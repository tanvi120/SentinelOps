"""Regression tests for the test-database safety guards (tests/db_safety.py).

These need no PostgreSQL server and never contact port 5432. Connections are
faked in-process; the end-to-end cases run a child pytest in which
``psycopg.connect`` (and raw socket connects) are replaced by a trap that
records CONNECT_ATTEMPTED and raises, so a regression can fail the test but can
never reach a real database.
"""

import json
import os
import re
import subprocess
import sys
import textwrap
from types import SimpleNamespace

import pytest
from sqlalchemy.engine import URL, make_url

from tests import db_safety
from tests.conftest import ROOT
from tests.db_safety import UnsafeTestDatabaseConfig, load_test_db_config

VALID = {
    "TEST_DB_NAME": "sentinelops_test",
    "TEST_DB_HOST": "127.0.0.1",
    "TEST_DB_PORT": "55432",
    "TEST_DB_USER": "postgres",
}


def env(**overrides):
    merged = {**VALID, **overrides}
    return {k: v for k, v in merged.items() if v is not None}


class FakeAdmin:
    """Records every statement; reports the server port it 'listens' on."""

    def __init__(self, server_port):
        self.server_port = server_port
        self.statements = []

    def execute(self, sql):
        self.statements.append(sql)
        return SimpleNamespace(fetchone=lambda: (self.server_port,))

    def drops(self):
        return [s for s in self.statements if "DROP DATABASE" in s]

    def __enter__(self):  # like a real psycopg connection
        return self

    def __exit__(self, *exc):
        return False


# --- configuration is required, with no defaults ---------------------------


def test_valid_configuration_is_accepted():
    config = load_test_db_config(env())
    assert (config.name, config.host, config.port, config.user) == (
        "sentinelops_test", "127.0.0.1", 55432, "postgres",
    )
    assert config.password == ""


def test_empty_configuration_reports_all_four_in_order():
    with pytest.raises(UnsafeTestDatabaseConfig) as caught:
        load_test_db_config({})
    assert caught.value.missing == db_safety.REQUIRED_VARIABLES
    assert len(db_safety.REQUIRED_VARIABLES) == 4


@pytest.mark.parametrize("value", [None, "", "   ", "\t\n"], ids=["unset", "empty", "spaces", "whitespace"])
@pytest.mark.parametrize("variable", db_safety.REQUIRED_VARIABLES)
def test_each_required_variable_is_identified_exactly(variable, value):
    with pytest.raises(UnsafeTestDatabaseConfig) as caught:
        load_test_db_config(env(**{variable: value}))
    error = caught.value
    assert error.missing == (variable,)
    assert f"missing: {variable}." in str(error)
    # No other variable name may appear (the message carries no examples).
    for other in db_safety.REQUIRED_VARIABLES:
        if other != variable:
            assert other not in str(error)


def test_two_missing_variables_are_both_identified():
    with pytest.raises(UnsafeTestDatabaseConfig) as caught:
        load_test_db_config(env(TEST_DB_USER=None, TEST_DB_HOST=""))
    assert caught.value.missing == ("TEST_DB_HOST", "TEST_DB_USER")


def test_password_is_optional():
    assert load_test_db_config(env()).password == ""
    assert load_test_db_config(env(TEST_DB_PASSWORD="pw")).password == "pw"


def test_non_missing_rejections_have_no_missing_attribute():
    with pytest.raises(UnsafeTestDatabaseConfig) as caught:
        load_test_db_config(env(TEST_DB_PORT="5432"))
    assert caught.value.missing == ()


# --- port ------------------------------------------------------------------


@pytest.mark.parametrize("port", ["5432", " 5432 ", "05432"])
def test_port_5432_is_rejected_unconditionally(port):
    with pytest.raises(UnsafeTestDatabaseConfig, match="5432"):
        load_test_db_config(env(TEST_DB_PORT=port))


@pytest.mark.parametrize("port", ["abc", "", "0", "80", "1023", "65536", "-1"])
def test_invalid_ports_are_rejected(port):
    with pytest.raises(UnsafeTestDatabaseConfig):
        load_test_db_config(env(TEST_DB_PORT=port))


# --- database name and host ------------------------------------------------


@pytest.mark.parametrize(
    "name",
    [
        "postgres", "sentinelops", "sentinelops_pytest", "template1",
        "test", "_test", "sentinelops_test_backup", "SentinelOps_test",
        "sentinel-ops_test", 'x"; DROP DATABASE postgres; --_test',
        "sentinelops test", "1abc_test", "a" * 60 + "_test",
    ],
)
def test_non_test_database_names_are_rejected(name):
    with pytest.raises(UnsafeTestDatabaseConfig, match="database name"):
        load_test_db_config(env(TEST_DB_NAME=name))


@pytest.mark.parametrize("host", ["db.example.com", "10.0.0.5", "0.0.0.0", "192.168.1.2"])
def test_non_loopback_hosts_are_rejected(host):
    with pytest.raises(UnsafeTestDatabaseConfig, match="loopback"):
        load_test_db_config(env(TEST_DB_HOST=host))


# --- nothing connects or drops for unsafe targets --------------------------


def test_unsafe_config_fails_before_any_connect():
    calls = []
    for bad in (
        db_safety.TestDbConfig("sentinelops", "127.0.0.1", 55432, "u", ""),
        db_safety.TestDbConfig("sentinelops_test", "127.0.0.1", 5432, "u", ""),
        db_safety.TestDbConfig("sentinelops_test", "prod.example.com", 55432, "u", ""),
    ):
        with pytest.raises(UnsafeTestDatabaseConfig):
            db_safety.connect_admin(bad, lambda **kw: calls.append(kw))
    assert calls == []


@pytest.mark.parametrize("server_port", [5432, 5433, None])
def test_drop_never_runs_when_server_port_does_not_match(server_port):
    config = load_test_db_config(env())
    admin = FakeAdmin(server_port)
    with pytest.raises(UnsafeTestDatabaseConfig):
        db_safety.drop_test_database(admin, config)
    assert admin.drops() == []


@pytest.mark.parametrize(
    "bad",
    [
        db_safety.TestDbConfig("sentinelops", "127.0.0.1", 55432, "u", ""),
        db_safety.TestDbConfig("postgres", "127.0.0.1", 55432, "u", ""),
        db_safety.TestDbConfig("sentinelops_test", "127.0.0.1", 5432, "u", ""),
    ],
)
def test_drop_never_runs_for_hand_built_unsafe_config(bad):
    admin = FakeAdmin(bad.port)
    with pytest.raises(UnsafeTestDatabaseConfig):
        db_safety.drop_test_database(admin, bad)
    assert admin.statements == []


def test_create_refuses_unsafe_name():
    admin = FakeAdmin(55432)
    bad = db_safety.TestDbConfig("sentinelops", "127.0.0.1", 55432, "u", "")
    with pytest.raises(UnsafeTestDatabaseConfig):
        db_safety.create_test_database(admin, bad)
    assert admin.statements == []


def test_valid_target_drops_only_the_named_test_database():
    config = load_test_db_config(env())
    admin = FakeAdmin(55432)
    db_safety.drop_test_database(admin, config)
    assert admin.drops() == ['DROP DATABASE IF EXISTS "sentinelops_test" WITH (FORCE)']


def test_valid_config_connects_to_admin_database_on_validated_port():
    config = load_test_db_config(env(TEST_DB_PASSWORD="pw"))
    seen = {}
    db_safety.connect_admin(config, lambda **kw: seen.update(kw))
    assert seen["port"] == 55432 and seen["host"] == "127.0.0.1"
    assert seen["dbname"] == "postgres"


def test_server_port_is_verified_before_drop():
    admin = FakeAdmin(55432)
    db_safety.drop_test_database(admin, load_test_db_config(env()))
    assert len(admin.statements) == 2
    assert "inet_server_port" in admin.statements[0]
    assert "DROP DATABASE" in admin.statements[1]


@pytest.mark.parametrize("server_port", [5432, 55433, 1, None])
def test_failed_server_port_check_issues_only_the_check(server_port):
    admin = FakeAdmin(server_port)
    with pytest.raises(UnsafeTestDatabaseConfig, match="reports port"):
        db_safety.drop_test_database(admin, load_test_db_config(env()))
    assert len(admin.statements) == 1
    assert "inet_server_port" in admin.statements[0]
    assert admin.drops() == []


# --- the per-test TRUNCATE is guarded too ----------------------------------


def url(host="127.0.0.1", port=55432, database="sentinelops_test", username="postgres",
        drivername="postgresql+psycopg", query=None):
    """A real SQLAlchemy URL object (pure construction, no connection)."""
    return URL.create(drivername, username=username, password="pw", host=host,
                      port=port, database=database, query=query or {})


GOOD_URL = "postgresql+psycopg://postgres:pw@127.0.0.1:55432/sentinelops_test"


def test_engine_guard_accepts_matching_target():
    config = load_test_db_config(env())
    db_safety.assert_engine_targets_config(url(), config)
    db_safety.assert_engine_targets_config(make_url(GOOD_URL), config)


@pytest.mark.parametrize(
    "raw, message",
    [
        (GOOD_URL + "?host=prod.example.com&port=5432", "query parameters"),
        (GOOD_URL + "?dbname=production", "query parameters"),
        (GOOD_URL + "?port=5432", "query parameters"),
        (GOOD_URL + "?hostaddr=10.0.0.5", "query parameters"),
        (GOOD_URL + "?sslmode=disable", "query parameters"),  # any query at all
        ("postgresql+psycopg://root:pw@127.0.0.1:55432/sentinelops_test", "validated test database"),
        ("postgresql+psycopg://127.0.0.1:55432/sentinelops_test", "validated test database"),
        ("postgresql://postgres:pw@127.0.0.1:55432/sentinelops_test", "driver"),
        ("postgresql+psycopg2://postgres:pw@127.0.0.1:55432/sentinelops_test", "driver"),
        ("postgresql+asyncpg://postgres:pw@127.0.0.1:55432/sentinelops_test", "driver"),
        ("mysql+pymysql://postgres:pw@127.0.0.1:55432/sentinelops_test", "driver"),
        ("postgresql+psycopg://postgres:pw@127.0.0.1:5432/sentinelops_test", "validated test database"),
        ("postgresql+psycopg://postgres:pw@127.0.0.1/sentinelops_test", "validated test database"),
        ("postgresql+psycopg://postgres:pw@db.example.com:55432/sentinelops_test", "validated test database"),
        ("postgresql+psycopg://postgres:pw@127.0.0.1:55432/sentinelops", "validated test database"),
        ("postgresql+psycopg://postgres:pw@127.0.0.1:55432/other_test", "validated test database"),
        ("postgresql+psycopg://postgres:pw@127.0.0.1:55432/", "validated test database"),
    ],
)
def test_engine_guard_rejects_unsafe_urls_parsed_by_make_url(raw, message):
    with pytest.raises(UnsafeTestDatabaseConfig, match=message):
        db_safety.assert_engine_targets_config(make_url(raw), load_test_db_config(env()))


def test_engine_guard_empty_trailing_query_marker_is_not_a_query():
    # "?" with nothing after it parses to an empty query: same URL, accepted.
    assert len(make_url(GOOD_URL + "?").query) == 0
    db_safety.assert_engine_targets_config(make_url(GOOD_URL + "?"), load_test_db_config(env()))


def test_engine_guard_matches_the_configured_user_not_a_hardcoded_one():
    config = load_test_db_config(env(TEST_DB_USER="tester"))
    db_safety.assert_engine_targets_config(url(username="tester"), config)
    with pytest.raises(UnsafeTestDatabaseConfig):
        db_safety.assert_engine_targets_config(url(username="postgres"), config)


def test_engine_guard_query_override_would_really_change_the_target():
    # Why the query check matters: SQLAlchemy lets query params override the
    # URL's host/port/dbname when building the driver arguments (pure, no
    # connection is made by create_connect_args).
    from sqlalchemy.dialects.postgresql import psycopg as pg_dialect

    sneaky = make_url(GOOD_URL + "?host=prod.example.com&port=5432&dbname=production")
    _, kwargs = pg_dialect.dialect().create_connect_args(sneaky)
    assert (kwargs["host"], str(kwargs["port"]), kwargs["dbname"]) == ("prod.example.com", "5432", "production")
    with pytest.raises(UnsafeTestDatabaseConfig):
        db_safety.assert_engine_targets_config(sneaky, load_test_db_config(env()))


@pytest.mark.parametrize("broken", [object(), SimpleNamespace(host="127.0.0.1", port=55432, database="sentinelops_test")])
def test_engine_guard_fails_closed_on_unexpected_url_objects(broken):
    with pytest.raises(UnsafeTestDatabaseConfig):
        db_safety.assert_engine_targets_config(broken, load_test_db_config(env()))


# --- pg_ready core (prepare_test_database): order, mismatch, skip rules ----


class Recorder:
    def __init__(self, server_port=55432, connect_error=None):
        self.events = []
        self.admin = FakeAdmin(server_port)
        self.connect_error = connect_error

    def connect(self, **kwargs):
        self.events.append("connect")
        if self.connect_error:
            raise self.connect_error
        return self.admin

    def migrate(self):
        self.events.append("migrate")


class FakeOperationalError(Exception):
    pass


def prepare(recorder, engine_url=None, unreachable=(FakeOperationalError,)):
    config = load_test_db_config(env())
    db_safety.prepare_test_database(
        config, engine_url or url(), recorder.connect, recorder.migrate, unreachable
    )


def test_prepare_runs_in_safe_order():
    recorder = Recorder()
    prepare(recorder)
    statements = recorder.admin.statements
    assert recorder.events == ["connect", "migrate"]
    assert "inet_server_port" in statements[0]
    assert "DROP DATABASE" in statements[1]
    assert "CREATE DATABASE" in statements[2]


@pytest.mark.parametrize(
    "bad_url",
    [
        url(database="sentinelops"),
        url(database="other_test"),
        url(port=5432),
        url(port=55433),
        url(host="db.example.com"),
    ],
)
def test_mismatched_engine_fails_before_connection_or_migration(bad_url):
    recorder = Recorder()
    with pytest.raises(UnsafeTestDatabaseConfig, match="does not point at"):
        prepare(recorder, engine_url=bad_url)
    assert recorder.events == []  # no connect, no migrate
    assert recorder.admin.statements == []  # no SQL at all


def test_unsafe_config_is_never_converted_into_a_skip():
    # Even if the "unreachable" tuple is as broad as Exception, a safety
    # rejection must propagate as itself, not as ServerUnavailable.
    # Only the host is unsafe, so the engine check passes and the rejection
    # comes from inside the connect step, where a broad handler could swallow it.
    recorder = Recorder()
    bad = db_safety.TestDbConfig("sentinelops_test", "db.example.com", 55432, "u", "")
    with pytest.raises(UnsafeTestDatabaseConfig, match="host"):
        db_safety.prepare_test_database(
            bad, url(host="db.example.com"), recorder.connect, recorder.migrate, (Exception,)
        )
    assert recorder.events == []  # connect was never even called


def test_wrong_server_port_propagates_and_never_drops_or_migrates():
    recorder = Recorder(server_port=5432)
    with pytest.raises(UnsafeTestDatabaseConfig, match="reports port"):
        prepare(recorder, unreachable=(Exception,))
    assert recorder.admin.drops() == []
    assert "migrate" not in recorder.events


def test_only_listed_unreachable_error_becomes_server_unavailable():
    recorder = Recorder(connect_error=FakeOperationalError("refused"))
    with pytest.raises(db_safety.ServerUnavailable, match="refused"):
        prepare(recorder)
    assert recorder.events == ["connect"]


@pytest.mark.parametrize("error", [RuntimeError("boom"), KeyError("k"), ValueError("v")])
def test_unexpected_exceptions_propagate_unchanged(error):
    recorder = Recorder(connect_error=error)
    with pytest.raises(type(error)):
        prepare(recorder)
    assert recorder.events == ["connect"]


# --- the password never leaks, but still reaches the connection ------------

SECRET = "S3cr3t-Pa$$w0rd!"


def secret_config():
    return load_test_db_config(env(TEST_DB_PASSWORD=SECRET))


def test_repr_does_not_contain_the_password():
    assert SECRET not in repr(secret_config())
    assert SECRET not in repr(db_safety.TestDbConfig("x_test", "127.0.0.1", 55432, "u", SECRET))


def test_str_does_not_contain_the_password():
    assert SECRET not in str(secret_config())
    assert SECRET not in f"{secret_config()}" and SECRET not in "%s" % (secret_config(),)


def test_repr_still_shows_the_non_sensitive_fields():
    text = repr(secret_config())
    for expected in ("sentinelops_test", "127.0.0.1", "55432", "postgres"):
        assert expected in text
    assert "password" not in text


def test_password_field_is_still_a_normal_attribute_with_a_default():
    config = secret_config()
    assert config.password == SECRET
    assert db_safety.TestDbConfig("x_test", "127.0.0.1", 55432, "u").password == ""
    # Still part of equality, so two configs differing only by password differ.
    assert config != load_test_db_config(env(TEST_DB_PASSWORD="other"))


def test_password_reaches_connect_kwargs_but_not_logs(capsys, caplog):
    seen = {}
    with caplog.at_level("DEBUG"):
        db_safety.connect_admin(secret_config(), lambda **kw: seen.update(kw))
    assert seen["password"] == SECRET  # the connection still gets it
    out = capsys.readouterr()
    assert SECRET not in out.out + out.err + caplog.text


@pytest.mark.parametrize(
    "bad_env",
    [dict(TEST_DB_PORT="5432"), dict(TEST_DB_NAME="prod"), dict(TEST_DB_HOST="db.example.com"), dict(TEST_DB_USER="")],
)
def test_rejection_messages_never_contain_the_password(bad_env):
    with pytest.raises(UnsafeTestDatabaseConfig) as caught:
        load_test_db_config(env(TEST_DB_PASSWORD=SECRET, **bad_env))
    assert SECRET not in str(caught.value) and SECRET not in repr(caught.value)


def test_guard_and_drop_errors_never_contain_the_password():
    config = secret_config()
    with pytest.raises(UnsafeTestDatabaseConfig) as bad_server:
        db_safety.drop_test_database(FakeAdmin(5432), config)
    bad_url = make_url(f"postgresql+psycopg://postgres:{SECRET.replace('$', '%24')}@127.0.0.1:5432/sentinelops_test?host=x")
    with pytest.raises(UnsafeTestDatabaseConfig) as bad_engine:
        db_safety.assert_engine_targets_config(bad_url, config)
    for caught in (bad_server, bad_engine):
        assert SECRET not in str(caught.value) and SECRET not in repr(caught.value)


def test_a_failing_frame_does_not_print_the_password(tmp_path):
    # pytest prints the arguments of a failing frame; the config argument must
    # not carry the password into that output. Runs a tiny child pytest with
    # fake data only (no connection, no psycopg).
    ini = tmp_path / "pytest.ini"
    ini.write_text("[pytest]", encoding="utf-8")
    case = tmp_path / "test_leak_probe.py"
    case.write_text(
        textwrap.dedent(
            f"""
            from tests import db_safety

            def fails(config):
                raise RuntimeError("probe")

            def test_probe():
                fails(db_safety.TestDbConfig("x_test", "127.0.0.1", 55432, "u", __import__("os").environ["PROBE_SECRET"]))
            """
        ),
        encoding="utf-8",
    )
    result = subprocess.run(
        [sys.executable, "-c",
         "import json,sys; sys.path[:0]=json.loads(sys.argv[1]); import pytest; "
         "sys.exit(pytest.main(sys.argv[2:]))",
         json.dumps(sys.path + [str(ROOT)]), "-q", "-p", "no:cacheprovider", "--showlocals",
         "-c", str(ini), "--rootdir", str(tmp_path), str(case)],
        cwd=tmp_path, capture_output=True, text=True, timeout=120,
        env={**{k: v for k, v in os.environ.items() if not k.startswith(("TEST_DB_", "PYTEST_", "PG"))}, "PROBE_SECRET": SECRET},
    )
    output = result.stdout + result.stderr
    assert "RuntimeError: probe" in output and "TestDbConfig(" in output  # frame was printed
    assert SECRET not in output


# --- fixture ordering (structural) -------------------------------------------


def test_pg_ready_validates_configuration_before_importing_the_app():
    source = (ROOT / "tests" / "conftest.py").read_text(encoding="utf-8")
    body = source[source.index("def pg_ready():"):source.index("def db(pg_ready):")]
    validate = body.index("_require_config()")
    for later in ("import psycopg", "from alembic", "from database.connection import engine"):
        assert validate < body.index(later), f"{later!r} must come after _require_config()"
    assert body.index("prepare_test_database(") > validate


# --- end to end: child pytest with a connection trap ------------------------

CHILD_BOOTSTRAP = textwrap.dedent(
    """
    import json, os, socket, sys
    sys.path[:0] = json.loads(os.environ["CHILD_SYS_PATH"])

    SENTINEL = os.environ["CONNECT_SENTINEL"]

    def _record(what):
        with open(SENTINEL, "a") as handle:
            handle.write("CONNECT_ATTEMPTED " + what + "\\n")

    # Installed before pytest, conftest, the app or SQLAlchemy are imported.
    import psycopg

    def _trap_connect(*args, **kwargs):
        _record("psycopg.connect port=%r" % (kwargs.get("port"),))
        if os.environ.get("TRAP_MODE") == "unreachable":
            raise psycopg.OperationalError("simulated: server unreachable")
        raise SystemExit("CONNECT_ATTEMPTED")

    psycopg.connect = _trap_connect
    psycopg.Connection.connect = classmethod(lambda cls, *a, **k: _trap_connect(*a, **k))

    def _trap_socket(self, address, *a):
        _record("socket.connect %r" % (address,))
        raise SystemExit("CONNECT_ATTEMPTED")

    socket.socket.connect = _trap_socket
    socket.socket.connect_ex = _trap_socket

    import pytest

    class MismatchEngine:
        # Runs after collection (conftest and app already imported), before
        # any test or fixture executes.
        def pytest_collection_finish(self, session):
            from database.connection import engine
            engine.url = engine.url.set(database="some_other_database")

    class TrapGuard:
        # The trap must be in force for the whole child run. If anything
        # replaced it, or the tests run in another process (xdist worker),
        # stop at once instead of silently running untrapped.
        def _verify(self, config):
            problems = []
            if psycopg.connect is not _trap_connect:
                problems.append("psycopg.connect replaced")
            if socket.socket.connect is not _trap_socket:
                problems.append("socket.connect replaced")
            if hasattr(config, "workerinput") or config.pluginmanager.hasplugin("xdist"):
                problems.append("xdist active")
            if problems:
                pytest.exit("TRAP_BYPASSED: " + ", ".join(problems), returncode=3)

        def pytest_sessionstart(self, session):
            self._verify(session.config)
            with open(os.environ["TRAP_ARMED_FILE"], "w") as handle:
                handle.write("armed")

        @pytest.hookimpl(tryfirst=True)
        def pytest_runtest_setup(self, item):
            self._verify(item.config)

    plugins = [TrapGuard()]
    if os.environ.get("MISMATCH_ENGINE"):
        plugins.append(MismatchEngine())
    sys.exit(pytest.main(sys.argv[1:], plugins=plugins))
    """
)

DB_TEST = "tests/test_concurrency.py::test_monitoring_lock_is_exclusive_and_releasable"


CHILD_ENV_DROP_PREFIXES = ("TEST_DB_", "TRAP_", "MISMATCH_", "PYTEST_", "PG")


def run_child(tmp_path, config, trap_mode="raise", mismatch=False, extra_args=()):
    sentinel = tmp_path / "connect_sentinel.txt"
    armed = tmp_path / "trap_armed.txt"
    # PYTEST_* (addopts, plugins, autoload...) and libpq PG* variables never
    # leak into the child. With plugin autoload off, xdist/random-order cannot
    # load; they are also disabled explicitly. TrapGuard verifies all of it.
    child_env = {k: v for k, v in os.environ.items() if not k.startswith(CHILD_ENV_DROP_PREFIXES)}
    child_env.update(config)
    child_env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    child_env["CHILD_SYS_PATH"] = json.dumps(sys.path)
    child_env["CONNECT_SENTINEL"] = str(sentinel)
    child_env["TRAP_ARMED_FILE"] = str(armed)
    child_env["TRAP_MODE"] = trap_mode
    if mismatch:
        child_env["MISMATCH_ENGINE"] = "1"
    result = subprocess.run(
        [sys.executable, "-c", CHILD_BOOTSTRAP, "-q", "-x", "-p", "no:cacheprovider",
         "-p", "no:xdist", "-p", "no:randomly", *extra_args, DB_TEST],
        cwd=ROOT, env=child_env, capture_output=True, text=True, timeout=180,
    )
    output = result.stdout + result.stderr
    assert "TRAP_BYPASSED" not in output, output
    assert armed.exists(), f"connection trap was not armed in the child:\n{output}"
    attempts = sentinel.read_text() if sentinel.exists() else ""
    return result, attempts, output


@pytest.mark.parametrize(
    "overrides, message",
    [
        ({"TEST_DB_PORT": "5432"}, "5432"),
        ({"TEST_DB_PORT": None, "TEST_DB_NAME": None, "TEST_DB_HOST": None, "TEST_DB_USER": None}, "missing:"),
        ({"TEST_DB_NAME": "sentinelops"}, "database name"),
        ({"TEST_DB_HOST": "db.example.com"}, "loopback"),
    ],
    ids=["port-5432", "missing-config", "bad-db-name", "bad-host"],
)
def test_unsafe_config_never_attempts_a_connection(tmp_path, overrides, message):
    config = env(**overrides)
    result, attempts, output = run_child(tmp_path, config)

    assert attempts == "", f"connection attempted:\n{attempts}"
    assert "CONNECT_ATTEMPTED" not in output
    assert result.returncode != 0
    assert message in output
    assert "skipped" not in output  # rejected, never silently skipped


def test_trap_control_valid_config_does_reach_connect(tmp_path):
    # Proves the trap works: with a valid config the connect IS attempted,
    # and recorded, without any real connection (psycopg.connect is trapped).
    result, attempts, output = run_child(tmp_path, env(TEST_DB_PORT="55999"))
    assert "psycopg.connect port=55999" in attempts
    assert "CONNECT_ATTEMPTED" in output
    assert result.returncode != 0


def test_unreachable_isolated_server_skips_in_pg_ready(tmp_path):
    result, attempts, output = run_child(
        tmp_path, env(TEST_DB_PORT="55999"), trap_mode="unreachable", extra_args=("-rs",)
    )
    assert "psycopg.connect port=55999" in attempts  # the connect really was attempted
    # The actual skip reason from pg_ready, not just a "1 skipped" count.
    assert re.search(
        r"^SKIPPED \[1\] .+: PostgreSQL test server unavailable: simulated: server unreachable$",
        output,
        re.MULTILINE,
    ), output
    assert "TRAP_BYPASSED" not in output and "CONNECT_ATTEMPTED" not in output
    assert result.returncode == 0


def test_mismatched_engine_in_pg_ready_fails_before_any_connection(tmp_path):
    result, attempts, output = run_child(tmp_path, env(TEST_DB_PORT="55999"), mismatch=True)
    assert attempts == "", f"connection attempted:\n{attempts}"
    assert result.returncode != 0
    assert "does not point at the validated test database" in output
    assert "skipped" not in output
