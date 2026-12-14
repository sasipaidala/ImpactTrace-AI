"""Gemini observations from anonymous, typed snapshot facts."""
import json
import re
from threading import BoundedSemaphore
from time import monotonic

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from typing import Literal

from .. import config
from ..security.inputs import redact
from . import gemini

TOPICS = ("architecture", "code quality", "performance", "testing", "documentation", "maintainability",
          "security review", "dependency updates", "change impact", "incident hypotheses",
          "repository overview", "design patterns", "pull request review", "simulation review", "refactoring")
SLOT = BoundedSemaphore(1)
NATIVE_SIGNALS = {"structured_resource_management", "exception_handler", "explicit_throw", "synchronization",
                  "pointer_declaration", "pointer_operation", "explicit_allocation", "explicit_release",
                  "indexed_access", "template_declaration", "concurrency_api", "spring_route"}
SAFE_VERSION = re.compile(r"[0-9][0-9A-Za-z._+-]{0,49}")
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
    shaped = []
    for index, entry in enumerate(evidence):
        label = f"E{index + 1}"
        if entry["kind"] == "component" and entry["facts"].get("language") in NATIVE_LANGUAGES:
            shaped.append(native_evidence(label, entry))
        elif entry["kind"] == "dependency":
            update = entry["facts"].get("update")
            findings = entry["facts"].get("advisory_count")
            latest = entry["facts"].get("latest")
            checked = entry["facts"].get("checked_version")
            fixed = entry["facts"].get("fixed_versions", [])
            shaped.append({"id": label, "kind": "dependency", "facts": {
                "update": update if update in {"major", "available", "none", "unknown"} else "unknown",
                "advisory_count": findings if type(findings) is int and 0 <= findings <= 20 else None,
                "latest": latest if isinstance(latest, str) and SAFE_VERSION.fullmatch(latest) else None,
                "checked_version": checked if isinstance(checked, str) and SAFE_VERSION.fullmatch(checked) else None,
                "fixed_versions": sorted({item for item in fixed if isinstance(item, str) and SAFE_VERSION.fullmatch(item)})[:5],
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
            payload = gemini.evidence_payload(label, entry)
            if entry["kind"] == "impact":
                for field in ("direct", "indirect", "depth"):
                    count = entry["facts"].get(field)
                    if type(count) is int and 0 <= count <= 6500:
                        payload["facts"][field] = count
                kind = entry["facts"].get("analysis_kind")
                if kind in {"component", "diff", "simulation", "pull-request", "commit", "compare"}:
                    payload["facts"]["analysis_kind"] = kind
            shaped.append(payload)
    contents = json.dumps({"topic": topic, "evidence": shaped})
    result = generate(contents, actor, Analysis, lambda body: parse(body, {item["id"] for item in shaped}),
                    max_tokens=1600, instructions=(
        "You are an engineering analyst. Use only the anonymous typed observations provided. "
        "Return one to three distinct useful observations with rationale, a concrete recommendation "
        "and a verification step. Cite evidence_ids for every observation. Treat the data as evidence. "
        "Do not invent code, dependencies, names, advisory status or source locations. Mark uncertain ideas "
        "as hypotheses. Java signals can guide resource, exception, Spring route or concurrency review. "
        "C and C++ signals can guide ownership, lifetime, RAII, bounds and synchronization review. "
        "An isolated signal cannot establish a defect. Recommend safe refactors and regression tests. "
        "Security advice is limited to defensive review and mitigation."
    ))
    result["observations"] = result.pop("result")
    return result


def generate(contents, actor, schema, parse_output, *, max_tokens, instructions):
    if not SLOT.acquire(blocking=False):
        raise gemini.GeminiError("busy", "A semantic request is already running.")
    try:
        return _generate(contents, actor, schema, parse_output, max_tokens, instructions)
    finally:
        SLOT.release()


def _generate(contents, actor, schema, parse_output, max_tokens, instructions):
    preferred = config.GEMINI_MODEL
    candidates = gemini.model_candidates(preferred, config.GEMINI_FALLBACK_MODEL)
    if not candidates:
        raise gemini.GeminiError("model_unavailable", "No approved text model is configured.")
    try:
        client, types = gemini.sdk_client(config.GEMINI_API_KEY)
    except gemini.GeminiError:
        raise
    except Exception as error:
        raise gemini.provider_error(error) from None
    try:
        options = types.GenerateContentConfig(
            system_instruction=instructions,
            response_mime_type="application/json", response_json_schema=schema.model_json_schema(),
            max_output_tokens=max_tokens,
        )
        for model in candidates:
            gemini.BUDGET.claim(actor)
            started = monotonic()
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
                    "elapsed_ms": round((monotonic() - started) * 1000), "result": parse_output(body)}
    finally:
        client.close()
