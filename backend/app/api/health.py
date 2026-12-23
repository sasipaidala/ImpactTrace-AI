"""On-demand, owner-scoped intelligence outside immutable snapshot findings."""
from collections import Counter, OrderedDict
from threading import BoundedSemaphore, Lock
from time import monotonic

from sqlalchemy import func, select

from .code_review import review_request
from .context_evidence import selected_context
from ..security import gemini_access as policy
from .common import context, fail, route, string
from .. import config
from ..database import Component, Dependency, Impact, Incident
from ..integrations import freshness, gemini, github, registries, semantic
from ..security.inputs import redact

CACHE = OrderedDict()
CACHE_LOCK = Lock()
SEMANTIC_IN_FLIGHT = set()
PROVIDER_SLOT = BoundedSemaphore(1)
EXTERNAL_BUDGET = gemini.GenerationBudget()


def cached(key):
    with CACHE_LOCK:
        value = CACHE.get(key)
        if value and value[0] > monotonic():
            return value[1]


def remember(key, value, seconds):
    with CACHE_LOCK:
        CACHE[key] = (monotonic() + seconds, value)
        CACHE.move_to_end(key)
        while len(CACHE) > 128:
            CACHE.popitem(last=False)


def key_for(user, snap, stage, detail=None):
    return user.id, snap.id, stage, detail


def scoped_results(user, snap, stage):
    with CACHE_LOCK:
        now = monotonic()
        return [value for key, (expires, value) in reversed(CACHE.items())
                if expires > now and key[:3] == (user.id, snap.id, stage)][:12]


def package_rows(snap):
    return snap.findings.get("packages", [])


def static_health(db, snap):
    findings = snap.findings
    metrics = findings.get("metrics", {})
    cycles = len(metrics.get("clusters", []))
    issues = len(findings.get("issues", []))
    components = db.scalar(select(func.count()).select_from(Component).where(Component.snapshot_id == snap.id))
    linked = db.scalar(select(func.count()).select_from(Dependency).where(Dependency.snapshot_id == snap.id))
    recommendations = [
        {"priority": "medium", "category": "Testing", "evidence": "Coverage evidence is unavailable.",
         "action": "Record test coverage at this revision and prioritize tests around important entry points."},
        {"priority": "low", "category": "Documentation", "evidence": f"{linked} recorded dependency links.",
         "action": "Document entry points, ownership and local setup for the module graph."},
    ]
    fan_out = sorted(metrics.get("degrees", {}).items(), key=lambda item: (-item[1]["out"], item[0]))[:3]
    for module, degree in fan_out:
        if degree["out"] >= 3:
            recommendations.insert(0, {"priority": "medium", "category": "Maintainability",
                                       "evidence": f"{redact(module)} has {degree['out']} outgoing module dependencies.",
                                       "action": "Review whether its responsibilities can be split behind a smaller interface."})
    if cycles:
        recommendations.insert(0, {"priority": "medium", "category": "Architecture", "evidence": f"{cycles} cyclic clusters.",
                                   "action": "Inspect cyclic module boundaries and test initialization order."})
    if issues:
        recommendations.insert(0, {"priority": "high", "category": "Coverage", "evidence": f"{issues} parser issues.",
                                   "action": "Review parser issues before drawing conclusions from the graph."})
    return {"components": components, "relationships": linked, "cycles": cycles, "parser_issues": issues,
            "coverage": findings.get("coverage"), "test_coverage": None, "recommendations": recommendations}


def consent(data):
    if data.get("external") is not True:
        fail(422, "Consent to the selected external provider request.")


@route
def repository_health(db, user, request, data):
    snap, repo = context(db, user, request.path_params["snapshot_id"])
    if request.method == "GET":
        access = policy.status(db, user, request)
        allowed = access == "ready" and policy.public_repository(repo)
        return {"static": static_health(db, snap), "remote": cached(key_for(user, snap, "github")),
                "packages": package_rows(snap), "verified_packages": scoped_results(user, snap, "package"),
                "semantic": [{**item, "cached": True} for item in scoped_results(user, snap, "semantic")] if allowed else [], "semantic_topics": semantic.TOPICS,
                "review_components": [redact(item) for item in db.scalars(
                    select(Component.qualified_name).where(Component.snapshot_id == snap.id)
                    .order_by(Component.qualified_name).limit(80)) if redact(item) == item and len(item) <= 500],
                "manifest_inventory_available": "packages" in snap.findings,
                "github_available": not user.demo and repo.origin == "github",
                "registry_available": not user.demo and repo.origin == "github" and not repo.private,
                "semantic_available": allowed, "ai_access": policy.state(
                    "local_only" if access == "ready" and not allowed else access)}
    if user.demo:
        fail(403, "External intelligence requires a developer account.")
    stage = string(data, "stage", 25)
    if stage == "review":
        return review_request(db, user, snap, repo, request, data)
    if stage == "semantic":
        return semantic_request(db, user, snap, repo, request, data)
    if repo.origin != "github" or not repo.url:
        fail(422, "External repository verification requires a connected GitHub repository.")
    consent(data)
    if stage == "github":
        token = github.credentials(string(data, "token", 500, "", minimum=0))
        if repo.private and not token:
            fail(403, "Supply a repository-scoped read token.")
        cache_key = key_for(user, snap, stage)
        if not PROVIDER_SLOT.acquire(blocking=False):
            fail(429, "A verification request is already running.")
        try:
            claim(user)
            result = freshness.verify(repo.url, snap.branch, snap.revision, token, private=bool(repo.private))
            remember(cache_key, result, 1800)
            return result
        finally:
            PROVIDER_SLOT.release()
    if stage != "package":
        fail(422, "Choose a supported verification stage.")
    if repo.private:
        fail(403, "Live package verification is restricted to public repositories.")
    name = string(data, "name", 200)
    ecosystem = string(data, "ecosystem", 10)
    if ecosystem not in {"npm", "PyPI", "Maven"}:
        fail(422, "This manifest ecosystem supports local inventory only.")
    manifest = string(data, "manifest", 500, "", minimum=0)
    row = next((row for row in package_rows(snap) if row["name"] == name and row["ecosystem"] == ecosystem
                and (not manifest or row["manifest"] == manifest)), None)
    if row is None:
        fail(404, "Package is absent from the selected snapshot.")
    cache_key = key_for(user, snap, stage, (ecosystem, name, row["manifest"]))
    if (saved := cached(cache_key)) is not None:
        return saved
    if not PROVIDER_SLOT.acquire(blocking=False):
        fail(429, "A verification request is already running.")
    try:
        claim(user)
        # A repo imported as public may since have been made private.
        github.metadata(github.slug(repo.url), github.public_token())
        result = {**row, **registries.verify(row)}
        remember(cache_key, result, 900 if result["registry"].get("verified_at") else 60)
        return result
    finally:
        PROVIDER_SLOT.release()


def claim(user):
    try:
        EXTERNAL_BUDGET.claim(user.id)
    except gemini.GeminiError:
        fail(429, "The external verification budget is exhausted. Try again later.")


def build_evidence(db, user, snap, topic, selected=None):
    joins = Counter(source for source, in db.execute(
        select(Dependency.target).where(Dependency.snapshot_id == snap.id)))
    query = select(Component.evidence).where(Component.snapshot_id == snap.id).order_by(Component.qualified_name)
    nodes = list(db.scalars(query))
    ranked = sorted(nodes, key=lambda node: (node["id"] == selected, joins[node["id"]]), reverse=True)
    evidence = []
    for node in ranked[:7]:
        path = redact(node["path"])
        facts = {"type": node["kind"], "incoming_dependencies": joins[node["id"]]}
        if node.get("language") in semantic.NATIVE_LANGUAGES:
            facts.update(language=node["language"], syntax_signals=[
                *node.get("syntax_signals", []),
                *(["spring_route"] if node.get("httpEndpoint") and node["language"] == "Java" else []),
            ])
        evidence.append({"kind": "component", "label": redact(node["id"]), "path": path if path == node["path"] else "",
                         "line": node["line"], "facts": facts})
    cycles = len(snap.findings.get("metrics", {}).get("clusters", []))
    evidence.append({"kind": "architecture", "label": f"{cycles} cyclic module clusters", "facts": {"cycles": cycles}})
    remote = cached(key_for(user, snap, "github"))
    if remote:
        evidence.append({"kind": "freshness", "label": "GitHub revision comparison", "source": remote["source"],
                         "verified_at": remote["verified_at"], "facts": {"relation": remote["relation"]}})
    if topic == "dependency updates":
        for row in scoped_results(user, snap, "package")[:3]:
            if row["registry"].get("verified_at"):
                advisory = row["advisory"]
                evidence.append({"kind": "dependency", "label": row["name"], "source": row["registry"]["source"],
                                 "verified_at": row["registry"]["verified_at"], "facts": {"update": row.get("update"),
                                  "advisory_count": len(advisory["observations"]) if advisory["status"] == "verified" else None,
                                  "latest": row["registry"].get("latest"), "checked_version": row.get("resolved") or row.get("pinned"),
                                  "fixed_versions": [version for match in advisory.get("observations", [])[:5]
                                                     for version in match.get("fixed", [])[:3]]}})
    if topic in {"change impact", "pull request review"}:
        query = select(Impact).where(Impact.snapshot_id == snap.id)
        if topic != "change impact":
            query = query.where(Impact.kind == "pull-request")
        impact = db.scalar(query.order_by(Impact.created.desc()).limit(1))
        if impact:
            evidence.append({"kind": "impact", "label": "Latest recorded change analysis",
                             "facts": {"heuristic_score": impact.result["score"], "direct": impact.result.get("direct"),
                                       "indirect": impact.result.get("indirect"), "depth": impact.result.get("depth"),
                                       "analysis_kind": impact.kind}})
    if topic == "incident hypotheses":
        incident = db.scalar(select(Incident).where(Incident.snapshot_id == snap.id)
                             .order_by(Incident.created.desc()).limit(1))
        if incident and incident.details.get("evidence"):
            evidence.append({"kind": "incident", "label": "Recorded traceback match",
                             "facts": {"traceback_location_matches_component": True}})
    return evidence


def semantic_request(db, user, snap, repo, request, data, *, resolved=None):
    if not policy.public_repository(repo):
        fail(403, "This repository is eligible for local static analysis only.")
    access = policy.permit(db, user, request, data)
    if isinstance(access, dict):
        return access
    focus = data.get("context")
    if focus is None and data.get("topic") == "simulation review":
        latest = db.scalar(select(Impact.id).where(Impact.snapshot_id == snap.id, Impact.kind == "simulation")
                           .order_by(Impact.created.desc(), Impact.id.desc()).limit(1))
        if latest is None:
            return {"status": "local_only", "notice": "Run a What-if simulation before requesting an explanation."}
        focus = {"area": "simulation", "id": latest}
    if focus is not None:
        topic, evidence = resolved or selected_context(db, snap, focus, scoped_results(user, snap, "package"))
        if topic == "simulation review":
            facts = evidence[0]["facts"]
            changed = facts["python_syntax_changed"]
            if changed is False:
                return {"status": "local_only", "notice": "The Python syntax tree is unchanged. This edit stays in "
                        "Local Evidence Mode. The affected paths are a static estimate, not a confirmed behavior change."}
            if changed is None and not any(facts[key] for key in ("structural_changes", "links_added", "links_removed")):
                return {"status": "local_only", "notice": "This simulation has no recorded syntax or dependency change "
                        "to explain. Review the local diff and static impact estimate."}
        target, generator = "contextual", semantic.analyze_context
    else:
        topic = string(data, "topic", 30)
        if topic not in semantic.TOPICS:
            fail(422, "Choose a supported semantic topic.")
        selected = string(data, "component", 1000, "", minimum=0)
        evidence = build_evidence(db, user, snap, topic, selected)
        if selected and not any(item.get("label") == selected for item in evidence):
            fail(404, "Component is absent from the selected snapshot.")
        target, generator = "semantic", semantic.analyze
    cache_key = key_for(user, snap, target, (policy.CONSENT_VERSION, topic, config.GEMINI_MODEL,
                                            config.GEMINI_FALLBACK_MODEL, repr(evidence)))
    with CACHE_LOCK:
        saved = CACHE.get(cache_key)
        if data.get("regenerate") is not True and saved and saved[0] > monotonic():
            return {**saved[1], "cached": True}
        if cache_key in SEMANTIC_IN_FLIGHT:
            return {"status": "incomplete", "reason": "busy", "notice": "This evidence is already being interpreted."}
        SEMANTIC_IN_FLIGHT.add(cache_key)
    try:
        if focus is not None:
            try:
                metadata = github.metadata(github.slug(repo.url), github.public_token())
                if metadata.get("private") is not False:
                    return policy.state("local_only")
            except github.GitHubError:
                return {"status": "local_only", "notice": "Current public visibility could not be verified. Use local evidence."}
        result = generator(topic, evidence, access)
        result.update(topic=topic, verified_at=registries.timestamp(),
                      evidence={f"E{index + 1}": {key: value for key, value in row.items() if key != "facts"}
                                for index, row in enumerate(evidence)})
        remember(cache_key, result, 3600)
        return result
    except gemini.GeminiError as error:
        return {"status": "incomplete", "reason": error.code, "notice": str(error)}
    finally:
        with CACHE_LOCK:
            SEMANTIC_IN_FLIGHT.discard(cache_key)
