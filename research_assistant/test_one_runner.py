import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from unittest.mock import patch

import one_runner
from metrics import evaluate

READY = (one_runner.SOURCE / "build/core/DTNSim.class").is_file()


class OneRunnerTests(unittest.TestCase):
    def setUp(self):
        workspace = TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.folder = Path(workspace.name) / "trial"

    def test_rejects_out_of_range_and_non_integer_values_before_creating_files(self):
        invalid: list[tuple[Any, Any, Any]] = [
            (9, 1, 6), (101, 1, 6), (30, 0, 6), (30, 6, 6), (30, 1, 1),
            (30, 1, 21), (30, True, 6), ("30", 2, 6), (30, 1, 6.0),
        ]
        for args in invalid:
            with self.subTest(args=args), self.assertRaises(ValueError):
                one_runner.simulate(self.folder, *args)
        self.assertFalse(self.folder.exists())

    @unittest.skipUnless(READY, "The ONE 컴파일 필요")
    def test_reports_match_pinned_scenario(self):
        actual = one_runner.simulate(self.folder, 30, 3, 6)
        original = one_runner.TEMPLATE.parent
        self.assertEqual(actual.read_bytes(), (original / "runs.csv").read_bytes())
        saved = list((self.folder / "reports").glob("*.txt"))
        self.assertEqual(len(saved), 6)
        for path in saved:
            self.assertEqual(path.read_bytes(), (original / "reports" / path.name).read_bytes())
        self.assertEqual(evaluate(actual, "EpidemicRouter")["row_count"], 6)
        with self.assertRaises(ValueError):
            one_runner.simulate(self.folder, 40, 1, 6)

    @unittest.skipUnless(READY, "The ONE 컴파일 필요")
    def test_alternate_configuration(self):
        actual = one_runner.simulate(self.folder, 10, 1, 2)
        settings = (self.folder / "experiment.txt").read_text()
        for expected in ("Group.nrofHosts = 10", "Events1.hosts = 0, 10",
                         "SprayAndWaitRouter.nrofCopies = 2", "Scenario.endTime = 1800"):
            self.assertIn(expected, settings)
        self.assertEqual(evaluate(actual, "EpidemicRouter")["row_count"], 2)

    @unittest.skipUnless(READY, "The ONE 컴파일 필요")
    def test_timeout_is_not_published(self):
        with patch.object(one_runner, "command", side_effect=subprocess.TimeoutExpired("java", 45)), \
                self.assertRaises(TimeoutError):
            one_runner.simulate(self.folder, 30, 1, 6)
        self.assertFalse((self.folder / "runs.csv").exists())

    @unittest.skipUnless(READY, "The ONE 컴파일 필요")
    def test_tampered_template_cannot_change_run(self):
        path = self.folder.parent / "other.txt"
        path.write_text("Scenario.endTime = 900000")
        with patch.object(one_runner, "TEMPLATE", path), self.assertRaises(ValueError):
            one_runner.simulate(self.folder, 30, 1, 6)
        self.assertFalse(self.folder.exists())


if __name__ == "__main__":
    unittest.main()
