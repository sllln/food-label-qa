"""Start the whole application with one command:   python run.py

Starts the FastAPI service (src/api/) and the Streamlit UI (app/app.py), waits
until both answer, then opens the UI in the browser. Press Ctrl+C to stop both.
Run it from the repository root with the virtual environment activated.
"""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path
from urllib.parse import urlparse

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
UI_PORT = 8501
STARTUP_TIMEOUT_S = 60


def port_in_use(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(1)
        return s.connect_ex((host, port)) == 0


def wait_until_up(url: str, process: subprocess.Popen, name: str) -> None:
    """Poll `url` until it answers 200. Exit if the process dies or it takes too long."""
    deadline = time.monotonic() + STARTUP_TIMEOUT_S
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise SystemExit(f"[run.py] The {name} stopped while starting (see the messages above).")
        try:
            if requests.get(url, timeout=2).status_code == 200:
                return
        except requests.RequestException:
            pass
        time.sleep(0.5)
    raise SystemExit(f"[run.py] The {name} did not start within {STARTUP_TIMEOUT_S} seconds.")


def stop(processes: list[subprocess.Popen]) -> None:
    for p in processes:
        if p.poll() is None:
            p.terminate()
    for p in processes:
        try:
            p.wait(timeout=10)
        except subprocess.TimeoutExpired:
            p.kill()


def main() -> None:
    load_dotenv(ROOT / ".env")
    api_url = urlparse(os.getenv("API_URL", "http://127.0.0.1:8000"))
    api_host, api_port = api_url.hostname or "127.0.0.1", api_url.port or 8000
    if api_host not in ("127.0.0.1", "localhost"):
        raise SystemExit(f"[run.py] API_URL in .env must point to this computer, not {api_host}.")

    for name, port in (("API", api_port), ("UI", UI_PORT)):
        if port_in_use("127.0.0.1", port):
            raise SystemExit(f"[run.py] Port {port} ({name}) is already in use. Is the app "
                             "already running in another terminal? Stop it first (Ctrl+C).")

    processes: list[subprocess.Popen] = []
    try:
        # sys.executable = the Python of the activated virtual environment.
        api = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "src.api.main:app",
             "--host", api_host, "--port", str(api_port)],
            cwd=ROOT,
        )
        processes.append(api)
        wait_until_up(f"http://{api_host}:{api_port}/health", api, "API")

        # headless: no first-run e-mail question from Streamlit; we open the browser ourselves.
        ui = subprocess.Popen(
            [sys.executable, "-m", "streamlit", "run", "app/app.py",
             "--server.port", str(UI_PORT), "--server.headless", "true"],
            cwd=ROOT,
        )
        processes.append(ui)
        wait_until_up(f"http://localhost:{UI_PORT}/_stcore/health", ui, "UI")

        ui_url = f"http://localhost:{UI_PORT}"
        print(f"\n[run.py] Ready: {ui_url}  (API: http://{api_host}:{api_port}/docs)")
        print("[run.py] Press Ctrl+C to stop.\n")
        webbrowser.open(ui_url)

        while all(p.poll() is None for p in processes):  # until one of them stops
            time.sleep(1)
        print("[run.py] One part of the app stopped; stopping the other part.")
    except KeyboardInterrupt:
        print("\n[run.py] Stopping...")
    finally:
        stop(processes)


if __name__ == "__main__":
    main()
