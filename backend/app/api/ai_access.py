"""Minimal opt-in and revocation for the current Gemini consent policy."""
from .common import fail, route
from ..database import GeminiConsent
from ..security import gemini_access as policy


@route
def access(db, user, request, data):
    if request.method == "DELETE":
        policy.set_consent(db, user, False)
        code = policy.status(db, user, request, require_consent=False)
        return {**policy.state("consent" if code == "ready" else code), "version": policy.CONSENT_VERSION, "consented": False}
    if request.method == "POST":
        code = policy.status(db, user, request, require_consent=False)
        if code != "ready":
            return {**policy.state(code), "version": policy.CONSENT_VERSION, "consented": False}
        if data.get("version") != policy.CONSENT_VERSION:
            fail(409, "The Gemini privacy notice has changed. Read the current version and try again.")
        if any(data.get(key) is not True for key in ("adult", "professional", "consent")):
            fail(422, "Confirm all eligibility and consent statements.")
        policy.set_consent(db, user, True)
        return {**policy.state("ready"), "version": policy.CONSENT_VERSION, "consented": True}
    code = policy.status(db, user, request)
    record = db.get(GeminiConsent, user.id)
    return {**policy.state(code), "version": policy.CONSENT_VERSION, "consented": bool(record)}
