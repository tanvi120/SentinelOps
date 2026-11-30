
import psutil
import time


def get_top_memory_processes(limit=5):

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

        except (psutil.NoSuchProcess,
                psutil.AccessDenied,
                psutil.ZombieProcess):
            continue

    return sorted(
        processes,
        key=lambda x: x["memory_percent"],
        reverse=True
    )[:limit]


def get_top_cpu_processes(limit=5):

    processes_to_check = []

    for process in psutil.process_iter(["pid", "name"]):
        try:
            info = process.info

            if info["pid"] == 0:
                continue

            if info["name"] == "System Idle Process":
                continue

            process.cpu_percent(interval=None)
            processes_to_check.append(process)

        except (psutil.NoSuchProcess,
                psutil.AccessDenied,
                psutil.ZombieProcess):
            continue

    time.sleep(1)

    processes = []

    for process in processes_to_check:
        try:
            cpu_usage = process.cpu_percent(interval=None)

            processes.append({
                "pid": process.pid,
                "name": process.name(),
                "cpu_percent": round(cpu_usage, 2)
            })

        except (psutil.NoSuchProcess,
                psutil.AccessDenied,
                psutil.ZombieProcess):
            continue

    return sorted(
        processes,
        key=lambda x: x["cpu_percent"],
        reverse=True
    )[:limit]


if __name__ == "__main__":

    print("\n================================")
    print(" SENTINELOPS PROCESS INVESTIGATION")
    print("================================")

    print("\nTOP 5 RAM-CONSUMING PROCESSES")

    for process in get_top_memory_processes():
        print(
            f"PID: {process['pid']} | "
            f"Process: {process['name']} | "
            f"RAM: {process['memory_percent']}%"
        )

    print("\nTOP 5 CPU-CONSUMING PROCESSES")

    for process in get_top_cpu_processes():
        print(
            f"PID: {process['pid']} | "
            f"Process: {process['name']} | "
            f"CPU: {process['cpu_percent']}%"
        )
