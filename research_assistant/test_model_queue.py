import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import model_queue as queue


class QueueTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        change = patch.object(queue, "ROOT", self.root)
        change.start()
        self.addCleanup(change.stop)

    def test_reserved_space(self):
        with patch.object(queue.model_options, "inventory", return_value={"models": []}), \
                patch.object(queue.shutil, "disk_usage", return_value=SimpleNamespace(free=8_000_000_000)), \
                patch.object(queue, "pull") as pull:
            self.assertEqual(queue.install(["qwen3.5:9b"]), 1)
            self.assertEqual(queue.status()["models"][0]["state"], "space")
            pull.assert_not_called()

    def test_download_retry_and_validate(self):
        with patch.object(queue.model_options, "inventory", return_value={"models": []}), \
                patch.object(queue.shutil, "disk_usage", return_value=SimpleNamespace(free=30_000_000_000)), \
                patch.object(queue.time, "sleep"), patch.object(queue, "pull", side_effect=[OSError(), None]) as pull, \
                patch.object(queue.model_options, "resolve") as resolve, patch("model_bench.run") as bench:
            self.assertEqual(queue.install(["gemma4:12b"]), 0)
            self.assertEqual(pull.call_count, 2)
            resolve.assert_called_once_with("gemma4:12b")
            bench.assert_called_once_with("gemma4:12b")

    def test_incomplete_pulls_never_show_ready(self):
        queue.write("queue.json", {"qwen3.5:9b": {"state": "pulling", "updated": 1}})
        with patch.object(queue.model_options, "inventory", return_value={"models": []}):
            self.assertEqual(queue.status()["models"][0]["state"], "paused")
        with patch.object(queue, "HTTPConnection") as client:
            res = client.return_value.getresponse.return_value
            res.status = 200
            res.__iter__.return_value = [json.dumps({"status": "pulling"}).encode()]
            with self.assertRaises(RuntimeError):
                queue.pull("qwen3.5:9b", lambda *_: None)
