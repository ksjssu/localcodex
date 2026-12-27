import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import model_bench as bench


class BenchTests(unittest.TestCase):
    def test_requires_local_registration(self):
        with patch.object(bench.model_options, "inventory", return_value={"models": [{"name": "local"}]}), \
                patch.object(bench, "measure") as measure, self.assertRaises(ValueError):
            bench.run("not-installed")
        measure.assert_not_called()

    def test_measures_tool_arguments_and_sandbox(self):
        def chat(**kwargs):
            return {"message": kwargs, "eval_duration": 2_000_000_000, "eval_count": 100}
        tools = [{"function": {"name": "compare_delivery", "arguments": {"nodes": 37}}}]
        replies = [chat(content="다"), chat(tool_calls=tools), chat(content='{"source":"test"}'),
                   {"models": [{"name": "local", "size": 100, "size_vram": 72}]}]
        with patch.object(bench.model_options, "resolve", return_value={"tools": True, "thinking": True}), \
                patch.object(bench.assistant, "ollama", side_effect=replies) as api, \
                patch.object(bench.harness, "verify", return_value=[{"exit": 0, "output": "VERIFIED"}]) as verify:
            row = bench.measure("local")
        verify.assert_called_once_with(bench.TASK, "test", 10)
        self.assertTrue(row["tools"] and row["coding"] and row["korean"])
        self.assertEqual((row["gpu_pct"], row["cpu_pct"], row["tokens_per_second"]), (72, 28, 50))
        self.assertTrue(all(a.args[1]["think"] is False for a in api.call_args_list[:3]))

    def test_unsupported_and_malformed_output(self):
        replies = [{"message": {"content":"나"}}, {"message": {"content": "oops"}}, {"models": []}]
        with patch.object(bench.model_options, "resolve", return_value={"tools": False, "thinking": False}), \
                patch.object(bench.assistant, "ollama", side_effect=replies), \
                patch.object(bench.harness, "verify") as verify:
            row = bench.measure("local")
        verify.assert_not_called()
        self.assertFalse(row["coding"] or row["korean"])
        for key in ["tools", "tokens_per_second", "gpu_pct", "cpu_pct"]:
            self.assertIsNone(row[key])

    def test_replaces_matching_and_preserves_previous(self):
        with TemporaryDirectory() as tmp, patch.object(bench, "OUTPUT", Path(tmp) / "bench.json"), \
                patch.object(bench.model_options, "inventory", return_value={"models": [{"name": "local"}]}), \
                patch.object(bench, "measure", return_value={"model": "local", "coding": True, "korean": True,
                        "tools": None, "gpu_pct": None, "tokens_per_second": None, "seconds": 1}):
            bench.OUTPUT.write_text('{"results":[{"model":"other"},{"model":"local","coding":false}]}')
            bench.run("local")
            rows = json.loads(bench.OUTPUT.read_text())["results"]
            self.assertEqual(len(rows), 2)
            self.assertTrue(rows[1]["coding"])
            self.assertEqual(bench.OUTPUT.stat().st_mode & 0o777, 0o600)
