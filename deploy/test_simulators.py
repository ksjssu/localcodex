"""Bootstrap safety, offline reuse and local compiler compatibility."""
import io
import os
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

if __package__:
    from . import simulators
else:
    import simulators

with patch.object(sys, "path", [str(simulators.APP.parent), str(simulators.APP), *sys.path]):
    from research_assistant import ns3_runner


class SimulatorsTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(prefix="Signal Lab 새 사용자 ")
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.base = self.home / simulators.DATA
        override = patch.dict(os.environ, HOME=str(self.home))
        override.start()
        self.addCleanup(override.stop)

    def test_download_mismatch_rolls_back_before_extraction(self):
        def corrupt(*args):
            self.assertEqual(args[0], "curl")
            args[-2].write_bytes(b"invalid archive")

        with patch.object(simulators, "run", corrupt), self.assertRaisesRegex(ValueError, "SHA-256"):
            simulators.prepare("the-one", simulators.install_one)
        self.assertEqual(list(self.base.iterdir()), [])

    def test_existing_installation_survives_failed_checks(self):
        dest = self.base / "ns3"
        dest.mkdir(parents=True)
        marker = dest / "my-source.cc"
        marker.write_text("keep")
        install = Mock()
        with patch.object(simulators, "check", side_effect=RuntimeError), self.assertRaises(RuntimeError):
            simulators.prepare("ns3", install)
        self.assertEqual(marker.read_text(), "keep")
        install.assert_not_called()

    def test_staged_publish_and_repeat_offline(self):
        def install(home, target):
            self.assertNotEqual(home, self.home)
            (target / "verified").write_text("ok")

        installer = Mock(side_effect=install)
        with patch.object(simulators, "check") as check:
            simulators.prepare("ns3", installer)
            simulators.prepare("ns3", installer)
        installer.assert_called_once()
        self.assertEqual([c.args[3] for c in check.call_args_list], [True, False])
        self.assertEqual((self.base / "ns3/verified").read_text(), "ok")

    def test_unrelated_link_is_preserved(self):
        self.base.mkdir(parents=True)
        link = self.base / "the-one"
        link.symlink_to(self.home)
        with self.assertRaisesRegex(ValueError, "링크"):
            simulators.prepare("the-one", Mock())
        self.assertTrue(link.is_symlink())

    def test_partial_failure_still_attempts_other_component(self):
        with patch.object(simulators, "prepare", side_effect=[ValueError("bad"), "ok"]) as prepare, \
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(simulators.main(), 1)
        self.assertEqual([call.args[0] for call in prepare.call_args_list], ["the-one", "ns3"])

    def test_different_compiler_never_whitelists_existing_executable(self):
        dest = self.home / "failover"

        def compile_source(args, cwd, env, timeout):
            self.assertEqual(args[0], "g++")
            self.assertEqual((cwd / "failover.cc").read_bytes(), ns3_runner.SOURCE.read_bytes())
            (cwd / "failover").write_bytes(b"different toolchain")
            return 0, ""

        with patch.object(ns3_runner, "EXE", dest), patch.object(ns3_runner, "command", compile_source):
            with TemporaryDirectory(dir=self.home) as scratch:
                artifact = ns3_runner._executable(Path(scratch), True)
                self.assertEqual(artifact.parent, Path(scratch))
                self.assertFalse(dest.exists())
            self.assertFalse(artifact.exists())
            dest.write_bytes(b"different toolchain")
            with self.assertRaises(RuntimeError):
                ns3_runner._executable(self.home, True)
