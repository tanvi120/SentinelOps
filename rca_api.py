
from fastapi import FastAPI
from rca_engine import investigate_incidents
import io
from contextlib import redirect_stdout

app = FastAPI(title="SentinelOps RCA API")


@app.get("/")
def home():
    return {
        "system": "SentinelOps RCA API",
        "status": "Running"
    }


@app.get("/investigate")
def investigate():

    # Capture the RCA engine output
    output = io.StringIO()

    with redirect_stdout(output):
        investigate_incidents()

    analysis = output.getvalue()

    return {
        "status": "Investigation Completed",
        "root_cause_analysis": analysis
    }
