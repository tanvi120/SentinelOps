
import time

LOG_FILE = "sentinelops.log"

def detect_incidents():

    print("\n================================")
    print("   SENTINELOPS INCIDENT ENGINE")
    print("================================")

    try:
        with open(LOG_FILE, "r") as file:
            logs = file.readlines()

        incidents_found = 0

        for log in logs:

            if "APPLICATION FAILURE" in log:
                print("\n[CRITICAL] Application Failure Detected")
                print(log.strip())
                incidents_found += 1

            elif "High CPU Usage" in log:
                print("\n[WARNING] High CPU Usage Detected")
                print(log.strip())
                incidents_found += 1

            elif "High RAM Usage" in log:
                print("\n[WARNING] High RAM Usage Detected")
                print(log.strip())
                incidents_found += 1

            elif "Low Disk Space" in log:
                print("\n[WARNING] Low Disk Space Detected")
                print(log.strip())
                incidents_found += 1

        if incidents_found == 0:
            print("\nNo incidents detected.")

        print(f"\nTotal incidents found: {incidents_found}")

    except FileNotFoundError:
        print("Log file not found!")

while True:
    detect_incidents()
    time.sleep(10)
