"""OTP registration tests using a private in-memory email capture."""
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
import pytest
from sqlalchemy import func, select, text

from app import main
from app.api import registration
from app.database import OtpDelivery, PendingRegistration, User, create_database
from app.integrations import email_delivery
from app.security import auth
from test_api import Client, PASSWORD, client, route  # noqa: F401

REAL_DELIVERY = email_delivery.send_verification
EMAIL = "new-user@example.test"
START = route("auth/register")
VERIFY = route("auth/register/verify")
RESEND = route("auth/register/resend")


@pytest.fixture
def otp(client, monkeypatch):  # noqa: F811
    state = {"time": int(registration.time.time()), "messages": [], "accept": True}
    config = main.config
    for name, value in {"EMAIL_VERIFICATION": "required", "EMAIL_PROVIDER": "brevo",
                        "EMAIL_PROVIDER_API_KEY": "local-test-provider",
                        "EMAIL_SENDER_ADDRESS": "sender@example.test",
                        "OTP_DIGEST_SECRET": "a" * 48}.items():
        monkeypatch.setattr(config, name, value)
    monkeypatch.setattr(registration, "now", lambda: state["time"])

    def send(recipient, code, ttl):
        state["messages"].append((recipient, code, ttl))
        return state["accept"]

    monkeypatch.setattr(email_delivery, "send_verification", send)
    return client, state


def start(browser, email=EMAIL):
    status, result = browser.request("POST", START, {"email": email, "name": "New person", "password": PASSWORD})
    assert status == 202, result
    return result


def verify(browser, challenge, code):
    return browser.request("POST", VERIFY, {"challenge_id": challenge["challenge_id"], "code": code})


def resend(browser, challenge):
    return browser.request("POST", RESEND, {"challenge_id": challenge["challenge_id"]})


def wrong(code):
    return "0" * 6 if code != "0" * 6 else "1" * 6


def test_pending_has_no_access_and_verified_account_is_persistent(otp):
    browser, state = otp
    challenge = start(browser, "  New-User@Example.Test  ")
    recipient, code, ttl = state["messages"][-1]
    assert recipient == EMAIL and ttl == 300 and len(code) == 6
    assert "access_token" not in challenge and code not in challenge.values() and not browser.cookie
    assert browser.request("POST", route("auth/login"), {"email": EMAIL, "password": PASSWORD})[0] == 401
    assert browser.request("GET", route("repositories"))[0] == 401
    identifier = challenge["challenge_id"]
    with main.DB() as db:
        pending = db.get(PendingRegistration, identifier)
        assert pending.password_hash != PASSWORD and auth.check_password(PASSWORD, pending.password_hash)
        assert pending.otp_digest == registration.digest(identifier, code)
        assert db.scalar(select(func.count()).select_from(User)) == 0
    assert verify(browser, challenge, code) == (200, {"verified": True})
    assert not browser.cookie
    assert verify(browser, challenge, code)[0] == 410
    user = browser.login("login", {"email": "NEW-USER@example.test", "password": PASSWORD})
    assert user["email"] == EMAIL and browser.request("GET", route("repositories")) == (200, [])
    other = Client()
    assert other.request("GET", route("repositories"))[0] == 401
    with main.DB() as db:
        row = db.get(User, user["id"])
        pending = db.get(PendingRegistration, identifier)
        assert row.account_status == "active" and row.email_verified_at
        assert pending.consumed and pending.otp_digest is None and pending.password_hash is None and pending.email is None


def test_invalid_email_never_reaches_delivery(otp):
    browser, state = otp
    for invalid in ("bad..local@example.test", "bad@-example.test", "bad@exa_mple.test", "bad@éxample.test"):
        assert browser.request("POST", START, {"email": invalid, "name": "Person", "password": PASSWORD})[0] == 422
    assert state["messages"] == []


def test_wrong_code_locks_challenge_persistently(otp):
    browser, state = otp
    challenge = start(browser)
    code = state["messages"][-1][1]
    for _ in range(4):
        assert verify(browser, challenge, wrong(code))[0] == 422
    assert verify(browser, challenge, wrong(code))[0] == 429
    assert verify(browser, challenge, code)[0] == 429
    with main.DB() as db:
        assert db.get(PendingRegistration, challenge["challenge_id"]).attempts == 5


def test_expiry_and_resend_replace_previous_code(otp):
    browser, state = otp
    challenge = start(browser)
    old = state["messages"][-1][1]
    status, payload = resend(browser, challenge)
    assert status == 429 and payload["retry_after"] == 60
    state["time"] += 300
    assert verify(browser, challenge, old)[0] == 410
    status, result = resend(browser, challenge)
    assert status == 202 and result["delivery"] == "accepted" and result["resends_left"] == 2
    new = state["messages"][-1][1]
    assert new != old
    assert verify(browser, challenge, old)[0] == 422
    assert verify(browser, challenge, new)[0] == 200


def test_failed_resend_keeps_original_and_cannot_bypass_quota(otp):
    browser, state = otp
    challenge = start(browser)
    old = state["messages"][-1][1]
    state["accept"] = False
    state["time"] += 60
    status, result = resend(browser, challenge)
    assert status == 202 and result["delivery"] == "unavailable"
    assert verify(browser, challenge, old)[0] == 200
    with main.DB() as db:
        assert db.scalar(select(func.count()).select_from(OtpDelivery)) == 2


def test_initial_delivery_failure_and_resend_limit(otp):
    browser, state = otp
    state["accept"] = False
    challenge = start(browser)
    assert challenge["delivery"] == "unavailable" and challenge["expires_at"] is None
    assert verify(browser, challenge, state["messages"][-1][1])[0] == 410
    state["accept"] = True
    for remaining in (2, 1, 0):
        state["time"] += 60
        status, result = resend(browser, challenge)
        assert status == 202 and result["resends_left"] == remaining
    state["time"] += 60
    assert resend(browser, challenge)[0] == 429
    assert len(state["messages"]) == 4


def test_concurrent_activation_and_duplicate_mailbox(otp):
    browser, state = otp
    first = start(browser)
    first_code = state["messages"][-1][1]
    second = start(browser, EMAIL.upper())
    second_code = state["messages"][-1][1]
    assert first["delivery"] == second["delivery"] == "accepted"
    assert first["challenge_id"] != second["challenge_id"]

    def attempt(args):
        return verify(Client(), *args)[0]

    with ThreadPoolExecutor(3) as workers:
        outcomes = list(workers.map(attempt, [(first, first_code), (first, first_code), (second, second_code)]))
    assert sorted(outcomes) == [200, 409, 410]
    with main.DB() as db:
        assert db.scalar(select(func.count()).select_from(User).where(User.email == EMAIL)) == 1


def test_persisted_budget_and_expired_cleanup(otp, monkeypatch):
    browser, state = otp
    first = start(browser)
    monkeypatch.setattr(main.config, "OTP_DAILY_BUDGET", 1)
    state["time"] += 900
    assert browser.request("POST", START, {"email": "other@example.test", "name": "Other", "password": PASSWORD})[0] == 429
    with main.DB() as db:
        assert db.get(PendingRegistration, first["challenge_id"]) is None
        assert db.scalar(select(func.count()).select_from(OtpDelivery)) == 1
    state["time"] += 86400
    assert start(browser, "other@example.test")["delivery"] == "accepted"
    with main.DB() as db:
        assert db.scalar(select(func.count()).select_from(OtpDelivery)) == 1


def test_closed_signup_blocks_all_registration_routes(otp, monkeypatch):
    browser, state = otp
    challenge = start(browser)
    code = state["messages"][-1][1]
    monkeypatch.setattr(main.config, "REGISTRATION_MODE", "disabled")
    assert browser.request("POST", START, {})[0] == 403
    assert resend(browser, challenge)[0] == 403
    assert verify(browser, challenge, code)[0] == 403
    assert len(state["messages"]) == 1


def test_brevo_uses_https_and_message_stays_in_provider_request(otp, monkeypatch, caplog):
    code = "012345"

    def respond(request):
        assert str(request.url) == "https://api.brevo.com/v3/smtp/email"
        assert request.headers["api-key"] == "local-test-provider"
        sent = json.loads(request.content)
        assert sent["to"] == [{"email": EMAIL}]
        assert code in sent["textContent"] and code in sent["htmlContent"]
        assert PASSWORD not in request.content.decode()
        return httpx.Response(201, json={"messageId": "fixture"})

    client_type = httpx.Client
    monkeypatch.setattr(httpx, "Client", lambda **options: client_type(transport=httpx.MockTransport(respond), **options))
    assert not otp[1]["messages"]
    assert REAL_DELIVERY(EMAIL, code, 300)
    assert "local-test-provider" not in caplog.text and code not in caplog.text


def test_migrate_legacy_users_without_claiming_mailbox_proof(tmp_path):
    url = "sqlite:///" + (tmp_path / "migration.db").as_posix()
    env = dict(os.environ, APP_ENV="development", DATABASE_URL=url, DIRECT_DATABASE_URL="", ENABLE_AI="false")
    base = Path(__file__).resolve().parents[1]

    def migrate(*args):
        subprocess.run([sys.executable, "-m", "alembic", *args], env=env, cwd=base, check=True, timeout=25)

    migrate("upgrade", "0002")
    engine = create_database(url)
    try:
        with engine.begin() as conn:
            conn.execute(text("INSERT INTO users (id,email,name,password,role,demo,created,preferences) "
                              "VALUES (:id,:email,'Legacy','placeholder','developer',0,CURRENT_TIMESTAMP,'{}')"),
                         {"id": "a" * 32, "email": EMAIL})
        migrate("upgrade", "head")
        migrate("check")
        with engine.connect() as conn:
            assert conn.execute(text("SELECT account_status,email_verified_at FROM users")).one() == ("legacy", None)
            assert conn.scalar(text("SELECT version_num FROM alembic_version")) == "0006"
    finally:
        engine.dispose()
