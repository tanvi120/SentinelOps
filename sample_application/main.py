
from fastapi import FastAPI, HTTPException
from datetime import datetime
import time

app = FastAPI(title="SentinelOps Sample Application")

app_status = {
    "healthy": True,
    "failure_type": None,
    "high_latency": False,
    "database_failure": False
}


@app.get("/")
def home():
    return {"message": "Sample Application is running!"}


@app.get("/health")
def health():
    if not app_status["healthy"]:
        raise HTTPException(
            status_code=503,
            detail="Application is unhealthy"
        )

    if app_status["database_failure"]:
        raise HTTPException(
            status_code=503,
            detail="Simulated database connection failure"
        )

    if app_status["high_latency"]:
        time.sleep(5)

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
    return {
        "message": "Sample application data",
        "data": [10, 20, 30, 40, 50]
    }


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

    if failure_type == "HTTP_500":
        app_status["healthy"] = False
        app_status["failure_type"] = "HTTP_500"
        raise HTTPException(status_code=500, detail="Simulated HTTP 500 error")

    elif failure_type == "HTTP_503":
        app_status["healthy"] = False
        app_status["failure_type"] = "HTTP_503"
        raise HTTPException(status_code=503, detail="Simulated HTTP 503 error")

    elif failure_type == "HIGH_LATENCY":
        app_status["healthy"] = True
        app_status["high_latency"] = True
        app_status["failure_type"] = "HIGH_LATENCY"

    elif failure_type == "DATABASE_FAILURE":
        app_status["healthy"] = True
        app_status["database_failure"] = True
        app_status["failure_type"] = "DATABASE_FAILURE"

    elif failure_type == "APPLICATION_UNAVAILABLE":
        app_status["healthy"] = False
        app_status["failure_type"] = "APPLICATION_UNAVAILABLE"

    else:
        raise HTTPException(status_code=400, detail="Invalid failure type")

    return {
        "message": "Failure simulation activated",
        "failure_type": failure_type
    }


@app.post("/api/recovery")
def recover_application():
    app_status["healthy"] = True
    app_status["failure_type"] = None
    app_status["high_latency"] = False
    app_status["database_failure"] = False

    return {
        "message": "Application recovered successfully",
        "status": "healthy"
    }
