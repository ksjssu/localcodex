"""Exercise runtime installation and interrupted downloads with no network access."""
import hashlib
import io
import os
import subprocess
import tarfile
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

if __package__:
    from . import runtime
else:
    import runtime


class RuntimeTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(prefix="runtime test ")
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.prefix = self.home / ".local/share/signal-lab"
        environment = patch.dict(os.environ, HOME=str(self.home), PATH="/usr/bin:/bin")
        environment.start()
        self.addCleanup(environment.stop)
        self.partial = self.home / "test.part"
        archive = io.BytesIO()
        with tarfile.open(fileobj=archive, mode="w:gz") as bundle:
            member = tarfile.TarInfo("bin/ollama")
            script = b'#!/bin/sh\necho "Warning: client version is 0.40.26" >&2\n'
            member.size = len(script)
            member.mode = 0o755
            bundle.addfile(member, io.BytesIO(script))
        self.archive = archive.getvalue()
        self.release = runtime.Release("ollama", "0.40.26", (0, 30, 0), "https://example.invalid/",
                                       len(self.archive), hashlib.sha256(self.archive).hexdigest())

    def test_fresh_package_then_offline_reuse(self):
        self.prefix.mkdir(parents=True)
        cached = self.prefix / "ollama-0.40.26.tar.part"
        cached.write_bytes(self.archive)
        with patch.object(runtime.shutil, "which", return_value=None):
            local = runtime.ensure(self.release)
            self.assertTrue(local.is_symlink())
            self.assertTrue(runtime.compatible(local, self.release))
            self.assertFalse(cached.exists())
            with patch.object(runtime, "download", side_effect=AssertionError("network access")):
                self.assertEqual(runtime.ensure(self.release), local)

    def test_reuse_compatible_system_ollama(self):
        binary = self.home / "system ollama"
        binary.write_text('#!/bin/sh\necho "ollama version is 0.32.0"\n')
        binary.chmod(0o700)
        with patch.object(runtime.shutil, "which", return_value=str(binary)):
            self.assertEqual(runtime.ensure(self.release), binary)
        self.assertFalse(self.prefix.exists())
        binary.write_text('#!/bin/sh\necho "ollama version is 0.2.32"\n')
        self.assertFalse(runtime.compatible(binary, self.release))

    def test_catalog_support_required(self):
        binary = self.home / "codex"
        binary.write_text('#!/bin/sh\necho "codex-cli 0.179.0"\n')
        binary.chmod(0o700)
        self.assertFalse(runtime.compatible(binary, runtime.RELEASES["codex"]))
        binary.write_text('#!/bin/sh\nif [ "$1" = "--version" ]; then echo "codex-cli 0.179.0"; '
                          'else echo "in model_catalog_json" >&2; exit 1; fi\n')
        self.assertTrue(runtime.compatible(binary, runtime.RELEASES["codex"]))

    def test_resume_after_interruption(self):
        self.partial.write_bytes(self.archive[:20])

        def resume(cmd, **kwargs):
            self.assertEqual(cmd[cmd.index("--continue-at") + 1], "-")
            self.assertEqual(self.partial.read_bytes(), self.archive[:20])
            self.partial.write_bytes(self.archive)
            return subprocess.CompletedProcess(cmd, 0)

        with (patch.object(runtime.subprocess, "run", return_value=subprocess.CompletedProcess([], 28)),
              self.assertRaisesRegex(RuntimeError, "다운로드 실패")):
            runtime.download(self.release, self.partial)
        with patch.object(runtime.subprocess, "run", side_effect=resume):
            runtime.download(self.release, self.partial)
        self.assertEqual(self.partial.read_bytes(), self.archive)

    def test_mismatch_is_rejected_before_extraction(self):
        def broken(cmd, **kwargs):
            self.partial.write_bytes(b"!" * len(self.archive))
            return subprocess.CompletedProcess(cmd, 0)

        with (patch.object(runtime.subprocess, "run", side_effect=broken),
              self.assertRaisesRegex(RuntimeError, "SHA-256")):
            runtime.download(self.release, self.partial)
        self.assertFalse(self.partial.exists())

    def test_existing_files_and_symlinks_are_protected(self):
        existing = self.prefix / "bin/ollama"
        existing.parent.mkdir(parents=True)
        existing.write_text("keep")
        with (patch.object(runtime.shutil, "which", return_value=None),
              self.assertRaisesRegex(RuntimeError, "기존 파일")):
            runtime.ensure(self.release)
        self.partial.symlink_to(existing)
        with self.assertRaisesRegex(RuntimeError, "경로"):
            runtime.download(self.release, self.partial)
        self.assertEqual(existing.read_text(), "keep")


if __name__ == "__main__":
    unittest.main()
