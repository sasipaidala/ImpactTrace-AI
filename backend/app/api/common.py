import json
import logging
import re
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, OperationalError, TimeoutError
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from .. import config
from ..database import DB, Repository, Snapshot
from ..integrations.github import GitHubError
from ..security.auth import authenticate

LOGGER = logging.getLogger("uvicorn.error.impacttrace")


def fail(status, message):
    raise HTTPException(status, message)


def string(data, name, maximum, default=None, minimum=1, trim=True):
    value = data.get(name, default)
    if not isinstance(value, str):
        fail(422, f"{name.replace('_', ' ').capitalize()} must be text.")
    if trim:
        value = value.strip()
    if not minimum <= len(value) <= maximum or "\0" in value:
        fail(422, f"{name.replace('_', ' ').capitalize()} must contain {minimum}–{maximum} characters.")
    return value


def integer(data, name, low, high, default):
    supplied = data.get(name, default)
    if type(supplied) not in {int, str}:
        fail(422, f"{name} must be an integer.")
    try:
        value = int(supplied)
    except (ValueError, TypeError):
        fail(422, f"{name} must be an integer.")
    if not low <= value <= high:
        fail(422, f"{name} must be between {low} and {high}.")
    return value


def origin(request):
    if request.headers.get("origin") not in config.ORIGINS:
        fail(403, "This browser origin is not configured for sessions.")


def owner(db, user, repo_id):
    repo = db.scalar(select(Repository).where(Repository.id == repo_id, Repository.user_id == user.id))
    if repo is None:
        LOGGER.info("Repository scope denied")
        fail(404, "Repository not found.")
    return repo


def context(db, user, snapshot_id):
    row = db.execute(select(Snapshot, Repository).join(Repository)
                     .where(Snapshot.id == snapshot_id, Repository.user_id == user.id)).first()
    if not row:
        LOGGER.info("Snapshot scope denied")
        fail(404, "Snapshot not found.")
    return tuple(row)


def principal(db, request):
    user = authenticate(db, request.headers.get("authorization", ""))
    if user is None:
        fail(401, "Sign in to access this workspace.")
    return user


def authorize_upload(request, developer_only):
    with DB() as db:
        user = principal(db, request)
        if developer_only:
            real_account(user)
        elif snapshot_id := request.path_params.get("snapshot_id"):
            context(db, user, snapshot_id)


def real_account(user):
    if user.demo:
        fail(403, "Sign in with a developer account to connect your own repository.")


def route(handler=None, *, authenticated=True, upload=None, developer_only=False):
    def decorate(fn):
        async def handler(request: Request):
            data = {}
            if upload:
                await run_in_threadpool(authorize_upload, request, developer_only)
                async with request.form(max_files=1, max_fields=8, max_part_size=100_000) as form:
                    file = form.get("file")
                    if not hasattr(file, "read"):
                        fail(422, "Choose a file to upload.")
                    data = {key: item for key, item in form.items() if isinstance(item, str)}
                    data["filename"] = getattr(file, "filename", "") or ""
                    data["bytes"] = await file.read(upload + 1)
                    if not 0 < len(data["bytes"]) <= upload:
                        fail(413, "File is empty or exceeds the configured upload size.")
            elif request.method in {"POST", "PUT", "PATCH"}:
                raw = await request.body()
                try:
                    data = json.loads(raw) if raw else {}
                except (ValueError, UnicodeError, RecursionError):
                    fail(422, "Send a valid JSON object.")
                if not isinstance(data, dict):
                    fail(422, "Send a JSON object.")
            return await run_in_threadpool(invoke, fn, request, data, authenticated)

        handler.__name__ = fn.__name__
        handler.__doc__ = fn.__doc__
        return handler

    return decorate(handler) if handler else decorate


def invoke(fn, request, data, authenticated):
    try:
        with DB.begin() as db:
            user = principal(db, request) if authenticated else None
            result = fn(db, user, request, data)
            response, callback = result if isinstance(result, tuple) else (result, None)
        if callback:
            completed = callback()
            if isinstance(completed, Response):
                return completed
        return response if isinstance(response, Response) else JSONResponse(response)
    except ValueError as error:
        from ..security.inputs import redact

        if fn.__name__ in {"upload", "upload_logs"}:
            LOGGER.info("Upload input rejected")
        fail(422, redact(str(error))[:400] or "The supplied data could not be processed.")
    except RecursionError:
        fail(422, "The supplied data exceeds the supported nesting depth.")
    except GitHubError as error:
        LOGGER.info("GitHub request failed (HTTP %s, upstream %s, kind %s)", error.status, error.upstream_status, error.kind)
        headers = {"Retry-After": str(error.retry_after)} if error.retry_after else None
        raise HTTPException(error.status, str(error), headers=headers) from None
    except IntegrityError:
        fail(409, "That resource already exists or was changed in another request. Refresh and try again.")
    except (OperationalError, TimeoutError):
        fail(503, "The workspace database is temporarily unavailable. Try again shortly.")


def clean_filename(raw):
    name = raw.replace("\\", "/").rsplit("/", 1)[-1]
    return re.sub(r"[\x00-\x1f\x7f]", "", name)[:180]
