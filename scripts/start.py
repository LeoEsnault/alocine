#!/usr/bin/env python3
"""Run the local API and the built frontend until this process is stopped."""

from __future__ import annotations

import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
VENV_PYTHON = BACKEND / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def main() -> None:
    if not VENV_PYTHON.exists():
        raise SystemExit("Installation absente. Exécutez d'abord : python scripts/install_autostart.py")
    if not (FRONTEND / "dist" / "index.html").is_file():
        raise SystemExit("Frontend non construit. Exécutez d'abord : python scripts/install_autostart.py")

    npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
    if not npm:
        raise SystemExit("npm introuvable. Exécutez d'abord : python scripts/install_autostart.py")
    print("Démarrage : http://localhost:9000 (API : http://localhost:8091)", flush=True)
    processes = [
        subprocess.Popen(
            [str(VENV_PYTHON), "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8091"],
            cwd=BACKEND,
        ),
        subprocess.Popen([npm, "run", "serve"], cwd=FRONTEND),
    ]

    def stop_processes() -> None:
        for process in processes:
            if process.poll() is None:
                process.terminate()
        for process in processes:
            process.wait()

    def handle_signal(*_: object) -> None:
        stop_processes()
        raise SystemExit()

    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)
    try:
        while all(process.poll() is None for process in processes):
            time.sleep(0.5)
        exit_code = next(process.returncode for process in processes if process.returncode is not None)
    finally:
        stop_processes()
    raise SystemExit(exit_code)


if __name__ == "__main__":
    main()
