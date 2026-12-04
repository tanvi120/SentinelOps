
import asyncio
import time
from datetime import datetime
from http import HTTPStatus

import aiohttp

from core.safe_http import safe_get
from core.url_security import UnsafeURL


def describe_http_failure(status_code: int) -> str:
    """A meaningful message for a non-200 health response (never just 'None')."""

    try:
        reason = HTTPStatus(status_code).phrase
    except ValueError:
        reason = "Unexpected status"

    if 300 <= status_code < 400:
        return (
            f"Health endpoint returned HTTP {status_code} {reason} "
            f"(redirects are not followed; expected HTTP 200)"
        )

    return (
        f"Health endpoint returned HTTP {status_code} {reason} "
        f"(expected HTTP 200)"
    )


async def check_application_health(
    url: str,
    timeout_seconds: float = 5.0
):
    """Check application health using the secure HTTP client."""

    start_time = time.perf_counter()

    try:
        response = await safe_get(
            url=url,
            timeout_seconds=timeout_seconds
        )

        response_time = (
            time.perf_counter() - start_time
        ) * 1000

        status = (
            "healthy"
            if response.status_code == 200
            else "unhealthy"
        )

        return {
            "status": status,
            "http_status_code": response.status_code,
            "response_time_ms": round(response_time, 2),
            "error": (
                None
                if status == "healthy"
                else describe_http_failure(response.status_code)
            ),
            "checked_at": datetime.now().isoformat()
        }

    except (asyncio.TimeoutError, aiohttp.ServerTimeoutError):
        error_message = "Health check timed out"

    except UnsafeURL as error:
        error_message = str(error)

    except aiohttp.ClientError as error:
        error_message = str(error)

    except OSError as error:
        error_message = str(error)

    response_time = (
        time.perf_counter() - start_time
    ) * 1000

    return {
        "status": "unhealthy",
        "http_status_code": None,
        "response_time_ms": round(response_time, 2),
        "error": error_message,
        "checked_at": datetime.now().isoformat()
    }
