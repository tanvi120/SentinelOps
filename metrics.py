
import time
import logging
import json
import hashlib
import threading

from datetime import datetime

from evidence_collector import collect_system_evidence
from database.connection import SessionLocal

from services.incident_service import create_incident
from services.evidence_service import save_incident_evidence

LOG_FILE = "sentinelops.log"
EVIDENCE_FILE = "incident_evidence.jsonl"

THRESHOLDS = {
    "High CPU Usage": 80,
    "High RAM Usage": 85,
    "Low Disk Space": 90
}

SEVERITY_LEVELS = {
    "High CPU Usage": "HIGH",
    "High RAM Usage": "HIGH",
    "Low Disk Space": "WARNING"
}

active_alerts = {
    "High CPU Usage": False,
    "High RAM Usage": False,
    "Low Disk Space": False
}

logger = logging.getLogger(__name__)

def record_incident(incident_type, observed_value, evidence):

    detected_at = datetime.now().astimezone().isoformat()
    threshold = THRESHOLDS[incident_type]
    severity = SEVERITY_LEVELS[incident_type]

    incident_description = (
        f"Observed {observed_value:.1f}% usage. "
        f"Configured threshold: {threshold}%."
    )

    fingerprint = hashlib.sha256(
        incident_type.encode("utf-8")
    ).hexdigest()

    db = SessionLocal()

    try:
        incident = create_incident(
            db=db,
            title=incident_type,
            description=incident_description,
            severity=severity,
            fingerprint=fingerprint
        )

        evidence_data = {
            "detected_at": detected_at,
            "incident_type": incident_type,
            "observed_value": observed_value,
            "threshold": threshold,
            "severity": severity,
            "system_evidence": evidence
        }

        saved_evidence = save_incident_evidence(
            db=db,
            incident_id=incident.incident_id,
            evidence_type="SYSTEM_METRICS",
            evidence_data=json.dumps(evidence_data),
            cpu_usage=evidence["cpu_usage"],
            ram_usage=evidence["ram_usage"],
            disk_usage=evidence["disk_usage"],
            source="SentinelOps Metrics Monitor"
        )

        if not saved_evidence:
            raise RuntimeError("Unable to save incident evidence")

        with open(EVIDENCE_FILE, "a", encoding="utf-8") as file:
            file.write(json.dumps({
                "incident_id": incident.incident_id,
                **evidence_data
            }) + "\n")

        logger.warning(
            "%s: %.1f%% | Incident ID: %s",
            incident_type,
            observed_value,
            incident.incident_id
        )

        print("\nIncident successfully saved!")
        print("Incident ID:", incident.incident_id)
        print("Evidence ID:", saved_evidence.id)
        print("Severity:", severity)

        return True

    except Exception as error:
        db.rollback()
        logger.exception("Incident recording failed")

        print("\nERROR: Unable to save incident.")
        print("Details:", str(error))

        return False

    finally:
        db.close()

def run_monitoring_loop(stop_event):

    print("================================")
    print(" SENTINELOPS BACKGROUND MONITOR")
    print("================================")
    print("Monitoring CPU, RAM and Disk...")
    print("PostgreSQL integration enabled.")

    while not stop_event.is_set():

        try:
            evidence = collect_system_evidence()

            current_values = {
                "High CPU Usage": evidence["cpu_usage"],
                "High RAM Usage": evidence["ram_usage"],
                "Low Disk Space": evidence["disk_usage"]
            }

            print("\n--------------------------------")
            print(f"CPU Usage: {evidence['cpu_usage']}%")
            print(f"RAM Usage: {evidence['ram_usage']}%")
            print(f"Disk Usage: {evidence['disk_usage']}%")

            for incident_type, value in current_values.items():

                threshold = THRESHOLDS[incident_type]

                if value > threshold:

                    if not active_alerts[incident_type]:

                        print("\nALERT:", incident_type)

                        saved = record_incident(
                            incident_type,
                            value,
                            evidence
                        )

                        if saved:
                            active_alerts[incident_type] = True

                else:
                    active_alerts[incident_type] = False

            # Wait 4 seconds, but stop immediately if requested
            stop_event.wait(4)

        except Exception:
            logger.exception("Monitoring cycle failed")
            print("\nMonitoring cycle failed. Retrying...")
            stop_event.wait(5)

    print("\nBackground monitoring stopped.")

if __name__ == "__main__":

    logging.basicConfig(
        filename=LOG_FILE,
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s"
    )

    stop_event = threading.Event()

    try:
        run_monitoring_loop(stop_event)

    except KeyboardInterrupt:
        stop_event.set()