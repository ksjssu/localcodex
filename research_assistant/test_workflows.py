"""Integration checks using local fixtures in place of model inference."""
import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import assistant
import experiments
import memory
from harness import Task, load_task

HERE = Path(__file__).resolve().parent
EXAMPLES = HERE / "examples"
MODEL = "fixture:local"


class WorkflowTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.state = self.root / "state"
        self.enter = patch.object(assistant, "RUNS", self.state)
        self.enter.start()
        self.addCleanup(self.enter.stop)
        self.calls = []

    def api(self, *responses):
        replies = iter(responses)

        def send(path, body=None):
            if path == "/api/tags":
                return {"models": [{"name": MODEL}]}
            self.assertEqual(path, "/api/generate")
            if body is None:
                self.fail("missing request body")
            self.calls.append(json.loads(body["prompt"]))
            return {"response": json.dumps(next(replies))}
        return send

    def cli(self, *args):
        stream = io.StringIO()
        with patch.object(sys, "argv", ["assistant", *map(str, args)]), redirect_stdout(stream):
            self.assertEqual(assistant.main(), 0)
        return stream.getvalue()

    def test_multi_agent_end_to_end(self):
        self.cli("memory", "DTN", "--add", "전송이 취소되면 사본을 유지한다.")
        self.cli("memory", "other", "--add", "private")
        example = EXAMPLES / "spray"
        corrected = (example / "fixed.java").read_text()
        api = self.api({"plan": "홀수 분배와 전송 취소를 확인한다."}, {"source": corrected},
                       {"approved": True, "feedback": "분배 후 합계와 취소 조건을 보존한다."})
        with patch.object(assistant, "ollama", api):
            log = self.cli("code", example / "task.json", "--project", "DTN",
                           "--multi-agent", "--ollama", MODEL)
        self.assertIn("종료 상태 passed", log)
        planner, implementer, reviewer = self.calls
        self.assertEqual(planner["project_notes"], ["전송이 취소되면 사본을 유지한다."])
        self.assertNotIn("plan", planner)
        self.assertIn("plan", implementer)
        self.assertNotIn("plan", reviewer)
        self.assertNotIn("project_notes", reviewer)
        self.assertEqual(reviewer["candidate"], corrected)
        self.assertEqual(reviewer["reference_files"], {})
        self.assertIn("passed", self.cli("memory", "DTN", "--search", "검증"))
        self.assertNotIn("class Spray", self.cli("memory", "DTN"))

    def test_rejected_code_needs_new_verification(self):
        task = Task("수정", "test.py", "wrong", {}, [["python3", "test.py"]])
        api = self.api({"plan": "수정"}, {"source": "first"}, {"approved": False, "feedback": "경계 조건 누락"},
                       {"plan": "추가 수정"}, {"source": "second"}, {"approved": True, "feedback": "통과"})
        with patch.object(assistant, "ollama", api), patch.object(assistant, "verify",
                side_effect=[[{"exit": 1}], [{"exit": 0}], [{"exit": 0}]]) as checks:
            result = assistant.run(task, self.root, model=MODEL, multi=True)
        self.assertEqual(checks.call_count, 3)
        self.assertEqual(result["status"], "passed")
        self.assertEqual(self.calls[3]["failed_check"], {"review": "경계 조건 누락"})
        self.assertIn("+second", (self.root / "change.diff").read_text())

    def test_malformed_review_cannot_approve(self):
        api = self.api({"plan": "수정"}, {"source": "candidate"}, {"approved": "false", "feedback": "누락"})
        task = load_task(EXAMPLES / "route/task.json")
        with patch.object(assistant, "ollama", api), patch.object(assistant, "verify",
                side_effect=[[{"exit": 1}], [{"exit": 0}]]):
            result = assistant.run(task, self.root, model=MODEL, multi=True)
        self.assertEqual(result["status"], "error")
        self.assertFalse((self.root / "change.diff").exists())

    def test_evaluation_writes_only_new_file_and_summary(self):
        path = self.root / "report.md"
        cmd = ("evaluate", EXAMPLES / "metrics/synthetic.csv", "--baseline", "Epidemic",
               "--output", path, "--project", "DTN")
        self.cli(*cmd)
        self.assertIn("+10 %p", path.read_text())
        self.assertIn("지표 상충 1건", self.cli("memory", "DTN"))
        with self.assertRaises(FileExistsError):
            self.cli(*cmd)
        row, = memory.recall(self.state, "DTN")
        self.cli("memory", "DTN", "--forget", row["id"])
        self.assertEqual(memory.recall(self.state, "DTN"), [])

    def test_experiment_replays_real_compilers_without_claiming_a_gain(self):
        spray, route = EXAMPLES / "spray", EXAMPLES / "route"
        solution = {"source": (route / "fixed.cpp").read_text()}
        api = self.api({"source": (spray / "fixed.java").read_text()},
                       {"guide": "모든 전송 전제 조건을 확인한다."}, solution, solution)
        with patch.object(assistant, "ollama", api):
            self.cli("experiment", "--learn", spray / "task.json", "--holdout", route / "task.json",
                     "--ollama", MODEL, "--project", "DTN")
        comparison, = self.state.glob("experiment-*/comparison.json")
        result = json.loads(comparison.read_text())
        self.assertEqual(result["gains"], 0)
        self.assertFalse(result["candidate_for_review"])
        self.assertNotIn("nextHop", str(self.calls[1]))
        self.assertNotIn("repair_advice", self.calls[2])
        self.assertIn("repair_advice", self.calls[3])
        self.assertEqual(result["pairs"][0]["baseline"]["task_id"], result["pairs"][0]["revised"]["task_id"])
        self.assertEqual(result["pairs"][0]["revised"]["status"], "passed")
        self.assertEqual(len(memory.recall(self.state, "DTN")), 1)

    def test_experiment_requires_independent_holdout(self):
        task = EXAMPLES / "route/task.json"
        with self.assertRaises(ValueError):
            experiments.compare(task, [task], self.root, model=MODEL, attempts=1, timeout=5,
                                run=assistant.run, api=self.api())

    def test_experiment_keeps_old_guide_on_regression(self):
        learn = EXAMPLES / "spray/task.json"
        holdout = EXAMPLES / "route/task.json"
        other = self.root / "task.json"
        other.write_text(json.dumps({"goal": "other", "target": "toy.py", "inputs": [],
                                     "checks": [["python3", "toy.py"]]}))
        (self.root / "toy.py").write_text("print(42)")
        for last, candidate in [("passed", True), ("limit", False)]:
            statuses = iter(["passed", "limit", "passed", "passed", last])

            def trial(task, folder, statuses=statuses, **kwargs):
                status = next(statuses)
                report = {"task_id": task.target, "status": status,
                          "history": [{"checks": [{"exit": 1}]}]}
                return report

            folder = self.root / last
            folder.mkdir()
            result = experiments.compare(learn, [holdout, other], folder, model=MODEL,
                                         attempts=2, timeout=5, run=trial, api=self.api({"guide": "개선안"}))
            self.assertEqual(result["gains"], 1)
            self.assertEqual(result["candidate_for_review"], candidate)

    def test_real_one_reports(self):
        rows = assistant.metrics.evaluate(EXAMPLES / "one/runs.csv", "EpidemicRouter")
        pair, = rows["comparisons"]
        self.assertEqual(pair["seeds"], ["1", "2", "3"])
        self.assertAlmostEqual(pair["metrics"]["delivery_prob"]["baseline_mean"], 293 / 366)
        self.assertAlmostEqual(pair["metrics"]["delivery_prob"]["candidate_mean"], 251 / 366)
        self.assertTrue(pair["tradeoff"])
        self.assertEqual(assistant.metrics.render(rows), (EXAMPLES / "one/RESULT.md").read_text())


if __name__ == "__main__":
    unittest.main()
