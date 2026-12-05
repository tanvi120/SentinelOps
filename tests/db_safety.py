"""Fail-closed safety checks for the test database.

The test suite drops, recreates and truncates a PostgreSQL database. Everything
in here exists to make sure that can only ever happen to a clearly identified,
isolated test database. Nothing in this module opens a connection by itself:
configuration is validated first, and connections are only made through the
helpers below after validation has passed.

Rules (all unconditional, there is no override):
  * TEST_DB_NAME, TEST_DB_HOST, TEST_DB_PORT and TEST_DB_USER must be set
    explicitly. There are no defaults. TEST_DB_PASSWORD is optional.
  * The port must be a valid, non-privileged port and is never 5432.
  * The host must be a loopback address.
  * The database name must match ^[a-z][a-z0-9_]*_test$.
  * Before any DROP, the connected server is checked to be listening on the
    validated port, and the name is validated again.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable, Mapping

FORBIDDEN_PORTS = frozenset({5432})
ALLOWED_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
TEST_DB_NAME_PATTERN = re.compile(r"^[a-z][a-z0-9_]{0,50}_test$")
REQUIRED_VARIABLES = ("TEST_DB_NAME", "TEST_DB_HOST", "TEST_DB_PORT", "TEST_DB_USER")


class UnsafeTestDatabaseConfig(Exception):
    """Raised when the test database configuration is missing or unsafe."""


@dataclass(frozen=True)
class TestDbConfig:
    __test__ = False  # not a pytest test class

    name: str
    host: str
    port: int
    user: str
    password: str


def validate_database_name(name: str) -> str:
    if not isinstance(name, str) or not TEST_DB_NAME_PATTERN.fullmatch(name):
        raise UnsafeTestDatabaseConfig(
            f"Refusing database name {name!r}: the test database name must "
            "match ^[a-z][a-z0-9_]*_test$ (for example 'sentinelops_test')."
        )
    return name


def validate_port(raw: object) -> int:
    try:
        port = int(str(raw).strip())
    except ValueError:
        raise UnsafeTestDatabaseConfig(
            f"Refusing TEST_DB_PORT {raw!r}: it is not an integer."
        ) from None
    if port in FORBIDDEN_PORTS:
        raise UnsafeTestDatabaseConfig(
            f"Refusing TEST_DB_PORT {port}: the default PostgreSQL port is "
            "never allowed for tests. Start an isolated PostgreSQL instance "
            "on a different port."
        )
    if not 1024 <= port <= 65535:
        raise UnsafeTestDatabaseConfig(
            f"Refusing TEST_DB_PORT {port}: it must be between 1024 and 65535."
        )
    return port


def load_test_db_config(env: Mapping[str, str]) -> TestDbConfig:
    """Validate TEST_DB_* settings. Pure: never connects to anything."""
    missing = [v for v in REQUIRED_VARIABLES if not (env.get(v) or "").strip()]
    if missing:
        raise UnsafeTestDatabaseConfig(
            "Database tests require explicit configuration; missing: "
            + ", ".join(missing)
            + ". There are no defaults. Point them at a throwaway PostgreSQL "
            "instance, e.g. TEST_DB_HOST=127.0.0.1 TEST_DB_PORT=55432 "
            "TEST_DB_USER=postgres TEST_DB_NAME=sentinelops_test."
        )

    host = env["TEST_DB_HOST"].strip()
    if host.lower() not in ALLOWED_HOSTS:
        raise UnsafeTestDatabaseConfig(
            f"Refusing TEST_DB_HOST {host!r}: tests may only target a "
            "loopback address (127.0.0.1, localhost or ::1)."
        )

    return TestDbConfig(
        name=validate_database_name(env["TEST_DB_NAME"].strip()),
        host=host,
        port=validate_port(env["TEST_DB_PORT"]),
        user=env["TEST_DB_USER"].strip(),
        password=env.get("TEST_DB_PASSWORD", ""),
    )


def assert_engine_targets_config(url, config: TestDbConfig) -> None:
    """Ensure an application engine URL points exactly at the test database.

    Used before the per-test TRUNCATE so a misconfigured app engine can never
    be wiped. ``url`` is a SQLAlchemy URL (or anything with the same fields).
    """
    actual = (url.host, int(url.port) if url.port else None, url.database)
    expected = (config.host, config.port, config.name)
    if actual != expected:
        raise UnsafeTestDatabaseConfig(
            f"Refusing to modify {actual}: the application engine does not "
            f"point at the validated test database {expected}."
        )
    validate_database_name(url.database)
    validate_port(url.port)


def connect_admin(config: TestDbConfig, connect: Callable):
    """Open the admin connection. Only reachable with a validated config."""
    # Re-validate: a TestDbConfig could have been constructed by hand.
    validate_database_name(config.name)
    validate_port(config.port)
    if config.host.lower() not in ALLOWED_HOSTS:
        raise UnsafeTestDatabaseConfig(f"Refusing host {config.host!r}.")
    return connect(
        host=config.host,
        port=config.port,
        user=config.user,
        password=config.password,
        dbname="postgres",
        autocommit=True,
        connect_timeout=3,
    )


def verify_server_target(admin, config: TestDbConfig) -> None:
    """Confirm the live server is the one we validated, before any DROP."""
    row = admin.execute("SELECT inet_server_port()").fetchone()
    server_port = row[0] if row else None
    if server_port in FORBIDDEN_PORTS or server_port != config.port:
        raise UnsafeTestDatabaseConfig(
            f"Refusing to continue: connected server reports port "
            f"{server_port!r}, expected validated port {config.port}."
        )


def drop_test_database(admin, config: TestDbConfig) -> None:
    """The only place DROP DATABASE is issued."""
    validate_database_name(config.name)
    validate_port(config.port)
    verify_server_target(admin, config)
    admin.execute(f'DROP DATABASE IF EXISTS "{config.name}" WITH (FORCE)')


def create_test_database(admin, config: TestDbConfig) -> None:
    validate_database_name(config.name)
    admin.execute(f'CREATE DATABASE "{config.name}"')
