"""Start the local API, wait until it is healthy, open Bob, and stop the API on exit."""

import os
import socket
import sys
import threading
import time

import httpx2
import uvicorn

os.environ["PUBLIC_MODE"] = "0"  # Bob on this laptop never needs the public keys.

from app.main import app
from bob import run_bob

HOST = "127.0.0.1"
START_SECONDS = 20


def start_api() -> tuple[uvicorn.Server, threading.Thread, str]:
    # Port 0 lets Windows pick a free port, so another program cannot block Bob.
    listener = socket.socket()
    listener.bind((HOST, 0))
    url = f"http://{HOST}:{listener.getsockname()[1]}"
    # Only critical logs: an error trace must never show what the user typed.
    server = uvicorn.Server(uvicorn.Config(app, log_level="critical", access_log=False, timeout_graceful_shutdown=1))
    thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
    thread.start()
    return server, thread, url


def wait_until_healthy(url: str) -> bool:
    deadline = time.monotonic() + START_SECONDS
    with httpx2.Client(trust_env=False, timeout=2) as client:
        while time.monotonic() < deadline:
            try:
                if client.get(f"{url}/v1/health").status_code == 200:
                    return True
            except httpx2.HTTPError:
                pass
            time.sleep(0.1)
    return False


def stop_api(server: uvicorn.Server, thread: threading.Thread) -> None:
    server.should_exit = True
    thread.join(timeout=5)


def main() -> int:
    server, thread, url = start_api()
    try:
        if not wait_until_healthy(url):
            print("The local API did not start. In an emergency, call 112.")
            return 1
        print("Bob is running at the bottom right. Right-click Bob and choose Quit to stop.")
        return run_bob(url)
    finally:
        stop_api(server, thread)


if __name__ == "__main__":
    sys.exit(main())
