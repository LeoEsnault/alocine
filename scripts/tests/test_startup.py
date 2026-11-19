import hashlib
import io
import json
import os
import plistlib
import shutil
import subprocess
import tempfile
import tarfile
import unittest
from pathlib import Path
from unittest.mock import Mock, call, patch

from scripts import install_autostart as installer


class StartupTests(unittest.TestCase):
    @unittest.skipIf(os.name == "nt", "Lanceur POSIX uniquement")
    def test_shell_bootstraps_python_and_forwards_update(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ("dirname",):
                (root / name).symlink_to(shutil.which(name))
            for name, script in {
                "apt-get": "#!/bin/sh\nexit 0\n",
                "uname": "#!/bin/sh\necho Linux\n",
                "sudo": """#!/bin/sh
echo "$*" >> "$TEST_BIN/sudo.log"
if [ "$3" = install ]; then
    printf '#!/bin/sh\\nif [ "$1" = "-c" ]; then exit 0; fi\\necho "EXEC:$*"\\n' > "$TEST_BIN/python3"
    chmod +x "$TEST_BIN/python3"
fi
""",
                "chmod": f"#!/bin/sh\nexec {shutil.which('chmod')} \"$@\"\n",
            }.items():
                file = root / name
                file.write_text(script)
                file.chmod(0o755)
            result = subprocess.run(
                [str(installer.ROOT / "scripts" / "update.sh")],
                env={"PATH": str(root), "TEST_BIN": str(root)},
                text=True, capture_output=True, check=True,
            )
            self.assertIn("install_autostart.py --update", result.stdout)
            commands = (root / "sudo.log").read_text().splitlines()
            self.assertEqual(commands, ["-A apt-get update", "-A apt-get install --yes python3 python3-venv"])

    def test_node_version_matches_vite_requirements(self):
        for version in ("v20.19.0", "v22.12.0", "v24.0.0"):
            self.assertTrue(installer.supported_node(version), version)
        for version in ("v20.18.9", "v21.7.0", "v22.11.0", "invalid"):
            self.assertFalse(installer.supported_node(version), version)

    @unittest.skipIf(os.name == "nt", "Chemins systemd POSIX uniquement")
    def test_linux_service_starts_installer_and_handles_spaces(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(Path, "home", return_value=Path(directory)), patch.object(
                installer, "ROOT", Path('/tmp/alocine 100%')
            ), patch.object(
                installer, "INSTALLER", Path('/tmp/alocine 100%/scripts/install_autostart.py')
            ), patch.object(installer, "run") as run:
                installer.configure_linux("/opt/node 22/bin/node", "abc")
            service = Path(directory) / ".config/systemd/user/alocine.service"
            content = service.read_text()
            self.assertNotIn("WorkingDirectory=", content)
            self.assertIn('"/tmp/alocine 100%%/scripts/install_autostart.py" "--run"', content)
            self.assertIn('"--node" "/opt/node 22/bin/node" "--generation" "abc"', content)
            self.assertIn("Type=notify", content)
            self.assertEqual(run.call_args_list, [
                call(["systemctl", "--user", "daemon-reload"]),
                call(["systemctl", "--user", "enable", "alocine.service"]),
                call(["systemctl", "--user", "restart", "alocine.service"]),
                call(["systemctl", "--user", "is-enabled", "--quiet", "alocine.service"]),
                call(["systemctl", "--user", "is-active", "--quiet", "alocine.service"]),
            ])

    @unittest.skipUnless(shutil.which("systemd-analyze") and os.name != "nt", "systemd indisponible")
    def test_linux_unit_has_valid_systemd_syntax(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(Path, "home", return_value=Path(directory)), patch.object(installer, "run"):
                installer.configure_linux("/usr/bin/node", "abc")
            service = Path(directory) / ".config/systemd/user/alocine.service"
            subprocess.run(
                ["systemd-analyze", "--user", "verify", str(service)],
                check=True, capture_output=True, text=True,
            )

    def test_macos_agent_is_enabled_and_started(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(Path, "home", return_value=Path(directory)), patch.object(
                installer.os, "getuid", return_value=123, create=True
            ), patch.object(installer.subprocess, "run", return_value=Mock(returncode=1)), patch.object(
                installer, "run"
            ) as run:
                installer.configure_macos("/path with spaces/node", "abc")
            plist = Path(directory) / "Library/LaunchAgents/com.alocine.local.plist"
            with plist.open("rb") as file:
                agent = plistlib.load(file)
            self.assertEqual(agent["ProgramArguments"][-4:], ["--node", "/path with spaces/node", "--generation", "abc"])
            self.assertTrue(agent["RunAtLoad"])
            self.assertIn(call(["launchctl", "enable", "gui/123/com.alocine.local"]), run.call_args_list)
            self.assertIn(call(["launchctl", "bootstrap", "gui/123", str(plist)]), run.call_args_list)

    def test_windows_task_uses_installer_and_checks_enabled(self):
        with patch.object(installer.shutil, "which", return_value=r"C:\Windows\powershell.exe"), patch.object(
            installer, "run"
        ) as run:
            installer.configure_windows(r"C:\Program Files\nodejs\node.exe", "abc")
        create = next(args.args[0] for args in run.call_args_list if args.args[0][:2] == ["schtasks", "/Create"])
        self.assertIn("install_autostart.py", create[create.index("/TR") + 1])
        self.assertIn("--generation abc", create[create.index("/TR") + 1])
        self.assertIn(call(["schtasks", "/Run", "/TN", "Alocine"]), run.call_args_list)
        self.assertIn("$task.Settings.Enabled", run.call_args_list[-1].args[0][-1])

    def test_setup_checks_build_restarts_and_verifies_new_generation(self):
        with patch.object(installer, "ensure_node", return_value=("/opt/node", "/opt/npm.js")), patch.object(
            installer, "install_dependencies_and_build"
        ) as build, patch.object(installer, "configure_autostart") as configure, patch.object(
            installer, "wait_until_ready"
        ) as ready, patch.object(installer.secrets, "token_hex", return_value="new-token"), patch.object(
            installer.platform, "system", return_value="Linux"
        ), patch.object(installer, "run") as run, patch.dict(os.environ):
            installer.setup(update=True)
        build.assert_called_once_with("/opt/node", "/opt/npm.js")
        configure.assert_called_once_with("/opt/node", "new-token")
        ready.assert_called_once_with(generation="new-token")
        run.assert_called_once_with(["systemctl", "--user", "is-active", "--quiet", "alocine.service"])

    def test_readiness_does_not_accept_old_instance(self):
        with tempfile.TemporaryDirectory() as directory:
            marker = Path(directory) / "ready.json"
            marker.write_text(json.dumps({"generation": "old"}))
            with patch.object(installer, "READY_FILE", marker), patch.object(
                installer, "READY_TIMEOUT", 1
            ), patch.object(installer, "endpoints_ready", return_value=True), patch.object(
                installer.time, "sleep"
            ), patch.object(installer.time, "monotonic", side_effect=[0, 0, 2]):
                with self.assertRaisesRegex(RuntimeError, "n'a pas répondu"):
                    installer.wait_until_ready(generation="new")

    def test_process_failure_stops_the_other_child(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            python = root / "python"
            python.touch()
            vite = root / "node_modules/vite/bin/vite.js"
            vite.parent.mkdir(parents=True)
            vite.touch()
            dist = root / "dist"
            dist.mkdir()
            (dist / "index.html").touch()
            api = Mock()
            api.poll.return_value = None
            web = Mock()
            web.poll.return_value = None
            with patch.object(installer, "FRONTEND", root), patch.object(installer, "VENV_PYTHON", python), patch.object(
                installer, "ensure_ports_free"
            ), patch.object(installer.signal, "signal"), patch.object(
                installer.subprocess, "Popen", side_effect=[api, web]
            ), patch.object(installer, "wait_until_ready", side_effect=RuntimeError("échec")):
                with self.assertRaisesRegex(RuntimeError, "échec"):
                    installer.run_application("/node", "token")
            api.terminate.assert_called_once()
            web.terminate.assert_called_once()
            api.wait.assert_called_once_with(timeout=10)

    def test_python_packages_installed_only_when_needed(self):
        with tempfile.TemporaryDirectory() as directory:
            python = Path(directory) / "python"
            python.touch()
            with patch.object(installer, "VENV_PYTHON", python), patch.object(
                installer.subprocess, "run", return_value=Mock(returncode=0)
            ), patch.object(installer, "output", return_value='{"install": []}'), patch.object(
                installer, "run"
            ) as run:
                installer.ensure_python_dependencies()
            self.assertEqual(run.call_args_list, [call([str(python), "-m", "pip", "check"], installer.BACKEND)])

    def test_missing_python_package_is_installed(self):
        with tempfile.TemporaryDirectory() as directory:
            python = Path(directory) / "python"
            python.touch()
            with patch.object(installer, "VENV_PYTHON", python), patch.object(
                installer.subprocess, "run", return_value=Mock(returncode=0)
            ), patch.object(installer, "output", return_value='{"install": [{"name": "httpx"}]}'), patch.object(
                installer, "run"
            ) as run:
                installer.ensure_python_dependencies()
            self.assertEqual(run.call_args_list, [
                call([str(python), "-m", "pip", "install", "-r", "requirements.txt"], installer.BACKEND),
                call([str(python), "-m", "pip", "check"], installer.BACKEND),
            ])

    def test_linux_node_download_is_checked_and_installed(self):
        data = io.BytesIO()
        with tarfile.open(fileobj=data, mode="w:gz") as archive:
            content = b"node"
            info = tarfile.TarInfo(f"node-v{installer.NODE_VERSION}-linux-x64/bin/node")
            info.size = len(content)
            info.mode = 0o755
            archive.addfile(info, io.BytesIO(content))
        payload = data.getvalue()
        archive_name = f"node-v{installer.NODE_VERSION}-linux-x64.tar.gz"
        checksums = f"{hashlib.sha256(payload).hexdigest()}  {archive_name}\n".encode()
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory) / "node"
            with patch.object(installer, "NODE_HOME", home), patch.object(
                installer.platform, "machine", return_value="x86_64"
            ), patch.object(
                installer.urllib.request, "urlopen",
                side_effect=[io.BytesIO(checksums), io.BytesIO(payload)],
            ):
                installer.install_linux_node()
            self.assertEqual((home / "bin/node").read_bytes(), b"node")

    def test_linux_node_rejects_bad_checksum(self):
        archive_name = f"node-v{installer.NODE_VERSION}-linux-x64.tar.gz"
        checksums = f"{'0' * 64}  {archive_name}\n".encode()
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory) / "node"
            with patch.object(installer, "NODE_HOME", home), patch.object(
                installer.platform, "machine", return_value="x86_64"
            ), patch.object(
                installer.urllib.request, "urlopen",
                side_effect=[io.BytesIO(checksums), io.BytesIO(b"archive")],
            ):
                with self.assertRaisesRegex(SystemExit, "somme de contrôle"):
                    installer.install_linux_node()
            self.assertFalse(home.exists())

    def test_node_archive_rejects_paths_outside_destination(self):
        data = io.BytesIO()
        with tarfile.open(fileobj=data, mode="w:gz") as archive:
            info = tarfile.TarInfo("../outside")
            info.size = 3
            archive.addfile(info, io.BytesIO(b"bad"))
        data.seek(0)
        with tempfile.TemporaryDirectory() as directory, tarfile.open(fileobj=data, mode="r:gz") as archive:
            with self.assertRaises((ValueError, tarfile.TarError)):
                installer.extract_node_archive(archive, Path(directory))

    def test_npm_mismatch_requires_installation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "node_modules/pkg").mkdir(parents=True)
            (root / "package.json").write_text(json.dumps({"dependencies": {"pkg": "1"}}))
            (root / "package-lock.json").write_text(json.dumps({"packages": {
                "": {"dependencies": {"pkg": "1"}},
                "node_modules/pkg": {"version": "1.0.0", "integrity": "sha512-test"},
            }}))
            (root / "node_modules/.package-lock.json").write_text(json.dumps({"packages": {
                "node_modules/pkg": {"version": "1.0.0", "integrity": "sha512-test"},
            }}))
            package = root / "node_modules/pkg/package.json"
            package.write_text('{"version":"1.0.0"}')
            with patch.object(installer, "FRONTEND", root), patch.object(
                installer.subprocess, "run", return_value=Mock(returncode=0)
            ):
                self.assertTrue(installer.node_dependencies_match("/node", "/npm"))
                package.write_text('{"version":"2.0.0"}')
                self.assertFalse(installer.node_dependencies_match("/node", "/npm"))

    def test_missing_node_deps_are_installed_before_build(self):
        with patch.object(installer, "ensure_python_dependencies"), patch.object(
            installer, "node_dependencies_match", side_effect=[False, True]
        ), patch.object(installer, "run") as run:
            installer.install_dependencies_and_build("/node", "/npm")
        self.assertEqual(run.call_args_list, [
            call(["/node", "/npm", "ci"], installer.FRONTEND),
            call(["/node", "/npm", "run", "build"], installer.FRONTEND),
        ])


if __name__ == "__main__":
    unittest.main()
