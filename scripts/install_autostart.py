#!/usr/bin/env python3
"""Install dependencies, build the frontend, and configure per-user startup."""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
START_SCRIPT = ROOT / "scripts" / "start.py"
VENV = BACKEND / ".venv"
VENV_PYTHON = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
NPM = shutil.which("npm.cmd" if os.name == "nt" else "npm")


def run(command: list[str], cwd: Path | None = None) -> None:
    print("+", " ".join(command))
    subprocess.run(command, cwd=cwd, check=True)


def startup_path() -> str:
    if not NPM:
        raise SystemExit("npm est introuvable. Installez Node.js puis relancez ce script.")
    return f"{Path(NPM).parent}{os.pathsep}/usr/local/bin{os.pathsep}/usr/bin{os.pathsep}/bin"


def install_dependencies_and_build() -> None:
    if not NPM:
        raise SystemExit("npm est introuvable. Installez Node.js puis relancez ce script.")
    run([sys.executable, "-m", "venv", str(VENV)])
    run([str(VENV_PYTHON), "-m", "pip", "install", "--upgrade", "pip"])
    run([str(VENV_PYTHON), "-m", "pip", "install", "-r", "requirements.txt"], BACKEND)
    run([NPM, "ci"], FRONTEND)
    run([NPM, "run", "build"], FRONTEND)


def configure_linux() -> None:
    service_dir = Path.home() / ".config" / "systemd" / "user"
    service_dir.mkdir(parents=True, exist_ok=True)
    service = service_dir / "alocine.service"
    service.write_text(
        f"""[Unit]
Description=Alocine local

[Service]
Type=simple
WorkingDirectory={ROOT}
Environment=PATH={startup_path()}
ExecStart={sys.executable} {START_SCRIPT}
Restart=on-failure
RestartSec=5

[Install]
WantedBy=default.target
""",
        encoding="utf-8",
    )
    run(["systemctl", "--user", "daemon-reload"])
    run(["systemctl", "--user", "enable", "--now", "alocine.service"])


def configure_macos() -> None:
    agent_dir = Path.home() / "Library" / "LaunchAgents"
    agent_dir.mkdir(parents=True, exist_ok=True)
    plist = agent_dir / "com.alocine.local.plist"
    plist.write_text(
        f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>com.alocine.local</string>
  <key>ProgramArguments</key><array><string>{escape(sys.executable)}</string><string>{escape(str(START_SCRIPT))}</string></array>
  <key>WorkingDirectory</key><string>{escape(str(ROOT))}</string>
  <key>EnvironmentVariables</key><dict><key>PATH</key><string>{escape(startup_path())}</string></dict>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
</dict></plist>
""",
        encoding="utf-8",
    )
    subprocess.run(["launchctl", "bootout", f"gui/{os.getuid()}", str(plist)], check=False)
    run(["launchctl", "bootstrap", f"gui/{os.getuid()}", str(plist)])


def configure_windows() -> None:
    command = f'"{sys.executable}" "{START_SCRIPT}"'
    run(["schtasks", "/Create", "/TN", "Alocine", "/SC", "ONLOGON", "/TR", command, "/F"])
    run(["schtasks", "/Run", "/TN", "Alocine"])


def configure_autostart() -> None:
    operating_system = platform.system()
    if operating_system == "Linux":
        configure_linux()
    elif operating_system == "Darwin":
        configure_macos()
    elif operating_system == "Windows":
        configure_windows()
    else:
        raise SystemExit(f"Système non pris en charge : {operating_system}")


if __name__ == "__main__":
    install_dependencies_and_build()
    configure_autostart()
    print("Alocine est installé et démarrera automatiquement à votre prochaine ouverture de session.")
