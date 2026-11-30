
import os
import json

from dotenv import load_dotenv
from groq import Groq

from schemas.rca import RCAResponse

load_dotenv()

api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    raise ValueError("Groq API key not found in .env")

client = Groq(api_key=api_key)


def analyze_incident(incident, research, incident_id):

    prompt = f"""
You are SentinelOps, an evidence-based AI On-Call Engineer.

Analyze the incident using ONLY the information provided.

INCIDENT ID:
{incident_id}

INCIDENT DETAILS:
{incident}

SYSTEM EVIDENCE:
{research}

STRICT ACCURACY RULES:

1. Never invent CPU, RAM, disk or other thresholds.
2. Never invent system metrics, processes, logs or errors.
3. Only report thresholds explicitly provided in the input.
4. Separate confirmed evidence from possible causes.
5. Process information may have been collected after detection.
6. Never claim a process caused an incident without evidence.
7. The operating system is Windows.
8. Never recommend Linux-only commands.
9. If evidence is insufficient, clearly state that the root cause cannot be confirmed.
10. Never claim a fix has been executed.
11. Preserve the original incident severity.
12. Do not change WARNING to CRITICAL or vice versa.
13. Confidence must reflect the available evidence, not guesswork.
14. Do not treat high CPU usage alone as proof of a CPU-related incident.
15. Do not add information that is absent from the input.

Return ONLY valid JSON using exactly these fields:

{{
    "incident_id": "{incident_id}",
    "summary": "Short incident summary based on evidence",
    "failure_category": "Failure category supported by evidence",
    "severity": "Original incident severity",
    "confirmed_evidence": [],
    "probable_root_cause": "Explain the likely cause or state that it cannot be confirmed",
    "possible_causes": [],
    "confidence": 0.0,
    "evidence_references": [],
    "recommendations": [],
    "missing_information": [],
    "status": "completed"
}}

Do not include Markdown or text outside the JSON.
"""

    try:

        response = client.chat.completions.create(
            model="openai/gpt-oss-20b",
            messages=[
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.1,
            max_tokens=1200
        )

        if not response.choices:
            return {
                "status": "failed",
                "message": "Groq returned no response choices."
            }

        content = response.choices[0].message.content

        if not content or not content.strip():
            return {
                "status": "failed",
                "message": "Groq returned an empty response."
            }

        result = json.loads(content)

        validated_result = RCAResponse.model_validate(result)

        return {
            "status": "success",
            "data": validated_result.model_dump()
        }

    except json.JSONDecodeError:
        return {
            "status": "failed",
            "message": "Groq returned invalid JSON."
        }

    except Exception as error:
        print("Groq AI Error:", str(error))

        return {
            "status": "failed",
            "message": "AI investigation failed. Check the error logs."
        }


if __name__ == "__main__":

    incident = """
    Incident Type: High RAM Usage
    Original Severity: WARNING
    Observed RAM: 92.4%
    Threshold: 85%
    """

    research = """
    Operating System: Windows

    Evidence collected after incident detection:
    RAM: 92.4%
    CPU: 92.7%
    Disk: 38.7%
    """

    print("\n================================")
    print(" SENTINELOPS STRUCTURED AI TEST")
    print("================================")

    result = analyze_incident(
        incident=incident,
        research=research,
        incident_id="TEST-INCIDENT-001"
    )

    print(json.dumps(result, indent=4))
