
import re

from ai_engine import analyze_incident

def get_original_severity(incident):
    """
    Extract the original severity from incident details.
    """

    match = re.search(
        r"Original Severity\s*:\s*([A-Za-z]+)",
        incident,
        re.IGNORECASE
    )

    if match:
        return match.group(1).upper()

    return None

def investigate_incident(incident, evidence, incident_id):
    """
    Investigate an incident and validate the AI response.
    """

    if not incident:
        return {
            "status": "error",
            "message": "Incident details are missing."
        }

    if not incident_id:
        return {
            "status": "error",
            "message": "Incident ID is missing."
        }

    original_severity = get_original_severity(incident)

    if not original_severity:
        return {
            "status": "error",
            "message": "Original incident severity is missing."
        }

    if not evidence:
        evidence = "No system evidence available."

    try:
        result = analyze_incident(
            incident=incident,
            research=evidence,
            incident_id=incident_id
        )

        if result.get("status") != "success":
            return result

        data = result.get("data", {})

        # Validate incident ID
        if data.get("incident_id") != incident_id:
            return {
                "status": "failed",
                "message": "AI returned an incorrect incident ID."
            }

        # Validate original severity
        ai_severity = str(data.get("severity", "")).upper()

        if ai_severity != original_severity:
            return {
                "status": "failed",
                "message": "AI changed the original incident severity."
            }

        return {
            "status": "success",
            "data": data,
            "validation": {
                "incident_id_verified": True,
                "severity_verified": True
            }
        }

    except Exception:
        return {
            "status": "failed",
            "message": "Incident investigation or validation failed."
        }