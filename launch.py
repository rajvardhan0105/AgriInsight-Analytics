"""Cross-platform launcher for AgriInsight Analytics.

Initializes the SQLite database, avoids port collisions (e.g., if port 8501 is used
by another Streamlit app), starts Streamlit, waits for health readiness, and opens
the dashboard automatically in the default web browser.
"""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def find_existing_agriinsight_port() -> int | None:
    """Detect if AgriInsight Analytics is already running from this project directory."""
    try:
        import psutil
    except ImportError:
        return None

    target_dir = str(BASE_DIR.resolve()).lower()
    for proc in psutil.process_iter(["cmdline"]):
        try:
            cmd = proc.info.get("cmdline") or []
            joined = " ".join(cmd).lower()
            if "streamlit" in joined and "app.py" in joined:
                if str(Path(proc.cwd()).resolve()).lower() == target_dir:
                    for idx, token in enumerate(cmd):
                        if token == "--server.port" and idx + 1 < len(cmd):
                            return int(cmd[idx + 1])
                    return 8501
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess, ValueError):
            continue
    return None


def find_free_port(start_port: int = 8508, end_port: int = 8540) -> int:
    """Return the first available localhost TCP port in [start_port, end_port]."""
    for port in range(start_port, end_port + 1):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(0.25)
            if sock.connect_ex(("127.0.0.1", port)) != 0:
                return port
    raise RuntimeError(f"No free ports found between {start_port} and {end_port}.")


def wait_for_health(port: int, timeout_seconds: float = 25.0) -> bool:
    """Poll Streamlit health endpoint until it responds with HTTP 200."""
    deadline = time.time() + timeout_seconds
    url = f"http://127.0.0.1:{port}/_stcore/health"
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1.5) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            time.sleep(0.35)
    return False


def open_browser_url(url: str) -> None:
    """Open URL in the user's default browser reliably on Windows/macOS/Linux."""
    try:
        if os.name == "nt":
            os.startfile(url)  # type: ignore[attr-defined]
            return
    except Exception:
        pass
    webbrowser.open(url, new=2)


def main() -> int:
    os.chdir(BASE_DIR)
    if str(BASE_DIR) not in sys.path:
        sys.path.insert(0, str(BASE_DIR))

    from src.database.seed import ensure_seeded_database

    print("Checking AgriInsight Analytics database...")
    if ensure_seeded_database():
        print("Initialized and seeded SQLite benchmark datasets.")

    existing_port = find_existing_agriinsight_port()
    if existing_port is not None:
        url = f"http://localhost:{existing_port}"
        print(f"AgriInsight Analytics is already running at {url}. Opening browser...")
        open_browser_url(url)
        return 0

    port = find_free_port(8508, 8540)
    url = f"http://localhost:{port}"
    print(f"Starting AgriInsight Analytics server at {url} ...")
    print("Keep this window open while using the dashboard. Press Ctrl+C to stop.\n")

    cmd = [
        sys.executable,
        "-m",
        "streamlit",
        "run",
        "app.py",
        "--server.port",
        str(port),
        "--server.headless",
        "true",
        "--server.fileWatcherType",
        "none",
    ]
    proc = subprocess.Popen(cmd, cwd=str(BASE_DIR))

    try:
        if wait_for_health(port, timeout_seconds=25.0):
            print(f"Server is live! Opening {url} ...")
            open_browser_url(url)
        else:
            print(f"Server took longer than expected; try opening {url} manually.")
        return proc.wait()
    except KeyboardInterrupt:
        print("\nStopping AgriInsight Analytics server...")
        proc.terminate()
        proc.wait(timeout=5)
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
