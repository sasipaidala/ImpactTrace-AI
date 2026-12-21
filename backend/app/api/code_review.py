"""Owner-scoped review. No submitted or unapproved source can leave the API."""
import hashlib
import re

from sqlalchemy import select

from .common import fail, string
from .. import config
from ..security import gemini_access as policy
from ..database import Component, SourceFile
from ..integrations import code_review, gemini, github, registries
from ..security.inputs import redact

LANGUAGES = {"Python", "JavaScript", "TypeScript", "JSX", "TSX", "Java", "C", "C++", "C/C++ header"}
SENSITIVE_SOURCE = re.compile(
    r"(?i)-----BEGIN [A-Z ]*PRIVATE KEY-----|\b(?:getenv|environ|dotenv|process\.env|System\.getenv)\b"
    r"|\b(?:https?|file)://|(?:[A-Za-z]:\\Users\\|/(?:home|Users)/)"
)


def review_request(db, user, snap, repo, request, data):
    access = policy.permit(db, user, request, data)
    if isinstance(access, dict):
        return access
    if not policy.public_repository(repo):
        return policy.state("local_only")
    topic = string(data, "topic", 30)
    if topic not in code_review.TOPICS:
        fail(422, "Select a supported review goal.")
    identifier = string(data, "component", 1000)
    node = db.scalar(select(Component.evidence).where(Component.snapshot_id == snap.id,
                                                     Component.qualified_name == identifier))
    if not node or node["kind"] == "module" or node.get("definition") is False:
        fail(404, "Select a component definition from this snapshot.")
    original = db.scalar(select(SourceFile.source).where(SourceFile.snapshot_id == snap.id, SourceFile.path == node["path"]))
    if original is None:
        fail(404, "The original source is unavailable.")
    if hashlib.sha256(original.encode()).hexdigest() not in config.GEMINI_APPROVED_FILE_HASHES:
        return {"status": "local_only", "notice": "This source has no approved external review. Use local evidence and What-if analysis."}
    start, end = node["line"], node["end"]
    lines = original.splitlines(keepends=True)
    if not (1 <= start <= end <= len(lines) and end - start < 80):
        return {"status": "local_only", "notice": "Select a component with a complete source span of at most 80 lines."}
    excerpt = "".join(lines[start - 1:end])
    language = node.get("language", "Python")
    if language not in LANGUAGES or len(excerpt.encode()) > 3000 or redact(excerpt) != excerpt or SENSITIVE_SOURCE.search(excerpt):
        return {"status": "local_only", "notice": "This component exceeds the review bounds or contains sensitive patterns."}
    try:
        github.metadata(github.slug(repo.url), github.public_token())
    except github.GitHubError:
        return {"status": "local_only", "notice": "Current public visibility could not be verified."}
    try:
        result = code_review.review(topic, language, excerpt, access)
    except gemini.GeminiError as error:
        return {"status": "incomplete", "reason": error.code, "notice": str(error)}
    review = result.pop("result")
    replacement = review.get("replacement")
    proposed = None
    if replacement is not None:
        newline = "\r\n" if "\r\n" in excerpt else "\n"
        replacement = replacement.replace("\r\n", "\n").rstrip("\n").replace("\n", newline)
        if excerpt.endswith("\n"):
            replacement += newline
        draft = "".join(lines[:start - 1]) + replacement + "".join(lines[end:])
        if draft != original and len(draft.encode()) <= 256 * 1024:
            proposed = draft
    return {**result, "review": {key: value for key, value in review.items() if key != "replacement"},
            "evidence": {"path": node["path"], "line": start, "end": end, "id": "E1"},
            "proposed_source": proposed, "verified_at": registries.timestamp()}
