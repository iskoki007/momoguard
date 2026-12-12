import time
import signal
import sys
import threading

from main import start_system, flask_server, thai_time
from line_notify import send_line_start


def shutdown_handler(signum, frame):
    print("MomoGuard STOPPING...", flush=True)

    now = thai_time().strftime("%d/%m/%Y %H:%M:%S")

    message = (
        "MomoGuard System Stopped\n"
        "Smoke & Fire Detection Offline\n"
        "Camera Detection Stopped\n"
        f"Time: {now}"
    )

    try:
        success = send_line_start(message)
        print("SHUTDOWN LINE SENT:", success, flush=True)
    except Exception as e:
        print("SHUTDOWN LINE ERROR:", e, flush=True)

    sys.exit(0)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, shutdown_handler)
    signal.signal(signal.SIGINT, shutdown_handler)

    start_system()

    threading.Thread(
        target=flask_server,
        daemon=True
    ).start()

    print("MomoGuard AUTO DETECTION STARTED", flush=True)

    while True:
        time.sleep(1)
