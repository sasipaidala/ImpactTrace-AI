"""Budgeted Gemini explanations using Google Gen AI's standard Developer API."""

import json
import re
from collections import deque
from dataclasses import dataclass
from math import ceil
from threading import Lock
from time import monotonic

from httpx import TransportError
from sqlalchemy.exc import SQLAlchemyError

from .. import config
from .transport import failure_kind

# Google documents free standard text input/output for both serving models.
MODEL_ROUTES = {
    "gemini-3.7-flash": "gemini-3.8-flash",
    "gemini-3.8-flash": "gemini-3.8-flash",
    "gemini-3.1-flash-lite": "gemini-3.1-flash-lite",
}
MODEL_ID = re.compile(r"^gemini-[a-z0-9.-]{2,80}$")
FOCUS_AREAS = {"architecture", "impact", "incident", "impact and incident"}
EVIDENCE_KINDS = {"component", "impact", "incident"}
COMPONENT_TYPES = {"api", "class", "function", "method", "model", "module"}
MAX_REFERENCES = 4
TRANSPORT_MESSAGES = {
    "dns": "The Gemini host could not be resolved.",
    "tls": "A secure connection to Gemini could not be established.",
    "connection": "The Gemini API could not be reached.",
    "timeout": "Gemini did not respond in time.",
}


class GeminiError(Exception):
    def __init__(self, code, message, *, upstream_status=None):
        super().__init__(message)
        self.code = code
        self.upstream_status = upstream_status


@dataclass(frozen=True)
class Explanation:
    evidence_indices: tuple[int, ...]
    model: str | None
    notice: str


class GenerationBudget:
    """Keep a per-process ceiling on requests and bound per-workspace bursts."""

    def __init__(self, clock=monotonic):
        self.clock = clock
        self.lock = Lock()
        self.calls = deque()
        self.blocked_until = 0

    def claim(self, actor):
        now = self.clock()
        with self.lock:
            while self.calls and self.calls[0][0] <= now - 86400:
                self.calls.popleft()
            recent = [(when, key) for when, key in self.calls if when > now - 60]
            actor_calls = [when for when, key in recent if key == actor]
            delays = []
            if now < self.blocked_until:
                delays.append((self.blocked_until, "provider cooldown"))
            if len(self.calls) >= 20:
                delays.append((self.calls[0][0] + 86400, "daily application limit"))
            if len(recent) >= 6:
                delays.append((recent[0][0] + 60, "per-minute application limit"))
            if len(actor_calls) >= 2:
                delays.append((actor_calls[0] + 60, "per-minute account limit"))
            if delays:
                until, reason = max(delays)
                seconds = max(1, ceil(until - now))
                wait = f"{ceil(seconds / 60)} min" if seconds > 60 else f"{seconds} sec"
                raise GeminiError("rate_limit", f"The Gemini request budget reached its {reason}. "
                                  f"Try again in about {wait}. Showing local evidence.")
            self.calls.append((now, actor))

    def cool_down(self):
        with self.lock:
            self.blocked_until = self.clock() + 60


BUDGET = GenerationBudget()


def model_candidates(preferred, fallback):
    return list(dict.fromkeys(
        name for value in (preferred, fallback)
        if (name := value.removeprefix("models/")) in MODEL_ROUTES
    ))


def available_generation_model(candidates, available):
    for model in candidates:
        if model in available:
            return model
        if MODEL_ROUTES[model] in available:
            return MODEL_ROUTES[model]
    return None


def sdk_client(api_key):
    try:
        from google import genai
        from google.genai import types
    except ImportError:
        raise GeminiError("sdk_missing", "The official Gemini SDK is unavailable. Showing local evidence.") from None

    client = genai.Client(
        api_key=api_key, vertexai=False,
        http_options=types.HttpOptions(timeout=12000, retry_options=types.HttpRetryOptions(attempts=1)),
    )
    return client, types


def provider_error(error):
    status = getattr(error, "code", None)
    status = status if isinstance(status, int) else None
    details = getattr(error, "details", None)
    details = details.get("error", {}) if isinstance(details, dict) else {}
    reasons = details.get("details", []) if isinstance(details, dict) else []

    def failure(code, message):
        return GeminiError(code, message + " Showing local evidence.", upstream_status=status)

    if status == 404:
        return failure("model_unavailable", "The selected Gemini model is unavailable for this project.")
    if status == 401 or (isinstance(reasons, list) and any(
        isinstance(entry, dict) and entry.get("reason") == "API_KEY_INVALID" for entry in reasons
    )):
        return failure("authentication", "Gemini rejected the API key.")
    if status == 403:
        return failure("authorization", "Gemini denied this project's access.")
    if status == 429:
        return failure("rate_limit", "Gemini reported a quota or rate limit. Retry after the 60-second cooldown.")
    if status == 400:
        return failure("request", "Gemini rejected the explanation request.")
    if status == 503 and any(phrase in str(getattr(error, "message", "")).lower() for phrase in ("high demand", "overloaded")):
        return failure("capacity", "Gemini reported high demand or temporary capacity limits.")
    if status == 504:
        return failure("timeout", TRANSPORT_MESSAGES["timeout"])
    if isinstance(error, (TransportError, OSError)):
        kind = failure_kind(error)
        if kind in TRANSPORT_MESSAGES:
            return failure(kind, TRANSPORT_MESSAGES[kind])
    return failure("unavailable", "The Gemini API could not complete the request.")


def parse_explanation(text, allowed):
    try:
        result = json.loads(text)
        refs = result["evidence_ids"]
        if (
            set(result) != {"evidence_ids"}
            or not isinstance(refs, list) or not 1 <= len(refs) <= MAX_REFERENCES
            or not all(isinstance(item, str) and item in allowed for item in refs)
            or len(set(refs)) != len(refs)
        ):
            raise ValueError
    except (KeyError, TypeError, ValueError, RecursionError):
        raise GeminiError("invalid_evidence", "Gemini returned an invalid explanation or evidence references. Showing local evidence.") from None
    return tuple(allowed[label] for label in refs)


def evidence_payload(label, entry):
    facts = entry["facts"]
    kind = entry["kind"]
    selected = {}
    if kind == "component":
        count = facts.get("incoming_dependencies")
        component_type = facts.get("type")
        if type(count) is int and 0 <= count <= 100_000:
            selected["incoming_dependencies"] = count
        if isinstance(component_type, str) and component_type in COMPONENT_TYPES:
            selected["type"] = component_type
    elif kind == "impact":
        score = facts.get("heuristic_score")
        if type(score) is int and 0 <= score <= 100:
            selected["heuristic_score"] = score
    elif kind == "incident":
        match = facts.get("traceback_location_matches_component")
        if type(match) is bool:
            selected["traceback_location_matches_component"] = match
    return {"id": label, "kind": kind if kind in EVIDENCE_KINDS else "other", "facts": selected}


def send_generation(client, actor, *, model, contents, options):
    from ..security.gemini_access import MODEL, Permit

    if not isinstance(actor, Permit):
        raise GeminiError("restricted", "Gemini requires an authorized application request.")
    if model != MODEL:
        raise GeminiError("model_unavailable", "Only the approved Gemini Free model is available.")
    if len(contents.encode("utf-8")) > 10000:
        raise GeminiError("evidence_limit", "The evidence exceeds the Gemini request limit.")
    try:
        with actor.attempt():
            try:
                return client.models.generate_content(model=model, contents=contents, config=options)
            except Exception as error:
                raise provider_error(error) from None
    except SQLAlchemyError:
        raise GeminiError("unavailable", "Gemini admission is unavailable. Showing local evidence.") from None


def explain(evidence, actor, *, focus="architecture", diagnostic_model=None):
    preferred = diagnostic_model or config.GEMINI_MODEL
    candidates = model_candidates(preferred, "" if diagnostic_model else config.GEMINI_FALLBACK_MODEL)
    if not candidates:
        raise GeminiError("model_unavailable", "No configured Gemini model is approved for free-tier text. Showing local evidence.")

    try:
        client, types = sdk_client(config.GEMINI_API_KEY)
    except GeminiError:
        raise
    except Exception as error:
        raise provider_error(error) from None

    try:
        # The provider sees neither the user's text nor repository identifiers, source, or log text.
        references = {f"E{index + 1}": index for index in range(len(evidence))}
        contents = json.dumps({"focus": focus if focus in FOCUS_AREAS else "architecture", "evidence": [
            evidence_payload(label, evidence[index]) for label, index in references.items()
        ]})
        generation = types.GenerateContentConfig(
            system_instruction=(
                "Select and order up to four distinct evidence IDs that best explain the focus area. "
                "Earlier entries are more relevant to the user's request. Return only the JSON evidence_ids list in an object."
            ),
            response_mime_type="application/json", max_output_tokens=500,
            response_json_schema={"type": "object", "required": ["evidence_ids"], "properties": {
                "evidence_ids": {"type": "array", "minItems": 1, "maxItems": MAX_REFERENCES,
                                 "items": {"type": "string", "enum": list(references)}},
            }} if references else None,
        )
        for model in candidates:
            try:
                response = send_generation(client, actor, model=model, contents=contents, options=generation)
            except GeminiError as failure:
                if failure.code == "model_unavailable" and model != candidates[-1]:
                    continue
                raise
            try:
                response_text = response.text
            except (AttributeError, TypeError, ValueError):
                response_text = None
            cited = parse_explanation(response_text, references)
            version = getattr(response, "model_version", "")
            reported = version if isinstance(version, str) and MODEL_ID.fullmatch(version) else None
            if model != preferred.removeprefix("models/"):
                notice = f"Gemini used the configured fallback route {model}."
            elif reported and reported != model:
                notice = f"Google served the requested {model} through {reported}."
            else:
                notice = ""
            if not reported:
                notice = f"{notice} Google did not report a serving model version for {model}.".strip()
            return Explanation(cited, reported, notice)
    finally:
        client.close()
