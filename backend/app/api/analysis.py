import csv
import difflib
import io
import json
import re

from sqlalchemy import select
from starlette.responses import Response

from .common import clean_filename, context, fail, integer, route, string
from .. import config, demo, services
from ..database import Impact, Incident, LogRecord, Snapshot, utcnow
from ..engines import impacttrace, incidentbrain, repomind
from ..integrations import github
from ..security.inputs import FILE_LIMIT, read_archive, redact


def complete_impact(db, snapshot, user, kind, title, result):
    services.ensure_snapshot_room(db, snapshot, Impact, 100)
    item = Impact(snapshot_id=snapshot.id, kind=kind, title=redact(title)[:220], result=result)
    db.add(item)
    db.flush()
    services.audit(db, user, "impact-recorded")
    return services.impact_data(item)


@route
def impacts(db, user, request, data):
    snap, _ = context(db, user, request.path_params["snapshot_id"])
    graph = services.graph(db, snap) if request.method == "POST" else None
    if request.method == "GET":
        rows = db.scalars(select(Impact).where(Impact.snapshot_id == snap.id).order_by(Impact.created.desc()).limit(50))
        return [services.impact_data(row) for row in rows]
    mode = string(data, "mode", 20, "component")
    if mode == "component":
        component = string(data, "component", 1000)
        if not any(node["id"] == component for node in graph["nodes"]):
            fail(404, "Component not found in this snapshot.")
        result = impacttrace.compute(graph, selection=component)
        title = f"Change to {component}"
    elif mode == "diff":
        diff = string(data, "diff", 250_000, trim=False)
        changes = impacttrace.parse_diff(diff)
        if not changes:
            fail(422, "Provide a unified Git diff containing supported source paths.")
        result = impacttrace.compute(graph, changes=changes)
        result["diff"] = redact(diff)
        result["limitations"] = ["Unified diff mapped to the selected snapshot. Select the base revision for best accuracy."]
        title = "Uploaded Git diff"
    else:
        fail(422, "Choose a component or a unified diff.")
    return complete_impact(db, snap, user, mode, title, result)


@route
def simulations(db, user, request, data):
    snap, _ = context(db, user, request.path_params["snapshot_id"])
    path = string(data, "path", 500)
    proposed = string(data, "proposed", FILE_LIMIT, minimum=0, trim=False)
    if len(proposed.encode()) > FILE_LIMIT:
        fail(413, "Proposed source exceeds the source file size limit.")
    result = impacttrace.simulate(services.source_files(db, snap), services.graph(db, snap), path, proposed)
    if "diff" in result:
        result["diff"] = redact(result["diff"])
    return complete_impact(db, snap, user, "simulation", f"Simulate {path}", result)


def materialize_revision(db, repo, project, ref, token):
    branch = ref
    stored = db.scalar(select(Snapshot).where(Snapshot.repo_id == repo.id, Snapshot.revision == ref).limit(1))
    if stored:
        return stored, services.source_files(db, stored), services.graph(db, stored)
    services.ensure_capacity(db, repo)
    files = read_archive(github.archive(project, ref, token), config.MAX_FILES, strip_root=True)
    graph = repomind.analyze(files)
    graph["metrics"] = repomind.graph_metrics(graph)
    return services.store_snapshot(db, repo.id, files, branch, ref, graph), files, graph


@route
def compare(db, user, request, data):
    _, repo = context(db, user, request.path_params["snapshot_id"])
    if repo.origin != "github":
        fail(422, "Connect a GitHub repository to load commits and pull requests.")
    mode = string(data, "mode", 20, "pull-request")
    if mode not in {"pull-request", "commit", "compare"}:
        fail(422, "Choose pull request, commit, or compare.")
    token_value = string(data, "token", 500, "", minimum=0)
    if repo.private and not token_value:
        fail(403, "Supply your repository-scoped read token.")
    token = github.credentials(token_value)
    project = github.slug(repo.url)
    github.metadata(project, token, allow_private=bool(token_value))
    number = integer(data, "number", 1, 2147483647, 1)
    base = string(data, "base", 250, "", minimum=0)
    head = string(data, "head", 250, "", minimum=0)
    details = github.change_info(project, mode, base, head, number, token)
    # PR file changes use the merge base. Preserve both the actual base tip and merge base.
    base_sha, head_sha = details.get("merge_base", details["base"]), details["head"]
    snapshot, old, graph = materialize_revision(db, repo, project, base_sha, token)
    if details["head_repo"] == project:
        _, new, new_graph = materialize_revision(db, repo, project, head_sha, token)
    else:
        github.metadata(details["head_repo"], token, allow_private=bool(token_value))
        new = read_archive(github.archive(details["head_repo"], head_sha, token), config.MAX_FILES, strip_root=True)
        new_graph = repomind.analyze(new)
    changes = {}
    diffs = []
    summaries = []
    renames = {item["filename"]: item["previous_filename"] for item in details["files"] if item.get("previous_filename")}
    renamed_from = set(renames.values())
    for path in sorted(set(old).union(new) - renamed_from):
        old_path = renames.get(path, path)
        before, after = old.get(old_path, ""), new.get(path, "")
        if before == after and old_path == path:
            continue
        patch = "\n".join(difflib.unified_diff(before.splitlines(), after.splitlines(),
                                              f"a/{old_path}" if old_path in old else "/dev/null",
                                              f"b/{path}" if path in new else "/dev/null", lineterm=""))
        if patch:
            changes.update(impacttrace.parse_diff(patch))
            if len(diffs) < 60:
                diffs.append(patch[:12_000])
        else:
            changes[path] = {"old_path": old_path, "ranges": []}
    for item in details.pop("files"):
        summaries.append({"path": redact(item["filename"]), "status": item["status"],
                          "additions": item["additions"], "deletions": item["deletions"],
                          "patch_available": bool(item.get("patch"))})
    result = impacttrace.compute(graph, changes, next_graph=new_graph)
    result.update(diff=redact("\n".join(diffs)[:200_000]), git={**details, "files": summaries})
    result["limitations"] = (
        ["GitHub returned an incomplete file list. Source comparison was recomputed from retrieved snapshots."]
        if details["incomplete"] else []
    )
    if any(not item["patch_available"] for item in summaries):
        result["limitations"].append("GitHub omitted some patches. Source changes were recomputed from source snapshots.")
    if mode == "commit":
        services.upsert_commits(db, repo, [{"sha": head_sha, "message": details["title"], "timestamp": None,
                                            "files": sorted(changes)}])
    return complete_impact(db, snapshot, user, mode, details["title"], result)


def deployments(raw):
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            fail(422, "Deployment events must be a JSON list.")
    if not isinstance(raw, list) or len(raw) > 20:
        fail(422, "Supply at most 20 deployment events.")
    for event in raw:
        if not isinstance(event, dict) or not isinstance(event.get("timestamp"), str) or not incidentbrain.timestamp(event["timestamp"]):
            fail(422, "Each deployment needs a valid ISO timestamp.")
        if not isinstance(event.get("label", ""), str):
            fail(422, "A deployment label must be text.")
    return [{"timestamp": incidentbrain.timestamp(event["timestamp"]), "label": redact(event.get("label", "")[:160])}
            for event in raw]


@route(upload=config.MAX_LOG)
def upload_logs(db, user, request, data):
    snap, repo = context(db, user, request.path_params["snapshot_id"])
    filename = clean_filename(data["filename"])
    if filename.lower().rsplit(".", 1)[-1] not in {"txt", "log", "csv", "json", "jsonl", "ndjson"}:
        fail(422, "Supported log formats are TXT, LOG, CSV, JSON and JSONL.")
    try:
        text = data["bytes"].decode("utf-8-sig")
    except UnicodeError:
        fail(422, "Upload UTF-8 encoded log text.")
    if "\0" in text:
        fail(422, "Upload text logs without binary content.")
    services.audit(db, user, "logs-ingested")
    try:
        return services.ingest_logs(db, snap, repo, filename, text, deployments(data.get("deployments", "[]")))
    except csv.Error:
        fail(422, "The CSV log contains a malformed row or oversized field.")


@route
def demo_logs(db, user, request, data):
    snap, repo = context(db, user, request.path_params["snapshot_id"])
    if not user.demo:
        fail(403, "Sample logs are available in the demo workspace.")
    return services.ingest_logs(db, snap, repo, "checkout.log", demo.logs(),
                                [{"timestamp": "2026-12-10T08:35:00Z", "label": "Checkout rollout"}])


def filtered_logs(db, snapshot, params):
    conditions = [LogRecord.snapshot_id == snapshot.id]
    if severity := params.get("severity"):
        conditions.append(LogRecord.severity == severity.upper())
    if start := incidentbrain.timestamp(params.get("from")):
        conditions.append(LogRecord.timestamp >= start)
    if end := incidentbrain.timestamp(params.get("to")):
        conditions.append(LogRecord.timestamp <= end)
    query = params.get("q", "").casefold()[:200]
    exception = params.get("exception", "").casefold()[:120]
    if query:
        from sqlalchemy import String, cast

        conditions.append(cast(LogRecord.evidence, String).icontains(query, autoescape=True))
    if exception:
        conditions.append(LogRecord.evidence["exception"].as_string().icontains(exception, autoescape=True))
    return select(LogRecord.evidence).where(*conditions).order_by(LogRecord.timestamp.desc(), LogRecord.id)


@route
def logs(db, user, request, data):
    snap, _ = context(db, user, request.path_params["snapshot_id"])
    params = request.query_params
    statement = filtered_logs(db, snap, params)
    if params.get("format") == "csv":
        outfile = io.StringIO()
        writer = csv.writer(outfile)
        fields = ["timestamp", "severity", "exception", "message", "request_id", "status_code", "route", "service"]
        writer.writerow(fields)
        for row in db.scalars(statement.limit(3000)):
            cells = [str(row[field]) if row[field] is not None else "" for field in fields]
            writer.writerow(["'" + cell if re.match(r"^\s*[=+\-@]", cell) else cell for cell in cells])
        return Response(outfile.getvalue(), media_type="text/csv", headers={"Content-Disposition": 'attachment; filename="logs.csv"'})
    offset = integer(params, "offset", 0, 8000, 0)
    limit = integer(params, "limit", 1, 150, 50)
    rows = list(db.scalars(statement.offset(offset).limit(limit + 1)))
    return {"records": rows[:limit], "offset": offset, "more": len(rows) > limit}


@route
def incidents(db, user, request, data):
    snap, _ = context(db, user, request.path_params["snapshot_id"])
    query = select(Incident).where(Incident.snapshot_id == snap.id)
    status = request.query_params.get("status")
    if status:
        query = query.where(Incident.status == status)
    offset = integer(request.query_params, "offset", 0, 300, 0)
    rows = db.scalars(query.order_by(Incident.created.desc()).offset(offset).limit(50))
    return [services.incident_data(row) for row in rows]


@route
def incident(db, user, request, data):
    row = db.get(Incident, request.path_params["incident_id"])
    if row is None:
        fail(404, "Incident not found.")
    context(db, user, row.snapshot_id)
    if request.method == "PATCH":
        status = string(data, "status", 20)
        if status not in {"open", "investigating", "resolved", "archived"}:
            fail(422, "Select a supported incident status.")
        row.status = status
        services.audit(db, user, "incident-status-updated")
    return services.incident_data(row)


@route
def history(db, user, request, data):
    snap, repo = context(db, user, request.path_params["snapshot_id"])
    rows = list(db.scalars(select(Impact).join(Snapshot).where(Snapshot.repo_id == repo.id)
                           .order_by(Impact.created.desc()).limit(60)))
    return {
        "snapshots": services.snapshot_history(db, repo.id),
        "commits": services.commit_data(db, repo),
        "impacts": [services.impact_data(row) for row in rows], "selected": snap.id,
        "generated": utcnow().isoformat(),
    }
