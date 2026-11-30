
import time
import logging
import json
import hashlib
import requests

from datetime import datetime

from database.connection import SessionLocal
from models.incident import Incident

from services.incident_service import (
    create_incident,
    update_incident_status
)

from services.evidence_service import save_incident_evidence


# --------------------------------
# CONFIGURATION
# --------------------------------

HEALTH_URL = "http://127.0.0.1:8000/health"
CHECK_INTERVAL = 5

LOG_FILE = "sentinelops.log"

INCIDENT_TITLE = "Application Failure"
INCIDENT_SEVERITY = "CRITICAL"

FINGERPRINT = hashlib.sha256(
    b"sentinelops-application-health"
).hexdigest()

ACTIVE_STATUSES = [
    "OPEN",
    "INVESTIGATING",
    "PENDING_APPROVAL",
    "REMEDIATING",
    "VERIFYING"
]


# --------------------------------
# LOGGING
# --------------------------------

logging.basicConfig(
    filename=LOG_FILE,
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger(__name__)


# --------------------------------
# DATABASE INCIDENT RECORDING
# --------------------------------

def record_application_failure(status, details):

    db = SessionLocal()

    try:
        description = (
            f"Application health check failed. "
            f"Status: {status}. Details: {details}"
        )

        incident = create_incident(
            db=db,
            title=INCIDENT_TITLE,
            description=description,
            severity=INCIDENT_SEVERITY,
            fingerprint=FINGERPRINT
        )

        evidence_data = {
            "captured_at": datetime.now().astimezone().isoformat(),
            "health_url": HEALTH_URL,
            "status": status,
            "details": details
        }

        evidence = save_incident_evidence(
            db=db,
            incident_id=incident.incident_id,
            evidence_type="APPLICATION_HEALTH_CHECK",
            evidence_data=json.dumps(evidence_data),
            source="SentinelOps Application Monitor"
        )

        if not evidence:
            raise RuntimeError("Unable to save application evidence")

        print("\nAPPLICATION FAILURE SAVED")
        print("Incident ID:", incident.incident_id)
        print("Evidence ID:", evidence.id)

        logger.error(
            "Application failure recorded: %s",
            incident.incident_id
        )

    except Exception:
        db.rollback()
        logger.exception("Unable to save application failure")

        print("\nERROR: Could not save application failure to database.")

    finally:
        db.close()


# --------------------------------
# INCIDENT RECOVERY
# --------------------------------

def resolve_application_incident():

    db = SessionLocal()

    try:
        incident = (
            db.query(Incident)
            .filter(
                Incident.fingerprint == FINGERPRINT,
                Incident.status.in_(ACTIVE_STATUSES)
            )
            .order_by(Incident.last_seen.desc())
            .first()
        )

        if incident:

            update_incident_status(
                db=db,
                incident_id=incident.incident_id,
                new_status="RESOLVED",
                performed_by="SYSTEM"
            )

            print("\nAPPLICATION RECOVERED")
            print("Resolved Incident:", incident.incident_id)

            logger.info(
                "Application recovered. Incident resolved: %s",
                incident.incident_id
            )

    except Exception:
        db.rollback()
        logger.exception("Unable to resolve application incident")

        print("\nERROR: Could not update incident recovery status.")

    finally:
        db.close()


# --------------------------------
# HEALTH CHECK
# --------------------------------

def check_application():

    try:
        response = requests.get(
            HEALTH_URL,
            timeout=3
        )

        if response.status_code == 200:
            return "HEALTHY", f"HTTP {response.status_code}"

        return (
            "FAILURE",
            f"HTTP {response.status_code}"
        )

    except requests.RequestException as error:

        return "FAILURE", str(error)


# --------------------------------
# MONITORING LOOP
# --------------------------------

def run_monitor():

    print("================================")
    print("     SENTINELOPS MONITOR")
    print("================================")

    print("Monitoring URL:", HEALTH_URL)
    print("Check interval:", CHECK_INTERVAL, "seconds")
    print("PostgreSQL integration enabled.")
    print("\nMonitoring started...\n")

    last_status = None

    while True:

        try:

            current_status, details = check_application()

            if current_status != last_status:

                if current_status == "HEALTHY":

                    print("STATUS: HEALTHY - Application is running")

                    if last_status == "FAILURE":
                        resolve_application_incident()

                    logger.info("APPLICATION HEALTHY")

                else:

                    print("ALERT: APPLICATION FAILURE")
                    print("Details:", details)

                    record_application_failure(
                        status=current_status,
                        details=details
                    )

                last_status = current_status

            time.sleep(CHECK_INTERVAL)

        except KeyboardInterrupt:

            print("\nSentinelOps Monitor stopped.")
            break

        except Exception:

            logger.exception("Monitoring cycle failed")
            print("\nMonitoring cycle failed. Retrying...")
            time.sleep(CHECK_INTERVAL)


# --------------------------------
# START PROGRAM
# --------------------------------

if __name__ == "__main__":
    run_monitor()
