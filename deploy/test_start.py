"""Check the user-facing ZIP entry point without installing any system packages."""
import os
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


class LauncherTests(unittest.TestCase):
    def test_shell_syntax_and_no_install_for_help(self):
        with TemporaryDirectory(prefix="홈 경로 ") as home:
            for path in ("start.sh", "research_assistant/start.sh", "research_assistant/codex-local"):
                subprocess.run(["bash", "-n", ROOT / path], check=True)
                res = subprocess.run(["bash", ROOT / path, "--help"], cwd=home,
                                     env={**os.environ, "HOME": home}, capture_output=True, check=True)
                self.assertIn(b"--", res.stdout)
            self.assertEqual(list(Path(home).iterdir()), [])

    def test_unknown_or_conflicting_modes_do_nothing(self):
        with TemporaryDirectory(prefix="홈 경로 ") as home:
            for args in (["--typo"], ["--cli", "--lite"], ["--brief", "--stop"]):
                res = subprocess.run(["bash", ROOT / "start.sh", *args], cwd=home,
                                     env={**os.environ, "HOME": home}, capture_output=True, check=False)
                self.assertNotEqual(res.returncode, 0)
            self.assertEqual(list(Path(home).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
