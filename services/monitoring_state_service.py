
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from models.monitoring_state import MonitoringState


def get_or_create_monitoring_state(
    db: Session,
    app_id: int
):
    try:
        state = (
            db.query(MonitoringState)
            .filter(MonitoringState.app_id == app_id)
            .first()
        )

        if state:
            return state

        state = MonitoringState(
            app_id=app_id,
            failure_count=0,
            recovery_success_count=0,
            alerted=False,
            active_incident_id=None
        )

        db.add(state)
        db.commit()
        db.refresh(state)

        return state

    except IntegrityError:
        db.rollback()

        # Another worker may have created this state
        # at the same time.
        state = (
            db.query(MonitoringState)
            .filter(MonitoringState.app_id == app_id)
            .first()
        )

        if state:
            return state

        raise

    except Exception:
        db.rollback()
        raise


def save_monitoring_state(
    db: Session,
    state: MonitoringState
):
    try:
        db.add(state)
        db.commit()
        db.refresh(state)

        return state

    except Exception:
        db.rollback()
        raise


def reset_monitoring_state(
    db: Session,
    app_id: int
):
    try:
        state = (
            db.query(MonitoringState)
            .filter(MonitoringState.app_id == app_id)
            .first()
        )

        if not state:
            return None

        state.failure_count = 0
        state.recovery_success_count = 0
        state.alerted = False
        state.active_incident_id = None

        db.commit()
        db.refresh(state)

        return state

    except Exception:
        db.rollback()
        raise


def release_monitoring_state_for_incident(
    db: Session,
    incident
):
    """
    Clear the persistent monitoring state that points at a terminal incident.

    Called whenever an incident is resolved or failed, so the next failure of
    the same application can open a NEW incident instead of being suppressed by
    a stale ``alerted`` flag.

    The caller owns the transaction: this function only stages the change and
    does NOT commit, so the incident status and the state reset are atomic.
    """

    app_id = getattr(incident, "app_id", None)

    if app_id is None:
        return None

    state = (
        db.query(MonitoringState)
        .filter(MonitoringState.app_id == app_id)
        .first()
    )

    if not state:
        return None

    # Only release state that belongs to this incident (or has no owner yet).
    if state.active_incident_id not in (None, incident.incident_id):
        return state

    state.failure_count = 0
    state.recovery_success_count = 0
    state.alerted = False
    state.active_incident_id = None

    return state
