
import json
from ai_engine import analyze_incident

EVIDENCE_FILE = "incident_evidence.jsonl"

def investigate_incidents():

    print("\n================================")
    print("   SENTINELOPS AI RCA ENGINE")
    print("================================")

    try:
        with open(EVIDENCE_FILE, "r", encoding="utf-8") as file:
            records = [
                json.loads(line)
                for line in file
                if line.strip()
            ]

        if not records:
            print("\nNo incident evidence found.")
            return

        # Investigate the latest recorded incident
        incident = records[-1]

        print("\nINCIDENT:", incident["incident_type"])
        print("SEVERITY:", incident["severity"])
        print("DETECTED AT:", incident["detected_at"])
        print("OBSERVED VALUE:", incident["observed_value"], "%")
        print("THRESHOLD:", incident["threshold"], "%")

        # Separate incident detection from evidence collection
        research = f"""
        OPERATING SYSTEM: Windows

        INCIDENT DETECTION TIME:
        {incident['detected_at']}

        EVIDENCE COLLECTION TIME:
        {incident['evidence']['captured_at']}

        IMPORTANT:
        The following system readings were captured approximately
        7 seconds after the incident was detected.
        They are not historical readings from the exact detection time.

        SYSTEM METRICS AT EVIDENCE COLLECTION:
        CPU: {incident['evidence']['cpu_usage']}%
        RAM: {incident['evidence']['ram_usage']}%
        DISK: {incident['evidence']['disk_usage']}%

        TOP RAM-CONSUMING PROCESSES:
        {json.dumps(incident['evidence']['top_ram_processes'], indent=4)}

        Do not claim that a process caused the incident
        without sufficient evidence.
        """

        incident_details = f"""
        Incident Type: {incident['incident_type']}
        Original Severity: {incident['severity']}
        Detection Time: {incident['detected_at']}
        Observed Value: {incident['observed_value']}%
        Alert Threshold: {incident['threshold']}%
        """

        print("\nEvidence loaded successfully.")
        print("\nSending incident evidence to Groq AI...")

        result = analyze_incident(
            incident_details,
            research
        )

        print("\n========== AI ROOT CAUSE ANALYSIS ==========")
        print(result)

    except FileNotFoundError:
        print("\nIncident evidence file not found!")

    except Exception as error:
        print("\nInvestigation failed:", error)

if __name__ == "__main__":
    investigate_incidents()