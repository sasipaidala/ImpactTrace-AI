"""Owner-scoped workflow views and opt-in semantic interpretation."""
import json
from threading import Lock

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import select

from .common import context, fail, route
from .health import cached as read_cache, remember
from .. import config, services
from ..database import Component, Repository, Snapshot, SourceFile, User, WorkflowInterpretation, iso, utcnow
from ..engines import workflow_evidence, workflows
from ..integrations import gemini, github, semantic
from ..security.inputs import redact

SLOT = Lock()


class StepExplanation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    step: str = Field(max_length=4)
    explanation: str = Field(min_length=1, max_length=225)


class Interpretation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    workflow: str = Field(max_length=4)
    name: str = Field(min_length=1, max_length=100)
    summary: str = Field(min_length=1, max_length=400)
    verification: str = Field(min_length=1, max_length=220)
    steps: list[StepExplanation] = Field(default_factory=list, max_length=6)


class WorkflowResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    purpose: str = Field(min_length=1, max_length=350)
    observations: list[Interpretation] = Field(min_length=1, max_length=8)


def validate_interpretation(body, references, steps=None):
    try:
        if not isinstance(body, str) or len(body) > 8500:
            raise ValueError
        value = WorkflowResponse.model_validate_json(body)
        seen = set()
        rows = []
        for row in value.observations:
            if row.workflow not in references or row.workflow in seen:
                raise ValueError
            seen.add(row.workflow)
            step_map = (steps or {}).get(row.workflow, {})
            if (len({item.step for item in row.steps}) != len(row.steps)
                    or any(item.step not in step_map for item in row.steps)):
                raise ValueError
            rows.append({"workflow": references[row.workflow], "name": redact(row.name),
                         "summary": redact(row.summary), "verification": redact(row.verification),
                         "steps": [{"component": step_map[item.step], "explanation": redact(item.explanation)}
                                   for item in row.steps]})
        return {"purpose": redact(value.purpose), "observations": rows}
    except (ValidationError, ValueError, RecursionError):
        raise gemini.GeminiError("invalid_evidence", "Gemini returned invalid workflow references.") from None


def static_result(db, snap, graph=None):
    if "workflows" in snap.findings:
        return snap.findings["workflows"]
    key = ("workflow-static", snap.id, workflows.VERSION)
    if (saved := read_cache(key)) is not None:
        return saved
    result = services.discover_workflows(graph if graph is not None else services.graph(db, snap),
                                         services.source_files(db, snap))
    if result is not None:
        remember(key, result, 900)
    return result


def eligibility(user, repo):
    return bool(user and not user.demo and not repo.private and repo.origin == "github" and repo.url)


def enabled_for(user, repo):
    return eligibility(user, repo) and config.AI and config.GEMINI_SEMANTIC_VERIFIED and bool(config.GEMINI_API_KEY)


def current_configuration():
    return workflows.identify(workflows.VERSION, "structured-roles-v2", config.GEMINI_MODEL, config.GEMINI_FALLBACK_MODEL)


def interpret_import(db, snapshot_id):
    row = db.execute(select(Snapshot, Repository, User).join(Repository, Snapshot.repo_id == Repository.id)
                     .join(User, Repository.user_id == User.id).where(Snapshot.id == snapshot_id)).first()
    if not row:
        return "unavailable"
    snap, repo, user = row
    if not enabled_for(user, repo):
        return "disabled"
    static = static_result(db, snap)
    if not static or not static["workflows"]:
        return "unavailable"
    return interpret(db, user, snap, repo, static, current_configuration())["status"]


@route
def workspace(db, user, request, data):
    snap, repo = context(db, user, request.path_params["snapshot_id"])
    eligible = eligibility(user, repo)
    enabled = enabled_for(user, repo)
    configuration = current_configuration()
    static = static_result(db, snap)
    if static is None:
        fail(503, "Workflow discovery is unavailable for this snapshot. Architecture evidence is still available.")
    if request.method == "GET":
        cached = db.get(WorkflowInterpretation, snap.id) if enabled else None
        interpretation = cached.result if cached and cached.configuration == configuration else None
        return {**static, "snapshot": services.snapshot_data(snap), "semantic_available": enabled,
                "interpretation": interpretation}
    if not eligible or data.get("external") is not True:
        fail(403, "External interpretation requires consent and an eligible public repository.")
    if not enabled:
        return {"status": "disabled", "notice": "Gemini workflow interpretation is disabled."}
    if not static["workflows"]:
        return {"status": "unavailable", "notice": "There are no static workflow candidates to interpret."}
    return interpret(db, user, snap, repo, static, configuration)


def interpret(db, user, snap, repo, static, configuration):
    if not SLOT.acquire(blocking=False):
        return {"status": "incomplete", "notice": "A workflow interpretation is already running. Retry shortly."}
    try:
        # Serialize cross-worker cache misses on PostgreSQL. The in-process gate
        # also keeps concurrent requests from holding database locks while waiting.
        db.execute(select(Snapshot.id).where(Snapshot.id == snap.id).with_for_update()).scalar_one()
        cached = db.get(WorkflowInterpretation, snap.id)
        if cached and cached.configuration == configuration:
            return cached.result
        github.metadata(github.slug(repo.url), None)
        candidates = static["workflows"][:6]
        references = {f"W{index}": row["id"] for index, row in enumerate(candidates, 1)}
        component_ids = {step["component"] for item in candidates for step in item["steps"][:workflow_evidence.LIMIT]}
        nodes = {node["id"]: node for node in db.scalars(
            select(Component.evidence).where(Component.snapshot_id == snap.id, Component.qualified_name.in_(component_ids)))}
        paths = {node["path"] for node in nodes.values() if node["path"].lower().endswith(".py")}
        sources = dict(db.execute(select(SourceFile.path, SourceFile.source).where(
            SourceFile.snapshot_id == snap.id, SourceFile.path.in_(sorted(paths)[:24]))).all()) if paths else {}
        shaped, refs = workflow_evidence.summarize(candidates, nodes, sources)
        try:
            result = semantic.generate(
                json.dumps(shaped), user.id, WorkflowResponse, lambda body: validate_interpretation(body, references, refs),
                max_tokens=1200, instructions=(
                    "Summarize these anonymous static workflow candidates. Reference only the supplied workflow IDs. "
                    "Give operation-level names, supported step explanations using their local step reference, and verification suggestions. "
                    "Relationships are static and the listed order is not a runtime trace. Do not assert a business purpose when evidence "
                    "is insufficient. Do not cite paths, source locations, symbols, external services or runtime events."
                ),
            )
        except gemini.GeminiError as error:
            return {"status": "incomplete", "notice": str(error)}
        result = {**result, "generated": iso(utcnow()), "classification": "gemini-hypothesis"}
        if cached is None:
            db.add(WorkflowInterpretation(snapshot_id=snap.id, configuration=configuration, result=result))
        else:
            cached.configuration, cached.result = configuration, result
        # Commit before releasing the local gate so the next request observes the saved result.
        db.commit()
        return result
    finally:
        SLOT.release()
