import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import actions
import assistant
import memory


class DashboardActionsTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "state"
        runs = patch.object(assistant, "RUNS", self.root)
        runs.start()
        self.addCleanup(runs.stop)

    def test_cases_are_fresh_and_do_not_expose_checks(self):
        cases = actions.cases()
        self.assertEqual(set(cases), {"spray", "route"})
        for value in cases.values():
            self.assertEqual(set(value), {"goal", "target", "source"})
        cases["route"]["source"] = "changed"
        self.assertNotEqual(actions.cases()["route"]["source"], "changed")

    def test_invalid_options_rejected_before_execution(self):
        for invalid in [{"case": "../spray"}, {"case": []}, {"mode": "custom"},
                        {"task": "examples/spray/task.json"}, {"checks": [["sh"]]}, {"model": "x"},
                        {"project": "\n"}, {"attempts": True}, {"attempts": 4}, {"attempts": 0},
                        {"source": "가" * 16001}, {"source": ""}, {"source": None},
                        {"goal": "a\0b"}, {"goal": "x" * 1501}]:
            with self.subTest(invalid=tuple(invalid)), self.assertRaises(ValueError):
                actions.code({"case": "route", "mode": "verify", **invalid}, "test")
        for invalid in [{"guide": "x"}, {"source": "x"}, {"case": "/tmp/test"}, {"attempts": 1.5}]:
            with self.subTest(invalid=tuple(invalid)), self.assertRaises(ValueError):
                actions.experiment({"case": "spray", **invalid}, "test")
        self.assertFalse(self.root.exists())

    def test_example_then_verify_in_fresh_sandboxes(self):
        initial = actions.cases()["route"]["source"]
        with patch.object(assistant, "ollama") as request:
            result = actions.code({"case": "route", "mode": "example"}, "not-used")
            verified = actions.code({"case": "route", "mode": "verify", "source": result["source"]}, "")
            request.assert_not_called()
        self.assertEqual(result["status"], "passed", result)
        self.assertEqual([s["passed"] for s in result["history"]], [False, True])
        self.assertIn("failover", result["history"][0]["output"])
        self.assertIn("if (!active)", result["diff"])
        self.assertEqual(actions.cases()["route"]["source"], initial)
        self.assertEqual(verified["status"], "passed", verified)
        self.assertEqual(verified["diff"], "")
        self.assertNotEqual(verified["run_id"], result["run_id"])
        self.assertEqual((self.root / result["run_id"]).stat().st_mode & 0o777, 0o700)

    def test_review_rejection_and_goal_forwarding(self):
        replies = iter([{"plan": "홀수 확인"}, {"source": "fixed"},
                        {"approved": False, "feedback": "전송 취소 조건 누락"}])
        calls = []

        def api(url, payload=None):
            if url == "/api/tags":
                return {"models": [{"name": "local"}]}
            if payload is None:
                self.fail("missing prompt")
            calls.append(json.loads(payload["prompt"]))
            return {"response": json.dumps(next(replies))}

        with patch.object(assistant, "ollama", api), patch.object(assistant, "verify", side_effect=[
                [{"output": "failed", "exit": 1}], [{"output": "compiled", "exit": 0}]]):
            result = actions.code({"case": "spray", "mode": "multi", "attempts": 1,
                                   "goal": "추가 메모", "project": "test"}, "local")
        self.assertIn("추가 메모", calls[0]["goal"])
        self.assertEqual(result["history"][0]["roles"], ["planner", "implementer"])
        self.assertEqual(result["history"][1]["roles"], ["reviewer"])
        self.assertFalse(result["history"][1]["passed"])
        self.assertIn("전송 취소", result["history"][1]["feedback"])
        self.assertEqual(result["source"], "fixed")
        self.assertEqual(result["diff"], "")
        self.assertEqual(result["status"], "limit")
        self.assertEqual(len(memory.recall(self.root, "test")), 1)

    def test_failed_check_does_not_publish_unverified_source(self):
        with patch.object(assistant, "verify", side_effect=TimeoutError("verification timed out")):
            result = actions.code({"case": "spray", "mode": "verify", "source": "edited"}, "")
        self.assertEqual(result["status"], "error")
        self.assertEqual(result["error"], "verification timed out")
        self.assertEqual(result["history"], [])
        self.assertEqual(result["source"], "edited")
        self.assertEqual(result["diff"], "")

    def test_experiment_separates_cases(self):
        def compare(learn, holdout, folder, **opts):
            self.assertEqual(learn.parent.name, "route")
            self.assertEqual(holdout[0].parent.name, "spray")
            self.assertEqual(opts["model"], "local")
            self.assertEqual(opts["attempts"], 2)
            (folder / "guide.txt").write_text("재검증")
            return {"gains": 0, "regressions": 0, "pairs": []}

        with patch.object(actions.experiments, "compare", compare):
            result = actions.experiment({"case": "route", "project": "one"}, "local")
        self.assertEqual(result["guide"], "재검증")
        self.assertTrue(result["run_id"].startswith("experiment-"))
        self.assertEqual(memory.recall(self.root, "one")[0]["kind"], "experiment")
        self.assertFalse(memory.recall(self.root, "DTN"))


if __name__ == "__main__":
    unittest.main()
