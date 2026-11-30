
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database.connection import get_db
from schemas.monitored_app import (
    MonitoredAppCreate,
    MonitoredAppUpdate
)
from services.monitored_app_service import (
    create_monitored_app,
    get_all_monitored_apps,
    get_monitored_app_by_id,
    update_monitored_app,
    delete_monitored_app
)

router = APIRouter(
    prefix="/api/monitored-apps",
    tags=["Monitored Applications"]
)


def app_to_dict(app):
    return {
        "id": app.id,
        "name": app.name,
        "health_url": app.health_url,
        "environment": app.environment,
        "interval_seconds": app.interval_seconds,
        "failure_threshold": app.failure_threshold,
        "timeout_seconds": app.timeout_seconds,
        "enabled": app.enabled,
        "created_at": app.created_at,
        "updated_at": app.updated_at
    }


@router.post("/")
def register_application(
    app_data: MonitoredAppCreate,
    db: Session = Depends(get_db)
):
    app = create_monitored_app(db, app_data)
    return {
        "message": "Application registered successfully",
        "data": app_to_dict(app)
    }


@router.get("/")
def list_applications(db: Session = Depends(get_db)):
    apps = get_all_monitored_apps(db)
    return {
        "total": len(apps),
        "applications": [app_to_dict(app) for app in apps]
    }


@router.get("/{app_id}")
def get_application(
    app_id: int,
    db: Session = Depends(get_db)
):
    app = get_monitored_app_by_id(db, app_id)

    if not app:
        raise HTTPException(
            status_code=404,
            detail="Monitored application not found"
        )

    return app_to_dict(app)


@router.patch("/{app_id}")
def edit_application(
    app_id: int,
    app_data: MonitoredAppUpdate,
    db: Session = Depends(get_db)
):
    app = update_monitored_app(db, app_id, app_data)

    if not app:
        raise HTTPException(
            status_code=404,
            detail="Monitored application not found"
        )

    return {
        "message": "Application updated successfully",
        "data": app_to_dict(app)
    }


@router.delete("/{app_id}")
def remove_application(
    app_id: int,
    db: Session = Depends(get_db)
):
    app = delete_monitored_app(db, app_id)

    if not app:
        raise HTTPException(
            status_code=404,
            detail="Monitored application not found"
        )

    return {
        "message": "Application deleted successfully",
        "app_id": app_id
    }



from app.monitoring.health_checker import check_application_health
from services.app_health_service import (
    save_health_check,
    get_app_health_history
)


@router.get("/{app_id}/health")
async def check_registered_application(
    app_id: int,
    db: Session = Depends(get_db)
):
    app = get_monitored_app_by_id(db, app_id)

    if not app:
        raise HTTPException(
            status_code=404,
            detail="Monitored application not found"
        )

    result = await check_application_health(
        app.health_url,
        app.timeout_seconds
    )

    save_health_check(db, app_id, result)

    return {
        "application": app.name,
        "app_id": app_id,
        "health": result
    }


@router.get("/{app_id}/history")
def application_health_history(
    app_id: int,
    db: Session = Depends(get_db)
):
    app = get_monitored_app_by_id(db, app_id)

    if not app:
        raise HTTPException(
            status_code=404,
            detail="Monitored application not found"
        )

    history = get_app_health_history(db, app_id)

    return {
        "application": app.name,
        "app_id": app_id,
        "total_records": len(history),
        "history": [
            {
                "id": record.id,
                "status": record.status,
                "http_status_code": record.http_status_code,
                "response_time_ms": record.response_time_ms,
                "error": record.error,
                "checked_at": record.checked_at
            }
            for record in history
        ]
    }
