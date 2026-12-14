import base64
import binascii
import hashlib
import hmac
import json
import re
import secrets
import time
from datetime import timedelta

from sqlalchemy import delete, select, update

from .. import config
from ..database import Session, User, utcnow

try:
    from argon2 import PasswordHasher
    from argon2.exceptions import VerificationError
except ImportError:
    ARGON = None
    ARGON_VERIFICATION_ERRORS = ()
else:
    ARGON = PasswordHasher(time_cost=3, memory_cost=32768, parallelism=2)
    ARGON_VERIFICATION_ERRORS = (VerificationError,)

ACCESS_SECONDS = 600
REFRESH_DAYS = 7
COOKIE = "impacttrace_refresh"
COOKIE_PATH = "/api/v1/auth"


def b64(value):
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def unb64(value):
    return base64.b64decode(value + "=" * (-len(value) % 4), altchars=b"-_", validate=True)


def hash_password(password):
    if ARGON:
        return ARGON.hash(password)
    if config.PRODUCTION:
        raise RuntimeError("Install Argon2 before using production authentication.")
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=16384, r=8, p=1)
    return f"scrypt:{b64(salt)}:{b64(digest)}"


def check_password(password, saved):
    try:
        if saved.startswith("scrypt:"):
            _, salt, digest = saved.split(":")
            candidate = hashlib.scrypt(password.encode(), salt=unb64(salt), n=16384, r=8, p=1)
            return hmac.compare_digest(candidate, unb64(digest))
        if ARGON:
            return ARGON.verify(saved, password)
    except (ValueError, binascii.Error, *ARGON_VERIFICATION_ERRORS):
        return False
    return False


def session_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def can_sign_in(user):
    return bool(user and (user.account_status == "legacy" or
                         user.account_status == "active" and user.email_verified_at is not None))


def make_session(db, user):
    value = secrets.token_urlsafe(40)
    now = utcnow()
    expires = user.created.replace(tzinfo=now.tzinfo) + timedelta(hours=8) if user.demo else now + timedelta(days=REFRESH_DAYS)
    db.execute(delete(Session).where(Session.user_id == user.id, Session.expires <= now))
    entry = Session(user_id=user.id, refresh_hash=session_hash(value), expires=expires)
    db.add(entry)
    db.flush()
    return entry, value


def rotate_session(db, refresh):
    if not re.fullmatch(r"[A-Za-z0-9_-]{54}", refresh):
        return None
    old_hash = session_hash(refresh)
    current = db.scalar(select(Session).where(Session.refresh_hash == old_hash, Session.expires > utcnow()))
    if current is None:
        return None
    user = db.get(User, current.user_id)
    if not can_sign_in(user):
        return None
    new_value = secrets.token_urlsafe(40)
    changed = db.execute(update(Session).where(Session.id == current.id, Session.refresh_hash == old_hash)
                         .values(refresh_hash=session_hash(new_value)))
    if changed.rowcount != 1:
        return None
    return user, current, new_value


JWT_HEADER = b64(b'{"alg":"HS256","typ":"JWT"}')


def jwt_signature(body):
    return b64(hmac.digest(config.JWT_SECRET.encode(), body.encode(), "sha256"))


def access_token(user, session):
    now = int(time.time())
    expires = min(now + ACCESS_SECONDS, int(session.expires.replace(tzinfo=utcnow().tzinfo).timestamp()))
    payload = b64(json.dumps({"sub": user.id, "sid": session.id, "iss": "impacttrace",
                              "aud": "impacttrace-api", "iat": now, "exp": expires}).encode())
    body = f"{JWT_HEADER}.{payload}"
    return f"{body}.{jwt_signature(body)}"


def signed_claims(authorization):
    if not authorization.startswith("Bearer ") or len(authorization) > 1500:
        return None
    try:
        header, payload, signature = authorization[7:].split(".")
        if header != JWT_HEADER or not hmac.compare_digest(signature, jwt_signature(f"{header}.{payload}")):
            return None
        claims = json.loads(unb64(payload))
        if (not isinstance(claims, dict) or claims.get("iss") != "impacttrace" or claims.get("aud") != "impacttrace-api"
                or any(not isinstance(claims.get(key), str) or not re.fullmatch(r"[0-9a-f]{32}", claims[key])
                       for key in ("sid", "sub"))
                or type(claims.get("iat")) is not int or type(claims.get("exp")) is not int
                or not 0 < claims["exp"] - claims["iat"] <= ACCESS_SECONDS
                or claims["iat"] > int(time.time())):
            return None
        return claims
    except (ValueError, KeyError, TypeError):
        return None


def authenticate(db, authorization):
    claims = signed_claims(authorization)
    if claims is None or claims["exp"] <= int(time.time()):
        return None
    user = db.scalar(select(User).join(Session).where(Session.id == claims["sid"], Session.user_id == claims["sub"],
                                                    Session.expires > utcnow()))
    return user if can_sign_in(user) else None


def revoke(db, cookie, authorization=""):
    if cookie and re.fullmatch(r"[A-Za-z0-9_-]{54}", cookie):
        db.execute(delete(Session).where(Session.refresh_hash == session_hash(cookie)))
    if (claims := signed_claims(authorization)) and claims["exp"] > int(time.time()):
        db.execute(delete(Session).where(Session.id == claims["sid"], Session.user_id == claims["sub"]))
