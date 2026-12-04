"""Persistent monitoring state: survives across sessions and is released on resolve."""

from models.monitoring_state import MonitoringState
from services.monitoring_state_service import (
    get_or_create_monitoring_state,
    release_monitoring_state_for_incident,
    reset_monitoring_state,
    save_monitoring_state,
)
from database.connection import SessionLocal
from tests.helpers import make_app, make_incident


def test_state_is_persisted_across_sessions(db):
    app = make_app(db)
    state = get_or_create_monitoring_state(db, app.id)
    state.failure_count = 2
    state.alerted = True
    save_monitoring_state(db, state)

    other = SessionLocal()
    try:
        reloaded = get_or_create_monitoring_state(other, app.id)
        assert (reloaded.failure_count, reloaded.alerted) == (2, True)
        assert other.query(MonitoringState).count() == 1  # not duplicated
    finally:
        other.close()


def test_reset_clears_counters(db):
    app = make_app(db)
    state = get_or_create_monitoring_state(db, app.id)
    state.failure_count = 5
    state.alerted = True
    save_monitoring_state(db, state)

    reset = reset_monitoring_state(db, app.id)
    assert (reset.failure_count, reset.alerted, reset.active_incident_id) == (0, False, None)


def test_release_only_clears_state_owned_by_that_incident(db):
    app = make_app(db)
    mine = make_incident(db, app_id=app.id, fingerprint="a")
    theirs = make_incident(db, app_id=app.id, fingerprint="b")

    state = get_or_create_monitoring_state(db, app.id)
    state.alerted = True
    state.active_incident_id = theirs.incident_id
    save_monitoring_state(db, state)

    release_monitoring_state_for_incident(db, mine)
    db.commit()
    db.refresh(state)
    assert state.alerted is True  # belongs to a different incident

    release_monitoring_state_for_incident(db, theirs)
    db.commit()
    db.refresh(state)
    assert state.alerted is False and state.active_incident_id is None
