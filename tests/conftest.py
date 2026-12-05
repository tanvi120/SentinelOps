"""Shared fixtures.

Database tests run against a dedicated PostgreSQL database that is dropped,
recreated and migrated with Alembic at the start of the session. They require
EXPLICIT configuration, with no defaults: TEST_DB_HOST (loopback only),
TEST_DB_PORT (never 5432), TEST_DB_USER, TEST_DB_NAME (must end in "_test") and
optionally TEST_DB_PASSWORD. Unsafe or missing configuration makes the database
tests ERROR before any connection is opened; it is never silently skipped. If
the configuration is valid but no server is reachable the tests are skipped.
All validation lives in tests/db_safety.py.
"""

import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests import db_safety  # noqa: E402

try:
    TEST_DB_CONFIG = db_safety.load_test_db_config(os.environ)
    TEST_DB_CONFIG_ERROR = None
except db_safety.UnsafeTestDatabaseConfig as error:
    TEST_DB_CONFIG = None
    TEST_DB_CONFIG_ERROR = str(error)

if TEST_DB_CONFIG is not None:
    TEST_DB_NAME = TEST_DB_CONFIG.name
    TEST_DB_HOST = TEST_DB_CONFIG.host
    TEST_DB_PORT = str(TEST_DB_CONFIG.port)
    TEST_DB_USER = TEST_DB_CONFIG.user
    TEST_DB_PASSWORD = TEST_DB_CONFIG.password
else:
    # Inert target so that importing application modules can never reach a
    # real database: port 1 refuses connections, the name is a test name.
    TEST_DB_NAME = "unconfigured_test"
    TEST_DB_HOST = "127.0.0.1"
    TEST_DB_PORT = "1"
    TEST_DB_USER = "unconfigured"
    TEST_DB_PASSWORD = ""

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


def _require_config():
    """Fail (not skip) before any connection if configuration is unsafe."""
    if TEST_DB_CONFIG is None:
        pytest.fail(f"Unsafe test database configuration: {TEST_DB_CONFIG_ERROR}", pytrace=False)
    return TEST_DB_CONFIG


def _admin_connect():
    import psycopg

    return db_safety.connect_admin(_require_config(), psycopg.connect)


@pytest.fixture(scope="session")
def pg_ready():
    # Validate the configuration first: nothing below (psycopg, alembic or the
    # application engine) is imported until the configuration is known safe.
    db_config = _require_config()

    import psycopg
    from alembic import command
    from alembic.config import Config

    from database.connection import engine

    def migrate():
        config = Config(str(ROOT / "alembic.ini"))
        config.set_main_option("script_location", str(ROOT / "migrations"))
        command.upgrade(config, "head")

    try:
        # Validates the engine target first, then connects, drops, creates and
        # migrates. Safety rejections propagate; only an unreachable server skips.
        db_safety.prepare_test_database(
            db_config,
            engine.url,
            psycopg.connect,
            migrate,
            unreachable=(psycopg.OperationalError,),
        )
    except db_safety.ServerUnavailable as error:
        pytest.skip(f"PostgreSQL test server unavailable: {error}")

    yield

    engine.dispose()

    with _admin_connect() as admin:
        db_safety.drop_test_database(admin, db_config)


@pytest.fixture()
def db(pg_ready):
    from sqlalchemy import text

    from database.connection import SessionLocal, engine

    # TRUNCATE is destructive too: only ever run it against the test database.
    db_safety.assert_engine_targets_config(engine.url, _require_config())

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
