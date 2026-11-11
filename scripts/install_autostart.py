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

MINIMUM_PYTHON = (3, 11)
MINIMUM_NODE_MAJOR = 20
ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
START_SCRIPT = ROOT / "scripts" / "start.py"
VENV = BACKEND / ".venv"
VENV_PYTHON = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
PYTHON: str
NPM: str


def run(command: list[str], cwd: Path | None = None) -> None:
    print("+", " ".join(command))
    subprocess.run(command, cwd=cwd, check=True)


def command_output(command: list[str]) -> str | None:
    try:
        return subprocess.check_output(command, text=True, stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def version_at_least(version: tuple[int, ...], minimum: tuple[int, ...]) -> bool:
    return version >= minimum


def find_python() -> str | None:
    candidates = [sys.executable, "python3.12", "python3.11", "python3"]
    if os.name == "nt":
        candidates.extend(["py", "python"])
    for candidate in candidates:
        executable = shutil.which(candidate) or candidate
        output = command_output([executable, "--version"])
        if not output:
            continue
        version = tuple(int(value) for value in output.removeprefix("Python ").split(".")[:3])
        if version_at_least(version, MINIMUM_PYTHON):
            return executable
    return None


def find_npm() -> str | None:
    executable = shutil.which("npm.cmd" if os.name == "nt" else "npm")
    node = shutil.which("node.exe" if os.name == "nt" else "node")
    if not executable or not node:
        return None
    output = command_output([node, "--version"])
    if not output:
        return None
    major = int(output.removeprefix("v").split(".", 1)[0])
    return executable if major >= MINIMUM_NODE_MAJOR else None


def install_prerequisites() -> None:
    operating_system = platform.system()
    if operating_system == "Darwin":
        if not shutil.which("brew"):
            raise SystemExit(
                "Homebrew est requis pour installer Python et Node automatiquement. "
                "Installez-le depuis https://brew.sh puis relancez ce script."
            )
        run(["brew", "install", "python@3.12", "node@20"])
    elif operating_system == "Windows":
        if not shutil.which("winget"):
            raise SystemExit(
                "winget est requis pour installer Python et Node automatiquement. "
                "Installez App Installer puis relancez ce script."
            )
        run(["winget", "install", "--exact", "--id", "Python.Python.3.12", "--accept-package-agreements", "--accept-source-agreements"])
        run(["winget", "install", "--exact", "--id", "OpenJS.NodeJS.LTS", "--accept-package-agreements", "--accept-source-agreements"])
    elif operating_system == "Linux":
        if shutil.which("apt-get"):
            run(["sudo", "apt-get", "update"])
            run(["sudo", "apt-get", "install", "--yes", "python3.11", "python3.11-venv", "nodejs", "npm"])
        elif shutil.which("dnf"):
            run(["sudo", "dnf", "install", "--assumeyes", "python3.11", "nodejs"])
        elif shutil.which("pacman"):
            run(["sudo", "pacman", "--sync", "--noconfirm", "python", "nodejs", "npm"])
        else:
            raise SystemExit(
                "Gestionnaire de paquets Linux non pris en charge. "
                "Installez Python 3.11+ et Node.js 20+ puis relancez ce script."
            )
    else:
        raise SystemExit(f"Système non pris en charge : {operating_system}")


def resolve_prerequisites() -> None:
    global PYTHON, NPM
    PYTHON = find_python() or ""
    NPM = find_npm() or ""
    if PYTHON and NPM:
        return
    print("Installation de Python 3.11+ et Node.js 20+…")
    install_prerequisites()
    PYTHON = find_python() or ""
    NPM = find_npm() or ""
    if not PYTHON or not NPM:
        raise SystemExit(
            "Python 3.11+ et Node.js 20+ doivent être disponibles dans le PATH. "
            "Ouvrez un nouveau terminal puis relancez ce script."
        )


def startup_path() -> str:
    return f"{Path(NPM).parent}{os.pathsep}/usr/local/bin{os.pathsep}/usr/bin{os.pathsep}/bin"


def install_dependencies_and_build() -> None:
    run([PYTHON, "-m", "venv", str(VENV)])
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
ExecStart={PYTHON} {START_SCRIPT}
Restart=on-failure
RestartSec=5

[Install]
WantedBy=default.target
""",
        encoding="utf-8",
    )
    run(["systemctl", "--user", "daemon-reload"])
    run(["systemctl", "--user", "enable", "alocine.service"])
    run(["systemctl", "--user", "restart", "alocine.service"])


def configure_macos() -> None:
    agent_dir = Path.home() / "Library" / "LaunchAgents"
    agent_dir.mkdir(parents=True, exist_ok=True)
    plist = agent_dir / "com.alocine.local.plist"
    plist.write_text(
        f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>com.alocine.local</string>
  <key>ProgramArguments</key><array><string>{escape(PYTHON)}</string><string>{escape(str(START_SCRIPT))}</string></array>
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
    command = f'"{PYTHON}" "{START_SCRIPT}"'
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
    resolve_prerequisites()
    install_dependencies_and_build()
    configure_autostart()
    print("Alocine est installé sur http://localhost:9000 et démarrera automatiquement à votre prochaine ouverture de session.")
