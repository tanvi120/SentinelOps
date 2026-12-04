
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import func

from database.connection import get_db
from core.security import AuthenticatedUser, require_viewer

from models.incident import Incident
from models.monitored_app import MonitoredApp
from models.app_health_check import AppHealthCheck


router = APIRouter(
    prefix="/api/dashboard",
    tags=["Dashboard"]
)

ACTIVE_STATUSES = [
    "OPEN",
    "INVESTIGATING",
    "PENDING_APPROVAL",
    "REMEDIATING",
    "VERIFYING"
]


@router.get("/overview")
def dashboard_overview(
    current_user: AuthenticatedUser = Depends(require_viewer),
    db: Session = Depends(get_db)
):

    total_applications = (
        db.query(MonitoredApp)
        .filter(MonitoredApp.enabled.is_(True))
        .count()
    )

    healthy_applications = (
        db.query(MonitoredApp.id)
        .join(
            AppHealthCheck,
            MonitoredApp.id == AppHealthCheck.app_id
        )
        .filter(
            MonitoredApp.enabled.is_(True),
            AppHealthCheck.status == "healthy",
            AppHealthCheck.id.in_(
                db.query(func.max(AppHealthCheck.id))
                .group_by(AppHealthCheck.app_id)
            )
        )
        .count()
    )

    unhealthy_applications = max(
        total_applications - healthy_applications,
        0
    )

    active_incidents = (
        db.query(Incident)
        .filter(Incident.status.in_(ACTIVE_STATUSES))
        .count()
    )

    resolved_incidents = (
        db.query(Incident)
        .filter(Incident.status == "RESOLVED")
        .count()
    )

    total_incidents = db.query(Incident).count()

    return {
        "total_applications": total_applications,
        "healthy_applications": healthy_applications,
        "unhealthy_or_unknown_applications": unhealthy_applications,
        "active_incidents": active_incidents,
        "resolved_incidents": resolved_incidents,
        "total_incidents": total_incidents
    }


@router.get("/applications")
def dashboard_applications(
    current_user: AuthenticatedUser = Depends(require_viewer),
    db: Session = Depends(get_db)
):

    applications = (
        db.query(MonitoredApp)
        .filter(MonitoredApp.enabled.is_(True))
        .order_by(MonitoredApp.id.asc())
        .all()
    )

    results = []

    for app in applications:

        latest_check = (
            db.query(AppHealthCheck)
            .filter(AppHealthCheck.app_id == app.id)
            .order_by(AppHealthCheck.checked_at.desc())
            .first()
        )

        average_response_time = (
            db.query(func.avg(AppHealthCheck.response_time_ms))
            .filter(
                AppHealthCheck.app_id == app.id,
                AppHealthCheck.response_time_ms.isnot(None)
            )
            .scalar()
        )

        total_errors = (
            db.query(AppHealthCheck)
            .filter(
                AppHealthCheck.app_id == app.id,
                AppHealthCheck.status == "unhealthy"
            )
            .count()
        )

        results.append({
            "app_id": app.id,
            "name": app.name,
            "environment": app.environment,
            "health_url": app.health_url,
            "enabled": app.enabled,
            "health_status": (
                latest_check.status
                if latest_check else "unknown"
            ),
            "last_checked_at": (
                latest_check.checked_at
                if latest_check else None
            ),
            "last_http_status_code": (
                latest_check.http_status_code
                if latest_check else None
            ),
            "last_response_time_ms": (
                latest_check.response_time_ms
                if latest_check else None
            ),
            "last_error": (
                latest_check.error
                if latest_check else None
            ),
            "average_response_time_ms": (
                round(float(average_response_time), 2)
                if average_response_time is not None
                else None
            ),
            "total_errors": total_errors
        })

    return {
        "total": len(results),
        "applications": results
    }


@router.get("/incidents")
def dashboard_incidents(
    current_user: AuthenticatedUser = Depends(require_viewer),
    db: Session = Depends(get_db)
):

    incidents = (
        db.query(Incident)
        .order_by(Incident.created_at.desc())
        .limit(50)
        .all()
    )

    results = []

    for incident in incidents:

        app = None

        if incident.app_id is not None:
            app = (
                db.query(MonitoredApp)
                .filter(MonitoredApp.id == incident.app_id)
                .first()
            )

        results.append({
            "incident_id": incident.incident_id,
            "app_id": incident.app_id,
            "application_name": (
                app.name if app else None
            ),
            "title": incident.title,
            "description": incident.description,
            "severity": incident.severity,
            "status": incident.status,
            "first_seen": incident.first_seen,
            "last_seen": incident.last_seen,
            "created_at": incident.created_at,
            "resolved_at": incident.resolved_at
        })

    return {
        "total": len(results),
        "incidents": results
    }


@router.get("/health-history")
def dashboard_health_history(
    app_id: int | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    current_user: AuthenticatedUser = Depends(require_viewer),
    db: Session = Depends(get_db)
):

    query = db.query(AppHealthCheck)

    if app_id is not None:
        query = query.filter(
            AppHealthCheck.app_id == app_id
        )

    history = (
        query
        .order_by(AppHealthCheck.checked_at.desc())
        .limit(limit)
        .all()
    )

    results = []

    for record in history:

        app = (
            db.query(MonitoredApp)
            .filter(MonitoredApp.id == record.app_id)
            .first()
        )

        results.append({
            "id": record.id,
            "app_id": record.app_id,
            "application_name": (
                app.name if app else None
            ),
            "status": record.status,
            "http_status_code": record.http_status_code,
            "response_time_ms": record.response_time_ms,
            "error": record.error,
            "checked_at": record.checked_at
        })

    return {
        "total": len(results),
        "history": results
    }
