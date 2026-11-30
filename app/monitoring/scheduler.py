
import asyncio
import logging
import time

from database.connection import SessionLocal
from services.monitored_app_service import get_all_monitored_apps
from services.app_health_service import save_health_check
from app.monitoring.health_checker import check_application_health

logger = logging.getLogger("SentinelOps.Scheduler")

failure_counts = {}
alerted_apps = set()
active_tasks = {}
next_check_times = {}


async def check_registered_app(app_config):
    app_id = app_config["id"]
    app_name = app_config["name"]

    db = SessionLocal()

    try:
        result = await check_application_health(
            app_config["health_url"],
            app_config["timeout_seconds"]
        )

        save_health_check(db, app_id, result)

        print("\n------------------------------")
        print(f"Application: {app_name}")
        print(f"Status: {result['status']}")
        print(f"HTTP Code: {result['http_status_code']}")
        print(f"Response Time: {result['response_time_ms']} ms")

        if result["status"] == "unhealthy":
            failure_counts[app_id] = failure_counts.get(app_id, 0) + 1

            print(f"Failure count: {failure_counts[app_id]}")

            if (
                failure_counts[app_id] >= app_config["failure_threshold"]
                and app_id not in alerted_apps
            ):
                logger.error(
                    "%s is unhealthy after %s consecutive checks",
                    app_name,
                    failure_counts[app_id]
                )

                print(f"ALERT: {app_name} is DOWN!")
                alerted_apps.add(app_id)

        else:
            failure_counts[app_id] = 0

            if app_id in alerted_apps:
                logger.info("%s has recovered", app_name)
                print(f"RECOVERY: {app_name} is healthy again!")

                alerted_apps.discard(app_id)

    except Exception:
        logger.exception(
            "Monitoring failed for application %s",
            app_name
        )

    finally:
        db.close()


async def monitoring_scheduler(stop_event):
    logger.info("Automatic application monitoring started")

    while not stop_event.is_set():
        db = SessionLocal()

        try:
            applications = get_all_monitored_apps(db)

            current_app_ids = set()

            for app in applications:
                if not app.enabled:
                    continue

                app_id = app.id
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

            # Remove scheduling information for deleted applications.
            for app_id in list(next_check_times):
                if app_id not in current_app_ids:
                    next_check_times.pop(app_id, None)
                    failure_counts.pop(app_id, None)
                    alerted_apps.discard(app_id)

        except Exception:
            logger.exception("Automatic monitoring scheduler error")

        finally:
            db.close()

        # Clean up completed tasks.
        for app_id, task in list(active_tasks.items()):
            if task.done():
                active_tasks.pop(app_id, None)

        await asyncio.sleep(1)

    # Wait for running health checks before shutting down.
    if active_tasks:
        await asyncio.gather(
            *active_tasks.values(),
            return_exceptions=True
        )

    logger.info("Automatic application monitoring stopped")
