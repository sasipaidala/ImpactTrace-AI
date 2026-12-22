"""Fail-closed Gemini rollout policy. Ingress supplies country after proxy authentication."""
from contextlib import contextmanager
from time import time

from sqlalchemy import delete, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from .. import config
from ..database import GeminiConsent, GeminiQuota, uid
from .auth import authenticate

CONSENT_VERSION = "gemini-free-2026-12-v1"
MODEL = "gemini-3.1-flash-lite"
# Deliberately small rollout subset of Google's supported regions. Configuration can only narrow it.
SUPPORTED = frozenset({"AU", "CA", "IN", "JP", "NZ", "SG", "US"})
NOTICES = {
    "local": "Local evidence mode. Gemini is disabled.",
    "restricted": "Gemini requires an active, email-verified developer account eligible for this rollout.",
    "region": "Gemini Free is unavailable in this region or the region could not be verified.",
    "consent": "Confirm eligibility and accept the current Gemini privacy notice before generating.",
    "ready": "Gemini is available for eligible evidence with your permission for each request.",
    "request_consent": "Confirm this external request before sending evidence to Gemini.",
    "local_only": "This repository is eligible for local analysis only.",
}


def public_repository(repo):
    return repo.origin == "github" and not repo.private and bool(repo.url)


def status(db, user, request, *, require_consent=True):
    if not config.AI or not config.GEMINI_SEMANTIC_VERIFIED or not config.GEMINI_API_KEY:
        return "local"
    if (not user or user.demo or user.role != "developer" or user.account_status != "active"
            or not user.email_verified_at):
        return "restricted"
    if not config.GEMINI_ELIGIBLE_DEVELOPERS and user.id not in config.GEMINI_APPROVED_ACCOUNT_IDS:
        return "restricted"
    country = getattr(request.state, "impacttrace_country", None)
    if country not in SUPPORTED or country not in config.GEMINI_ALLOWED_COUNTRIES:
        return "region"
    if require_consent:
        consent = db.get(GeminiConsent, user.id)
        if not consent or consent.version != CONSENT_VERSION:
            return "consent"
    return "ready"


def state(code):
    return {"status": code, "reason": code, "notice": NOTICES[code]}


def serialize(db):
    # The upsert and no-op update take a single writer lock on both backends.
    insert = pg_insert if db.get_bind().dialect.name == "postgresql" else sqlite_insert
    db.execute(insert(GeminiQuota).values(id=1, ledger={}).on_conflict_do_nothing(index_elements=["id"]))
    db.execute(update(GeminiQuota).where(GeminiQuota.id == 1).values(id=1))


def set_consent(db, user, accepted):
    if not accepted and db.get(GeminiConsent, user.id) is None:
        return
    serialize(db)
    db.execute(delete(GeminiConsent).where(GeminiConsent.user_id == user.id))
    if accepted:
        db.add(GeminiConsent(user_id=user.id, version=CONSENT_VERSION))


class Permit:
    def __init__(self, db, user, request):
        self.engine = db.get_bind()
        self.actor = user.id
        self.request = request

    def authorize(self, db):
        from ..integrations.gemini import GeminiError

        user = authenticate(db, self.request.headers.get("authorization", ""))
        code = status(db, user, self.request) if user and user.id == self.actor else "restricted"
        if code != "ready":
            raise GeminiError(code, NOTICES[code])

    @contextmanager
    def attempt(self):
        from ..integrations.gemini import GeminiError, TRANSPORT_MESSAGES

        lease = uid()
        with Session(self.engine) as db, db.begin():
            serialize(db)
            self.authorize(db)
            row = db.get(GeminiQuota, 1)
            now = int(time())
            ledger = row.ledger
            events = [[when, actor if when > now - 60 else None]
                      for when, actor in ledger.get("attempts", []) if when > now - 86400]
            recent = [item for item in events if item[0] > now - 60]
            if (ledger.get("cooldown", 0) > now or len(events) >= 20 or len(recent) >= 6
                    or sum(actor == self.actor for _, actor in recent) >= 2):
                raise GeminiError("rate_limit", "Gemini request quota is exhausted or cooling down. Local evidence is available.")
            if ledger.get("expires", 0) > now:
                raise GeminiError("busy", "A Gemini request is already running. Try again shortly.")
            row.ledger = {**ledger, "attempts": [*events, [now, self.actor]], "lease": lease, "expires": now + 120}
        cooldown = False
        try:
            yield
            with Session(self.engine) as db:
                self.authorize(db)
        except GeminiError as error:
            cooldown = error.code in {*TRANSPORT_MESSAGES, "rate_limit", "capacity", "unavailable"}
            raise
        finally:
            with Session(self.engine) as db, db.begin():
                serialize(db)
                row = db.get(GeminiQuota, 1)
                if row.ledger.get("lease") == lease:
                    row.ledger = {**row.ledger, "lease": None, "expires": 0,
                                  "cooldown": int(time()) + 60 if cooldown else 0}


def permit(db, user, request, data):
    code = status(db, user, request)
    if code == "ready" and data.get("external") is not True:
        code = "request_consent"
    return Permit(db, user, request) if code == "ready" else state(code)
