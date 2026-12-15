import hashlib
import json
import logging
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from itertools import groupby

from sqlalchemy import delete, func, insert, select, update
from sqlalchemy.orm import aliased, load_only

from . import demo
from .database import (
    DB, Audit, Commit, Component, Dependency, Impact, Incident, Job, LogRecord, LogUpload,
    Repository, Session, Snapshot, SourceFile, User, iso, uid, utcnow,
)
from .engines import impacttrace, incidentbrain, repomind, workflows
from .security.inputs import redact

WORK = ThreadPoolExecutor(max_workers=1, thread_name_prefix="impacttrace-analysis")
LOGGER = logging.getLogger("uvicorn.error.impacttrace")
SNAPSHOT_RETENTION = 12
MAX_PENDING_JOBS = 5
MAX_USER_PENDING_JOBS = 2
MAX_REPO_JOBS = 32


def public_user(user):
    return {"id": user.id, "name": user.name, "email": None if user.demo else user.email, "role": user.role,
            "demo": bool(user.demo), "preferences": user.preferences}


def audit(db, user, action):
    db.add(Audit(user_id=user.id, action=action))


def graph(db, snapshot):
    nodes = db.scalars(select(Component.evidence).where(Component.snapshot_id == snapshot.id).order_by(Component.qualified_name))
    edges = db.scalars(select(Dependency.evidence).where(Dependency.snapshot_id == snapshot.id)
                       .order_by(Dependency.source, Dependency.target))
    return {"nodes": list(nodes), "edges": list(edges), **{key: value for key, value in snapshot.findings.items() if key != "workflows"}}


def source_files(db, snapshot):
    return dict(db.execute(select(SourceFile.path, SourceFile.source).where(SourceFile.snapshot_id == snapshot.id)).all())


def snapshot_data(snapshot):
    return {"id": snapshot.id, "branch": snapshot.branch, "revision": snapshot.revision, "created": iso(snapshot.created),
            "files": snapshot.findings["files"], "components": snapshot.findings["components"]}


def job_data(job):
    return {"id": job.id, "repo_id": job.repo_id, "snapshot_id": job.snapshot_id, "status": job.status,
            "progress": job.progress, "stage": job.stage, "created": iso(job.created)}


def snapshot_history(db, repo_id):
    rows = db.scalars(select(Snapshot).where(Snapshot.repo_id == repo_id)
                      .order_by(Snapshot.created.desc(), Snapshot.id.desc()).limit(SNAPSHOT_RETENTION))
    return [snapshot_data(row) for row in rows]


def repository_summary(repo, snapshots, job):
    return {"id": repo.id, "name": repo.name, "origin": repo.origin, "url": repo.url, "private": bool(repo.private),
            "created": iso(repo.created), "snapshots": snapshots,
            "job": job_data(job) if job else None}


JOB_SUMMARY = load_only(Job.id, Job.repo_id, Job.snapshot_id, Job.status, Job.progress, Job.stage, Job.created)


def repository_data(db, repo):
    job = db.scalar(select(Job).options(JOB_SUMMARY).where(Job.repo_id == repo.id)
                    .order_by(Job.created.desc(), Job.id.desc()).limit(1))
    return repository_summary(repo, snapshot_history(db, repo.id), job)


def repository_list(db, user):
    repos = list(db.scalars(select(Repository).where(Repository.user_id == user.id)
                            .order_by(Repository.created.desc()).limit(25)))
    if not repos:
        return []
    ids = [repo.id for repo in repos]
    # Read job status first. A scan can commit between these two reads.
    # The client stops polling on completion, so it must see the new snapshot by then.
    candidate = aliased(Job)
    latest = (select(candidate.id).where(candidate.repo_id == Repository.id)
              .order_by(candidate.created.desc(), candidate.id.desc()).limit(1).correlate(Repository).scalar_subquery())
    jobs = {row.repo_id: row for row in db.scalars(select(Job).options(JOB_SUMMARY)
            .join(Repository, Job.id == latest).where(Repository.id.in_(ids)))}
    ranked = select(Snapshot.id, Snapshot.repo_id, Snapshot.created,
                    func.row_number().over(partition_by=Snapshot.repo_id,
                                           order_by=(Snapshot.created.desc(), Snapshot.id.desc())).label("position")
                    ).where(Snapshot.repo_id.in_(ids)).subquery()
    snapshots = defaultdict(list)
    for row in db.scalars(select(Snapshot).join(ranked, ranked.c.id == Snapshot.id)
                          .where(ranked.c.position <= SNAPSHOT_RETENTION).order_by(ranked.c.repo_id, ranked.c.position)):
        snapshots[row.repo_id].append(snapshot_data(row))
    return [repository_summary(repo, snapshots[repo.id], jobs.get(repo.id)) for repo in repos]


def discover_workflows(analysis, files):
    try:
        return workflows.discover(analysis, files)
    except Exception as error:
        LOGGER.error("Workflow discovery unavailable (%s)", type(error).__name__)
        return None


def store_snapshot(db, repo_id, files, branch, revision, analysis):
    repo = db.scalar(select(Repository).where(Repository.id == repo_id).with_for_update())
    if repo is None:
        raise ValueError("The repository is no longer available.")
    old = db.scalar(select(Snapshot).where(Snapshot.repo_id == repo_id, Snapshot.branch == branch, Snapshot.revision == revision))
    if old:
        return old
    ensure_capacity(db, repo)
    findings = {key: val for key, val in analysis.items() if key not in {"nodes", "edges"}}
    findings.update(files=len(files), components=len(analysis["nodes"]))
    findings["workflows"] = analysis["workflows"] if "workflows" in analysis else discover_workflows(analysis, files)
    snapshot = Snapshot(repo_id=repo_id, branch=branch, revision=revision, findings=findings)
    db.add(snapshot)
    db.flush()
    if files:
        db.execute(insert(SourceFile), [{"snapshot_id": snapshot.id, "path": path, "source": text}
                                       for path, text in files.items()])
    if analysis["nodes"]:
        db.execute(insert(Component), [{"snapshot_id": snapshot.id, "qualified_name": node["id"],
                                       "kind": node["kind"], "evidence": node} for node in analysis["nodes"]])
    if analysis["edges"]:
        db.execute(insert(Dependency), [{"snapshot_id": snapshot.id, "source": edge["source"],
                                        "target": edge["target"], "evidence": edge} for edge in analysis["edges"]])
    return snapshot


def ensure_capacity(db, repo):
    count = db.scalar(select(func.count()).select_from(Snapshot).where(Snapshot.repo_id == repo.id))
    if count >= SNAPSHOT_RETENTION:
        raise ValueError(f"This repository has reached its limit of {SNAPSHOT_RETENTION} snapshots.")


def ensure_snapshot_room(db, snapshot, model, maximum):
    db.execute(select(Snapshot.id).where(Snapshot.id == snapshot.id).with_for_update())
    count = db.scalar(select(func.count()).select_from(model).where(model.snapshot_id == snapshot.id))
    if count >= maximum:
        raise ValueError("This snapshot has reached its storage limit for this operation.")


def file_revision(files):
    digest = hashlib.sha256()
    # Include only validated resolver metadata when it can affect graph identity.
    aliases = getattr(files, "inventory", {}).get("aliases")
    if aliases:
        digest.update(b"tsconfig.paths\0" + json.dumps(aliases, sort_keys=True).encode() + b"\0")
    packages = getattr(files, "inventory", {}).get("packages")
    if packages:
        digest.update(b"package-inventory\0" + json.dumps(packages, sort_keys=True).encode() + b"\0")
    for name, contents in sorted(files.items()):
        digest.update(name.encode() + b"\0" + contents.encode() + b"\0")
    return digest.hexdigest()


def ensure_job_room(db, repo):
    active = Job.status.in_(["queued", "running"])
    queue = db.scalar(select(func.count()).select_from(Job).where(active))
    if queue >= MAX_PENDING_JOBS:
        raise ValueError("The analysis queue is full. Try again after the current scan finishes.")
    user_queue = db.scalar(select(func.count()).select_from(Job).join(Repository)
                           .where(active, Repository.user_id == repo.user_id))
    if user_queue >= MAX_USER_PENDING_JOBS:
        raise ValueError("This workspace has reached its concurrent scan limit.")


def enqueue(db, repo, files, branch, revision, *, interpret_workflows=False):
    active = db.scalar(select(Job).where(Job.repo_id == repo.id, Job.status.in_(["queued", "running"])).limit(1))
    if active:
        return active, False
    known = db.scalar(select(Snapshot).where(Snapshot.repo_id == repo.id, Snapshot.revision == revision, Snapshot.branch == branch))
    if known:
        previous = db.scalar(select(Job).where(Job.repo_id == repo.id, Job.snapshot_id == known.id, Job.status == "complete")
                             .order_by(Job.created.desc(), Job.id.desc()).limit(1))
        if previous:
            return previous, False
    else:
        ensure_job_room(db, repo)
        ensure_capacity(db, repo)
    total = db.scalar(select(func.count()).select_from(Job).where(Job.repo_id == repo.id))
    if total >= MAX_REPO_JOBS:
        raise ValueError("This repository has reached its scan history limit.")
    job = (Job(repo_id=repo.id, snapshot_id=known.id, status="complete", progress=100, stage="Reused cached revision")
           if known else Job(repo_id=repo.id, payload={"files": files, "branch": branch, "revision": revision,
                                                      "inventory": getattr(files, "inventory", {}),
                                                      "interpret_workflows": interpret_workflows}))
    db.add(job)
    db.flush()
    return job, not known


def run_job(job_id):
    with DB() as db:
        claimed = db.execute(update(Job).where(Job.id == job_id, Job.status == "queued")
                             .values(status="running", progress=15, stage="Parsing source files")
                             .returning(Job.payload)).first()
        db.commit()
        if claimed is None or claimed.payload is None:
            return
        payload = claimed.payload
    try:
        analysis = repomind.analyze(payload["files"], inventory=payload.get("inventory"))
        with DB.begin() as db:
            db.execute(update(Job).where(Job.id == job_id).values(progress=70, stage="Linking dependency evidence"))
        analysis["metrics"] = repomind.graph_metrics(analysis)
        with DB.begin() as db:
            db.execute(update(Job).where(Job.id == job_id).values(progress=85, stage="Discovering workflow candidates"))
        analysis["workflows"] = discover_workflows(analysis, payload["files"])
        with DB.begin() as db:
            job = db.get(Job, job_id)
            if job is None:
                return
            snapshot = store_snapshot(db, job.repo_id, payload["files"], payload["branch"], payload["revision"], analysis)
            job.snapshot_id = snapshot.id
            job.payload = None
            job.progress = 100
            job.status = "complete"
            job.stage = "Snapshot ready"
            snapshot_id = snapshot.id
        if payload.get("interpret_workflows"):
            enrich_workflows(job_id, snapshot_id)
    except Exception as error:
        LOGGER.error("Repository analysis failed (%s)", type(error).__name__)
        with DB.begin() as db:
            db.execute(update(Job).where(Job.id == job_id).values(status="failed", stage="Analysis failed. Retry this job."))


def enrich_workflows(job_id, snapshot_id):
    from .api.workflow import interpret_import

    try:
        with DB.begin() as db:
            result = interpret_import(db, snapshot_id)
        notice = "Workflow interpretation ready" if result == "complete" else "Static workflow ready"
    except Exception as error:
        LOGGER.info("Optional workflow interpretation unavailable (%s)", type(error).__name__)
        notice = "Static workflow ready"
    try:
        with DB.begin() as db:
            db.execute(update(Job).where(Job.id == job_id, Job.status == "complete").values(stage=notice))
    except Exception as error:
        LOGGER.info("Could not update optional workflow job status (%s)", type(error).__name__)


def recover_jobs():
    with DB.begin() as db:
        db.execute(update(Job).where(Job.status == "running").values(status="interrupted", stage="Interrupted. Retry this job."))
        queued = list(db.scalars(select(Job.id).where(Job.status == "queued").order_by(Job.created).limit(MAX_PENDING_JOBS)))
        db.execute(delete(Session).where(Session.expires < utcnow()))
        db.execute(delete(User).where(User.demo == 1, User.created < utcnow() - timedelta(hours=8)))
    for job in queued:
        WORK.submit(run_job, job)


def commit_data(db, repo):
    return list(db.scalars(select(Commit.details).where(Commit.repo_id == repo.id).limit(80)))


def upsert_commits(db, repo, history):
    existing = {row.sha: row for row in db.scalars(select(Commit).where(Commit.repo_id == repo.id))}
    for commit in history:
        sha = commit["sha"]
        if sha in existing:
            stored = existing[sha]
            stored.details = {**stored.details, **commit, "files": sorted(
                set(stored.details.get("files", [])) | set(commit.get("files", []))
            )}
        elif len(existing) < 80:
            item = Commit(repo_id=repo.id, sha=sha, details=commit)
            db.add(item)
            existing[sha] = item


def impact_data(impact):
    return {"id": impact.id, "title": impact.title, "kind": impact.kind, "snapshot_id": impact.snapshot_id,
            "created": iso(impact.created), "result": impact.result}


def incident_data(item):
    return {"id": item.id, "status": item.status, "created": iso(item.created), **item.details}


def ingest_logs(db, snapshot, repo, filename, text, deployments):
    records = incidentbrain.parse_logs(text, filename)
    if not records:
        raise ValueError("No readable event records were found.")
    db.execute(select(Snapshot.id).where(Snapshot.id == snapshot.id).with_for_update())
    total = db.scalar(select(func.count()).select_from(LogRecord).where(LogRecord.snapshot_id == snapshot.id))
    if total + len(records) > 8000:
        raise ValueError("This snapshot has reached its log record limit.")
    upload = LogUpload(snapshot_id=snapshot.id, filename=redact(filename)[:240], record_count=len(records))
    db.add(upload)
    db.flush()
    groups = defaultdict(list)
    for row in records:
        key = incidentbrain.fingerprint(row)
        row = {"id": uid(), **row}
        if key:
            groups[key].append(row)
        db.add(LogRecord(id=row["id"], snapshot_id=snapshot.id, upload_id=upload.id, timestamp=row["timestamp"],
                         severity=row["severity"], fingerprint=key, evidence=row))
    db.flush()

    if not groups:
        return {"upload_id": upload.id, "records": len(records), "incidents": [],
                "truncated": len(records) >= incidentbrain.MAX_RECORDS}
    incident_ids = dict(db.execute(select(Incident.fingerprint, Incident.id)
                                   .where(Incident.snapshot_id == snapshot.id)).all())
    if len(groups) > 200 or len(groups.keys() | incident_ids.keys()) > 300:
        raise ValueError("This upload exceeds the incident group limit. Narrow the log export and retry.")

    correlate = incidentbrain.correlator(graph(db, snapshot))
    commits = commit_data(db, repo)
    impacts = [impact_data(row) for row in db.scalars(select(Impact).where(Impact.snapshot_id == snapshot.id)
                                                       .order_by(Impact.created.desc()).limit(80))]
    existing = {row.fingerprint: row for row in db.scalars(select(Incident).where(
        Incident.id.in_([incident_ids[key] for key in groups if key in incident_ids])))}
    ranked = select(
        LogRecord.id, LogRecord.fingerprint,
        func.count().over(partition_by=LogRecord.fingerprint).label("total"),
        func.row_number().over(partition_by=LogRecord.fingerprint,
                               order_by=(LogRecord.timestamp, LogRecord.id)).label("position"),
    ).where(LogRecord.snapshot_id == snapshot.id, LogRecord.fingerprint.in_(groups)).subquery()
    samples = db.execute(select(ranked.c.fingerprint, ranked.c.total, LogRecord.evidence)
                         .join(LogRecord, LogRecord.id == ranked.c.id).where(ranked.c.position <= 400)
                         .order_by(ranked.c.fingerprint, ranked.c.position).execution_options(yield_per=400))
    updated = {}
    for key, sample in groupby(samples, key=lambda row: row.fingerprint):
        rows = list(sample)
        all_items = [row.evidence for row in rows]
        incident = existing.get(key)
        earlier = incident.details.get("deployments", []) if incident else []
        evidence_events = {(item["timestamp"], item.get("label", "")): item for item in [*earlier, *deployments]}
        correlated = correlate(all_items, commits, list(evidence_events.values())[-40:], impacts)
        row = all_items[0]
        severity = "critical" if any(entry["severity"] == "CRITICAL" for entry in all_items) else "error"
        details = {**correlated, "title": row["exception"] or row["message"][:140] or "HTTP failure",
                   "message": row["message"], "severity": severity, "count": rows[0].total,
                   "sample_count": len(all_items), "records": all_items[:60]}
        if incident:
            incident.details = details
        else:
            incident = Incident(snapshot_id=snapshot.id, fingerprint=key, details=details)
            db.add(incident)
        updated[key] = incident
    db.flush()
    return {"upload_id": upload.id, "records": len(records), "incidents": [incident_data(updated[key]) for key in groups],
            "truncated": len(records) >= incidentbrain.MAX_RECORDS}


def create_demo(db, user):
    repo = Repository(user_id=user.id, name="checkout-service", origin="demo")
    db.add(repo)
    db.flush()
    files = demo.sources()
    parsed = repomind.analyze(files)
    parsed["metrics"] = repomind.graph_metrics(parsed)
    snapshot = store_snapshot(db, repo.id, files, "main", demo.COMMIT, parsed)
    upsert_commits(db, repo, demo.history())
    db.add(Job(repo_id=repo.id, snapshot_id=snapshot.id, status="complete", progress=100, stage="Snapshot ready"))
    diff = "--- a/store/pricing.py\n+++ b/store/pricing.py\n@@ -4,5 +4,5 @@\n"
    impact = impacttrace.compute(parsed, impacttrace.parse_diff(diff))
    db.add(Impact(snapshot_id=snapshot.id, title="Discount rollout", kind="diff", result=impact))
    db.flush()
    ingest_logs(db, snapshot, repo, "checkout.log", demo.logs(),
                [{"label": "Checkout rollout", "timestamp": "2026-12-10T08:35:00Z"}])
    return repo


def overview(db, user, snapshot=None):
    ids = [snapshot.id] if snapshot else select(Snapshot.id).join(Repository).where(Repository.user_id == user.id)
    repo_count = db.scalar(select(func.count()).select_from(Repository).where(Repository.user_id == user.id))
    kinds = dict(db.execute(select(Component.kind, func.count()).where(Component.snapshot_id.in_(ids)).group_by(Component.kind)).all())
    edge_count = db.scalar(select(func.count()).select_from(Dependency).where(Dependency.snapshot_id.in_(ids)))
    files = db.scalar(select(func.count()).select_from(SourceFile).where(SourceFile.snapshot_id.in_(ids)))
    analysis = list(db.execute(select(Impact.id, Impact.title, Impact.created)
                               .where(Impact.snapshot_id.in_(ids)).order_by(Impact.created.desc()).limit(15)))
    risk_level = Impact.result["risk"].as_string()
    risk = dict(db.execute(select(risk_level, func.count()).where(Impact.snapshot_id.in_(ids)).group_by(risk_level)).all())
    incidents = list(db.execute(select(Incident.id, Incident.details["title"].as_string().label("title"), Incident.created)
                                .where(Incident.snapshot_id.in_(ids)).order_by(Incident.created.desc()).limit(15)))
    severity_level = Incident.details["severity"].as_string()
    severity = dict(db.execute(select(severity_level, func.count()).where(Incident.snapshot_id.in_(ids)).group_by(severity_level)).all())
    findings = [snapshot.findings] if snapshot else list(db.scalars(select(Snapshot.findings).where(Snapshot.id.in_(ids))))
    cycles = sum(len(row.get("metrics", {}).get("cycles", [])) for row in findings)
    jobs = list(db.execute(select(Job.id, Job.stage, Job.created).join(Repository).where(Repository.user_id == user.id)
                           .order_by(Job.created.desc()).limit(15)))
    activity = [
        *[{"id": row.id, "title": row.stage, "kind": "scan", "created": iso(row.created)} for row in jobs],
        *[{"id": row.id, "title": row.title, "kind": "impact", "created": iso(row.created)} for row in analysis[:15]],
        *[{"id": row.id, "title": row.title, "kind": "incident", "created": iso(row.created)} for row in incidents],
    ]
    return {"repositories": repo_count, "files": files, "components": sum(kinds.values()), "apis": kinds.get("api", 0),
            "dependencies": edge_count, "cycles": cycles, "incidents": sum(severity.values()), "kinds": kinds,
            "risk": risk, "severity": severity,
            "depth": max((row.get("metrics", {}).get("depth", 0) for row in findings), default=0),
            "activity": sorted(activity, key=lambda row: row["created"], reverse=True)[:15]}
