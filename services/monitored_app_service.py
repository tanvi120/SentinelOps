
from sqlalchemy.orm import Session

from models.monitored_app import MonitoredApp
from schemas.monitored_app import (
    MonitoredAppCreate,
    MonitoredAppUpdate
)


def create_monitored_app(
    db: Session,
    app_data: MonitoredAppCreate
):
    """Register a new application for monitoring."""

    monitored_app = MonitoredApp(
        **app_data.dict()
    )

    try:
        db.add(monitored_app)
        db.commit()
        db.refresh(monitored_app)

        return monitored_app

    except Exception:
        db.rollback()
        raise


def get_all_monitored_apps(db: Session):
    """Retrieve all registered applications."""

    return (
        db.query(MonitoredApp)
        .order_by(MonitoredApp.id.asc())
        .all()
    )


def get_monitored_app_by_id(
    db: Session,
    app_id: int
):
    """Retrieve one application using its ID."""

    return (
        db.query(MonitoredApp)
        .filter(MonitoredApp.id == app_id)
        .first()
    )


def update_monitored_app(
    db: Session,
    app_id: int,
    app_data: MonitoredAppUpdate
):
    """Update an existing monitored application."""

    monitored_app = get_monitored_app_by_id(
        db,
        app_id
    )

    if not monitored_app:
        return None

    update_data = app_data.dict(
        exclude_unset=True
    )

    for key, value in update_data.items():
        setattr(monitored_app, key, value)

    try:
        db.commit()
        db.refresh(monitored_app)

        return monitored_app

    except Exception:
        db.rollback()
        raise


def delete_monitored_app(
    db: Session,
    app_id: int
):
    """Delete a registered monitored application."""

    monitored_app = get_monitored_app_by_id(
        db,
        app_id
    )

    if not monitored_app:
        return None

    try:
        db.delete(monitored_app)
        db.commit()

        return monitored_app

    except Exception:
        db.rollback()
        raise
