from pathlib import PurePosixPath

from sqlalchemy import func, select

from .common import clean_filename, context, fail, owner, real_account, route, string
from .. import config, services
from ..database import Job, Repository, Snapshot, SourceFile
from ..integrations import github
from ..security.inputs import read_archive, redact


@route
def repositories(db, user, request, data):
    return services.repository_list(db, user)


def room(db, user):
    count = db.scalar(select(func.count()).select_from(Repository).where(Repository.user_id == user.id))
    if count >= 20:
        fail(409, "This workspace has reached its limit of 20 repositories.")


def queued(db, user, repo, files, branch, revision, *, interpret_workflows=False):
    job, schedule = services.enqueue(db, repo, files, branch, revision, interpret_workflows=interpret_workflows)
    if schedule:
        services.audit(db, user, "scan-submitted")
    result = services.repository_data(db, repo)
    result["job"] = services.job_data(job)
    return result, (lambda: services.WORK.submit(services.run_job, job.id)) if schedule else None


@route(upload=config.MAX_UPLOAD, developer_only=True)
def upload(db, user, request, data):
    real_account(user)
    name = clean_filename(data["filename"])
    if not name.lower().endswith(".zip"):
        fail(422, "Select a .zip archive containing supported source files.")
    if data.get("repo_id"):
        repo = owner(db, user, string(data, "repo_id", 32))
        if repo.origin != "upload":
            fail(422, "Upload a new revision for a ZIP repository.")
    else:
        room(db, user)
        repo = None
    files = read_archive(data["bytes"], config.MAX_FILES)
    if repo is None:
        repo = Repository(user_id=user.id, name=PurePosixPath(name).stem, origin="upload", private=1)
        db.add(repo)
        db.flush()
    return queued(db, user, repo, files, "upload", services.file_revision(files))


@route
def connect(db, user, request, data):
    real_account(user)
    url = string(data, "url", 400)
    ref = string(data, "ref", 250, "", minimum=0)
    user_token = string(data, "token", 500, "", minimum=0)
    token = github.credentials(user_token)
    details = github.repository(url, ref, token, allow_private=bool(user_token))
    repo = db.scalar(select(Repository).where(Repository.user_id == user.id, Repository.url == details["url"]))
    if repo is None:
        room(db, user)
        repo = Repository(user_id=user.id, origin="github", name=details["name"], url=details["url"], private=int(details["private"]))
        db.add(repo)
        db.flush()
    elif repo.private and not user_token:
        fail(403, "Supply your repository-scoped read token to update this private repository.")
    if details["private"]:
        repo.private = 1
    cached = db.scalar(select(Snapshot).where(Snapshot.repo_id == repo.id, Snapshot.branch == details["branch"],
                                               Snapshot.revision == details["revision"]))
    files = {}
    if not cached:
        project, revision = github.slug(url), details["revision"]
        archive = github.archive(project, revision, token) if token else github.public_archive(project, revision)
        files = read_archive(archive, config.MAX_FILES, strip_root=True)
    history = details["commits"]
    for commit in history:
        commit["message"] = redact(commit["message"])
    services.upsert_commits(db, repo, history)
    result, callback = queued(db, user, repo, files, details["branch"], details["revision"],
                              interpret_workflows=data.get("interpret_workflows") is True and not repo.private)
    result["branches"] = details["branches"]
    return result, callback


@route
def branches(db, user, request, data):
    repo = owner(db, user, request.path_params["repo_id"])
    if repo.origin != "github":
        return []
    if repo.private:
        fail(403, "Use the scan form with your repository-scoped token to list private branches.")
    project, token = github.slug(repo.url), github.public_token()
    github.metadata(project, token)
    rows = github.endpoint(project, "branches?per_page=100", token)
    return [row["name"] for row in rows]


@route
def remove(db, user, request, data):
    real_account(user)
    repo = owner(db, user, request.path_params["repo_id"])
    db.delete(repo)
    services.audit(db, user, "repository-deleted")
    return {"deleted": True}


@route
def job(db, user, request, data):
    row = db.get(Job, request.path_params["job_id"])
    if not row:
        fail(404, "Job not found.")
    repo = owner(db, user, row.repo_id)
    if request.method == "GET":
        return services.job_data(row)
    if row.status not in {"interrupted", "failed"} or not row.payload:
        fail(409, "This job is not eligible for retry.")
    services.ensure_job_room(db, repo)
    row.status, row.progress, row.stage = "queued", 0, "Queued"
    return services.job_data(row), lambda: services.WORK.submit(services.run_job, row.id)


@route
def architecture(db, user, request, data):
    snap, repo = context(db, user, request.path_params["snapshot_id"])
    return {**services.graph(db, snap), "snapshot": services.snapshot_data(snap), "repository": repo.name,
            "commits": services.commit_data(db, repo)}


@route
def sources(db, user, request, data):
    scope = db.execute(select(Snapshot.id, Snapshot.revision, Repository.url).join(Repository)
                       .where(Snapshot.id == request.path_params["snapshot_id"], Repository.user_id == user.id)).first()
    if scope is None:
        fail(404, "Snapshot not found.")
    path = request.query_params.get("path")
    if path is None:
        return list(db.scalars(select(SourceFile.path).where(SourceFile.snapshot_id == scope.id).order_by(SourceFile.path)))
    source = db.scalar(select(SourceFile.source).where(SourceFile.snapshot_id == scope.id, SourceFile.path == path))
    if source is None:
        fail(404, "Source file not found in this snapshot.")
    from urllib.parse import quote

    return {"path": path, "source": source,
            "url": f"{scope.url}/blob/{scope.revision}/{quote(path)}" if scope.url else None}


@route
def overview(db, user, request, data):
    snapshot_id = request.query_params.get("snapshot")
    snap = context(db, user, snapshot_id)[0] if snapshot_id else None
    return services.overview(db, user, snap)
