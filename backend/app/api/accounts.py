import re
import secrets
from datetime import timedelta
from math import ceil

from sqlalchemy import delete, func, select, update
from starlette.responses import JSONResponse
from starlette.requests import Request

from .common import fail, origin, route, string
from .registration import start as start_registration
from .. import config, services
from ..database import Session, User, utcnow
from ..security import auth

EMAIL = re.compile(r"^[^\s@]+@[^\s@.]+(?:\.[^\s@.]+)+$")
DUMMY_HASH = auth.hash_password(secrets.token_urlsafe(24))

try:
    from pydantic import BaseModel, Field, ValidationError
except ImportError:
    Credentials = None
else:
    class Credentials(BaseModel):
        email: str = Field(min_length=5, max_length=254)
        password: str = Field(min_length=1, max_length=128)


def credentials(data, register):
    if Credentials:
        try:
            data = Credentials.model_validate(data).model_dump()
        except ValidationError:
            fail(422, "Enter a valid email and password.")

    email = string(data, "email", 254).casefold()
    password = string(data, "password", 128, minimum=12 if register else 1, trim=False)
    if not EMAIL.fullmatch(email):
        fail(422, "Enter a valid email address.")
    return email, password


def login_response(user, session, value):
    response = JSONResponse({"user": services.public_user(user), "access_token": auth.access_token(user, session)})
    response.set_cookie(auth.COOKIE, value, path=auth.COOKIE_PATH, httponly=True, secure=config.PRODUCTION,
                        samesite="lax", max_age=max(0, ceil(
                            (session.expires.replace(tzinfo=utcnow().tzinfo) - utcnow()).total_seconds())))
    return response


@route(authenticated=False)
def _register(db, _, request, data):
    """Start email verification or use the explicit offline development mode."""
    origin(request)
    email, password = credentials(data, register=True)
    name = string(data, "name", 100)
    if config.EMAIL_VERIFICATION == "required" and not config.otp_configured():
        fail(503, "Verification email is temporarily unavailable.")
    password_hash = auth.hash_password(password)
    if config.EMAIL_VERIFICATION == "required" or config.PRODUCTION:
        return start_registration(db, request, email, name, password_hash)
    if db.scalar(select(User.id).where(User.email == email)):
        fail(409, "The account could not be created. Try signing in.")
    user = User(email=email, name=name, password=password_hash)
    db.add(user)
    db.flush()
    auth.revoke(db, request.cookies.get(auth.COOKIE), request.headers.get("authorization", ""))
    services.audit(db, user, "account-created")
    return login_response(user, *auth.make_session(db, user))


async def register(request: Request):
    if config.REGISTRATION_MODE == "disabled":
        fail(403, "Public registration is closed. Sign in or explore the demo.")
    return await _register(request)


@route(authenticated=False)
def login(db, _, request, data):
    """Verify credentials and issue a browser session."""
    origin(request)
    email, password = credentials(data, register=False)
    user = db.scalar(select(User).where(User.email == email, User.demo == 0).with_for_update())
    valid = auth.check_password(password, user.password if user else DUMMY_HASH)
    if not auth.can_sign_in(user) or not valid:
        services.LOGGER.info("Authentication failed")
        fail(401, "Email or password is incorrect.")
    if db.get_bind().dialect.name == "sqlite":
        # SQLite ignores FOR UPDATE. Guard the session insert with a write lock
        # and recheck credentials verified before the lock was acquired.
        matched = db.execute(update(User).where(User.id == user.id, User.password == user.password)
                             .values(password=User.password))
        if matched.rowcount != 1:
            fail(401, "Email or password is incorrect.")
    auth.revoke(db, request.cookies.get(auth.COOKIE), request.headers.get("authorization", ""))
    services.audit(db, user, "login")
    return login_response(user, *auth.make_session(db, user))


@route(authenticated=False)
def refresh(db, _, request, data):
    origin(request)
    value = request.cookies.get(auth.COOKIE, "")
    session = auth.rotate_session(db, value) if value else None
    if not session:
        if value:
            services.LOGGER.info("Session refresh rejected")
        fail(401, "Sign in to access this workspace.")
    return login_response(*session)


@route(authenticated=False)
def logout(db, _, request, data):
    origin(request)
    auth.revoke(db, request.cookies.get(auth.COOKIE), request.headers.get("authorization", ""))
    response = JSONResponse({"signed_out": True})
    response.delete_cookie(auth.COOKIE, path=auth.COOKIE_PATH, httponly=True, secure=config.PRODUCTION, samesite="lax")
    return response


@route(authenticated=False)
def enter_demo(db, _, request, data):
    origin(request)
    if not config.DEMO:
        fail(403, "Demo mode is disabled.")
    db.execute(delete(User).where(User.demo == 1, User.created < utcnow() - timedelta(hours=8)))
    current = auth.authenticate(db, request.headers.get("authorization", ""))
    if current and current.demo:
        auth.revoke(db, request.cookies.get(auth.COOKIE), request.headers.get("authorization", ""))
        return login_response(current, *auth.make_session(db, current))
    active_demos = db.scalar(select(func.count()).select_from(User).where(User.demo == 1))
    if active_demos >= config.MAX_DEMO_ACCOUNTS:
        fail(503, "The demo workspace is at capacity. Try again later.")
    auth.revoke(db, request.cookies.get(auth.COOKIE), request.headers.get("authorization", ""))
    account = User(email=f"{secrets.token_hex(16)}@demo.invalid", name="Demo engineer", password="disabled", demo=1)
    db.add(account)
    db.flush()
    services.create_demo(db, account)
    return login_response(account, *auth.make_session(db, account))


@route
def me(db, user, request, data):
    return services.public_user(user)


@route
def settings(db, user, request, data):
    if "name" in data:
        if user.demo:
            fail(403, "Profile changes require a developer account.")
        user.name = string(data, "name", 100)
    theme = data.get("theme", user.preferences.get("theme", "system"))
    if not isinstance(theme, str) or theme not in {"light", "dark", "system"}:
        fail(422, "Choose light, dark or system theme.")
    user.preferences = {"theme": theme}
    services.audit(db, user, "settings-updated")
    return services.public_user(user)


@route
def password(db, user, request, data):
    origin(request)
    if user.demo:
        fail(403, "Demo accounts do not have passwords.")
    previous = string(data, "current_password", 128, trim=False)
    new = string(data, "new_password", 128, minimum=12, trim=False)
    if not auth.check_password(previous, user.password):
        fail(422, "Current password is incorrect.")
    result = db.execute(update(User).where(User.id == user.id, User.password == user.password)
                        .values(password=auth.hash_password(new)))
    if result.rowcount != 1:
        fail(409, "Account credentials changed. Sign in again.")
    db.execute(delete(Session).where(Session.user_id == user.id))
    services.audit(db, user, "password-updated")
    return login_response(user, *auth.make_session(db, user))


@route
def admin_audit(db, user, request, data):
    if user.role != "administrator":
        services.LOGGER.info("Administrative access denied")
        fail(403, "Administrator access is required.")
    services.LOGGER.info("Administrative audit read")
    entries = db.scalars(select(services.Audit).order_by(services.Audit.created.desc()).limit(100))
    return [{"id": entry.id, "action": entry.action, "created": services.iso(entry.created)} for entry in entries]
