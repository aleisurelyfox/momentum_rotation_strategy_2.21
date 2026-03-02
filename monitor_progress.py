import os
import time

progress_file = "progress.txt"

def monitor():
    print("Monitoring progress...")
    while True:
        if os.path.exists(progress_file):
            with open(progress_file, "r", encoding="utf-8") as f:
                print(f"\rCurrent Progress: {f.read().strip()}", end="")
        else:
            print("\rWaiting for progress updates...", end="")
        time.sleep(10)

if __name__ == "__main__":
    monitor()
