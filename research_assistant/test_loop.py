import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import assistant
from harness import Task, load_task, verify

HERE = Path(__file__).resolve().parent
FAILED = [{"command": ["python3", "check.py"], "exit": 1, "output": "got 2 expected 3"}]
PASSED = [{"command": ["python3", "check.py"], "exit": 0, "output": "ok"}]


class LoopTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.task = Task("단위 테스트", "code.py", "value = 2\n",
                         {"check.py": "from code import value\nassert value == 3"},
                         [["python3", "-B", "check.py"]])

    def test_feedback_then_verified_patch(self):
        output = {"response": json.dumps({"source": "value = 3\n"})}
        with patch("assistant.ollama", side_effect=[{"models": [{"name": "model:1"}]}, output]) as api:
            report = assistant.run(self.task, self.folder, model="model:1")
        self.assertEqual(report["status"], "passed", report)
        self.assertEqual([r["checks"][-1]["exit"] for r in report["history"]], [1, 0])
        sent = json.loads(api.call_args.args[1]["prompt"])
        self.assertIn("AssertionError", sent["failed_check"]["output"])
        self.assertEqual(sent["reference_files"], {})
        self.assertIn("+value = 3", (self.folder / "change.diff").read_text())
        self.assertEqual(self.task.original, "value = 2\n")

    def test_no_proposal_when_baseline_passes(self):
        with patch("assistant.verify", return_value=PASSED), patch("assistant.propose") as propose:
            report = assistant.run(self.task, self.folder, model="model")
        self.assertEqual(report["status"], "passed")
        self.assertFalse((self.folder / "change.diff").exists())
        propose.assert_not_called()

    def test_repeat_and_limit(self):
        with patch("assistant.verify", return_value=FAILED), patch("assistant.propose") as propose:
            propose.return_value = self.task.original
            self.assertEqual(assistant.run(self.task, self.folder, model="x")["status"], "repeated")
            propose.return_value = "value = 1"
            report = assistant.run(self.task, self.folder, model="x", attempts=1)
            self.assertEqual(report["status"], "limit")
            self.assertEqual(len(report["history"]), 2)
            self.assertFalse((self.folder / "change.diff").exists())

    def test_resume_rechecks_and_rejects_changed_inputs(self):
        new = self.folder / "new"
        new.mkdir()
        with patch("assistant.verify", return_value=FAILED) as checks:
            assistant.run(self.task, self.folder)
            assistant.run(self.task, new, resume=self.folder)
            self.assertEqual(checks.call_count, 2)
            self.task.inputs["check.py"] = "print('changed')"
            report = assistant.run(self.task, new, resume=self.folder)
            self.assertEqual(report["status"], "error")
            self.assertEqual(checks.call_count, 2)

    def test_only_source_accepted_from_local_model(self):
        with patch("assistant.ollama") as api:
            api.side_effect = [{"models": [{"name": "model"}]},
                               {"response": '{"source":"pass","checks":[]}' }]
            with self.assertRaises(ValueError):
                assistant.propose(self.task, "code", FAILED[0], "model")
            api.side_effect = [{"models": [{"name": "x-cloud"}]}]
            with self.assertRaises(ValueError):
                assistant.propose(self.task, "code", FAILED[0], "x-cloud")

    def test_invalid_paths_and_empty_checks(self):
        spec = {"target": "a.py", "inputs": [], "goal": "task", "checks": [["python3", "a.py"]]}
        path = self.folder / "task.json"
        (self.folder / "a.py").write_text("pass")
        (self.folder / "link.py").symlink_to(self.folder / "a.py")
        for bad in [{"target": n} for n in ("../a.py", "/tmp/test", ".", "build/x", "link.py")] + [
                {"inputs": ["a.py"]}, {"checks": []}, {"checks": ["python3 a.py"]}, {"context": ["check.py"]}]:
            path.write_text(json.dumps(dict(spec, **bad)))
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                load_task(path)

    def test_source_is_read_only_and_build_starts_empty(self):
        self.task.checks = [["python3", "-c", ("from pathlib import Path; "
                             "assert not Path('build/mark').exists(); Path('build/mark').touch(); "
                             "Path('check.py').write_text('pass')")]]
        for _ in range(2):
            result, = verify(self.task, self.task.original, 10)
            self.assertNotEqual(result["exit"], 0)
            self.assertIn("PermissionError" if "PermissionError" in result["output"] else "Read-only file system",
                          result["output"])

    def test_timeout_stops_without_proposal(self):
        self.task.checks = [["python3", "-c", "import time;time.sleep(15)"]]
        with patch("assistant.propose") as proposal:
            report = assistant.run(self.task, self.folder, model="x", timeout=1)
        proposal.assert_not_called()
        self.assertEqual(report["status"], "error")
        self.assertIn("1초", report["error"])

    def test_routing_cases(self):
        for example, ext in (("spray", "java"), ("route", "cpp")):
            with self.subTest(example=example):
                base = HERE / "examples" / example
                task = load_task(base / "task.json")
                folder = self.folder / example
                folder.mkdir()
                result = assistant.run(task, folder, candidates=[base / f"fixed.{ext}"])
                self.assertEqual(result["status"], "passed", result)
                self.assertEqual([r["checks"][-1]["exit"] for r in result["history"]], [1, 0])
                self.assertEqual((base / task.target).read_text(), task.original)


if __name__ == "__main__":
    unittest.main()
