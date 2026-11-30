
import psutil
import json
import time

from datetime import datetime

RECOVERY_FILE = "recovery_records.jsonl"
EVIDENCE_FILE = "incident_evidence.jsonl"

THRESHOLDS = {
    "High CPU Usage": 80,
    "High RAM Usage": 85,
    "Low Disk Space": 90
}

def check_system_health():

    print("\nCollecting current system metrics...")

    cpu_usage = psutil.cpu_percent(interval=1)
    ram_usage = psutil.virtual_memory().percent
    disk_usage = psutil.disk_usage("C:\\").percent

    return {
        "cpu_usage": cpu_usage,
        "ram_usage": ram_usage,
        "disk_usage": disk_usage
    }

def verify_recovery():

    print("\n================================")
    print(" SENTINELOPS RECOVERY ENGINE")
    print("================================")

    try:
        with open(
            EVIDENCE_FILE,
            "r",
            encoding="utf-8"
        ) as file:

            incidents = [
                json.loads(line)
                for line in file
                if line.strip()
            ]

        if not incidents:
            print("\nNo incident found.")
            return

        incident = incidents[-1]
        incident_type = incident["incident_type"]

        print("\nOriginal Incident:", incident_type)

        # Capture current system health
        metrics = check_system_health()

        print("\nCURRENT SYSTEM METRICS")
        print("-------------------------------")

        for key, value in metrics.items():
            print(f"{key}: {value}%")

        threshold = THRESHOLDS.get(incident_type)

        if threshold is None:
            print("\nNo automatic recovery threshold configured.")
            return

        if incident_type == "High CPU Usage":
            current_value = metrics["cpu_usage"]

        elif incident_type == "High RAM Usage":
            current_value = metrics["ram_usage"]

        else:
            current_value = metrics["disk_usage"]

        print("\nIncident Threshold:", threshold, "%")

        if current_value <= threshold:

            recovery_status = "RECOVERED"

            print("\nSUCCESS: System metric is back within threshold.")

        else:

            recovery_status = "NOT RECOVERED"

            print("\nALERT: Incident condition is still active.")

        result = {
            "incident_type": incident_type,
            "verified_at": datetime.now().astimezone().isoformat(),
            "metric_checked": incident_type,
            "current_value": current_value,
            "threshold": threshold,
            "recovery_status": recovery_status,
            "system_metrics": metrics
        }

        with open(
            RECOVERY_FILE,
            "a",
            encoding="utf-8"
        ) as file:

            file.write(json.dumps(result) + "\n")

        print("\nRecovery result saved.")
        print("File:", RECOVERY_FILE)

    except FileNotFoundError:
        print("\nIncident evidence file not found!")

    except Exception as error:
        print("\nRecovery verification error:", error)

if __name__ == "__main__":
    verify_recovery()