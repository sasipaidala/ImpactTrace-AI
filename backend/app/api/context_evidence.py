"""Resolve a contextual request against the authorized, immutable snapshot."""
import ast
from collections import Counter, defaultdict

from sqlalchemy import func, select

from .common import fail, integer, string
from ..database import Component, Dependency, Impact, Incident, SourceFile
from ..engines.workflow_evidence import OPERATIONS, ROLES
from ..security.inputs import redact

TOPIC = {
    "architecture": "architecture", "dependencies": "dependency relationships",
    "impact": "change impact", "simulation": "simulation review", "pull-request": "pull request review",
    "incident": "incident hypotheses", "health": "repository health", "workflow": "workflow explanation",
}
CODE_TOPICS = {"code explanation", "execution logic", "code quality", "refactoring", "beginner explanation",
               "component relationships"}
IMPACT_KINDS = {"impact": {"component", "diff"}, "simulation": {"simulation"},
                "pull-request": {"pull-request", "commit", "compare"}}


def reference(role, label, facts, path="", line=None):
    safe_path = path if redact(path) == path else ""
    return {"kind": role, "label": redact(label), "path": safe_path, "line": line if safe_path else None, "facts": facts}


def component_refs(db, snap, identifiers):
    if not identifiers:
        return {}
    return {row["id"]: row for row in db.scalars(select(Component.evidence).where(
        Component.snapshot_id == snap.id, Component.qualified_name.in_(identifiers)))}


def symbol_reference(node, **facts):
    verb = node.get("method") or (node.get("httpEndpoint") or "").partition(" ")[0]
    return reference("component", node["id"],
                     {"role": ROLES.get(node["kind"], "component"), "operation": OPERATIONS.get(verb), **facts},
                     node["path"], node["line"])


def code_evidence(db, snap, query):
    component = string(query, "component", 1000, "", minimum=0)
    node = component_refs(db, snap, [component]).get(component)
    if component and not node:
        fail(404, "Component not found in this snapshot.")
    path = node["path"] if node else string(query, "path", 500)
    source = db.scalar(select(SourceFile.source).where(SourceFile.snapshot_id == snap.id, SourceFile.path == path))
    if source is None:
        fail(404, "Source file not found in this snapshot.")
    lines = len(source.split("\n"))
    start = node["line"] if node else integer(query, "line", 1, lines, 1)
    end = node.get("end", start) if node else integer(query, "end", start, lines, start)
    facts = {"line_count": end - start + 1}
    if path.lower().endswith(".py"):
        try:
            tree = ast.parse(source)
        except (ValueError, SyntaxError, RecursionError):
            pass
        else:
            inside = [item for item in ast.walk(tree) if start <= getattr(item, "lineno", 0) <= end]
            facts.update(conditions=sum(isinstance(item, (ast.If, ast.IfExp, ast.Match)) for item in inside),
                         calls=sum(isinstance(item, ast.Call) for item in inside),
                         loops=sum(isinstance(item, (ast.For, ast.AsyncFor, ast.While)) for item in inside),
                         returns=sum(isinstance(item, ast.Return) for item in inside),
                         exception_boundaries=sum(isinstance(item, (ast.Try, ast.TryStar)) for item in inside))
    evidence = [symbol_reference(node, **facts) if node else reference("code", "Selected lines", facts, path, start)]
    if node:
        evidence.extend(dependencies(db, snap, query, node)[1:7])
    return evidence


def dependencies(db, snap, query, node):
    outgoing, incoming = defaultdict(set), defaultdict(set)
    edges = db.scalars(select(Dependency.evidence).where(Dependency.snapshot_id == snap.id)
                       .order_by(Dependency.source, Dependency.target, Dependency.id))
    chosen = string(query, "peer", 1000, "", minimum=0)
    related = []
    identifier = node["id"]
    modules = {}
    module_ids = set()
    if node["kind"] == "module":
        for item in db.scalars(select(Component.evidence).where(Component.snapshot_id == snap.id)):
            modules[item["id"]] = item["module"]
            if item["kind"] == "module":
                module_ids.add(item["id"])
    for edge in edges:
        source, target = edge["source"], edge["target"]
        if modules:
            source, target = modules.get(source), modules.get(target)
            if source == target or source not in module_ids or target not in module_ids:
                continue
        outgoing[source].add(target)
        incoming[target].add(source)
        if ((source == identifier and (not chosen or chosen == target))
                or (target == identifier and (not chosen or chosen == source))):
            if len(related) < 6:
                related.append((source, edge))
    if chosen and not related:
        fail(404, "Relationship not found for the selected components.")
    first = outgoing[identifier]
    second = set().union(*(outgoing[key] for key in first)) - first - {identifier}
    found = snap.findings.get("metrics", {}).get("clusters", [])
    result = [symbol_reference(node, outgoing=len(first), incoming=len(incoming[identifier]),
                               indirect=len(second), in_cycle=any(identifier in group for group in found))]
    for source, edge in related:
        result.append(reference("relationship", "Recorded dependency",
                                {"direction": "outgoing" if source == identifier else "incoming",
                                 "relationship": edge["kind"], "inferred": edge.get("certainty") != "static"},
                                edge.get("path", ""), edge.get("line")))
    return result


def analysis_evidence(db, snap, area, query):
    record = db.get(Impact, string(query, "id", 32))
    if not record or record.snapshot_id != snap.id or record.kind not in IMPACT_KINDS[area]:
        fail(404, "Matching change analysis not found in this snapshot.")
    item = record.result
    fields = {key: item.get(key) for key in ("score", "direct", "indirect", "depth")}
    git = item.get("git") or {}
    files = git.get("files", [])
    fields.update(analysis_kind=record.kind, structural_changes=len(item.get("changes", [])),
                  changed_files=len(files) or len(item.get("paths", [])),
                  links_added=len(item.get("linksAdded", [])), links_removed=len(item.get("linksRemoved", [])))
    if area == "pull-request" and files:
        fields.update(additions=sum(row.get("additions", 0) for row in files),
                      deletions=sum(row.get("deletions", 0) for row in files))
    if area == "simulation":
        fields["python_syntax_changed"] = item.get("python_syntax_changed")
    affected = item.get("affected", [])[:5]
    selected = component_refs(db, snap, [row["id"] for row in affected])
    return [reference("change", "Selected deterministic change analysis", fields), *[
        symbol_reference(selected[row["id"]], distance=row.get("distance"))
        for row in affected if row["id"] in selected]]


def incident_evidence(db, snap, query):
    record = db.get(Incident, string(query, "id", 32))
    if not record or record.snapshot_id != snap.id:
        fail(404, "Incident not found in this snapshot.")
    item = record.details
    matches = item.get("evidence", [])
    candidates = item.get("candidates", [])[:5]
    nodes = component_refs(db, snap, [row["id"] for row in candidates])
    return [reference("incident", "Selected incident evidence", {
        "event_count": item.get("count"), "traceback_location_matches": len(matches),
        "candidate_count": len(item.get("candidates", [])), "deployment_count": len(item.get("deployments", [])),
        "severity": item.get("severity"),
    }), *[symbol_reference(nodes[row["id"]]) for row in candidates if row["id"] in nodes]]


def workflow_evidence(db, snap, query):
    from .workflow import static_result

    static = static_result(db, snap)
    identifier = string(query, "id", 100)
    chosen = next((row for row in (static or {}).get("workflows", []) if row["id"] == identifier), None)
    if not chosen:
        fail(404, "Workflow not found in this snapshot.")
    focus = string(query, "component", 1000, "", minimum=0)
    steps = chosen["steps"]
    if focus:
        steps = [row for row in steps if row["component"] == focus]
        if not steps:
            fail(404, "Step not found in this workflow.")
    nodes = component_refs(db, snap, [row["component"] for row in steps[:6]])
    links = Counter(row["kind"] for row in chosen["relationships"]
                    if not focus or focus in (row["source"], row["target"]))
    facts = {"step_count": len(chosen["steps"]), "request_count": links["request"], "database_count": links["database"],
             "call_count": links["calls"] + links["service"], "selected_step": bool(focus)}
    result = [reference("workflow", "Static workflow evidence", facts)]
    for row in steps[:6]:
        if node := nodes.get(row["component"]):
            signals = Counter(item["kind"] for item in row.get("signals", []))
            result.append(symbol_reference(node, conditions=signals["if"] + signals["ifexp"] + signals["match"],
                                           returns=signals["return"], exception_boundaries=signals["try"] + signals["excepthandler"]))
    return result


def summary_evidence(db, snap, area, query, packages):
    kinds = dict(db.execute(select(Component.kind, func.count()).where(Component.snapshot_id == snap.id)
                            .group_by(Component.kind)).all())
    fields = {"files": snap.findings.get("files"), "components": sum(kinds.values()), "endpoints": kinds.get("api", 0),
              "data_models": kinds.get("model", 0), "ui_components": kinds.get("component", 0),
              "cyclic_clusters": len(snap.findings.get("metrics", {}).get("clusters", []))}
    if area == "health":
        fields.update(manifest_count=len(snap.findings.get("packages", [])), parser_issues=len(snap.findings.get("issues", [])),
                      verified_packages=sum(bool(row["registry"].get("verified_at")) for row in packages))
    evidence = [reference(area, "Snapshot summary", fields)]
    identifier = string(query, "component", 1000, "", minimum=0)
    node = component_refs(db, snap, [identifier]).get(identifier)
    if identifier and not node:
        fail(404, "Component not found in this snapshot.")
    if node:
        evidence.extend(dependencies(db, snap, query, node))
    elif area == "architecture":
        for kind in ("api", "model", "component", "module"):
            node = db.scalar(select(Component.evidence).where(Component.snapshot_id == snap.id, Component.kind == kind)
                             .order_by(Component.qualified_name).limit(1))
            if node:
                evidence.append(symbol_reference(node))
    if area == "health":
        for row in packages[:4]:
            if row["registry"].get("verified_at"):
                advisory = row["advisory"]
                entry = reference("package", row["name"], {
                    "update": row.get("update"),
                    "advisory_count": len(advisory["observations"]) if advisory["status"] == "verified" else None,
                })
                evidence.append({**entry, "source": row["registry"]["source"], "verified_at": row["registry"]["verified_at"]})
    return evidence[:12]


def selected_context(db, snap, query, packages):
    if not isinstance(query, dict):
        fail(422, "Choose a supported analysis context.")
    area = string(query, "area", 20)
    if area == "code":
        topic = string(query, "topic", 30, "code explanation")
        if topic not in CODE_TOPICS:
            fail(422, "Choose a supported code explanation.")
        return topic, code_evidence(db, snap, query)
    if area not in TOPIC:
        fail(422, "Choose a supported analysis context.")
    if area in IMPACT_KINDS:
        evidence = analysis_evidence(db, snap, area, query)
    elif area == "incident":
        evidence = incident_evidence(db, snap, query)
    elif area == "workflow":
        evidence = workflow_evidence(db, snap, query)
    else:
        evidence = summary_evidence(db, snap, area, query, packages)
    return TOPIC[area], evidence
