"""Exercise live Brevo recovery over the local API with a disposable account."""
import argparse
import os
import re
import secrets
import sys
from getpass import GetPassWarning, getpass
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from warnings import catch_warnings, simplefilter


def expect(response, status, action):
    if response.status_code != status:
        raise RuntimeError(f"{action} returned HTTP {response.status_code}; expected {status}.")
    return response.json()


def verify(email, database, report):
    origin = "http://127.0.0.1:5173"
    os.environ.update(
        APP_ENV="development", DATABASE_URL=f"sqlite:///{database}", DIRECT_DATABASE_URL="",
        REGISTRATION_MODE="disabled", ALLOWED_ORIGINS=origin, ENABLE_AI="false", ENABLE_DEMO_MODE="false",
    )

    from alembic import command
    from alembic.config import Config
    from starlette.testclient import TestClient

    from app import config, main
    from app.api.registration import validate_email
    from app.database import User, utcnow
    from app.integrations import email_delivery
    from app.security.auth import hash_password

    validate_email(email)
    if not config.otp_configured():
        raise RuntimeError("Brevo requires a sender, an API key and an independent OTP digest secret.")
    command.upgrade(Config("alembic.ini"), "head")
    old_password = secrets.token_urlsafe(24)
    new_password = secrets.token_urlsafe(24)
    with main.DB.begin() as db:
        user = User(email=email, name="Disposable recovery test", password=hash_password(old_password),
                    account_status="active", email_verified_at=utcnow())
        db.add(user)
        db.flush()
        identifier = user.id
    old, recovery = (TestClient(main.app, headers={"Origin": origin}) for _ in range(2))

    def call(client, route, data=None):
        return client.post("/api/v1/auth/" + route, json=data)

    def sign_in(client, password, status):
        return expect(call(client, "login", {"email": email, "password": password}), status, "Sign-in")

    try:
        prior = sign_in(old, old_password, 200)
        expect(call(old, "refresh"), 200, "Initial credential refresh")
        expect(call(recovery, "register", {}), 403, "Restricted registration")
        accepted = []
        send_recovery = email_delivery.send_recovery

        def observe_recovery(*args):
            accepted.append(send_recovery(*args))

        with patch.object(email_delivery, "send_recovery", observe_recovery):
            challenge = expect(call(recovery, "recovery/start", {"email": email}), 202, "Recovery request")
        if accepted != [True]:
            raise RuntimeError("Brevo did not accept the recovery email. Check the verified sender and current quota.")
        report("Brevo accepted the recovery email.")
        report('Use the newest email titled "Reset your ImpactTrace AI password". Check inbox and spam.')
        body = {"challenge_id": challenge["challenge_id"]}
        with catch_warnings():
            simplefilter("error", GetPassWarning)
            for _ in range(config.OTP_MAX_ATTEMPTS):
                code = getpass("Enter the six-digit recovery code (masked): ").strip()
                if not re.fullmatch(r"[0-9]{6}", code):
                    report("Enter only the six digits from the most recent recovery email.")
                    continue
                response = call(recovery, "recovery/verify", {**body, "code": code})
                if response.status_code != 422:
                    break
                report("The code did not match this challenge. Check the latest recovery email.")
            else:
                raise RuntimeError("No matching recovery code was entered.")
        verified = expect(response, 200, "OTP verification")
        result = expect(call(recovery, "recovery/reset", {**body, "reset_token": verified["reset_token"],
                        "new_password": new_password, "confirm_password": new_password}), 200, "Password reset")
        if result.get("reset") is not True or result.get("notification_requested") is not True:
            raise RuntimeError("Reset or notification scheduling could not be confirmed.")
        expect(old.get("/api/v1/users/me", headers={"Authorization": "Bearer " + prior["access_token"]}),
               401, "Revoked access credential")
        expect(call(old, "refresh"), 401, "Revoked refresh credential")
        sign_in(recovery, old_password, 401)
        if sign_in(recovery, new_password, 200)["user"]["id"] != identifier:
            raise RuntimeError("The account identifier changed.")
        report("Recovery OTP accepted. Reset, old-session revocation and new-password sign-in passed.")
        confirmed = input("Did the password-change notification arrive in the authorized inbox? [y/N] ")
        if confirmed.strip().casefold() not in {"y", "yes"}:
            raise RuntimeError("The password-change notification inbox receipt was not confirmed.")
    finally:
        old.close()
        recovery.close()
        main.engine.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--email", required=True, help="Mailbox authorized for this disposable test")
    parser.add_argument("--status-file", type=Path, help="Optional destination for credential-free acceptance status")
    options = parser.parse_args()

    def report(message):
        print(message, flush=True)
        if options.status_file is not None:
            with options.status_file.open("a", encoding="utf-8") as status_file:
                status_file.write(message + "\n")

    if not sys.stdin.isatty():
        report("Use an interactive console for masked OTP entry.")
        return 1
    try:
        with TemporaryDirectory(prefix="impacttrace-recovery-delivery-") as directory:
            verify(options.email.strip().casefold(), (Path(directory) / "acceptance.db").as_posix(), report)
    except (EOFError, GetPassWarning, KeyboardInterrupt):
        report("Live recovery was interrupted before confirmation.")
        return 1
    except RuntimeError as error:
        report(f"Live recovery check failed. {error}")
        return 1
    except Exception as error:
        report(f"Live recovery check failed ({type(error).__name__}).")
        return 1
    report("Live Brevo recovery, notification inbox receipt and session revocation passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
