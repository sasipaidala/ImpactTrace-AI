"""Owner-scoped review. No submitted or unapproved source can leave the API."""
import hashlib

from sqlalchemy import select

from .common import fail, string
from .. import config, demo
from ..database import Component, SourceFile
from ..integrations import code_review, gemini, github, registries
from ..security.inputs import redact

LANGUAGES = {"Python", "JavaScript", "TypeScript", "JSX", "TSX", "Java", "C", "C++", "C/C++ header"}


def review_request(db, user, snap, repo, data):
    if not config.AI or not config.GEMINI_SEMANTIC_VERIFIED or not config.GEMINI_API_KEY:
        return {"status": "disabled", "notice": "Source review requires a verified Gemini configuration."}
    if user.demo or data.get("external") is not True:
        fail(403, "Source review requires a developer account and explicit consent.")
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
    # An authenticated reviewer can use the exact bundled synthetic source even
    # when it came from a local upload. No other private input qualifies.
    synthetic = node["path"] == "store/pricing.py" and original == demo.sources().get(node["path"])
    digest = hashlib.sha256(original.encode()).hexdigest()
    approved_public = repo.origin == "github" and not repo.private and repo.url and digest in config.GEMINI_APPROVED_FILE_HASHES
    if not synthetic and not approved_public:
        return {"status": "local_only", "notice": "This source has no approved external review. Use local evidence and What-if analysis."}
    if approved_public and not synthetic:
        github.metadata(github.slug(repo.url), None)
    start, end = node["line"], node["end"]
    lines = original.splitlines(keepends=True)
    if not (1 <= start <= end <= len(lines) and end - start < 80):
        return {"status": "local_only", "notice": "Select a component with a complete source span of at most 80 lines."}
    excerpt = "".join(lines[start - 1:end])
    language = node.get("language", "Python")
    if language not in LANGUAGES or len(excerpt.encode()) > 3000 or redact(excerpt) != excerpt:
        return {"status": "local_only", "notice": "This component exceeds the review bounds or contains sensitive patterns."}
    try:
        result = code_review.review(topic, language, excerpt, user.id)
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
