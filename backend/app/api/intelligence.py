import re
from collections import Counter

from sqlalchemy import select
from starlette.responses import Response

from .workflow import static_result
from .common import context, fail, route, string
from .context_evidence import selected_context
from .health import cached, key_for, scoped_results, semantic_request
from .. import services
from ..security import gemini_access as policy
from ..database import Impact, Incident, Report, SourceFile, iso, uid, utcnow
from ..reports import report_bytes
from ..security.inputs import redact


@route
def assistant(db, user, request, data):
    snap, repo = context(db, user, request.path_params["snapshot_id"])
    question = redact(string(data, "question", 1000))
    graph = services.graph(db, snap)
    words = set(re.findall(r"[\w/]{3,}", question.lower())) - {"what", "how", "does", "the", "for", "can", "tell", "this", "are"}
    suggested = []
    focus = data.get("context")
    resolved = selected_context(db, snap, focus, scoped_results(user, snap, "package")) if focus is not None else None
    if resolved:
        for index, entry in enumerate(resolved[1][:7], 1):
            facts = ", ".join(f"{key.replace('_', ' ')}: {value}" for key, value in entry["facts"].items() if value is not None)
            suggested.append({"id": f"selected-{index}", "path": entry["path"], "line": entry["line"], "end": entry["line"],
                              "description": f"{entry['label']}. {facts}"})
    if not resolved and words.intersection({"incident", "cause", "error", "failure", "traceback"}):
        rows = db.scalars(select(Incident).where(Incident.snapshot_id == snap.id)
                          .order_by(Incident.created.desc(), Incident.id).limit(2))
        for row in rows:
            for entry in row.details["evidence"][:3]:
                suggested.append({"id": f"event-{entry['record']}-{entry['line']}", "path": entry["path"],
                                  "line": entry["line"], "end": entry["line"],
                                  "kind": "incident", "facts": {"traceback_location_matches_component": True},
                                  "description": f"{row.details['title']}: event {entry['record']} points to {entry['component']}."})
    if not resolved and words.intersection({"impact", "risk", "change", "affected", "tests"}):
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
    semantic = None
    if data.get("external") is True and policy.public_repository(repo):
        choices = (
            ("dependency updates", {"dependency", "dependencies", "version", "upgrade", "vulnerabilities"}),
            ("pull request review", {"pull", "pr", "merge"}),
            ("simulation review", {"simulation", "what-if", "hypothetical", "simulate"}),
            ("change impact", {"impact", "risk", "change", "affected"}),
            ("incident hypotheses", {"incident", "cause", "error", "failure", "traceback"}),
            ("testing", {"test", "tests", "coverage", "regression"}),
            ("documentation", {"document", "documentation", "readme"}),
            ("performance", {"slow", "performance", "latency"}),
            ("refactoring", {"refactor", "refactoring"}),
            ("maintainability", {"maintainability"}),
            ("design patterns", {"pattern", "patterns"}),
            ("repository overview", {"overview", "purpose", "functionality"}),
            ("code quality", {"function", "quality", "explain", "review"}),
        )
        topic = next((topic for topic, keywords in choices if words & keywords), "architecture")
        focus_component = next((node["id"] for node in ranked if node["id"].casefold() in question.casefold() and
                                len(node["id"]) >= 6 and len(node["id"]) <= 1000), "")
        semantic = semantic_request(db, user, snap, repo, request, {"external": True, "topic": topic,
                                                                    "component": focus_component, "context": focus},
                                    resolved=resolved)
        notice = semantic.get("notice", "")
    elif data.get("external") is True:
        notice = policy.NOTICES["local_only"]
    answer = " ".join(entry["description"] for entry in evidence[:4])
    return {"answer": answer or "This snapshot has no matching analysis evidence.", "engine": engine,
            "model": model, "evidence": evidence, "notice": notice, **({"semantic": semantic} if semantic else {})}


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
            f"{snap.findings['files']} source files, {len(graph['nodes'])} components and {len(graph['edges'])} relationships.",
            f"Module dependency depth: {metrics['depth']}. Cyclic clusters: {len(metrics['clusters'])}.",
            *["Cycle: " + " → ".join(cycle) for cycle in metrics["cycles"][:12]],
            *[f"{edge['source']} → {edge['target']} ({edge['kind']}) • {edge['path']}:{edge['line']}"
              for edge in graph["edges"][:38]],
        ]))
    if kind in {"architecture", "combined"} and (workflow := static_result(db, snap, graph)) is not None:
        stats = workflow["analytics"]
        sections.append(("Workflow candidates and graph analytics", [
            f'{workflow["candidate_count"]} candidate entry points. {stats["weak_components"]} weak components.',
            f'{stats["cycles"]} cyclic groups. {stats["isolated"]} isolated components.',
            "Workflow order is a bounded traversal of static references. Runtime order and branch outcomes require verification.",
            *[redact(f'{row["name"]}: {len(row["steps"])} sampled steps ({row["kind"]})')
              for row in workflow["workflows"][:12]],
            *[redact(f'{entity["name"]}: {len(entity["columns"])} declared columns')
              for entity in workflow["entities"][:12]],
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
    if coverage := graph.get("coverage"):
        sections.append(("Language coverage", [
            f"{coverage['analyzed']} of {coverage['eligible']} eligible files analyzed.",
            *[f"{language}: {count} eligible files" for language, count in coverage["languages"].items()],
            *[f"{language}: {count} unsupported files" for language, count in coverage["unsupported"].items()],
            *[f"{item['path']}:{item['line']} {item['message']}" for item in graph.get("warnings", [])[:20]],
        ]))
    if kind == "combined":
        if remote := cached(key_for(user, snap, "github")):
            sections.append(("GitHub verification at report generation", [
                f"Remote revision: {remote['remote_revision']}", f"Retrieved in UTC: {remote['verified_at']}",
                f"Relation: {remote['relation']}", f"Source: {remote['source']}",
            ]))
        for package in scoped_results(user, snap, "package"):
            registry, advisory = package["registry"], package["advisory"]
            sections.append((f"Dependency verification: {package['name']}", [
                f"Declared: {package['declared'] or 'unknown'}",
                f"Resolved: {package['resolved'] or 'unknown'}. Declared pin: {package['pinned'] or 'none'}.",
                f"Registry version: {registry.get('latest', 'unavailable')}",
                f"Registry retrieval: {registry.get('verified_at', 'unavailable')} {registry.get('source', '')}",
                f"Advisory status: {advisory['status']}. Retrieved: {advisory.get('verified_at', 'unavailable')}",
                *[f"{item['id']} {item['source']}" for item in advisory.get("observations", [])],
            ]))
    if kind == "combined" or data.get("include_ai") is True:
        can_read_ai = (data.get("include_ai") is True and policy.public_repository(repo)
                       and policy.status(db, user, request) == "ready")
        analyses = (scoped_results(user, snap, "contextual") + scoped_results(user, snap, "semantic"))[:6] if can_read_ai else []
        sections.append(("Gemini observations and hypotheses", [
            line for result in analyses for line in [
                f"{result['topic']} | {result['verified_at']} | requested {result['requested_model']} | "
                f"serving {result['serving_model'] or 'unreported'}",
                *[f"{item['status']}: {item['finding']} {item['recommendation']} Verify: {item['validation']}"
                  for item in result["observations"]],
                *[f"{key}: {ref['label']}" + (f" ({ref['path']}:{ref.get('line') or 1})" if ref.get("path") else "")
                  for key, ref in result.get("evidence", {}).items()
                  if any(key in row["evidence_ids"] for row in result["observations"])],
            ]
        ] or ["No completed semantic analysis was available when this report was generated."]))
    sections.append(("Limitations", [
        "Static analysis cannot detect all dynamic relationships. Risk is an engineering heuristic.",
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
    _, repo = context(db, user, report.snapshot_id)
    if request.method == "DELETE":
        db.delete(report)
        services.audit(db, user, "report-deleted")
        return {"deleted": True}
    sections = report.sections
    if not policy.public_repository(repo) or policy.status(db, user, request) != "ready":
        sections = [
            [section[0], ["No completed semantic analysis is available in local evidence mode."], {}]
            if section[0] == "Gemini observations and hypotheses" else section
            for section in sections
        ]
    if request.query_params.get("format") == "json":
        return {**report_data(report), "sections": sections}
    return Response(report_bytes(report.title, sections), media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="impacttrace-{report.kind}-{report.id[:8]}.pdf"'})
