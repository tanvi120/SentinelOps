
import asyncio
import logging

from app.monitoring.health_checker import check_application_health

logger = logging.getLogger("SentinelOps.Monitoring")


async def monitor_application(
    app_name: str,
    health_url: str,
    interval_seconds: int = 10,
    failure_threshold: int = 3,
    max_checks: int = None
):
    failure_count = 0
    failure_alerted = False
    check_count = 0

    print(f"Monitoring started for: {app_name}")
    print(f"Health URL: {health_url}")
    print(f"Check interval: {interval_seconds} seconds")

    while True:
        result = await check_application_health(health_url)

        check_count += 1

        print("\n------------------------------")
        print(f"Application: {app_name}")
        print(f"Status: {result['status']}")
        print(f"HTTP Code: {result['http_status_code']}")
        print(f"Response Time: {result['response_time_ms']} ms")

        if result["status"] == "unhealthy":
            failure_count += 1

            print(f"Failure count: {failure_count}")

            if (
                failure_count >= failure_threshold
                and not failure_alerted
            ):
                print("ALERT: Application is DOWN!")
                logger.error(
                    "%s is unhealthy after %s consecutive checks",
                    app_name,
                    failure_count
                )
                failure_alerted = True

        else:
            if failure_alerted:
                print("RECOVERY: Application is healthy again!")

            failure_count = 0
            failure_alerted = False

        if max_checks is not None and check_count >= max_checks:
            print("\nMonitoring test completed.")
            break

        await asyncio.sleep(interval_seconds)
