#!/usr/bin/env python3
"""Install, update and run Alocine through the user's startup manager."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import plistlib
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
INSTALLER = Path(__file__).resolve()
VENV = BACKEND / ".venv"
VENV_PYTHON = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
NODE_VERSION = "22.22.0"
NODE_HOME = ROOT / ".tools" / f"node-v{NODE_VERSION}"
SERVICE = "alocine.service"
MAC_LABEL = "com.alocine.local"
WINDOWS_TASK = "Alocine"
READY_TIMEOUT = 60
READY_FILE = ROOT / ".tools" / "alocine-ready.json"


def run(command: list[str], cwd: Path | None = None) -> None:
    print("+", subprocess.list2cmdline(command), flush=True)
    subprocess.run(command, cwd=cwd, check=True)


def output(command: list[str], cwd: Path | None = None) -> str:
    return subprocess.check_output(command, cwd=cwd, text=True, stderr=subprocess.PIPE).strip()


def supported_node(version: str) -> bool:
    try:
        major, minor = (int(value) for value in version.removeprefix("v").split(".")[:2])
    except (ValueError, TypeError):
        return False
    return (major == 20 and minor >= 19) or (major == 22 and minor >= 12) or major > 22


def find_node() -> tuple[str, str] | None:
    candidates = []
    node_name = "node.exe" if os.name == "nt" else "node"
    if found := shutil.which(node_name):
        candidates.append(Path(found))
    if os.name == "nt":
        candidates.append(Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "nodejs" / node_name)
    else:
        candidates.append(NODE_HOME / "bin" / node_name)
        if platform.system() == "Darwin" and shutil.which("brew"):
            result = subprocess.run(
                ["brew", "--prefix", "node@22"], capture_output=True, text=True, check=False
            )
            if result.returncode == 0:
                candidates.append(Path(result.stdout.strip()) / "bin" / node_name)
    for node in candidates:
        if not node.is_file():
            continue
        try:
            version = output([str(node), "--version"])
        except (OSError, subprocess.CalledProcessError):
            continue
        npm_cli = node.parent.parent / "lib" / "node_modules" / "npm" / "bin" / "npm-cli.js"
        if os.name == "nt":
            npm_cli = node.parent / "node_modules" / "npm" / "bin" / "npm-cli.js"
        if supported_node(version) and npm_cli.is_file():
            return str(node), str(npm_cli)
    return None


def extract_node_archive(package: tarfile.TarFile, destination: Path) -> None:
    if hasattr(tarfile, "data_filter"):
        package.extractall(destination, filter="data")
        return
    root = destination.resolve()
    for member in package:
        target = (root / member.name).resolve()
        if not target.is_relative_to(root) or not (
            member.isfile() or member.isdir() or member.issym() or member.islnk()
        ):
            raise ValueError(f"Entrée d'archive Node.js invalide : {member.name}")
        if member.issym() or member.islnk():
            link = Path(member.linkname)
            link_target = ((target.parent if member.issym() else root) / link).resolve()
            if link.is_absolute() or not link_target.is_relative_to(root):
                raise ValueError(f"Lien d'archive Node.js invalide : {member.name}")
        member.mode &= 0o777
        package.extract(member, destination)


def install_linux_node() -> None:
    architecture = {"x86_64": "x64", "amd64": "x64", "aarch64": "arm64", "arm64": "arm64"}.get(
        platform.machine().lower()
    )
    if architecture is None:
        raise SystemExit("Architecture non prise en charge pour installer Node.js automatiquement.")
    archive = f"node-v{NODE_VERSION}-linux-{architecture}.tar.gz"
    base_url = f"https://nodejs.org/dist/v{NODE_VERSION}"
    with tempfile.TemporaryDirectory() as directory:
        temporary = Path(directory)
        with urllib.request.urlopen(f"{base_url}/SHASUMS256.txt", timeout=60) as response:
            checksums = response.read().decode("utf-8")
        expected = next(
            (line.split()[0] for line in checksums.splitlines() if line.split()[-1:] == [archive]),
            None,
        )
        if expected is None:
            raise SystemExit("Somme de contrôle Node.js introuvable.")
        archive_path = temporary / archive
        with urllib.request.urlopen(f"{base_url}/{archive}", timeout=120) as response, archive_path.open("wb") as downloaded:
            shutil.copyfileobj(response, downloaded)
        with archive_path.open("rb") as downloaded:
            digest = hashlib.file_digest(downloaded, "sha256").hexdigest()
        if digest != expected:
            raise SystemExit("La somme de contrôle de Node.js ne correspond pas.")
        with tarfile.open(archive_path, "r:gz") as package:
            extract_node_archive(package, temporary)
        extracted = temporary / f"node-v{NODE_VERSION}-linux-{architecture}"
        if not (extracted / "bin" / "node").is_file():
            raise SystemExit("Archive Node.js invalide.")
        NODE_HOME.parent.mkdir(parents=True, exist_ok=True)
        if NODE_HOME.exists():
            backup = NODE_HOME.with_name(f"{NODE_HOME.name}-invalide-{secrets.token_hex(4)}")
            NODE_HOME.rename(backup)
            print(f"Ancienne installation Node.js conservée dans {backup}.", flush=True)
        shutil.move(str(extracted), str(NODE_HOME))


def ensure_node() -> tuple[str, str]:
    if found := find_node():
        return found
    system = platform.system()
    print("Installation de Node.js 22 et npm…", flush=True)
    if system == "Linux":
        install_linux_node()
    elif system == "Darwin":
        if not shutil.which("brew"):
            raise SystemExit("Homebrew est nécessaire pour installer Node.js : https://brew.sh")
        run(["brew", "install", "node@22"])
    elif system == "Windows":
        if not shutil.which("winget"):
            raise SystemExit("winget est nécessaire pour installer Node.js (App Installer).")
        run(["winget", "install", "--exact", "--id", "OpenJS.NodeJS.LTS", "--accept-package-agreements", "--accept-source-agreements"])
    else:
        raise SystemExit(f"Système non pris en charge : {system}")
    found = find_node()
    if not found:
        raise SystemExit("Node.js ou npm reste introuvable ou incompatible après l'installation.")
    return found


def ensure_python_dependencies() -> None:
    if not VENV_PYTHON.is_file():
        command = [sys.executable, "-m", "venv", str(VENV)]
        print("+", subprocess.list2cmdline(command), flush=True)
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        if result.returncode:
            print(result.stderr or result.stdout, file=sys.stderr, flush=True)
            if platform.system() == "Linux" and shutil.which("apt-get") and (
                "ensurepip" in (result.stdout + result.stderr).lower()
                or "no module named venv" in (result.stdout + result.stderr).lower()
            ):
                version = f"{sys.version_info.major}.{sys.version_info.minor}"
                run(["sudo", "-A", "apt-get", "install", "--yes", f"python{version}-venv"])
                run(command)
            else:
                raise subprocess.CalledProcessError(result.returncode, command)
    python = str(VENV_PYTHON)
    try:
        version_check = subprocess.run(
            [python, "-c", "import sys; sys.exit(sys.version_info < (3, 11))"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
        )
        needs_repair = version_check.returncode != 0
    except OSError:
        needs_repair = True
    if needs_repair:
        print("Réparation de l'environnement Python incompatible…", flush=True)
        run([sys.executable, "-m", "venv", "--upgrade", str(VENV)])
    pip_check = subprocess.run(
        [python, "-m", "pip", "--version"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
    )
    if pip_check.returncode:
        print("Installation de pip dans l'environnement Python…", flush=True)
        run([python, "-m", "ensurepip", "--upgrade"])
    try:
        report = json.loads(output([
            python, "-m", "pip", "install", "--dry-run", "--quiet",
            "--disable-pip-version-check", "--report", "-", "-r", "requirements.txt",
        ], BACKEND))
    except subprocess.CalledProcessError as exc:
        raise SystemExit(f"Impossible de vérifier les dépendances Python : {exc.stderr}") from exc
    if report["install"]:
        run([python, "-m", "pip", "install", "-r", "requirements.txt"], BACKEND)
    run([python, "-m", "pip", "check"], BACKEND)


def node_dependencies_match(node: str, npm_cli: str) -> bool:
    installed_lock = FRONTEND / "node_modules" / ".package-lock.json"
    try:
        lock = json.loads((FRONTEND / "package-lock.json").read_text(encoding="utf-8"))
        manifest = json.loads((FRONTEND / "package.json").read_text(encoding="utf-8"))
        installed = json.loads(installed_lock.read_text(encoding="utf-8"))
        if any(
            lock["packages"][""].get(key, {}) != manifest.get(key, {})
            for key in ("dependencies", "devDependencies", "optionalDependencies")
        ):
            return False
        for path, entry in installed["packages"].items():
            expected = lock["packages"].get(path)
            package = json.loads((FRONTEND / path / "package.json").read_text(encoding="utf-8"))
            if not expected or any(entry.get(key) != expected.get(key) for key in ("version", "integrity")):
                return False
            if package.get("version") != entry.get("version"):
                return False
    except (OSError, ValueError, KeyError, TypeError):
        return False
    check = subprocess.run(
        [node, npm_cli, "ls", "--all", "--omit=optional"],
        cwd=FRONTEND, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
    )
    if check.returncode:
        return False
    probe = subprocess.run(
        [node, "--input-type=module", "-e", "await import('vite'); await import('rolldown')"],
        cwd=FRONTEND, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
    )
    return probe.returncode == 0


def install_dependencies_and_build(node: str, npm_cli: str) -> None:
    ensure_python_dependencies()
    if not node_dependencies_match(node, npm_cli):
        print("Installation des dépendances npm manquantes ou différentes du verrou…", flush=True)
        run([node, npm_cli, "ci"], FRONTEND)
        if not node_dependencies_match(node, npm_cli):
            raise SystemExit("Les dépendances npm restent incohérentes après installation.")
    else:
        print("Dépendances npm déjà à jour.", flush=True)
    run([node, npm_cli, "run", "build"], FRONTEND)


def systemd_quote(value: str) -> str:
    return '"' + value.replace("%", "%%").replace("\\", "\\\\").replace('"', '\\"') + '"'


def configure_linux(node: str, generation: str) -> None:
    service_dir = Path.home() / ".config" / "systemd" / "user"
    service_dir.mkdir(parents=True, exist_ok=True)
    service = service_dir / SERVICE
    args = " ".join(systemd_quote(part) for part in (
        sys.executable, str(INSTALLER), "--run", "--node", node, "--generation", generation
    ))
    service.write_text(
        f"""[Unit]
Description=Alocine local

[Service]
Type=notify
NotifyAccess=main
TimeoutStartSec=90
ExecStart={args}
Restart=on-failure
RestartSec=5

[Install]
WantedBy=default.target
""",
        encoding="utf-8",
    )
    run(["systemctl", "--user", "daemon-reload"])
    run(["systemctl", "--user", "enable", SERVICE])
    run(["systemctl", "--user", "restart", SERVICE])
    run(["systemctl", "--user", "is-enabled", "--quiet", SERVICE])
    run(["systemctl", "--user", "is-active", "--quiet", SERVICE])


def configure_macos(node: str, generation: str) -> None:
    agent_dir = Path.home() / "Library" / "LaunchAgents"
    agent_dir.mkdir(parents=True, exist_ok=True)
    plist = agent_dir / f"{MAC_LABEL}.plist"
    domain = f"gui/{os.getuid()}"
    run(["launchctl", "print", domain])
    existing = subprocess.run(
        ["launchctl", "print", f"{domain}/{MAC_LABEL}"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
    )
    if existing.returncode == 0:
        run(["launchctl", "bootout", f"{domain}/{MAC_LABEL}"])
    with plist.open("wb") as file:
        plistlib.dump({
            "Label": MAC_LABEL,
            "ProgramArguments": [sys.executable, str(INSTALLER), "--run", "--node", node, "--generation", generation],
            "WorkingDirectory": str(ROOT),
            "RunAtLoad": True,
            "KeepAlive": True,
        }, file)
    run(["launchctl", "enable", f"{domain}/{MAC_LABEL}"])
    run(["launchctl", "bootstrap", domain, str(plist)])
    run(["launchctl", "print", f"{domain}/{MAC_LABEL}"])


def configure_windows(node: str, generation: str) -> None:
    powershell = shutil.which("powershell.exe")
    if not powershell:
        raise SystemExit("PowerShell est nécessaire pour configurer le démarrage automatique.")
    run([powershell, "-NoProfile", "-NonInteractive", "-Command",
         "$ErrorActionPreference='Stop'; $task=Get-ScheduledTask -TaskName 'Alocine' -ErrorAction SilentlyContinue; "
         "if ($task -and $task.State -eq 'Running') { Stop-ScheduledTask -TaskName 'Alocine'; "
         "for ($i=0; $i -lt 30 -and (Get-ScheduledTask -TaskName 'Alocine').State -eq 'Running'; $i++) "
         "{ Start-Sleep -Seconds 1 }; if ((Get-ScheduledTask -TaskName 'Alocine').State -eq 'Running') { exit 1 } }"])
    command = subprocess.list2cmdline([
        sys.executable, str(INSTALLER), "--run", "--node", node, "--generation", generation
    ])
    run(["schtasks", "/Create", "/TN", WINDOWS_TASK, "/SC", "ONLOGON", "/TR", command, "/F"])
    run(["schtasks", "/Run", "/TN", WINDOWS_TASK])
    run([powershell, "-NoProfile", "-NonInteractive", "-Command",
         "$ErrorActionPreference='Stop'; $task=Get-ScheduledTask -TaskName 'Alocine'; "
         "if (-not $task.Settings.Enabled -or -not $task.Triggers.Enabled) { exit 1 }"])


def configure_autostart(node: str, generation: str) -> None:
    system = platform.system()
    if system == "Linux":
        configure_linux(node, generation)
    elif system == "Darwin":
        configure_macos(node, generation)
    elif system == "Windows":
        configure_windows(node, generation)
    else:
        raise SystemExit(f"Système non pris en charge : {system}")


def endpoints_ready() -> bool:
    try:
        with urllib.request.urlopen("http://127.0.0.1:8091/api/health", timeout=2) as response:
            if json.load(response).get("status") != "ok":
                return False
        with urllib.request.urlopen("http://127.0.0.1:9000/", timeout=2) as response:
            return response.status == 200 and b'id="root"' in response.read()
    except (OSError, ValueError, urllib.error.URLError):
        return False


def wait_until_ready(
    processes: list[subprocess.Popen] | None = None, *, generation: str | None = None
) -> None:
    deadline = time.monotonic() + READY_TIMEOUT
    while time.monotonic() < deadline:
        if processes and any(process.poll() is not None for process in processes):
            raise RuntimeError("Un processus Alocine s'est arrêté pendant le démarrage.")
        marker_matches = True
        if generation is not None:
            try:
                marker_matches = json.loads(READY_FILE.read_text(encoding="utf-8"))["generation"] == generation
            except (OSError, ValueError, KeyError, TypeError):
                marker_matches = False
        if marker_matches and endpoints_ready():
            return
        time.sleep(0.5)
    raise RuntimeError("L'application n'a pas répondu sur les ports 9000 et 8091.")


def notify_systemd_ready() -> None:
    address = os.environ.get("NOTIFY_SOCKET")
    if not address:
        return
    if address.startswith("@"):
        address = "\0" + address[1:]
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as notifier:
        notifier.connect(address)
        notifier.sendall(b"READY=1")


def ensure_ports_free() -> None:
    for host, port in (("127.0.0.1", 8091), ("0.0.0.0", 9000)):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
            try:
                listener.bind((host, port))
            except OSError as exc:
                raise RuntimeError(f"Le port {port} est déjà utilisé.") from exc


def run_application(node: str, generation: str) -> None:
    vite = FRONTEND / "node_modules" / "vite" / "bin" / "vite.js"
    if not VENV_PYTHON.is_file() or not vite.is_file() or not (FRONTEND / "dist" / "index.html").is_file():
        raise SystemExit("Installation incomplète : relancez l'installateur.")
    ensure_ports_free()
    processes: list[subprocess.Popen] = []

    def stop(_signum, _frame):
        raise SystemExit(0)

    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)
    try:
        processes.append(subprocess.Popen(
            [str(VENV_PYTHON), "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8091"],
            cwd=BACKEND,
        ))
        processes.append(subprocess.Popen(
            [node, str(vite), "preview", "--host", "0.0.0.0", "--port", "9000", "--strictPort"],
            cwd=FRONTEND,
        ))
        wait_until_ready(processes)
        READY_FILE.parent.mkdir(parents=True, exist_ok=True)
        temporary_marker = READY_FILE.with_name(f"{READY_FILE.name}.{os.getpid()}")
        temporary_marker.write_text(json.dumps({"generation": generation, "pid": os.getpid()}), encoding="utf-8")
        temporary_marker.replace(READY_FILE)
        notify_systemd_ready()
        print("Alocine est prêt : http://localhost:9000", flush=True)
        while all(process.poll() is None for process in processes):
            time.sleep(0.5)
        raise SystemExit("Un processus Alocine s'est arrêté ; le gestionnaire de démarrage va le relancer.")
    finally:
        for process in processes:
            if process.poll() is None:
                process.terminate()
        for process in processes:
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def setup(*, update: bool = False) -> None:
    if sys.version_info < (3, 11):
        raise SystemExit("Python 3.11 ou supérieur est requis. Utilisez le lanceur d'installation.")
    node, npm_cli = ensure_node()
    os.environ["PATH"] = str(Path(node).parent) + os.pathsep + os.environ.get("PATH", "")
    install_dependencies_and_build(node, npm_cli)
    generation = secrets.token_hex(16)
    configure_autostart(node, generation)
    wait_until_ready(generation=generation)
    if platform.system() == "Windows":
        run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
             "$ErrorActionPreference='Stop'; if ((Get-ScheduledTask -TaskName 'Alocine').State -ne 'Running') { exit 1 }"])
    elif platform.system() == "Linux":
        run(["systemctl", "--user", "is-active", "--quiet", SERVICE])
    else:
        run(["launchctl", "print", f"gui/{os.getuid()}/{MAC_LABEL}"])
    action = "mis à jour" if update else "installé"
    print(f"Alocine est {action}, lancé sur http://localhost:9000 et configuré au démarrage de session.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Installer, mettre à jour ou exécuter Alocine.")
    parser.add_argument("--run", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--node", help=argparse.SUPPRESS)
    parser.add_argument("--generation", help=argparse.SUPPRESS)
    parser.add_argument("--update", action="store_true", help="Vérifier et mettre à jour l'installation locale.")
    args = parser.parse_args()
    if args.run:
        if not args.node or not args.generation or args.update:
            parser.error("--run nécessite --node et --generation, et exclut --update")
        run_application(args.node, args.generation)
    else:
        if args.node or args.generation:
            parser.error("--node et --generation sont réservés au démarrage automatique")
        setup(update=args.update)


if __name__ == "__main__":
    main()
