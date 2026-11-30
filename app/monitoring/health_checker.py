
import httpx
import time
from datetime import datetime


async def check_application_health(
    url: str,
    timeout_seconds: float = 5.0
):
    start_time = time.perf_counter()

    try:
        async with httpx.AsyncClient(
            timeout=timeout_seconds
        ) as client:

            response = await client.get(url)

            response_time = (
                time.perf_counter() - start_time
            ) * 1000

            return {
                "url": url,
                "status": (
                    "healthy"
                    if response.status_code == 200
                    else "unhealthy"
                ),
                "http_status_code": response.status_code,
                "response_time_ms": round(response_time, 2),
                "error": None,
                "checked_at": datetime.now().isoformat()
            }

    except httpx.TimeoutException:
        return {
            "url": url,
            "status": "unhealthy",
            "http_status_code": None,
            "response_time_ms": round(
                (time.perf_counter() - start_time) * 1000, 2
            ),
            "error": "Request timed out",
            "checked_at": datetime.now().isoformat()
        }

    except httpx.RequestError as error:
        return {
            "url": url,
            "status": "unhealthy",
            "http_status_code": None,
            "response_time_ms": round(
                (time.perf_counter() - start_time) * 1000, 2
            ),
            "error": str(error),
            "checked_at": datetime.now().isoformat()
        }
