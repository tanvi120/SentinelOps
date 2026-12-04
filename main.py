
import asyncio
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from core.config import settings
from core.logging_config import logger

from app.api.health import router as health_router
from app.api.incidents import router as incidents_router
from app.api.rca import router as rca_router
from app.api.remediation import router as remediation_router
from app.api.approvals import router as approvals_router
from app.api.execution import router as execution_router
from app.api.recovery import router as recovery_router
from app.api.monitored_apps import router as monitored_apps_router
from app.api.dashboard import router as dashboard_router

from app.monitoring.scheduler import monitoring_scheduler
from metrics import run_monitoring_loop

monitor_stop_event = threading.Event()
monitor_thread = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global monitor_thread

    logger.info("SentinelOps application starting...")

    monitor_stop_event.clear()

    # Start existing CPU, RAM and Disk monitoring.
    monitor_thread = threading.Thread(
        target=run_monitoring_loop,
        args=(monitor_stop_event,),
        name="SentinelOps-Metrics-Monitor",
        daemon=True
    )

    monitor_thread.start()

    logger.info("SentinelOps background monitoring started")

    # Start automatic application monitoring.
    scheduler_task = asyncio.create_task(
        monitoring_scheduler(monitor_stop_event)
    )

    logger.info("Application monitoring scheduler started")

    yield

    # Stop both monitoring systems.
    logger.info("Stopping SentinelOps monitoring...")

    monitor_stop_event.set()

    await scheduler_task

    if monitor_thread and monitor_thread.is_alive():
        monitor_thread.join(timeout=10)

    logger.info("SentinelOps application stopped")


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="AI-powered incident detection, investigation and recovery platform",
    lifespan=lifespan
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["X-API-Key", "Content-Type"],
)


@app.get("/")
def home():
    return {
        "application": "SentinelOps",
        "status": "Running",
        "message": "SentinelOps API is working!"
    }


app.include_router(health_router)
app.include_router(incidents_router)
app.include_router(rca_router)
app.include_router(remediation_router)
app.include_router(approvals_router)
app.include_router(execution_router)
app.include_router(recovery_router)
app.include_router(monitored_apps_router)
app.include_router(dashboard_router)
