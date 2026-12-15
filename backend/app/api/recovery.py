"""Email recovery for verified developer accounts."""
import hmac
import re
import secrets

from sqlalchemy import delete, select
from starlette.background import BackgroundTask
from starlette.responses import JSONResponse

from . import registration
from .common import fail, origin, route, string
from .. import config, services
from ..database import PasswordRecovery, Session, User, uid
from ..integrations import email_delivery
from ..security import auth

GRANT_SECONDS = 300
UNAVAILABLE = "This recovery authorization is no longer valid. Start again."
GENERIC = "If this address belongs to an eligible account, a recovery code will be sent."


def available(request):
    origin(request)
    if not config.otp_configured():
        fail(503, "Password recovery email is temporarily unavailable.")


def eligible(user):
    return bool(user and user.role == "developer" and not user.demo
                and user.account_status == "active" and user.email_verified_at is not None)


def active(db, data, stamp):
    identifier = string(data, "challenge_id", 32, minimum=32)
    if not re.fullmatch(r"[0-9a-f]{32}", identifier):
        fail(422, "Start password recovery again.")
    entry = db.get(PasswordRecovery, identifier)
    if not entry or entry.consumed is not None or entry.flow_expires <= stamp:
        fail(410, UNAVAILABLE)
    return entry


def binding(user):
    return registration.digest("recovery-credential", user.password)


def account(db, entry, *, for_update=False):
    query = select(User).where(User.id == (entry.user_id or "0" * 32))
    user = db.scalar(query.with_for_update() if for_update else query)
    if (eligible(user) and registration.digest("email", user.email) == entry.email_key
            and hmac.compare_digest(binding(user), entry.credential_digest or "")):
        return user
    return None


def otp_digest(identifier, code):
    return registration.digest("recovery-code:" + identifier, code)


def prepare_delivery(entry, user, stamp):
    code = f"{secrets.randbelow(1_000_000):06d}"
    candidate = otp_digest(entry.id, code)
    while hmac.compare_digest(entry.otp_digest or "", candidate):
        code = f"{secrets.randbelow(1_000_000):06d}"
        candidate = otp_digest(entry.id, code)
    ttl = min(config.OTP_TTL_SECONDS, entry.flow_expires - stamp)
    entry.otp_digest = candidate
    entry.code_expires = stamp + ttl
    entry.last_delivery = stamp
    response = {
        "verification_required": True, "challenge_id": entry.id,
        "expires_at": entry.code_expires, "flow_expires_at": entry.flow_expires,
        "resend_at": stamp + config.OTP_RESEND_SECONDS,
        "resends_left": max(0, config.OTP_MAX_RESENDS - entry.resends),
        "server_time": stamp, "message": GENERIC,
    }
    # The response and committed challenge are independent of provider acceptance.
    # Run the provider request only after the response has been sent.
    background = BackgroundTask(email_delivery.send_recovery, user.email, code, ttl) if user else None
    return JSONResponse(response, status_code=202, background=background)


@route(authenticated=False)
def start(db, _, request, data):
    available(request)
    email = string(data, "email", 254).casefold()
    registration.validate_email(email)
    registration.lock(db)
    stamp = registration.now()
    registration.expire_records(db, stamp)
    email_key = registration.digest("email", email)
    if limited := registration.reserve_delivery(db, request, email_key, stamp):
        return limited

    user = db.scalar(select(User).where(User.email == email))
    user = user if eligible(user) else None
    entry = PasswordRecovery(id=uid(), email_key=email_key, user_id=user.id if user else None,
                             credential_digest=binding(user) if user else None,
                             flow_expires=stamp + registration.FLOW_SECONDS, resends=0, attempts=0)
    db.add(entry)
    return prepare_delivery(entry, user, stamp)


def awaiting_code(entry):
    if entry.grant_digest:
        fail(410, UNAVAILABLE)
    if entry.attempts >= config.OTP_MAX_ATTEMPTS:
        fail(429, "This recovery reached its attempt limit. Start again.")


@route(authenticated=False)
def resend(db, _, request, data):
    available(request)
    registration.lock(db)
    stamp = registration.now()
    entry = active(db, data, stamp)
    awaiting_code(entry)
    remaining = entry.last_delivery + config.OTP_RESEND_SECONDS - stamp
    if remaining > 0:
        return registration.retry(remaining, "Wait before requesting another code.")
    if entry.resends >= config.OTP_MAX_RESENDS:
        fail(429, "This recovery reached its resend limit. Start again after it expires.")
    registration.expire_records(db, stamp)
    if limited := registration.reserve_delivery(db, request, entry.email_key, stamp):
        return limited
    entry.resends += 1
    return prepare_delivery(entry, account(db, entry), stamp)


@route(authenticated=False)
def verify(db, _, request, data):
    available(request)
    code = string(data, "code", 6, minimum=6, trim=False)
    if not re.fullmatch(r"[0-9]{6}", code):
        fail(422, "Enter all six digits.")
    registration.lock(db)
    stamp = registration.now()
    entry = active(db, data, stamp)
    awaiting_code(entry)
    if entry.code_expires <= stamp:
        fail(410, "This code has expired. Request a new code.")
    user = account(db, entry)
    if not hmac.compare_digest(entry.otp_digest, otp_digest(entry.id, code)) or user is None:
        entry.attempts += 1
        locked = entry.attempts >= config.OTP_MAX_ATTEMPTS
        detail = "This recovery reached its attempt limit. Start again." if locked else "That verification code is incorrect."
        return JSONResponse({"detail": detail}, status_code=429 if locked else 422)

    grant = secrets.token_urlsafe(32)
    entry.otp_digest = None
    entry.grant_digest = registration.digest("recovery-grant:" + entry.id, grant)
    entry.grant_expires = entry.flow_expires = stamp + GRANT_SECONDS
    return {"verified": True, "reset_token": grant}


@route(authenticated=False)
def reset(db, _, request, data):
    available(request)
    token = string(data, "reset_token", 43, minimum=43, trim=False)
    password = string(data, "new_password", 128, minimum=12, trim=False)
    confirmation = string(data, "confirm_password", 128, minimum=12, trim=False)
    if password != confirmation:
        fail(422, "The passwords must match.")
    if not re.fullmatch(r"[A-Za-z0-9_-]{43}", token):
        fail(410, UNAVAILABLE)
    registration.lock(db)
    stamp = registration.now()
    entry = active(db, data, stamp)
    if (not entry.grant_digest or not entry.grant_expires or entry.grant_expires <= stamp
            or not hmac.compare_digest(entry.grant_digest, registration.digest("recovery-grant:" + entry.id, token))):
        fail(410, UNAVAILABLE)
    user = account(db, entry, for_update=True)
    if user is None:
        fail(410, UNAVAILABLE)

    user.password = auth.hash_password(password)
    db.execute(delete(Session).where(Session.user_id == user.id))
    entry.consumed = stamp
    entry.email_key = entry.user_id = entry.credential_digest = entry.grant_digest = entry.grant_expires = None
    services.audit(db, user, "password-reset")

    limited = registration.reserve_delivery(db, request, registration.digest("email", user.email), stamp, notification=True)
    background = None if limited is not None else BackgroundTask(email_delivery.send_password_changed, user.email)
    return JSONResponse({"reset": True, "notification_requested": background is not None}, background=background)
