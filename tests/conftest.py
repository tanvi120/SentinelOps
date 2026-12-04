"""Shared fixtures.

Database tests run against a dedicated PostgreSQL database that is dropped,
recreated and migrated with Alembic at the start of the session. Point them at
a server with the TEST_DB_* variables (defaults: 127.0.0.1:5432, user
postgres). If no server is reachable the database tests are skipped, so the
pure unit tests still run anywhere. NEVER point this at a real database: the
test database named by TEST_DB_NAME is DROPPED.
"""

import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

TEST_DB_NAME = os.getenv("TEST_DB_NAME", "sentinelops_pytest")
TEST_DB_HOST = os.getenv("TEST_DB_HOST", "127.0.0.1")
TEST_DB_PORT = os.getenv("TEST_DB_PORT", "5432")
TEST_DB_USER = os.getenv("TEST_DB_USER", "postgres")
TEST_DB_PASSWORD = os.getenv("TEST_DB_PASSWORD", "")

ADMIN_KEY = "test-admin-key"
OPERATOR_KEY = "test-operator-key"
VIEWER_KEY = "test-viewer-key"

# Must be set before any application module is imported.
os.environ["DB_USER"] = TEST_DB_USER
os.environ["DB_PASSWORD"] = TEST_DB_PASSWORD
os.environ["DB_HOST"] = TEST_DB_HOST
os.environ["DB_PORT"] = TEST_DB_PORT
os.environ["DB_NAME"] = TEST_DB_NAME
os.environ["ADMIN_API_KEY"] = ADMIN_KEY
os.environ["OPERATOR_API_KEY"] = OPERATOR_KEY
os.environ["VIEWER_API_KEY"] = VIEWER_KEY
os.environ["SSRF_ALLOWED_HOSTS"] = "localhost,127.0.0.1"
os.environ["DEMO_REMEDIATION_TARGETS"] = "127.0.0.1:9000"


def _admin_connect():
    import psycopg

    return psycopg.connect(
        host=TEST_DB_HOST,
        port=TEST_DB_PORT,
        user=TEST_DB_USER,
        password=TEST_DB_PASSWORD,
        dbname="postgres",
        autocommit=True,
        connect_timeout=3,
    )


@pytest.fixture(scope="session")
def pg_ready():
    try:
        admin = _admin_connect()
    except Exception as error:  # pragma: no cover - environment dependent
        pytest.skip(f"PostgreSQL test server unavailable: {error}")

    with admin:
        admin.execute(f'DROP DATABASE IF EXISTS "{TEST_DB_NAME}" WITH (FORCE)')
        admin.execute(f'CREATE DATABASE "{TEST_DB_NAME}"')

    from alembic import command
    from alembic.config import Config

    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "migrations"))
    command.upgrade(config, "head")

    yield

    from database.connection import engine

    engine.dispose()

    with _admin_connect() as admin:
        admin.execute(f'DROP DATABASE IF EXISTS "{TEST_DB_NAME}" WITH (FORCE)')


@pytest.fixture()
def db(pg_ready):
    from sqlalchemy import text

    from database.connection import SessionLocal, engine

    with engine.begin() as connection:
        tables = connection.execute(
            text(
                "SELECT tablename FROM pg_tables WHERE schemaname='public' "
                "AND tablename <> 'alembic_version'"
            )
        ).scalars().all()

        if tables:
            joined = ", ".join(f'"{name}"' for name in tables)
            connection.execute(
                text(f"TRUNCATE {joined} RESTART IDENTITY CASCADE")
            )

    session = SessionLocal()

    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(db):
    from fastapi.testclient import TestClient

    import main

    # No context manager: the background scheduler (lifespan) is not started.
    return TestClient(main.app)


def headers(role):
    key = {"admin": ADMIN_KEY, "operator": OPERATOR_KEY, "viewer": VIEWER_KEY}[role]
    return {"X-API-Key": key}
