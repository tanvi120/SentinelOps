
import json

EVIDENCE_FILE = "incident_evidence.jsonl"


def generate_remediation():

    print("\n================================")
    print(" SENTINELOPS REMEDIATION ENGINE")
    print("================================")

    try:
        with open(EVIDENCE_FILE, "r", encoding="utf-8") as file:
            records = [
                json.loads(line)
                for line in file
                if line.strip()
            ]

        if not records:
            print("\nNo incidents available.")
            return

        incident = records[-1]

        incident_type = incident["incident_type"]

        print("\nIncident:", incident_type)
        print("Severity:", incident["severity"])

        if incident_type == "High RAM Usage":

            actions = [
                "Identify applications consuming high memory.",
                "Close unnecessary Chrome tabs and applications.",
                "Check whether any application has a memory leak.",
                "Monitor RAM usage after reducing unnecessary workloads."
            ]

        elif incident_type == "High CPU Usage":

            actions = [
                "Identify processes consuming high CPU.",
                "Check for unnecessary background applications.",
                "Investigate applications with unusually high CPU usage.",
                "Monitor CPU usage after investigation."
            ]

        elif incident_type == "Low Disk Space":

            actions = [
                "Identify folders consuming excessive disk space.",
                "Review temporary files.",
                "Check the Recycle Bin.",
                "Remove unnecessary files only after user approval."
            ]

        elif incident_type == "Application Failure":

            actions = [
                "Check application logs for errors.",
                "Verify whether the application service is running.",
                "Check backend and database connectivity.",
                "Restart the application only after user approval."
            ]

        else:

            actions = [
                "Collect additional system information.",
                "Review incident logs.",
                "Investigate the issue manually."
            ]

        print("\nSUGGESTED REMEDIATION ACTIONS")
        print("--------------------------------")

        for index, action in enumerate(actions, 1):
            print(f"{index}. {action}")

        print("\nNo system changes have been executed.")
        print("Human approval will be required for future actions.")

    except FileNotFoundError:
        print("\nIncident evidence file not found!")

    except Exception as error:
        print("\nRemediation error:", error)


if __name__ == "__main__":
    generate_remediation()
