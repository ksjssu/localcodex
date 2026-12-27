"""Catalog regression tests without a live Ollama or a paid account."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import local_catalog as picker


class LocalCatalogTests(unittest.TestCase):
    def test_bootstrap_pulls_once_then_reuses_and_refuses_remote(self):
        tag = {"name": picker.DEFAULT_MODEL}
        local = {"models": [tag]}
        show = {"capabilities": ["tools"]}
        remote = {"models": [dict(tag, remote_host="cloud")]}
        responses = [{"models": []}, local, show, local, local, show, remote, ConnectionRefusedError()]
        with tempfile.TemporaryDirectory() as tmp, patch.object(picker, "request", side_effect=responses), \
                patch.object(picker.subprocess, "run") as pull, patch("sys.stdout"):
            picker.prepare_default(Path(tmp))
            picker.prepare_default(Path(tmp))
            with self.assertRaises(ValueError):
                picker.prepare_default(Path(tmp))
            with self.assertRaises(ConnectionRefusedError):
                picker.prepare_default(Path(tmp))
            pull.assert_called_once_with(["ollama", "pull", picker.DEFAULT_MODEL], check=True)

    def test_selected_first_only_installed_local_tools(self):
        rows = [{"name": "other:small"}, {"name": "qwen3.5:4b"}, {"name": "other:small"},
                {"name": "only-text"}, {"name": "x-cloud"}, {"name": "proxy", "remote_host": "host"},
                {"name": "remote", "remote_model": "qwen"}, {"name": "hidden-at-show"}, {"name": "bad\ntag"}]
        queried = []

        def api(endpoint, data=None):
            if endpoint == "/api/tags":
                return {"models": rows}
            assert data
            name = data["model"]
            queried.append(name)
            if name == "only-text":
                return {"capabilities": ["completion"]}
            if name == "hidden-at-show":
                return {"capabilities": ["tools"], "remote_model": "other"}
            if name == "other:small":
                return {"capabilities": ["tools"], "model_info": {
                    "general.architecture": "tiny", "tiny.context_length": 8192}}
            return {"capabilities": ["tools", "thinking", "vision"]}

        with patch.object(picker, "request", api):
            models = picker.catalog(picker.DEFAULT_MODEL)["models"]
        self.assertEqual(queried, [picker.DEFAULT_MODEL, "other:small", "only-text", "hidden-at-show"])
        self.assertEqual([m["slug"] for m in models], [picker.DEFAULT_MODEL, "other:small"])
        self.assertTrue(all(m["visibility"] == "list" for m in models))
        self.assertEqual(models[0]["input_modalities"], ["text", "image"])
        self.assertEqual(models[1]["context_window"], 8192)
        self.assertEqual(models[1]["input_modalities"], ["text"])

    def test_fail_closed_and_preserve_existing_catalog(self):
        with tempfile.TemporaryDirectory(prefix="local models ") as tmp:
            path = Path(tmp) / "ollama-models.json"
            path.write_text("old")
            for show in ({"capabilities": []}, {"remote_host": "other", "capabilities": ["tools"]}):
                responses = [{"models": [{"name": "a"}]}, show]
                with patch.object(picker, "request", side_effect=responses), self.assertRaises(ValueError):
                    picker.write_catalog(path.parent, "a")
                self.assertEqual(path.read_text(), "old")
            with patch.object(picker, "request", return_value={"models": []}), self.assertRaises(ValueError):
                picker.write_catalog(path.parent, "uninstalled")

    def test_new_session_reflects_added_and_removed_models(self):
        with tempfile.TemporaryDirectory() as tmp:
            for other in ("first", "second"):
                with patch.object(picker, "request", side_effect=[
                    {"models": [{"name": "a"}, {"name": other}]},
                    {"capabilities": ["tools"]}, {"capabilities": ["tools"]}
                ]):
                    result = picker.write_catalog(Path(tmp), "a")
                names = [m["slug"] for m in json.loads(result.read_text())["models"]]
                self.assertEqual(names, ["a", other])
                self.assertEqual(result.stat().st_mode & 0o077, 0)

    def test_secondary_metadata_failure_does_not_hide_selected(self):
        with patch.object(picker, "request", side_effect=[
            {"models": [{"name": "a"}, {"name": "unavailable"}]}, {"capabilities": ["tools"]},
            TimeoutError()]), patch("sys.stderr"):
            rows = picker.catalog("a")["models"]
        self.assertEqual([m["slug"] for m in rows], ["a"])


if __name__ == "__main__":
    unittest.main()
