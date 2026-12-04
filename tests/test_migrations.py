"""Alembic chain consistency and constraint behaviour on real PostgreSQL."""

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from tests.conftest import ROOT
from tests.helpers import make_action, make_incident


def _script():
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "migrations"))
    return ScriptDirectory.from_config(config)


def test_single_alembic_head():
    assert len(_script().get_heads()) == 1


def test_chain_is_linear_with_one_base():
    script = _script()
    revisions = list(script.walk_revisions())

    assert len([r for r in revisions if r.down_revision is None]) == 1
    # Every revision has at most one parent and at most one child.
    parents = [r.down_revision for r in revisions if r.down_revision]
    assert len(parents) == len(set(parents))
    for revision in revisions:
        assert not isinstance(revision.down_revision, tuple)


def test_database_is_at_head(db):
    head = _script().get_current_head()
    version = db.execute(text("SELECT version_num FROM alembic_version")).scalar()
    assert version == head


def test_models_match_migrations(db):
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext

    from database.connection import Base, engine
    import models  # noqa: F401

    with engine.connect() as connection:
        context = MigrationContext.configure(connection)
        diff = compare_metadata(context, Base.metadata)

    # Ignore server-default / comment style noise; real drift is add/remove.
    structural = [d for d in diff if d[0] in (
        "add_table", "remove_table", "add_column", "remove_column",
        "add_index", "remove_index",
    )]
    assert structural == []


def test_one_pending_approval_per_action_enforced_by_database(db):
    incident = make_incident(db)
    action = make_action(db, incident.incident_id)

    insert = text(
        "INSERT INTO approvals(approval_id,incident_id,action_id,status,requested_at)"
        " VALUES (:a,:i,:x,:s,now())"
    )
    params = {"i": incident.incident_id, "x": action.action_id}

    db.execute(insert, {**params, "a": "A1", "s": "PENDING"})
    db.commit()

    # Decided approvals are unrestricted.
    db.execute(insert, {**params, "a": "A2", "s": "REJECTED"})
    db.execute(insert, {**params, "a": "A3", "s": "REJECTED"})
    db.commit()

    with pytest.raises(IntegrityError):
        db.execute(insert, {**params, "a": "A4", "s": "PENDING"})
        db.commit()
    db.rollback()


def test_one_active_or_successful_execution_per_action(db):
    incident = make_incident(db)
    action = make_action(db, incident.incident_id)

    insert = text(
        "INSERT INTO execution_records(execution_id,incident_id,action_id,approval_id,status,created_at)"
        " VALUES (:e,:i,:x,'APR',:s,now())"
    )
    params = {"i": incident.incident_id, "x": action.action_id}

    db.execute(
        text(
            "INSERT INTO approvals(approval_id,incident_id,action_id,status,requested_at)"
            " VALUES ('APR',:i,:x,'REJECTED',now())"
        ),
        params,
    )
    db.commit()

    # Failed attempts may repeat.
    db.execute(insert, {**params, "e": "E1", "s": "FAILED"})
    db.execute(insert, {**params, "e": "E2", "s": "FAILED"})
    db.execute(insert, {**params, "e": "E3", "s": "RUNNING"})
    db.commit()

    for status in ("RUNNING", "SUCCESS"):
        with pytest.raises(IntegrityError):
            db.execute(insert, {**params, "e": f"X-{status}", "s": status})
            db.commit()
        db.rollback()
