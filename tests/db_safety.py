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
from dataclasses import dataclass, field
from typing import Callable, Mapping

FORBIDDEN_PORTS = frozenset({5432})
ALLOWED_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
EXPECTED_DRIVERNAME = "postgresql+psycopg"
TEST_DB_NAME_PATTERN = re.compile(r"^[a-z][a-z0-9_]{0,50}_test$")
REQUIRED_VARIABLES = ("TEST_DB_NAME", "TEST_DB_HOST", "TEST_DB_PORT", "TEST_DB_USER")


class UnsafeTestDatabaseConfig(Exception):
    """Raised when the test database configuration is missing or unsafe.

    ``missing`` lists the exact required variables that were unset or blank
    (empty tuple for any other kind of rejection).
    """

    def __init__(self, message: str, missing: tuple = ()):
        super().__init__(message)
        self.missing = tuple(missing)


class ServerUnavailable(Exception):
    """The validated, isolated test server could not be reached."""


@dataclass(frozen=True)
class TestDbConfig:
    __test__ = False  # not a pytest test class

    name: str
    host: str
    port: int
    user: str
    password: str = field(default="", repr=False)  # never shown in repr/str/tracebacks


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
    missing = tuple(v for v in REQUIRED_VARIABLES if not (env.get(v) or "").strip())
    if missing:
        raise UnsafeTestDatabaseConfig(
            "Database tests require explicit configuration; missing: "
            + ", ".join(missing)
            + ". There are no defaults. Point the TEST_DB_* settings at a "
            "throwaway PostgreSQL instance on a loopback address and a "
            "non-default port, with a database name ending in _test.",
            missing=missing,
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

    Used before anything touches the app engine (migrations, TRUNCATE) so a
    misconfigured engine can never be wiped. ``url`` is a SQLAlchemy URL.
    Fails closed: the driver, user, host, port and database must all match the
    validated config, and the URL must carry no query parameters at all (a
    ``?host=...&port=...`` or ``?dbname=...`` would override the parts above).
    """
    drivername = getattr(url, "drivername", None)
    if drivername != EXPECTED_DRIVERNAME:
        raise UnsafeTestDatabaseConfig(
            f"Refusing application engine with driver {drivername!r}: "
            f"expected {EXPECTED_DRIVERNAME!r}."
        )

    query = getattr(url, "query", None)
    if query is None or len(query) != 0:
        raise UnsafeTestDatabaseConfig(
            "Refusing application engine URL that carries query parameters "
            f"({sorted(query) if query else 'unreadable'}): they can override "
            "the validated host, port or database."
        )

    port = getattr(url, "port", None)
    actual = (
        getattr(url, "username", None),
        getattr(url, "host", None),
        int(port) if port else None,
        getattr(url, "database", None),
    )
    expected = (config.user, config.host, config.port, config.name)
    if actual != expected:
        raise UnsafeTestDatabaseConfig(
            f"Refusing to modify (user, host, port, database) = {actual}: the "
            f"application engine does not point at the validated test "
            f"database {expected}."
        )
    validate_database_name(actual[3])
    validate_port(actual[2])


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


def prepare_test_database(
    config: TestDbConfig,
    engine_url,
    connect: Callable,
    migrate: Callable[[], None],
    unreachable: tuple = (),
) -> None:
    """Everything ``pg_ready`` does before the tests run, in a fixed order.

    1. The application engine must point at the validated test database.
       This happens before any connection and before any migration.
    2. Connect to the validated server. Safety rejections are always
       re-raised; only an exception type listed in ``unreachable`` becomes
       ServerUnavailable (the caller may skip on that); anything else
       propagates unchanged.
    3. Verify the server port, then DROP and CREATE the test database.
    4. Run migrations.
    """
    assert_engine_targets_config(engine_url, config)
    try:
        admin = connect_admin(config, connect)
    except UnsafeTestDatabaseConfig:
        raise
    except unreachable as error:
        raise ServerUnavailable(str(error)) from error
    with admin:
        drop_test_database(admin, config)
        create_test_database(admin, config)
    migrate()
