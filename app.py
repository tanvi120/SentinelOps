
from fastapi import FastAPI, HTTPException

# Create our FastAPI application
app = FastAPI(title="SentinelOps Sample Application")

# Application status
app_healthy = True


# Home page
@app.get("/")
def home():
    return {
        "application": "SentinelOps Sample Application",
        "message": "Application is running!"
    }


# Health check
@app.get("/health")
def health_check():

    if app_healthy:
        return {
            "status": "Healthy",
            "message": "Application is working properly"
        }

    raise HTTPException(
        status_code=503,
        detail="Application failure detected!"
    )


# Simulate application failure
@app.post("/simulate-failure")
def simulate_failure():
    global app_healthy
    app_healthy = False

    return {
        "status": "Failed",
        "message": "Application failure simulated!"
    }


# Recover application
@app.post("/recover")
def recover_application():
    global app_healthy
    app_healthy = True

    return {
        "status": "Recovered",
        "message": "Application is working again!"
    }
