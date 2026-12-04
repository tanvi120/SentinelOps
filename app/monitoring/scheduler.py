
import asyncio
import json
import logging
import time

from core.safe_http import safe_get

from database.connection import SessionLocal
from models.incident import Incident

from services.monitored_app_service import get_all_monitored_apps
from services.app_health_service import save_health_check
from services.incident_service import create_incident
from services.evidence_service import save_incident_evidence
from services.rca_service import investigate_incident
from services.investigation_service import (
    save_investigation,
    get_incident_investigations
)
from services.recovery_service import verify_monitored_app_recovery

from services.monitoring_state_service import (
    get_or_create_monitoring_state,
    save_monitoring_state,
    reset_monitoring_state
)

from services.monitoring_lock_service import MonitoringLock

from app.monitoring.health_checker import check_application_health


logger = logging.getLogger("SentinelOps.Scheduler")

active_tasks = {}
next_check_times = {}
inactive_app_ids = set()

REQUIRED_RECOVERY_CHECKS = 3

ACTIVE_STATUSES = [
    "OPEN",
    "INVESTIGATING",
    "PENDING_APPROVAL",
    "REMEDIATING",
    "VERIFYING"
]


async def collect_application_logs(health_url, timeout_seconds):

    logs_url = health_url.rsplit("/", 1)[0] + "/api/logs"

    try:
        response = await safe_get(
            url=logs_url,
            timeout_seconds=timeout_seconds
        )

        if response.status_code >= 400:
            raise RuntimeError(
                f"Log endpoint returned HTTP {response.status_code}"
            )

        return {
            "logs_url": logs_url,
            "status_code": response.status_code,
            "logs": response.json()
        }

    except Exception as error:
        logger.warning(
            "Could not collect application logs from %s: %s",
            logs_url,
            error
        )

        return {
            "logs_url": logs_url,
            "error": str(error),
            "logs": None
        }


def find_active_app_incident(db, app_id):

    return (
        db.query(Incident)
        .filter(
            Incident.app_id == app_id,
            Incident.status.in_(ACTIVE_STATUSES)
        )
        .order_by(Incident.created_at.desc())
        .first()
    )


async def run_automatic_rca(db, incident, health_evidence, logs_result):

    incident_id = incident.incident_id

    try:

        existing_investigations = get_incident_investigations(
            db,
            incident_id
        )

        if existing_investigations:
            logger.info(
                "RCA already exists for incident %s. Skipping.",
                incident_id
            )
            return

        incident_details = f"""
Incident ID: {incident_id}
Incident Title: {incident.title}
Original Severity: {incident.severity}
Incident Description: {incident.description}
"""

        evidence_details = json.dumps(
            {
                "application_health": health_evidence,
                "application_logs": logs_result.get("logs"),
                "log_collection_error": (
                    logs_result.get("error")
                    if logs_result.get("logs") is None
                    else None
                )
            },
            indent=2,
            default=str
        )

        print("\n================================")
        print(" AUTOMATIC AI ROOT CAUSE ANALYSIS")
        print("================================")
        print("Incident ID:", incident_id)
        print("Sending evidence to Groq AI...")

        result = await asyncio.to_thread(
            investigate_incident,
            incident=incident_details,
            evidence=evidence_details,
            incident_id=incident_id
        )

        if result.get("status") != "success":

            logger.error(
                "Automatic RCA failed for %s: %s",
                incident_id,
                result.get("message")
            )

            print("Automatic RCA failed:", result.get("message"))
            return

        saved_investigation = save_investigation(
            db=db,
            incident_id=incident_id,
            investigation_data=result["data"]
        )

        if not saved_investigation:
            logger.error(
                "Could not save RCA for incident %s",
                incident_id
            )
            return

        print("\nAI INVESTIGATION COMPLETED!")
        print("Incident ID:", incident_id)
        print("Investigation ID:", saved_investigation.id)
        print(
            "Failure Category:",
            result["data"].get("failure_category")
        )
        print(
            "Probable Root Cause:",
            result["data"].get("probable_root_cause")
        )
        print(
            "Confidence:",
            result["data"].get("confidence")
        )
        print("Investigation saved in PostgreSQL.")

        logger.info(
            "Automatic RCA completed for incident %s",
            incident_id
        )

    except Exception:
        logger.exception(
            "Automatic RCA processing failed for incident %s",
            incident_id
        )


async def check_registered_app(app_config):

    app_id = app_config["id"]
    app_name = app_config["name"]

    db = SessionLocal()
    monitoring_lock = None

    try:

        # Acquire a per-application lock before reading monitoring state.
        # It lives on its own dedicated connection so that commits made by the
        # working session below can never strand it on a pooled connection.
        monitoring_lock = MonitoringLock(db.get_bind(), app_id)

        if not monitoring_lock.acquired:

            logger.debug(
                "Skipping monitoring check for app %s. "
                "Another worker already owns its monitoring lock.",
                app_id
            )

            return

        # Load persistent monitoring state from PostgreSQL.
        state = get_or_create_monitoring_state(
            db=db,
            app_id=app_id
        )

        # Defensive: never let a stale "alerted" flag (pointing at an
        # incident that is already resolved/failed) suppress a new incident.
        if state.alerted and find_active_app_incident(db, app_id) is None:

            logger.warning(
                "Clearing stale monitoring state for app %s "
                "(alerted, but no active incident exists)",
                app_id
            )

            state = reset_monitoring_state(db, app_id)

        result = await check_application_health(
            app_config["health_url"],
            app_config["timeout_seconds"]
        )

        save_health_check(db, app_id, result)

        print("\n------------------------------")
        print(f"Application: {app_name}")
        print(f"App ID: {app_id}")
        print(f"Status: {result['status']}")
        print(f"HTTP Code: {result['http_status_code']}")
        print(f"Response Time: {result['response_time_ms']} ms")

        # ----------------------------------
        # APPLICATION IS UNHEALTHY
        # ----------------------------------

        if result["status"] == "unhealthy":

            state.failure_count += 1

            # A failed check resets recovery progress.
            state.recovery_success_count = 0

            save_monitoring_state(db, state)

            print(f"Failure count: {state.failure_count}")

            if (
                state.failure_count >= app_config["failure_threshold"]
                and not state.alerted
            ):

                incident = create_incident(
                    db=db,
                    title=f"{app_name} is unhealthy",
                    description=(
                        f"Application: {app_name}\n"
                        f"Health URL: {app_config['health_url']}\n"
                        f"HTTP Status: {result['http_status_code']}\n"
                        f"Response Time: {result['response_time_ms']} ms\n"
                        f"Error: {result['error']}\n"
                        f"Failure Count: {state.failure_count}"
                    ),
                    severity="HIGH",
                    fingerprint=f"MONITORED_APP:{app_id}:HEALTH_FAILURE",
                    app_id=app_id
                )

                incident_id = incident.incident_id

                # Persist incident tracking immediately.
                state.active_incident_id = incident_id
                state.alerted = True

                save_monitoring_state(db, state)

                print("\nALERT: Application is DOWN!")
                print("PostgreSQL Incident ID:", incident_id)

                health_evidence = {
                    "application": app_name,
                    "app_id": app_id,
                    "health_url": app_config["health_url"],
                    "status": result["status"],
                    "http_status_code": result["http_status_code"],
                    "response_time_ms": result["response_time_ms"],
                    "error": result["error"],
                    "checked_at": result["checked_at"],
                    "consecutive_failures": state.failure_count
                }

                save_incident_evidence(
                    db=db,
                    incident_id=incident_id,
                    evidence_type="APPLICATION_HEALTH",
                    evidence_data=json.dumps(health_evidence),
                    source="Automatic Application Monitor"
                )

                print("Health evidence saved.")

                logs_result = await collect_application_logs(
                    app_config["health_url"],
                    app_config["timeout_seconds"]
                )

                if logs_result["logs"] is not None:

                    save_incident_evidence(
                        db=db,
                        incident_id=incident_id,
                        evidence_type="APPLICATION_LOGS",
                        evidence_data=json.dumps(
                            logs_result["logs"],
                            default=str
                        ),
                        source="Application Log Collector"
                    )

                    print("Application logs saved.")

                else:

                    save_incident_evidence(
                        db=db,
                        incident_id=incident_id,
                        evidence_type="APPLICATION_LOG_COLLECTION_ERROR",
                        evidence_data=json.dumps(
                            logs_result,
                            default=str
                        ),
                        source="Application Log Collector"
                    )

                    print("Application log collection failed.")

                await run_automatic_rca(
                    db=db,
                    incident=incident,
                    health_evidence=health_evidence,
                    logs_result=logs_result
                )

            elif state.alerted:

                print(
                    "Recovery verification reset: application failed again."
                )

        # ----------------------------------
        # APPLICATION IS HEALTHY
        # ----------------------------------

        else:

            state.failure_count = 0

            # Restore active incident tracking after backend restart.
            if not state.alerted:

                existing_incident = find_active_app_incident(
                    db,
                    app_id
                )

                if existing_incident:

                    state.active_incident_id = (
                        existing_incident.incident_id
                    )

                    state.alerted = True
                    state.recovery_success_count = 0

                    save_monitoring_state(db, state)

                    print(
                        "Restored active incident:",
                        existing_incident.incident_id
                    )

            if state.alerted:

                state.recovery_success_count += 1

                save_monitoring_state(db, state)

                successful_checks = state.recovery_success_count

                print(
                    f"Recovery verification: "
                    f"{successful_checks}/{REQUIRED_RECOVERY_CHECKS}"
                )

                incident_id = state.active_incident_id

                if not incident_id:

                    incident = find_active_app_incident(db, app_id)

                    if incident:

                        incident_id = incident.incident_id
                        state.active_incident_id = incident_id

                        save_monitoring_state(db, state)

                if not incident_id:

                    logger.warning(
                        "No active incident found for recovered app %s",
                        app_name
                    )

                    reset_monitoring_state(db, app_id)
                    return

                if successful_checks >= REQUIRED_RECOVERY_CHECKS:

                    recovery, message = verify_monitored_app_recovery(
                        db=db,
                        incident_id=incident_id,
                        successful_checks=successful_checks,
                        required_checks=REQUIRED_RECOVERY_CHECKS
                    )

                    if recovery:

                        print("\n================================")
                        print(" APPLICATION RECOVERY VERIFIED")
                        print("================================")
                        print("Application:", app_name)
                        print("Incident ID:", incident_id)
                        print("Recovery ID:", recovery.recovery_id)
                        print("Recovery Status:", recovery.status)
                        print(message)

                        logger.info(
                            "Incident %s automatically resolved",
                            incident_id
                        )

                        # Clear persistent counters after verified recovery.
                        reset_monitoring_state(db, app_id)

                    else:

                        logger.warning(
                            "Recovery verification pending: %s",
                            message
                        )

                        print(message)

                else:

                    print(
                        "Application is healthy, but incident remains open."
                    )

    except Exception:

        logger.exception(
            "Monitoring failed for application %s",
            app_name
        )

    finally:

        # Always release the lock; MonitoringLock invalidates its own
        # connection if the unlock fails, which makes PostgreSQL drop it.
        if monitoring_lock is not None:

            try:

                monitoring_lock.release()

            except Exception:

                logger.exception(
                    "Could not release monitoring lock for app %s",
                    app_id
                )

        db.close()


async def monitoring_scheduler(stop_event):

    logger.info("Automatic application monitoring started")

    while not stop_event.is_set():

        db = SessionLocal()

        try:

            applications = get_all_monitored_apps(db)

            current_app_ids = set()

            for app in applications:

                app_id = app.id

                # Reset persistent state once when an app is disabled.
                if not app.enabled:

                    if app_id not in inactive_app_ids:

                        reset_monitoring_state(db, app_id)
                        inactive_app_ids.add(app_id)

                    continue

                inactive_app_ids.discard(app_id)
                current_app_ids.add(app_id)

                current_time = time.monotonic()

                if (
                    app_id not in active_tasks
                    and current_time >= next_check_times.get(app_id, 0)
                ):

                    app_config = {
                        "id": app.id,
                        "name": app.name,
                        "health_url": app.health_url,
                        "timeout_seconds": app.timeout_seconds,
                        "interval_seconds": app.interval_seconds,
                        "failure_threshold": app.failure_threshold
                    }

                    active_tasks[app_id] = asyncio.create_task(
                        check_registered_app(app_config)
                    )

                    next_check_times[app_id] = (
                        current_time + app.interval_seconds
                    )

            # Clean up deleted applications.
            for app_id in list(next_check_times):

                if app_id not in current_app_ids:

                    next_check_times.pop(app_id, None)
                    inactive_app_ids.discard(app_id)

        except Exception:

            logger.exception("Monitoring scheduler error")

        finally:
            db.close()

        # Clean completed tasks.
        for app_id, task in list(active_tasks.items()):

            if task.done():
                active_tasks.pop(app_id, None)

        await asyncio.sleep(1)

    if active_tasks:

        await asyncio.gather(
            *active_tasks.values(),
            return_exceptions=True
        )

    logger.info("Automatic application monitoring stopped")
