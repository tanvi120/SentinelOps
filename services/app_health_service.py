
from sqlalchemy.orm import Session

from models.app_health_check import AppHealthCheck


def save_health_check(
    db: Session,
    app_id: int,
    result: dict
):
    health_check = AppHealthCheck(
        app_id=app_id,
        status=result["status"],
        http_status_code=result.get("http_status_code"),
        response_time_ms=result.get("response_time_ms"),
        error=result.get("error")
    )

    try:
        db.add(health_check)
        db.commit()
        db.refresh(health_check)

        return health_check

    except Exception:
        db.rollback()
        raise


def get_app_health_history(
    db: Session,
    app_id: int,
    limit: int = 50
):
    return (
        db.query(AppHealthCheck)
        .filter(AppHealthCheck.app_id == app_id)
        .order_by(AppHealthCheck.checked_at.desc())
        .limit(limit)
        .all()
    )
