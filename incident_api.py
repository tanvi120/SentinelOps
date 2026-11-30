
from fastapi import FastAPI
from datetime import datetime

app = FastAPI(title="SentinelOps Incident API")

LOG_FILE = "sentinelops.log"


@app.get("/")
def home():
    return {
        "system": "SentinelOps Incident API",
        "status": "Running"
    }


@app.get("/incidents")
def get_incidents():

    incidents = []

    try:
        with open(LOG_FILE, "r") as file:
            logs = file.readlines()

        for log in logs:

            if "APPLICATION FAILURE" in log:
                incidents.append({
                    "type": "Application Failure",
                    "severity": "CRITICAL",
                    "details": log.strip()
                })

            elif "High RAM Usage" in log:
                incidents.append({
                    "type": "High RAM Usage",
                    "severity": "WARNING",
                    "details": log.strip()
                })

            elif "High CPU Usage" in log:
                incidents.append({
                    "type": "High CPU Usage",
                    "severity": "WARNING",
                    "details": log.strip()
                })

            elif "Low Disk Space" in log:
                incidents.append({
                    "type": "Low Disk Space",
                    "severity": "WARNING",
                    "details": log.strip()
                })

    except FileNotFoundError:
        return {"error": "Log file not found"}

    return {
        "total_incidents": len(incidents),
        "incidents": incidents
    }
