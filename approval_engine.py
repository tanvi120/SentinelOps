
import json
from datetime import datetime

EVIDENCE_FILE = "incident_evidence.jsonl"
APPROVAL_FILE = "approval_records.jsonl"


def request_approval():

    print("\n================================")
    print(" SENTINELOPS HUMAN APPROVAL")
    print("================================")

    try:
        with open(EVIDENCE_FILE, "r", encoding="utf-8") as file:
            records = [
                json.loads(line)
                for line in file
                if line.strip()
            ]

        if not records:
            print("No incidents found.")
            return

        incident = records[-1]
        incident_type = incident["incident_type"]

        if incident_type == "High RAM Usage":
            actions = [
                "Identify applications consuming high memory",
                "Close unnecessary Chrome tabs and applications",
                "Check applications for memory leaks",
                "Monitor RAM usage after reducing workloads"
            ]

        elif incident_type == "High CPU Usage":
            actions = [
                "Identify processes consuming high CPU",
                "Check unnecessary background applications",
                "Investigate unusually high CPU usage",
                "Monitor CPU usage"
            ]

        elif incident_type == "Low Disk Space":
            actions = [
                "Identify folders consuming excessive disk space",
                "Review temporary files",
                "Check the Recycle Bin",
                "Remove unnecessary files after review"
            ]

        elif incident_type == "Application Failure":
            actions = [
                "Check application logs",
                "Verify application service status",
                "Check backend connectivity",
                "Consider restarting the application"
            ]

        else:
            actions = [
                "Collect additional system information",
                "Review incident logs",
                "Investigate the issue manually"
            ]

        print("\nIncident:", incident_type)

        approval_records = []

        for index, action in enumerate(actions, 1):

            print(f"\n{index}. {action}")

            decision = input(
                "Approve this action? (yes/no): "
            ).strip().lower()

            if decision in ["yes", "y"]:
                status = "APPROVED"
            else:
                status = "REJECTED"

            record = {
                "incident_type": incident_type,
                "action": action,
                "decision": status,
                "timestamp": datetime.now().astimezone().isoformat()
            }

            approval_records.append(record)

            print("Decision:", status)

        with open(
            APPROVAL_FILE,
            "a",
            encoding="utf-8"
        ) as file:

            for record in approval_records:
                file.write(json.dumps(record) + "\n")

        print("\n================================")
        print(" APPROVAL PROCESS COMPLETED")
        print("================================")

        print("Total actions:", len(actions))
        print(
            "Approved:",
            sum(r["decision"] == "APPROVED" for r in approval_records)
        )
        print(
            "Rejected:",
            sum(r["decision"] == "REJECTED" for r in approval_records)
        )

        print("\nApproval records saved.")
        print("No system changes were executed.")

    except FileNotFoundError:
        print("Incident evidence file not found!")

    except Exception as error:
        print("Approval error:", error)


if __name__ == "__main__":
    request_approval()
