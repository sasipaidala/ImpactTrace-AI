"""Create one authorized developer from a trusted operator terminal."""

import os
import sys
from getpass import GetPassWarning, getpass
from warnings import catch_warnings, simplefilter

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException

from app.api.accounts import credentials
from app.api.common import string
from app.config import production_database, sqlalchemy_url
from app.database import User, create_database
from app.main import SCHEMA_REVISION
from app.security.auth import hash_password
from app.services import audit


def provision(session, name, email, password):
    if session.scalars(text("SELECT version_num FROM alembic_version")).all() != [SCHEMA_REVISION]:
        raise ValueError("The database is not at the release schema revision.")
    email, password = credentials({"email": email, "password": password}, register=True)
    name = string({"name": name}, "name", 100)
    user = User(name=name, email=email, password=hash_password(password), role="developer")
    session.add(user)
    session.flush()
    audit(session, user, "account-provisioned")


def main():
    url = sqlalchemy_url(os.getenv("IMPACTTRACE_BOOTSTRAP_DATABASE_URL", ""))
    if not sys.stdin.isatty() or not production_database(url):
        print("Set the approved PostgreSQL TLS URL in IMPACTTRACE_BOOTSTRAP_DATABASE_URL and use an interactive terminal.")
        return 1
    engine = None
    try:
        print("Create one developer using the approved database connection.")
        name = input("Name: ")
        email = input("Email: ")
        with catch_warnings():
            simplefilter("error", GetPassWarning)
            password = getpass("Password: ")
            if getpass("Repeat password: ") != password:
                print("The passwords differ.")
                return 1
        engine = create_database(url, runtime=True)
        with Session(engine) as session, session.begin():
            provision(session, name, email, password)
    except (EOFError, KeyboardInterrupt, SQLAlchemyError, ValueError, HTTPException, GetPassWarning):
        print("No account was created. Check the input, target schema and runtime permissions.")
        return 1
    finally:
        if engine is not None:
            engine.dispose()
    print("Created an authorized developer account.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
