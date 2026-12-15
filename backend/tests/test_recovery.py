"""Verify recovery through the local API with synthetic mailbox capture."""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from sqlalchemy import func, select, text

from app import main
from app.api import registration
from app.database import OtpDelivery, PasswordRecovery, Repository, User, utcnow
from app.integrations import email_delivery
from app.security import auth
from test_api import Client, PASSWORD, client, route  # noqa: F401

EMAIL = "recovery@example.test"
NEW_PASSWORD = "New synthetic passphrase 734"


@pytest.fixture
def recovery(client, monkeypatch):  # noqa: F811
    state = {"time": registration.now(), "codes": [], "notices": [], "accepted": True}
    monkeypatch.setattr(registration, "now", lambda: state["time"])
    settings = {
        "REGISTRATION_MODE": "disabled", "EMAIL_PROVIDER": "brevo",
        "EMAIL_PROVIDER_API_KEY": "fixture-provider", "EMAIL_SENDER_ADDRESS": "sender@example.test",
        "OTP_DIGEST_SECRET": "r" * 48,
    }
    for name, value in settings.items():
        monkeypatch.setattr(main.config, name, value)

    def deliver(email, code, ttl):
        state["codes"].append((email, code, ttl))
        return state["accepted"]

    monkeypatch.setattr(email_delivery, "send_recovery", deliver)
    monkeypatch.setattr(email_delivery, "send_password_changed", state["notices"].append)
    with main.DB.begin() as db:
        owner = User(email=EMAIL, name="Maintainer", password=auth.hash_password(PASSWORD),
                     account_status="active", email_verified_at=utcnow())
        db.add(owner)
        db.flush()
        state["owner"] = owner.id
        repository = Repository(user_id=owner.id, name="Owned repository", origin="zip", private=1)
        db.add(repository)
        db.flush()
        state["repository"] = repository.id
    return state


def post(browser, action, data, **options):
    return browser.request("POST", route("auth/recovery/" + action), data, **options)


def start(browser, email=EMAIL):
    status, response = post(browser, "start", {"email": email})
    assert status == 202, response
    return response


def verify(browser, challenge, code):
    return post(browser, "verify", {"challenge_id": challenge["challenge_id"], "code": code})


def reset(browser, challenge, token, **overrides):
    return post(browser, "reset", {"challenge_id": challenge["challenge_id"], "reset_token": token,
                                   "new_password": NEW_PASSWORD, "confirm_password": NEW_PASSWORD, **overrides})


def test_recovery_keeps_user_and_repository_and_ends_both_sessions(recovery):
    first, second, browser = Client(), Client(), Client()
    for current in first, second:
        current.login("login", {"email": EMAIL, "password": PASSWORD})
    first.login("refresh")
    assert browser.request("POST", route("auth/register"), {})[0] == 403
    challenge = start(browser, EMAIL.upper())
    identifier = challenge["challenge_id"]
    recipient, code, ttl = recovery["codes"][-1]
    assert (recipient, ttl) == (EMAIL, 300) and len(code) == 6
    assert "reset_token" not in challenge and code not in challenge.values() and not browser.cookie
    with main.DB() as db:
        entry = db.get(PasswordRecovery, identifier)
        assert entry.otp_digest != registration.digest(identifier, code)
        assert code != entry.otp_digest
    status, proof = verify(browser, challenge, code)
    assert status == 200 and proof["verified"] and not browser.cookie
    assert verify(browser, challenge, code)[0] == 410
    assert reset(browser, challenge, proof["reset_token"], confirm_password=PASSWORD)[0] == 422
    assert reset(browser, challenge, proof["reset_token"]) == (200, {"reset": True, "notification_requested": True})
    assert recovery["notices"] == [EMAIL]
    assert reset(browser, challenge, proof["reset_token"])[0] == 410
    for current in first, second:
        assert current.request("GET", route("users/me"))[0] == 401
        assert current.request("POST", route("auth/refresh"))[0] == 401
    assert browser.request("POST", route("auth/login"), {"email": EMAIL, "password": PASSWORD})[0] == 401
    assert browser.login("login", {"email": EMAIL, "password": NEW_PASSWORD})["id"] == recovery["owner"]
    with main.DB() as db:
        entry = db.get(PasswordRecovery, identifier)
        assert entry.otp_digest is entry.grant_digest is entry.credential_digest is entry.email_key is None
        assert db.get(Repository, recovery["repository"]).user_id == recovery["owner"]


def test_ineligible_and_failed_delivery_use_the_same_public_challenge(recovery):
    with main.DB.begin() as db:
        for local, overrides in [
            ("legacy", {"account_status": "legacy", "email_verified_at": None}),
            ("disabled", {"account_status": "disabled"}),
            ("operator", {"role": "administrator"}),
            ("demo", {"demo": 1}),
        ]:
            account = {"email": local + "@example.test", "name": local, "password": "fixture",
                       "account_status": "active", "email_verified_at": utcnow()}
            db.add(User(**(account | overrides)))
    recovery["accepted"] = False
    reference = start(Client())
    for local in ("legacy", "disabled", "operator", "demo", "missing"):
        browser = Client()
        shadow = start(browser, local + "@example.test")
        assert shadow.pop("challenge_id") != reference["challenge_id"]
        assert shadow == {key: value for key, value in reference.items() if key != "challenge_id"}
    assert len(recovery["codes"]) == 1
    assert verify(Client(), reference, "0" * 6 if recovery["codes"][0][1] != "0" * 6 else "1" * 6)[0] == 422
    shadow = start(Client(), "other-missing@example.test")
    assert verify(Client(), shadow, recovery["codes"][0][1])[0] == 422
    recovery["time"] += 300
    assert verify(Client(), reference, "000000")[0] == verify(Client(), shadow, "000000")[0] == 410
    assert post(Client(), "start", {"email": EMAIL}, origin="https://untrusted.example")[0] == 403


def test_resend_cooldown_and_grant_expiry(recovery):
    browser = Client()
    challenge = start(browser)
    body = {"challenge_id": challenge["challenge_id"]}
    old = recovery["codes"][-1][1]
    assert post(browser, "resend", body)[1]["retry_after"] == 60
    recovery["time"] += 300
    assert verify(browser, challenge, old)[0] == 410
    status, resent = post(browser, "resend", body)
    assert status == 202 and resent["resends_left"] == 2
    current = recovery["codes"][-1][1]
    assert current != old
    assert verify(browser, challenge, old)[0] == 422
    status, proof = verify(browser, challenge, current)
    assert status == 200
    recovery["time"] += 300
    assert reset(browser, challenge, proof["reset_token"])[0] == 410


def test_account_change_and_concurrent_resets_invalidate_other_grants(recovery):
    pairs = []
    for _ in range(2):
        challenge = start(Client())
        status, proof = verify(Client(), challenge, recovery["codes"][-1][1])
        assert status == 200
        pairs.append((challenge, proof["reset_token"]))
    with ThreadPoolExecutor(max_workers=3) as workers:
        candidates = (pairs[0], pairs[0], pairs[1])
        results = list(workers.map(lambda pair: reset(Client(), *pair), candidates))
    assert sorted(result[0] for result in results) == [200, 410, 410]
    assert recovery["notices"] == [EMAIL]


def test_registration_is_separate_and_notifications_respect_shared_budget(recovery, monkeypatch):
    browser = Client()
    monkeypatch.setattr(main.config, "REGISTRATION_MODE", "open")
    monkeypatch.setattr(main.config, "EMAIL_VERIFICATION", "required")
    monkeypatch.setattr(main.config, "OTP_DAILY_BUDGET", 2)
    messages = []
    monkeypatch.setattr(email_delivery, "send_verification", lambda _, code, _ttl: messages.append(code) or True)
    credentials = {"email": "signup@example.test", "name": "New signup", "password": PASSWORD}
    status, signup = browser.request("POST", route("auth/register"), credentials)
    assert status == 202
    assert verify(browser, signup, messages[0])[0] == 410
    challenge = start(browser)
    assert browser.request("POST", route("auth/register/verify"), {
        "challenge_id": challenge["challenge_id"], "code": recovery["codes"][-1][1],
    })[0] == 410
    assert browser.request("POST", route("auth/register/verify"), {
        "challenge_id": signup["challenge_id"], "code": messages[0],
    })[0] == 200
    assert post(browser, "start", {"email": "unknown@example.test"})[0] == 429
    status, proof = verify(browser, challenge, recovery["codes"][-1][1])
    assert status == 200
    assert reset(browser, challenge, proof["reset_token"]) == (200, {"reset": True, "notification_requested": False})
    assert recovery["notices"] == []
    with main.DB() as db:
        assert db.scalar(select(func.count()).select_from(OtpDelivery)) == 2


@pytest.mark.parametrize("starting_revision", [None, "0003", "0004"])
def test_fresh_recovery_schema_and_0003_preservation(tmp_path, starting_revision):
    url = "sqlite:///" + (tmp_path / "recovery.db").as_posix()
    env = dict(os.environ, APP_ENV="development", DATABASE_URL=url, DIRECT_DATABASE_URL="", ENABLE_AI="false")
    backend = Path(__file__).resolve().parents[1]
    from app.database import create_database

    def alembic(*args):
        subprocess.run([sys.executable, "-m", "alembic", *args], cwd=backend, env=env, check=True, timeout=25)

    engine = create_database(url)
    try:
        if starting_revision:
            alembic("upgrade", starting_revision)
            with engine.begin() as db:
                db.execute(text("INSERT INTO users (id,email,name,password,role,demo,created,preferences,account_status) "
                                "VALUES (:id,:email,'Maintainer','fixture','developer',0,CURRENT_TIMESTAMP,'{}','legacy')"),
                           {"id": "a" * 32, "email": EMAIL})
        alembic("upgrade", "head")
        alembic("check")
        with engine.connect() as db:
            assert db.scalar(text("SELECT version_num FROM alembic_version")) == "0005"
            assert db.scalar(text("SELECT count(*) FROM password_recoveries")) == 0
            assert db.scalar(text("SELECT email FROM users")) == (EMAIL if starting_revision else None)
    finally:
        engine.dispose()
