"""
Project Runner: Intelligent Cisco Network Automation & Predictive Platform
Launches Uvicorn server, mock simulator, and opens dashboard in default browser.
"""

import os
import sys
import time
import webbrowser
import threading
import subprocess
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
os.chdir(BASE_DIR)


def open_browser():
    """Opens browser after server starts."""
    time.sleep(2.5)
    url = "http://127.0.0.1:8000"
    print(f"\n[*] Opening web dashboard at {url} ...")
    webbrowser.open(url)


def main():
    print("=" * 79)
    print("  Intelligent Cisco Network Automation & Predictive Failure Detection Platform")
    print("  Topology Simulator, Config Automation & Health Analytics")
    print("=" * 79)

    venv_python = BASE_DIR / ".venv" / "Scripts" / "python.exe"
    if not venv_python.exists():
        # Fallback to sys.executable
        venv_python = Path(sys.executable)

    threading.Thread(target=open_browser, daemon=True).start()

    cmd = [
        str(venv_python), "-m", "uvicorn",
        "backend.app.main:app",
        "--host", "0.0.0.0",
        "--port", "8000",
        "--reload"
    ]

    print(f"[*] Starting server on 0.0.0.0:8000 ...")
    print("[*] Press Ctrl+C to stop.\n")
    try:
        subprocess.run(cmd)
    except KeyboardInterrupt:
        print("\n[*] Server shutdown cleanly.")


if __name__ == "__main__":
    main()
