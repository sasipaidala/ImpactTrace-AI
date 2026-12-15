"""Persist and consume email challenges across processes and restarts."""
import hmac
import re
import secrets
import time

from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import sessionmaker
from starlette.responses import JSONResponse

from .common import fail, origin, route, string
from .. import config, services
from ..database import OtpDelivery, OtpLock, PasswordRecovery, PendingRegistration, User, uid, utcnow
from ..integrations import email_delivery

FLOW_SECONDS = 900
DAY = 86400
LOCAL_PART = re.compile(r"[a-z0-9!#$%&'*+/=?^_`{|}~-]+(?:\.[a-z0-9!#$%&'*+/=?^_`{|}~-]+)*")
DOMAIN_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")


def now():
    return int(time.time())


def digest(purpose, value):
    return hmac.digest(config.OTP_DIGEST_SECRET.encode(), (purpose + "\0" + value).encode(), "sha256").hex()


def lock(db):
    # The first database statement acquires a write lock on SQLite and a row
    # lock on PostgreSQL. The lock is released before contacting Brevo.
    insert = sqlite_insert if db.get_bind().dialect.name == "sqlite" else postgres_insert
    db.execute(insert(OtpLock).values(id=1, held=0).on_conflict_do_nothing(index_elements=["id"]))
    db.execute(update(OtpLock).where(OtpLock.id == 1).values(held=0))


def expire_records(db, timestamp):
    for model in (PendingRegistration, PasswordRecovery):
        db.execute(delete(model).where(model.id.in_(
            select(model.id).where(model.flow_expires <= timestamp).limit(500))))
    db.execute(delete(OtpDelivery).where(OtpDelivery.id.in_(
        select(OtpDelivery.id).where(OtpDelivery.created <= timestamp - DAY).limit(500))))


def clean_expired():
    from .common import DB

    with DB.begin() as db:
        lock(db)
        expire_records(db, now())


def retry(seconds, message="Too many verification requests. Try again later."):
    return JSONResponse({"detail": message, "retry_after": max(1, seconds)}, status_code=429,
                        headers={"Retry-After": str(max(1, seconds))})


def reserve_delivery(db, request, email_key, timestamp, *, notification=False):
    address = request.scope.get("state", {}).get("impacttrace_client", "unknown")
    ip_key = digest("ip", address)
    windows = [(DAY, config.OTP_DAILY_BUDGET, None), (60, 10, None)]
    if not notification:
        windows.extend(((FLOW_SECONDS, 4, OtpDelivery.email_key == email_key),
                        (DAY, 8, OtpDelivery.email_key == email_key),
                        (FLOW_SECONDS, 12, OtpDelivery.ip_key == ip_key)))
    for seconds, limit, scope in windows:
        query = select(func.count(), func.min(OtpDelivery.created)).where(OtpDelivery.created > timestamp - seconds)
        if scope is not None:
            query = query.where(scope)
        count, earliest = db.execute(query).one()
        if count >= limit:
            return retry(earliest + seconds - timestamp)
    db.add(OtpDelivery(email_key=email_key, ip_key=ip_key, created=timestamp))
    return None


def reserve(db, request, entry, timestamp):
    if limited := reserve_delivery(db, request, digest("email", entry.email), timestamp):
        return limited
    entry.last_delivery = timestamp
    entry.generation = uid()
    return None


def snapshot(entry, delivery):
    return {"verification_required": True, "challenge_id": entry.id, "delivery": delivery,
            "expires_at": entry.code_expires or None, "flow_expires_at": entry.flow_expires,
            "resend_at": entry.last_delivery + config.OTP_RESEND_SECONDS,
            "resends_left": max(0, config.OTP_MAX_RESENDS - entry.resends), "server_time": now()}


def schedule(db, entry):
    identifier, generation, recipient = entry.id, entry.generation, entry.email
    code = f"{secrets.randbelow(1_000_000):06d}"
    candidate = digest(identifier, code)
    while entry.otp_digest and hmac.compare_digest(entry.otp_digest, candidate):
        code = f"{secrets.randbelow(1_000_000):06d}"
        candidate = digest(identifier, code)
    connection = sessionmaker(bind=db.get_bind(), expire_on_commit=False)
    ttl = config.OTP_TTL_SECONDS

    def deliver():
        accepted = email_delivery.send_verification(recipient, code, ttl)
        with connection.begin() as transaction:
            lock(transaction)
            pending = transaction.get(PendingRegistration, identifier)
            stamp = now()
            if not pending or pending.generation != generation or pending.flow_expires <= stamp or pending.consumed:
                return JSONResponse({"detail": "This registration has expired. Start again."}, status_code=410)
            pending.generation = None
            if accepted:
                pending.otp_digest = candidate
                pending.code_expires = min(stamp + ttl, pending.flow_expires)
            return JSONResponse(snapshot(pending, "accepted" if accepted else "unavailable"), status_code=202)

    return snapshot(entry, "pending"), deliver


def start(db, request, email, name, password_hash):
    if not config.otp_configured():
        fail(503, "Verification email is temporarily unavailable.")
    validate_email(email)
    lock(db)
    stamp = now()
    expire_records(db, stamp)
    # A flow does not reserve an email. An existing account is undisclosed until
    # successful mailbox proof, and only INSERT may create a new account.
    pending = PendingRegistration(id=uid(), email=email, name=name, password_hash=password_hash,
                                  flow_expires=stamp + FLOW_SECONDS, code_expires=0, resends=0, attempts=0)
    if limited := reserve(db, request, pending, stamp):
        return limited
    db.add(pending)
    return schedule(db, pending)


def validate_email(email):
    local, _, domain = email.partition("@")
    labels = domain.split(".")
    if (len(local) > 64 or not LOCAL_PART.fullmatch(local) or len(labels) < 2
            or not all(DOMAIN_LABEL.fullmatch(label) for label in labels)):
        fail(422, "Enter a valid email address.")


def available(request, data):
    if config.REGISTRATION_MODE == "disabled" or config.EMAIL_VERIFICATION != "required":
        fail(403, "Public email registration is closed.")
    origin(request)
    if not config.otp_configured():
        fail(503, "Verification email is temporarily unavailable.")
    identifier = string(data, "challenge_id", 32, minimum=32)
    if not re.fullmatch(r"[0-9a-f]{32}", identifier):
        fail(422, "Start registration again.")
    return identifier


def active(db, identifier, stamp):
    pending = db.get(PendingRegistration, identifier)
    if not pending or pending.consumed or pending.flow_expires <= stamp:
        fail(410, "This registration is no longer available. Start again.")
    if pending.attempts >= config.OTP_MAX_ATTEMPTS:
        fail(429, "This verification reached its attempt limit. Start registration again.")
    return pending


@route(authenticated=False)
def resend(db, _, request, data):
    identifier = available(request, data)
    lock(db)
    stamp = now()
    pending = active(db, identifier, stamp)
    remaining = pending.last_delivery + config.OTP_RESEND_SECONDS - stamp
    if remaining > 0:
        return retry(remaining, "Wait before requesting another code.")
    if pending.resends >= config.OTP_MAX_RESENDS:
        fail(429, "This registration reached its resend limit. Start again after it expires.")
    expire_records(db, stamp)
    if limited := reserve(db, request, pending, stamp):
        return limited
    pending.resends += 1
    return schedule(db, pending)


@route(authenticated=False)
def verify(db, _, request, data):
    identifier = available(request, data)
    code = string(data, "code", 6, minimum=6, trim=False)
    if not re.fullmatch(r"[0-9]{6}", code):
        fail(422, "Enter all six digits.")
    lock(db)
    stamp = now()
    pending = active(db, identifier, stamp)
    if pending.generation and pending.last_delivery + config.OTP_RESEND_SECONDS > stamp:
        fail(409, "Wait for the email delivery request to finish.")
    if not pending.otp_digest or pending.code_expires <= stamp:
        fail(410, "This code has expired or was not sent. Request a new code.")
    if not hmac.compare_digest(pending.otp_digest, digest(identifier, code)):
        pending.attempts += 1
        locked = pending.attempts >= config.OTP_MAX_ATTEMPTS
        return JSONResponse({"detail": "This verification reached its attempt limit. Start registration again."
                             if locked else "That verification code is incorrect."}, status_code=429 if locked else 422)

    insert = sqlite_insert if db.get_bind().dialect.name == "sqlite" else postgres_insert
    inserted = db.execute(insert(User).values(email=pending.email, name=pending.name, password=pending.password_hash,
                          account_status="active", email_verified_at=utcnow()).on_conflict_do_nothing(
                              index_elements=["email"]).returning(User.id)).scalar_one_or_none()
    pending.consumed = stamp
    pending.otp_digest = pending.password_hash = pending.email = pending.name = pending.generation = None
    if inserted is None:
        return JSONResponse({"detail": "The account could not be created. Try signing in."}, status_code=409)
    services.audit(db, db.get(User, inserted), "account-email-verified")
    return {"verified": True}
