
from fastapi import FastAPI, HTTPException
from datetime import datetime
from pathlib import Path
from collections import deque
from logging.handlers import RotatingFileHandler
import logging
import os
import re
import time
import uuid


# ----------------------------------
# APPLICATION LOGGING
# ----------------------------------

LOG_FILE = Path(
    os.getenv("SAMPLE_APP_LOG_FILE")
    or Path(__file__).resolve().parent / "sample_application.log"
)

# Every log line is tagged with the id of the simulation RUN that wrote it, so
# /api/logs can return only the current run. A run starts when the process
# starts and again each time a failure is injected into a healthy application.
# Lines from earlier runs/processes stay in the file for audit but are never
# served as evidence for the current incident.
run_state = {
    "run_id": uuid.uuid4().hex[:8],
    "started_at": datetime.now().isoformat(timespec="seconds")
}


class RunIdFilter(logging.Filter):
    def filter(self, record):
        record.run_id = run_state["run_id"]
        return True


logger = logging.getLogger("SampleApplication")
logger.setLevel(logging.INFO)

if not logger.handlers:
    file_handler = RotatingFileHandler(
        LOG_FILE,
        maxBytes=1024 * 1024,
        backupCount=3,
        encoding="utf-8"
    )

    formatter = logging.Formatter(
        "%(asctime)s - %(levelname)s - [run %(run_id)s] %(message)s"
    )

    file_handler.setFormatter(formatter)
    file_handler.addFilter(RunIdFilter())
    logger.addHandler(file_handler)

LOG_LINE = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d{3} - \w+ - \[run ([0-9a-f]+)\] ")


def start_new_run():
    run_state["run_id"] = uuid.uuid4().hex[:8]
    run_state["started_at"] = datetime.now().isoformat(timespec="seconds")


def is_idle():
    return (
        app_status["healthy"]
        and not app_status["high_latency"]
        and not app_status["database_failure"]
        and app_status["failure_type"] is None
    )


app = FastAPI(title="SentinelOps Sample Application")


app_status = {
    "healthy": True,
    "failure_type": None,
    "high_latency": False,
    "database_failure": False
}


@app.get("/")
def home():
    logger.info("Home endpoint accessed")

    return {
        "message": "Sample Application is running!"
    }


@app.get("/health")
def health():

    if not app_status["healthy"]:
        logger.error("Health check failed: Application unhealthy")

        raise HTTPException(
            status_code=503,
            detail="Application is unhealthy"
        )

    if app_status["database_failure"]:
        logger.error("Health check failed: Database connection failure")

        raise HTTPException(
            status_code=503,
            detail="Simulated database connection failure"
        )

    if app_status["high_latency"]:
        logger.warning("High latency simulation active")
        time.sleep(5)

    logger.info("Health check successful")

    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat()
    }


@app.get("/api/status")
def get_status():
    return {
        "application": "Sample Application",
        "status": "healthy" if app_status["healthy"] else "unhealthy",
        "failure_type": app_status["failure_type"]
    }


@app.get("/api/data")
def get_data():
    logger.info("Data endpoint accessed")

    return {
        "message": "Sample application data",
        "data": [10, 20, 30, 40, 50]
    }


# ----------------------------------
# APPLICATION LOGS API
# ----------------------------------

@app.get("/api/logs")
def get_application_logs(scope: str = "run"):
    """
    Recent application log lines.

    scope=run (default): only lines written by the CURRENT simulation run, so a
    log collector can never mix in stale entries from earlier runs.
    scope=all: the raw tail of the log file across all runs (audit/debugging).
    """

    if scope not in ("run", "all"):
        raise HTTPException(
            status_code=400,
            detail="scope must be 'run' or 'all'"
        )

    try:
        if not LOG_FILE.exists():
            return {
                "total_logs": 0,
                "logs": [],
                "scope": scope,
                "run_id": run_state["run_id"],
                "run_started_at": run_state["started_at"]
            }

        with open(LOG_FILE, "r", encoding="utf-8") as file:
            if scope == "all":
                selected = deque(file, maxlen=50)
            else:
                selected = deque(maxlen=50)
                include = False

                for line in file:
                    match = LOG_LINE.match(line)

                    if match:
                        include = match.group(1) == run_state["run_id"]

                    # lines without a timestamp (e.g. tracebacks) belong to
                    # the entry before them
                    if include:
                        selected.append(line)

        return {
            "total_logs": len(selected),
            "logs": list(selected),
            "scope": scope,
            "run_id": run_state["run_id"],
            "run_started_at": run_state["started_at"]
        }

    except Exception:
        logger.exception("Unable to retrieve application logs")

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve application logs"
        )


# ----------------------------------
# FAILURE SIMULATION
# ----------------------------------

@app.get("/api/failure-simulation")
def get_failure_options():
    return {
        "available_failures": [
            "HTTP_500",
            "HTTP_503",
            "HIGH_LATENCY",
            "DATABASE_FAILURE",
            "APPLICATION_UNAVAILABLE"
        ],
        "current_failure": app_status["failure_type"]
    }


@app.post("/api/failure-simulation")
def simulate_failure(failure_type: str):

    failure_type = failure_type.upper()

    if failure_type in (
        "HTTP_500", "HTTP_503", "HIGH_LATENCY",
        "DATABASE_FAILURE", "APPLICATION_UNAVAILABLE"
    ) and is_idle():
        # A failure injected into a healthy app begins a new, isolated run.
        start_new_run()

    if failure_type == "HTTP_500":
        app_status["healthy"] = False
        app_status["failure_type"] = "HTTP_500"

        logger.error("Failure simulation activated: HTTP 500")

        raise HTTPException(
            status_code=500,
            detail="Simulated HTTP 500 error"
        )

    elif failure_type == "HTTP_503":
        app_status["healthy"] = False
        app_status["failure_type"] = "HTTP_503"

        logger.error("Failure simulation activated: HTTP 503")

        raise HTTPException(
            status_code=503,
            detail="Simulated HTTP 503 error"
        )

    elif failure_type == "HIGH_LATENCY":
        app_status["healthy"] = True
        app_status["high_latency"] = True
        app_status["failure_type"] = "HIGH_LATENCY"

        logger.warning("Failure simulation activated: HIGH LATENCY")

    elif failure_type == "DATABASE_FAILURE":
        app_status["healthy"] = True
        app_status["database_failure"] = True
        app_status["failure_type"] = "DATABASE_FAILURE"

        logger.error("Failure simulation activated: DATABASE FAILURE")

    elif failure_type == "APPLICATION_UNAVAILABLE":
        app_status["healthy"] = False
        app_status["failure_type"] = "APPLICATION_UNAVAILABLE"

        logger.error("Failure simulation activated: APPLICATION UNAVAILABLE")

    else:
        raise HTTPException(
            status_code=400,
            detail="Invalid failure type"
        )

    return {
        "message": "Failure simulation activated",
        "failure_type": failure_type
    }


# ----------------------------------
# APPLICATION RECOVERY
# ----------------------------------

@app.post("/api/recovery")
def recover_application():

    app_status["healthy"] = True
    app_status["failure_type"] = None
    app_status["high_latency"] = False
    app_status["database_failure"] = False

    logger.info("Application recovery initiated successfully")

    return {
        "message": "Application recovered successfully",
        "status": "healthy"
    }
