import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, call, patch

from scripts import install_autostart, start


class StartupTests(unittest.TestCase):
    def test_start_requires_built_frontend(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(start, "FRONTEND", Path(directory)), patch.object(
                start.VENV_PYTHON.__class__, "exists", return_value=True
            ):
                with self.assertRaisesRegex(SystemExit, "Frontend non construit"):
                    start.main()

    def test_start_uses_local_api_and_built_frontend(self):
        with tempfile.TemporaryDirectory() as directory:
            frontend = Path(directory)
            (frontend / "dist").mkdir()
            (frontend / "dist" / "index.html").touch()
            process = Mock(returncode=0)
            process.poll.return_value = 0
            with patch.object(start, "FRONTEND", frontend), patch.object(
                start.VENV_PYTHON.__class__, "exists", return_value=True
            ), patch.object(start.shutil, "which", return_value="/usr/bin/npm"), patch.object(
                start.subprocess, "Popen", return_value=process
            ) as popen, patch.object(start.signal, "signal"):
                with self.assertRaises(SystemExit) as result:
                    start.main()
            self.assertEqual(result.exception.code, 0)
            self.assertEqual(popen.call_count, 2)
            self.assertEqual(
                popen.call_args_list[0],
                call(
                    [str(start.VENV_PYTHON), "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8091"],
                    cwd=start.BACKEND,
                ),
            )
            self.assertEqual(popen.call_args_list[1], call(["/usr/bin/npm", "run", "serve"], cwd=frontend))

    def test_linux_install_enables_and_restarts_service(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(Path, "home", return_value=Path(directory)), patch.object(
                install_autostart, "PYTHON", "/usr/bin/python3", create=True
            ), patch.object(
                install_autostart, "NPM", "/usr/bin/npm", create=True
            ), patch.object(install_autostart, "run") as run:
                install_autostart.configure_linux()
            service = Path(directory) / ".config/systemd/user/alocine.service"
            self.assertIn(f"ExecStart=/usr/bin/python3 {install_autostart.START_SCRIPT}", service.read_text())
            self.assertEqual(run.call_args_list, [
                call(["systemctl", "--user", "daemon-reload"]),
                call(["systemctl", "--user", "enable", "alocine.service"]),
                call(["systemctl", "--user", "restart", "alocine.service"]),
            ])


if __name__ == "__main__":
    unittest.main()
