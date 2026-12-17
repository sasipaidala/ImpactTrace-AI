import logging
import secrets
import threading
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from ipaddress import ip_address

from sqlalchemy import text
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from . import config, services
from .api import accounts, ai_access, analysis, intelligence, recovery, registration, repositories, workflow
from .api.health import repository_health
from .database import Base, DB, engine

LOGGER = logging.getLogger("uvicorn.error.impacttrace")
SCHEMA_REVISION = "0006"
READY_LOCK = threading.Lock()
READY_TTL_SECONDS = 5
ready_result = None


def check_database():
    with DB() as db:
        if config.PRODUCTION:
            revisions = db.scalars(text("SELECT version_num FROM alembic_version")).all()
            if revisions != [SCHEMA_REVISION]:
                raise RuntimeError("Database schema revision differs from the release.")
        else:
            db.execute(text("SELECT 1"))


@asynccontextmanager
async def lifespan(_):
    if not config.PRODUCTION and engine.dialect.name == "sqlite":
        await run_in_threadpool(Base.metadata.create_all, engine)
    if config.PRODUCTION:
        try:
            await run_in_threadpool(check_database)
        except Exception:
            raise RuntimeError("Deployment database is unavailable or not at the expected schema revision.") from None
    await run_in_threadpool(registration.clean_expired)
    await run_in_threadpool(services.recover_jobs)
    try:
        yield
    finally:
        await run_in_threadpool(engine.dispose)


try:
    from fastapi import FastAPI
except ImportError:
    if config.PRODUCTION:
        raise
    from starlette.applications import Starlette

    LOGGER.warning("Using the local Starlette fallback. Install requirements.txt for the FastAPI runtime.")
    app = Starlette(lifespan=lifespan)
else:
    app = FastAPI(title="ImpactTrace AI", version="1.0", lifespan=lifespan,
                  docs_url=None if config.PRODUCTION else "/docs", redoc_url=None,
                  openapi_url=None if config.PRODUCTION else "/openapi.json")


async def error_response(_request: Request, error: HTTPException):
    return JSONResponse({"detail": error.detail, "status": error.status_code}, status_code=error.status_code,
                        headers=error.headers)


async def unknown_error(_request: Request, error: Exception):
    LOGGER.error("Request failed (%s)", type(error).__name__)
    return JSONResponse({"detail": "The server could not complete this request.", "status": 500}, status_code=500)


app.add_exception_handler(HTTPException, error_response)
app.add_exception_handler(Exception, unknown_error)


class RequestPolicy:
    def __init__(self, app):
        self.app = app
        self.events = defaultdict(deque)
        self.lock = threading.Lock()
        self.analysis_slots = threading.BoundedSemaphore(2)
        self.demo_slot = threading.BoundedSemaphore(1)
        self.scan_slot = threading.BoundedSemaphore(1)

    def limit(self, scope, address):
        path = scope["path"]
        if path.startswith("/api/v1/auth/recovery/"):
            category, limit = "recovery", 10
        elif path.startswith("/api/v1/auth/") and path.endswith(("/login", "/register", "/register/resend", "/register/verify", "/demo", "/password")):
            category, limit = "auth", 10
        elif path.endswith(("/repositories/github", "/branches")) or path.startswith("/api/v1/pull-requests/"):
            category, limit = "github", 12
        elif path.startswith("/api/v1/auth/"):
            category, limit = "session", 60
        elif path.startswith(("/api/v1/report/", "/api/v1/reports/")) or (
            scope["method"] == "POST" and path.startswith((
                "/api/v1/impacts/", "/api/v1/simulations/", "/api/v1/assistant/", "/api/v1/logs/", "/api/v1/repository-health/",
                "/api/v1/jobs/", "/api/v1/repositories/upload", "/api/v1/workflows/",
            ))
        ) or (path.startswith("/api/v1/logs/") and scope["query_string"]):
            category, limit = "workspace-write-or-export", 60
        else:
            category, limit = "request", 240
        key = (address, category)
        now = time.monotonic()
        with self.lock:
            if key not in self.events and len(self.events) > 4000:
                self.events = defaultdict(deque, {item: dates for item, dates in self.events.items() if dates[-1] > now - 60})
                if len(self.events) > 4000:
                    return False
            seen = self.events[key]
            while seen and seen[0] < now - 60:
                seen.popleft()
            if len(seen) >= limit:
                return False
            seen.append(now)
            return True

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        path = scope["path"]
        started = False

        async def secure_send(message):
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
                headers = [(b"x-content-type-options", b"nosniff"), (b"referrer-policy", b"no-referrer"),
                           (b"x-frame-options", b"DENY"), (b"cache-control", b"no-store")]
                if path.startswith("/api/"):
                    headers.extend([(b"permissions-policy", b"camera=(), microphone=(), geolocation=()"),
                                    (b"content-security-policy", b"default-src 'none'; frame-ancestors 'none'")])
                if config.PRODUCTION:
                    headers.append((b"strict-transport-security", b"max-age=31536000"))
                names = {name for name, _ in headers}
                message["headers"] = [
                    (name, value) for name, value in message.get("headers", []) if name.lower() not in names
                ] + headers
            await send(message)

        upload = config.MAX_UPLOAD if path.endswith("/repositories/upload") else config.MAX_LOG if path.endswith("/logs/upload") else 1_200_000
        limit = upload + 120_000
        headers = dict(scope["headers"])
        address = (scope.get("client") or ("unknown",))[0]
        if config.PRODUCTION and (path == "/api" or path.startswith("/api/")):
            secret = config.PAGES_PROXY_SECRET.encode("ascii")
            proxy_headers = [value for name, value in scope["headers"] if name == b"x-impacttrace-proxy"]
            client_headers = [value for name, value in scope["headers"] if name == b"x-impacttrace-client"]
            try:
                if len(proxy_headers) != 1 or not secrets.compare_digest(proxy_headers[0], secret):
                    raise ValueError
                if len(client_headers) != 1 or b"%" in client_headers[0]:
                    raise ValueError
                client_ip = ip_address(client_headers[0].decode("ascii"))
                address = str(getattr(client_ip, "ipv4_mapped", None) or client_ip)
                countries = [value for name, value in scope["headers"] if name == b"x-impacttrace-country"]
                if len(countries) == 1 and len(countries[0]) == 2 and countries[0].isalpha() and countries[0].isupper():
                    scope.setdefault("state", {})["impacttrace_country"] = countries[0].decode("ascii")
            except ValueError:
                return await JSONResponse({"detail": "Use the approved application API endpoint."}, status_code=403)(
                    scope, receive, secure_send)
        scope.setdefault("state", {})["impacttrace_client"] = address
        try:
            announced = int(headers.get(b"content-length", b"0"))
        except ValueError:
            announced = limit + 1
        if not 0 <= announced <= limit:
            return await JSONResponse({"detail": "Request exceeds the configured size limit."}, status_code=413)(
                scope, receive, secure_send)
        if path.startswith("/api/") and not self.limit(scope, address):
            LOGGER.info("Request rate limited")
            return await JSONResponse({"detail": "Too many requests. Try again in a minute."}, status_code=429,
                                      headers={"Retry-After": "60"})(scope, receive, secure_send)

        consumed = 0

        async def limited_receive():
            nonlocal consumed
            message = await receive()
            consumed += len(message.get("body", b""))
            if consumed > limit:
                raise HTTPException(413, "Request exceeds the configured size limit.")
            return message

        write = scope["method"] == "POST" and path.startswith("/api/v1/")
        heavy = (write and (
            path.endswith(("/upload", "/sample", "/github", "/login", "/register", "/register/resend", "/password"))
            or path.startswith(("/api/v1/impacts/", "/api/v1/simulations/", "/api/v1/pull-requests/",
                                "/api/v1/assistant/", "/api/v1/reports/", "/api/v1/repository-health/"))
        )) or (scope["method"] == "GET" and path.startswith("/api/v1/") and (
            path.startswith("/api/v1/report/") or path.endswith("/branches")
            or (path.startswith("/api/v1/logs/") and b"format=csv" in scope["query_string"])
        ))
        if write and path == "/api/v1/auth/demo":
            slot = self.demo_slot
        elif write and (path in {"/api/v1/repositories/github", "/api/v1/repositories/upload"}
                        or path.startswith("/api/v1/jobs/")):
            slot = self.scan_slot
        else:
            slot = self.analysis_slots if heavy else None
        if slot and not slot.acquire(blocking=False):
            return await JSONResponse({"detail": "Analysis capacity is busy. Retry shortly."},
                                      headers={"Retry-After": "5"}, status_code=503)(scope, receive, secure_send)
        try:
            await self.app(scope, limited_receive, secure_send)
        except Exception as error:
            LOGGER.error("Request failed (%s)", type(error).__name__)
            if not started:
                await JSONResponse({"detail": "The server could not complete this request.", "status": 500},
                                   status_code=500)(scope, receive, secure_send)
        finally:
            if slot:
                slot.release()


app.add_middleware(CORSMiddleware, allow_origins=list(config.ORIGINS), allow_credentials=True,
                   allow_methods=["GET", "POST", "DELETE", "PATCH", "OPTIONS"],
                   allow_headers=["Authorization", "Content-Type"])
app.add_middleware(RequestPolicy)


async def health(_request: Request):
    return JSONResponse({"status": "ok", "demo": config.DEMO})


async def ready(_request: Request):
    global ready_result
    if not config.PRODUCTION:
        return readiness_response(await probe_database())
    if ready_result is not None and time.monotonic() - ready_result[0] < READY_TTL_SECONDS:
        return readiness_response(ready_result[1])
    if not READY_LOCK.acquire(blocking=False):
        return readiness_response(False)
    try:
        available = await probe_database()
        ready_result = (time.monotonic(), available)
        return readiness_response(available)
    finally:
        READY_LOCK.release()


async def probe_database():
    try:
        await run_in_threadpool(check_database)
        return True
    except Exception:
        return False


def readiness_response(available):
    if available:
        return JSONResponse({"status": "ready"})
    return JSONResponse({"status": "unavailable"}, status_code=503)


def add(path, endpoint, methods):
    if hasattr(app, "add_api_route"):
        for method in methods:
            app.add_api_route(path, endpoint, methods=[method], name=f"{endpoint.__name__}_{method.lower()}",
                              response_class=JSONResponse)
    else:
        app.add_route(path, endpoint, methods=methods)


add("/health", health, ["GET"])
add("/ready", ready, ["GET"])
routes = [
    ("/auth/register", accounts.register, ["POST"]), ("/auth/login", accounts.login, ["POST"]),
    ("/auth/register/resend", registration.resend, ["POST"]), ("/auth/register/verify", registration.verify, ["POST"]),
    ("/auth/recovery/start", recovery.start, ["POST"]), ("/auth/recovery/resend", recovery.resend, ["POST"]),
    ("/auth/recovery/verify", recovery.verify, ["POST"]), ("/auth/recovery/reset", recovery.reset, ["POST"]),
    ("/auth/refresh", accounts.refresh, ["POST"]), ("/auth/logout", accounts.logout, ["POST"]),
    ("/auth/demo", accounts.enter_demo, ["POST"]), ("/auth/password", accounts.password, ["POST"]),
    ("/users/me", accounts.me, ["GET"]), ("/settings", accounts.settings, ["PATCH"]),
    ("/admin/audit", accounts.admin_audit, ["GET"]),
    ("/overview", repositories.overview, ["GET"]), ("/repositories", repositories.repositories, ["GET"]),
    ("/repositories/upload", repositories.upload, ["POST"]), ("/repositories/github", repositories.connect, ["POST"]),
    ("/repositories/{repo_id}/branches", repositories.branches, ["GET"]),
    ("/repositories/{repo_id}", repositories.remove, ["DELETE"]),
    ("/jobs/{job_id}", repositories.job, ["GET", "POST"]),
    ("/ai-access", ai_access.access, ["GET", "POST", "DELETE"]),
    ("/workflows/{snapshot_id}", workflow.workspace, ["GET", "POST"]),
    ("/architecture/{snapshot_id}", repositories.architecture, ["GET"]),
    ("/dependencies/{snapshot_id}", repositories.architecture, ["GET"]),
    ("/sources/{snapshot_id}", repositories.sources, ["GET"]),
    ("/impacts/{snapshot_id}", analysis.impacts, ["GET", "POST"]),
    ("/simulations/{snapshot_id}", analysis.simulations, ["POST"]),
    ("/pull-requests/{snapshot_id}", analysis.compare, ["POST"]),
    ("/logs/{snapshot_id}", analysis.logs, ["GET"]),
    ("/logs/{snapshot_id}/upload", analysis.upload_logs, ["POST"]),
    ("/logs/{snapshot_id}/sample", analysis.demo_logs, ["POST"]),
    ("/incidents/{snapshot_id}", analysis.incidents, ["GET"]),
    ("/incident/{incident_id}", analysis.incident, ["GET", "PATCH"]),
    ("/history/{snapshot_id}", analysis.history, ["GET"]),
    ("/assistant/{snapshot_id}", intelligence.assistant, ["POST"]),
    ("/repository-health/{snapshot_id}", repository_health, ["GET", "POST"]),
    ("/reports/{snapshot_id}", intelligence.reports, ["GET", "POST"]),
    ("/report/{report_id}", intelligence.report_item, ["GET", "DELETE"]),
]
for path, endpoint, methods in routes:
    add(f"/api/v1{path}", endpoint, methods)
