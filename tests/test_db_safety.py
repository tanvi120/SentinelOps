"""Regression tests for the test-database safety guards (tests/db_safety.py).

These need no PostgreSQL server: connections are faked, or a plain listening
socket is used to prove that nothing ever connects.
"""

import json
import os
import socket
import subprocess
import sys
from types import SimpleNamespace

import pytest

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


# --- configuration is required, with no defaults ---------------------------


def test_valid_configuration_is_accepted():
    config = load_test_db_config(env())
    assert (config.name, config.host, config.port, config.user) == (
        "sentinelops_test", "127.0.0.1", 55432, "postgres",
    )
    assert config.password == ""


def test_empty_configuration_is_rejected():
    with pytest.raises(UnsafeTestDatabaseConfig, match="missing: .*TEST_DB_NAME"):
        load_test_db_config({})


@pytest.mark.parametrize("variable", db_safety.REQUIRED_VARIABLES)
def test_each_required_variable_is_required(variable):
    with pytest.raises(UnsafeTestDatabaseConfig, match=variable):
        load_test_db_config(env(**{variable: None}))
    with pytest.raises(UnsafeTestDatabaseConfig, match=variable):
        load_test_db_config(env(**{variable: "  "}))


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


# --- the per-test TRUNCATE is guarded too ----------------------------------


def url(host="127.0.0.1", port=55432, database="sentinelops_test"):
    return SimpleNamespace(host=host, port=port, database=database)


def test_engine_guard_accepts_matching_target():
    db_safety.assert_engine_targets_config(url(), load_test_db_config(env()))


@pytest.mark.parametrize(
    "bad",
    [url(port=5432), url(database="sentinelops"), url(host="db.example.com"), url(port=None)],
)
def test_engine_guard_rejects_any_other_target(bad):
    with pytest.raises(UnsafeTestDatabaseConfig):
        db_safety.assert_engine_targets_config(bad, load_test_db_config(env()))


# --- end to end: a real pytest run against a listening socket --------------


def _run_db_test(extra_env):
    child_env = {k: v for k, v in os.environ.items() if not k.startswith("TEST_DB_")}
    child_env.update(extra_env)
    # Reuse the parent's sys.path so the child sees the same pytest install.
    bootstrap = (
        "import json, sys; sys.path[:0] = json.loads(sys.argv[1]); import pytest; "
        "sys.exit(pytest.main(sys.argv[2:]))"
    )
    return subprocess.run(
        [sys.executable, "-c", bootstrap, json.dumps(sys.path), "-q", "-x",
         "tests/test_concurrency.py::test_monitoring_lock_is_exclusive_and_releasable"],
        cwd=ROOT, env=child_env, capture_output=True, text=True, timeout=120,
    )


@pytest.mark.parametrize(
    "overrides, message",
    [
        ({"TEST_DB_NAME": None, "TEST_DB_PORT": None, "TEST_DB_HOST": None, "TEST_DB_USER": None}, "missing"),
        ({"TEST_DB_PORT": "5432"}, "5432"),
        ({"TEST_DB_NAME": "sentinelops"}, "database name"),
    ],
)
def test_unsafe_pytest_run_errors_without_ever_connecting(overrides, message):
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen(5)
    listener.settimeout(0.2)
    port = listener.getsockname()[1]
    try:
        merged = env(TEST_DB_PORT=str(port))
        merged.update(overrides)
        result = _run_db_test({k: v for k, v in merged.items() if v is not None})

        assert result.returncode != 0
        assert message in result.stdout + result.stderr
        assert "skipped" not in result.stdout  # rejected, not silently skipped
        with pytest.raises(socket.timeout):  # nothing ever connected
            listener.accept()
    finally:
        listener.close()
