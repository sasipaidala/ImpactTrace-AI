import re
from collections import Counter

from sqlalchemy import select
from starlette.responses import Response

from .common import context, fail, route, string
from .. import config, services
from ..database import Impact, Incident, Report, SourceFile, iso, uid, utcnow
from ..integrations import gemini
from ..reports import report_bytes
from ..security.inputs import redact


@route
def assistant(db, user, request, data):
    snap, repo = context(db, user, request.path_params["snapshot_id"])
    question = redact(string(data, "question", 1000))
    graph = services.graph(db, snap)
    words = set(re.findall(r"[\w/]{3,}", question.lower())) - {"what", "how", "does", "the", "for", "can", "tell", "this", "are"}
    suggested = []
    focus = []
    if words.intersection({"incident", "cause", "error", "failure", "traceback"}):
        focus.append("incident")
        rows = db.scalars(select(Incident).where(Incident.snapshot_id == snap.id)
                          .order_by(Incident.created.desc(), Incident.id).limit(2))
        for row in rows:
            for entry in row.details["evidence"][:3]:
                suggested.append({"id": f"event-{entry['record']}-{entry['line']}", "path": entry["path"],
                                  "line": entry["line"], "end": entry["line"],
                                  "kind": "incident", "facts": {"traceback_location_matches_component": True},
                                  "description": f"{row.details['title']}: event {entry['record']} points to {entry['component']}."})
    if words.intersection({"impact", "risk", "change", "affected", "tests"}):
        focus.insert(0, "impact")
        rows = db.scalars(select(Impact).where(Impact.snapshot_id == snap.id)
                          .order_by(Impact.created.desc(), Impact.id).limit(2))
        for entry in rows:
            result = entry.result
            factors = ", ".join(f"{item['label']} +{item['points']}" for item in result["factors"] if item["points"])
            suggested.append({"id": f"impact-{entry.id}", "path": result["paths"][0] if result["paths"] else "",
                              "line": None, "end": None,
                              "kind": "impact", "facts": {"heuristic_score": result["score"]},
                              "description": f"{entry.title}: {result['score']}/100 heuristic. {factors}."})
    adjacency = {}
    for edge in graph["edges"]:
        adjacency.setdefault(edge["target"], []).append(edge["source"])

    def relevance(node):
        text = f"{node['id']} {node['path']} {node['kind']}".lower()
        return 4 * sum(word in text for word in words) + (node["kind"] == "api")

    ranked = sorted(graph["nodes"], key=relevance, reverse=True)
    for node in ranked[:max(0, 7 - len(suggested))]:
        callers = ", ".join(sorted(set(adjacency.get(node["id"], [])))[:3])
        extra = f" Static dependents include {callers}." if callers else ""
        suggested.append({"id": node["id"], "path": node["path"], "line": node["line"], "end": node["end"],
                          "kind": "component", "facts": {"type": node["kind"], "incoming_dependencies": len(set(adjacency.get(node["id"], [])))},
                          "description": f"{node['id']} is a {node['kind']} in this snapshot.{extra}"})
    paths = {entry["path"] for entry in suggested if entry["path"]}
    available_paths = set(db.scalars(select(SourceFile.path).where(SourceFile.snapshot_id == snap.id,
                                                                  SourceFile.path.in_(paths)))) if paths else set()
    evidence = []
    for entry in suggested:
        path = entry["path"]
        has_source = path in available_paths and redact(path) == path
        evidence.append({**entry, "id": redact(entry["id"]), "description": redact(entry["description"]),
                         "path": path if has_source else "",
                         "line": entry["line"] if has_source else None, "end": entry["end"] if has_source else None})
    engine = "Deterministic"
    notice = ""
    model = None
    if data.get("external") is True:
        if repo.private:
            notice = "External explanations are disabled for private repositories and ZIP uploads."
        elif not config.AI or not config.GEMINI_API_KEY:
            notice = "Gemini is disabled or missing its API key. Showing local evidence."
        elif evidence:
            try:
                result = gemini.explain(evidence, user.id, focus=" and ".join(focus) or "architecture")
                model, notice = result.model, result.notice
                evidence = [evidence[index] for index in result.evidence_indices]
                engine = "Gemini"
            except gemini.GeminiError as error:
                notice = str(error)
    answer = " ".join(entry["description"] for entry in evidence[:4])
    return {"answer": answer or "This snapshot has no matching analysis evidence.", "engine": engine,
            "model": model, "evidence": evidence, "notice": notice}


def report_data(row):
    return {"id": row.id, "title": row.title, "kind": row.kind, "created": iso(row.created), "snapshot_id": row.snapshot_id}


@route
def reports(db, user, request, data):
    snap, repo = context(db, user, request.path_params["snapshot_id"])
    if request.method == "GET":
        rows = db.scalars(select(Report).where(Report.snapshot_id == snap.id).order_by(Report.created.desc()).limit(60))
        return [report_data(row) for row in rows]
    kind = string(data, "kind", 35)
    if kind not in {"architecture", "dependencies", "impact", "pull-request", "incident", "combined"}:
        fail(422, "Choose a supported report type.")
    identifier = uid()
    title = f"{kind.replace('-', ' ').title()} report"
    sections = [("Scope and provenance", [
        f"Report ID: {identifier}", f"Repository: {repo.name}", f"Revision: {snap.revision}", f"Branch: {snap.branch}",
        f"Generated in UTC: {utcnow().isoformat(timespec='seconds')}",
        f"Data source: {'DEMO DATA' if user.demo else 'Authorized repository snapshot'}",
    ])]
    charts = {}
    graph = services.graph(db, snap)
    if kind in {"architecture", "dependencies", "combined"}:
        metrics = graph["metrics"]
        charts["Architecture findings"] = dict(Counter(node["kind"].title() for node in graph["nodes"]))
        sections.append(("Architecture findings", [
            f"{snap.findings['files']} Python files, {len(graph['nodes'])} components and {len(graph['edges'])} relationships.",
            f"Module dependency depth: {metrics['depth']}. Cyclic clusters: {len(metrics['clusters'])}.",
            *["Cycle: " + " → ".join(cycle) for cycle in metrics["cycles"][:12]],
            *[f"{edge['source']} → {edge['target']} ({edge['kind']}) • {edge['path']}:{edge['line']}"
              for edge in graph["edges"][:38]],
        ]))
    if kind in {"impact", "pull-request", "combined"}:
        impact_id = string(data, "analysis_id", 32) if data.get("analysis_id") is not None else None
        latest = select(Impact).where(Impact.snapshot_id == snap.id).order_by(Impact.created.desc()).limit(1)
        if kind == "pull-request":
            latest = latest.where(Impact.kind == "pull-request")
        record = db.scalar(latest.where(Impact.id == impact_id) if impact_id else latest)
        if impact_id and record is None:
            fail(404, "Impact analysis not found in this snapshot.")
        if record:
            result = record.result
            charts["Change impact"] = {"Changed": len(result["roots"]), "Direct": result["direct"], "Indirect": result["indirect"]}
            sections.append(("Change impact", [
                record.title, f"Risk indicator: {result['score']}/100 ({result['risk']}).",
                f"{result['direct']} direct and {result['indirect']} indirect dependents.",
                *[f"{item['label']}: +{item['points']}" for item in result["factors"] if item["points"]],
                *[f"{' → '.join(item['chain'])} • {item['path']}:{item['line']}" for item in result["affected"][:20]],
                *result["checks"], *result.get("limitations", []),
            ]))
        elif kind != "combined":
            fail(422, "Run a matching change analysis before generating this report.")
    if kind in {"incident", "combined"}:
        incident_id = string(data, "incident_id", 32) if data.get("incident_id") is not None else None
        latest = select(Incident).where(Incident.snapshot_id == snap.id).order_by(Incident.created.desc()).limit(1)
        record = db.scalar(latest.where(Incident.id == incident_id) if incident_id else latest)
        if incident_id and record is None:
            fail(404, "Incident not found in this snapshot.")
        if record:
            item = record.details
            charts["Incident evidence"] = dict(Counter(event["severity"].title() for event in item["records"]))
            sections.append(("Incident evidence", [
                f"{item['title']} • {record.status} • {item['count']} events", item["message"],
                *[f"Event {entry['record']} maps to {entry['path']}:{entry['line']}" for entry in item["evidence"][:15]],
                *[f"Candidate {node['id']}: {node['basis']}." for node in item["candidates"][:12]],
                *[f"Commit {commit['sha'][:12]}: {', '.join(commit['matched_paths'])}" for commit in item["commits"]],
                *item["missing"], *item["checks"],
            ]))
        elif kind != "combined":
            fail(422, "Upload matching incident evidence before generating this report.")
    sections.append(("Limitations", [
        "Static analysis cannot detect all dynamic Python relationships. Risk is an engineering heuristic.",
        "Incident correlations are candidates for verification. Timestamp proximity alone cannot establish causation.",
        f"Parser issues: {len(graph['issues'])}. Sampled unresolved references: {len(graph['unresolved'])}.",
    ]))
    clean = [[redact(heading), [redact(text) for text in lines], charts.get(heading, {})] for heading, lines in sections]
    services.ensure_snapshot_room(db, snap, Report, 60)
    report = Report(id=identifier, snapshot_id=snap.id, title=title, kind=kind, sections=clean)
    db.add(report)
    db.flush()
    services.audit(db, user, "report-created")
    return report_data(report)


@route
def report_item(db, user, request, data):
    report = db.get(Report, request.path_params["report_id"])
    if report is None:
        fail(404, "Report not found.")
    context(db, user, report.snapshot_id)
    if request.method == "DELETE":
        db.delete(report)
        services.audit(db, user, "report-deleted")
        return {"deleted": True}
    if request.query_params.get("format") == "json":
        return {**report_data(report), "sections": report.sections}
    return Response(report_bytes(report.title, report.sections), media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="impacttrace-{report.kind}-{report.id[:8]}.pdf"'})
