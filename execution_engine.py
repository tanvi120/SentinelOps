
import json
import psutil
from datetime import datetime

APPROVAL_FILE = "approval_records.jsonl"
EXECUTION_FILE = "execution_records.jsonl"

def identify_memory_usage():

    print("\nCollecting memory-consuming processes...")

    processes = []

    for process in psutil.process_iter(
        ["pid", "name", "memory_percent"]
    ):
        try:
            info = process.info

            processes.append({
                "pid": info["pid"],
                "name": info["name"],
                "memory_percent": round(
                    info["memory_percent"] or 0, 2
                )
            })

        except (
            psutil.NoSuchProcess,
            psutil.AccessDenied,
            psutil.ZombieProcess
        ):
            continue

    processes.sort(
        key=lambda x: x["memory_percent"],
        reverse=True
    )

    print("\nTOP 5 MEMORY-CONSUMING PROCESSES")

    for process in processes[:5]:
        print(
            f"{process['name']} | "
            f"PID: {process['pid']} | "
            f"RAM: {process['memory_percent']}%"
        )

    return "Diagnostic completed successfully"

def execute_action(action):

    # Only this read-only diagnostic action is implemented.
    if action == "Identify applications consuming high memory":
        return identify_memory_usage()

    return (
        "Skipped: No safe automated operation implemented. "
        "Manual intervention required."
    )

def run_execution_engine():

    print("\n================================")
    print(" SENTINELOPS EXECUTION ENGINE")
    print("================================")

    try:
        with open(
            APPROVAL_FILE,
            "r",
            encoding="utf-8"
        ) as file:

            records = [
                json.loads(line)
                for line in file
                if line.strip()
            ]

        if not records:
            print("\nNo approval records found.")
            return

        results = []

        for record in records:

            action = record["action"]
            decision = record["decision"]

            print("\nAction:", action)
            print("Approval:", decision)

            if decision != "APPROVED":
                status = "REJECTED - NOT EXECUTED"
                details = "Action was rejected by the user."

            else:
                details = execute_action(action)

                if details.startswith("Diagnostic completed"):
                    status = "EXECUTED"
                else:
                    status = "SKIPPED - MANUAL INTERVENTION"

            result = {
                "action": action,
                "approval": decision,
                "execution_status": status,
                "details": details,
                "timestamp": datetime.now().astimezone().isoformat()
            }

            results.append(result)

            print("Execution Status:", status)
            print("Details:", details)

        with open(
            EXECUTION_FILE,
            "a",
            encoding="utf-8"
        ) as file:

            for result in results:
                file.write(json.dumps(result) + "\n")

        print("\n================================")
        print(" EXECUTION SUMMARY")
        print("================================")

        print("Total actions:", len(results))
        print(
            "Executed:",
            sum(r["execution_status"] == "EXECUTED" for r in results)
        )
        print(
            "Rejected:",
            sum("REJECTED" in r["execution_status"] for r in results)
        )
        print(
            "Skipped:",
            sum("SKIPPED" in r["execution_status"] for r in results)
        )

        print("\nExecution records saved.")
        print("File:", EXECUTION_FILE)

    except FileNotFoundError:
        print("\nApproval records file not found!")

    except Exception as error:
        print("\nExecution error:", error)

if __name__ == "__main__":
    run_execution_engine()