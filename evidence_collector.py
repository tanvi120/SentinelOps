
import psutil
import platform

from datetime import datetime


def collect_system_evidence():

    print("\nCollecting system evidence...")

    cpu_usage = psutil.cpu_percent(interval=1)

    memory = psutil.virtual_memory()
    ram_usage = memory.percent

    # Use the current operating system's root disk
    disk_path = "C:\\" if platform.system() == "Windows" else "/"

    disk = psutil.disk_usage(disk_path)
    disk_usage = disk.percent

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

    top_processes = sorted(
        processes,
        key=lambda item: item["memory_percent"],
        reverse=True
    )[:5]

    evidence = {
        "captured_at": datetime.now().astimezone().isoformat(),
        "operating_system": platform.system(),
        "cpu_usage": cpu_usage,
        "ram_usage": ram_usage,
        "disk_usage": disk_usage,
        "top_ram_processes": top_processes
    }

    return evidence


if __name__ == "__main__":

    import json

    evidence = collect_system_evidence()

    with open(
        "incident_evidence.json",
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(evidence, file, indent=4)

    print("\nSYSTEM EVIDENCE")

    for key, value in evidence.items():
        print(f"{key}: {value}")

    print("\nEvidence successfully saved!")
