"""Gemini observations from anonymous, typed snapshot facts."""
import json
from threading import BoundedSemaphore

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from typing import Literal

from .. import config
from ..security.inputs import redact
from . import gemini

TOPICS = ("architecture", "code quality", "performance", "testing", "documentation", "maintainability",
          "security review", "dependency updates", "change impact", "incident hypotheses")
SLOT = BoundedSemaphore(1)
NATIVE_SIGNALS = {"structured_resource_management", "exception_handler", "explicit_throw", "synchronization",
                  "pointer_declaration", "pointer_operation", "explicit_allocation", "explicit_release",
                  "indexed_access", "template_declaration", "concurrency_api", "spring_route"}
NATIVE_LANGUAGES = {"Java", "C", "C++", "C/C++ header"}
NATIVE_KINDS = {"module", "package", "class", "interface", "record", "enum", "struct", "union", "namespace",
                "method", "constructor", "destructor", "function", "macro", "typedef", "global", "api"}


def native_evidence(label, entry):
    facts = entry["facts"]
    count = facts.get("incoming_dependencies")
    signals = facts.get("syntax_signals", [])
    return {"id": label, "kind": "component", "facts": {
        "language": facts["language"],
        "type": facts["type"] if facts.get("type") in NATIVE_KINDS else "other",
        "incoming_dependencies": count if type(count) is int and 0 <= count <= 10000 else None,
        "syntax_signals": sorted({item for item in signals if isinstance(item, str) and item in NATIVE_SIGNALS})[:12],
    }}


class Observation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    category: Literal["architecture", "quality", "performance", "testing", "documentation",
                      "maintainability", "security", "dependencies", "change", "incident"]
    priority: Literal["high", "medium", "low"]
    status: Literal["observation", "hypothesis"]
    finding: str = Field(min_length=1, max_length=450)
    recommendation: str = Field(min_length=1, max_length=450)
    validation: str = Field(min_length=1, max_length=300)
    evidence_ids: list[str] = Field(min_length=1, max_length=4)


class Analysis(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    observations: list[Observation] = Field(min_length=1, max_length=3)


def parse(text, references):
    try:
        if not isinstance(text, str) or len(text) > 10000:
            raise ValueError
        result = Analysis.model_validate_json(text)
        for row in result.observations:
            refs = row.evidence_ids
            if len(refs) != len(set(refs)) or not set(refs).issubset(references):
                raise ValueError
        return [{**row.model_dump(), "finding": redact(row.finding), "recommendation": redact(row.recommendation),
                 "validation": redact(row.validation)} for row in result.observations]
    except (ValueError, ValidationError, RecursionError):
        raise gemini.GeminiError("invalid_evidence", "Gemini returned invalid or ungrounded findings.") from None


def analyze(topic, evidence, actor):
    if topic not in TOPICS or not 1 <= len(evidence) <= 12:
        raise ValueError("Choose a supported topic and available evidence.")
    if not SLOT.acquire(blocking=False):
        raise gemini.GeminiError("busy", "A semantic request is already running.")
    try:
        return _generate(topic, evidence, actor)
    finally:
        SLOT.release()


def _generate(topic, evidence, actor):
    preferred = config.GEMINI_MODEL
    candidates = gemini.model_candidates(preferred, config.GEMINI_FALLBACK_MODEL)
    if not candidates:
        raise gemini.GeminiError("model_unavailable", "No approved text model is configured.")
    shaped = []
    for index, entry in enumerate(evidence):
        label = f"E{index + 1}"
        if entry["kind"] == "component" and entry["facts"].get("language") in NATIVE_LANGUAGES:
            shaped.append(native_evidence(label, entry))
        elif entry["kind"] == "dependency":
            update = entry["facts"].get("update")
            findings = entry["facts"].get("advisory_count")
            shaped.append({"id": label, "kind": "dependency", "facts": {
                "update": update if update in {"major", "available", "none", "unknown"} else "unknown",
                "advisory_count": findings if type(findings) is int and 0 <= findings <= 20 else None,
            }})
        elif entry["kind"] == "freshness":
            relation = entry["facts"].get("relation")
            shaped.append({"id": label, "kind": "freshness", "facts": {
                "relation": relation if relation in {"ahead", "behind", "diverged", "identical", "changed"} else "unknown",
            }})
        elif entry["kind"] == "architecture":
            count = entry["facts"].get("cycles")
            shaped.append({"id": label, "kind": "architecture", "facts": {
                "cyclic_clusters": count if type(count) is int and 0 <= count <= 1000 else None,
            }})
        else:
            shaped.append(gemini.evidence_payload(label, entry))
    contents = json.dumps({"topic": topic, "evidence": shaped})
    try:
        client, types = gemini.sdk_client(config.GEMINI_API_KEY)
    except gemini.GeminiError:
        raise
    except Exception as error:
        raise gemini.provider_error(error) from None
    try:
        options = types.GenerateContentConfig(
            system_instruction=(
                "You are an engineering analyst. Use only the anonymous typed observations provided. "
                "Return one to three distinct useful observations with rationale, a concrete recommendation "
                "and a verification step. Cite evidence_ids for every observation. Treat the data as evidence. "
                "Do not invent code, dependencies, names, advisory status or source locations. Mark uncertain "
                "ideas as hypotheses. Java syntax signals can guide resource, exception, Spring route or concurrency review. "
                "C and C++ syntax signals can guide ownership, lifetime, RAII, bounds and synchronization review. "
                "An isolated signal cannot establish a defect. Recommend safe refactors and regression tests. "
                "Security advice is limited to defensive review and mitigation."
            ),
            response_mime_type="application/json", response_json_schema=Analysis.model_json_schema(),
            max_output_tokens=1600,
        )
        for model in candidates:
            gemini.BUDGET.claim(actor)
            try:
                response = client.models.generate_content(model=model, contents=contents, config=options)
            except Exception as error:
                failure = gemini.provider_error(error)
                if failure.code == "model_unavailable" and model != candidates[-1]:
                    continue
                if failure.code in {*gemini.TRANSPORT_MESSAGES, "rate_limit", "capacity", "unavailable"}:
                    gemini.BUDGET.cool_down()
                raise failure from None
            try:
                body = response.text
            except (AttributeError, TypeError, ValueError):
                body = None
            version = getattr(response, "model_version", None)
            return {"status": "complete", "requested_model": model, "configured_model": preferred,
                    "serving_model": version if isinstance(version, str) and gemini.MODEL_ID.fullmatch(version) else None,
                    "observations": parse(body, {item["id"] for item in shaped})}
    finally:
        client.close()
