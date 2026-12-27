import csv
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from unittest.mock import patch

import metrics
import one_runner
import sweep


def fake_run(folder, nodes, seeds, copies):
    folder.mkdir()
    (folder / "experiment.txt").write_text(f"nodes={nodes} copies={copies}")
    rows = ["scenario,protocol,seed,report"]
    for seed in range(1, seeds + 1):
        for protocol in one_runner.PROTOCOLS:
            report = f"{protocol}-{seed}.txt"
            (folder / report).write_text(
                "created: 4\ndelivered: 2\ndelivery_prob: 0.50\nlatency_avg: 5\noverhead_ratio: 1\n")
            rows.append(f"RWP-{nodes},{protocol},{seed},{report}")
    manifest = folder / "runs.csv"
    manifest.write_text("\n".join(rows))
    return manifest


class SweepTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = self.root / "sweep"

    def test_invalid_input_never_runs(self):
        bad_nodes: list[Any] = [[], 10, "20", [10, 11, 12, 13], [10, 10], [10, 101], [9], [20, 10.0], [True], [{}]]
        with patch.object(one_runner, "simulate") as simulate:
            for nodes in bad_nodes:
                with self.subTest(nodes=nodes), self.assertRaises(ValueError):
                    sweep.run(self.folder, nodes, 1, 3)
            bad_params: list[tuple[Any, Any]] = [(0, 3), (6, 3), (True, 4), (1, 1), (1, 21), (1, 3.5)]
            for seeds, copies in bad_params:
                with self.subTest(seeds=seeds, copies=copies), self.assertRaises(ValueError):
                    sweep.run(self.folder, [20], seeds, copies)
            simulate.assert_not_called()
        self.assertFalse(self.folder.exists())

    def test_protect_existing_files_and_links(self):
        self.folder.mkdir()
        marker = self.folder / "runs.csv"
        marker.write_text("previous")
        link = self.root / "link"
        link.symlink_to(self.folder)
        with patch.object(one_runner, "simulate") as simulate:
            for target in (self.folder, marker, link):
                with self.subTest(target=target), self.assertRaises(ValueError):
                    sweep.run(target, [15, 20], 3, 4)
            simulate.assert_not_called()
        self.assertEqual(marker.read_text(), "previous")
        self.assertTrue(link.is_symlink())

    def test_three_conditions_and_reproducible_metadata(self):
        with patch.object(one_runner, "simulate", side_effect=fake_run) as simulate:
            manifest = sweep.run(self.folder, [10, 30, 100], 5, 20)
        self.assertEqual([c.args[1:] for c in simulate.call_args_list], [(10, 5, 20), (30, 5, 20), (100, 5, 20)])
        settings = json.loads((self.folder / "sweep.json").read_text())
        self.assertEqual(settings["nodes"], [10, 30, 100])
        self.assertEqual(settings["seed_values"], [1, 2, 3, 4, 5])
        self.assertEqual(settings["copies"], 20)
        self.assertEqual(settings["template_sha256"], one_runner.TEMPLATE_SHA256)
        for scenario in settings["scenarios"]:
            self.assertTrue((self.folder / scenario["manifest"]).is_file())
            self.assertIn(str(scenario["nodes"]), (self.folder / scenario["settings"]).read_text())
        with manifest.open() as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len({r["report"] for r in rows}), 30)
        self.assertTrue(all((self.folder / r["report"]).is_file() for r in rows))

    def test_later_failure_keeps_empty_destination(self):
        self.folder.mkdir()

        def fail_later(folder, node, seeds, copies):
            if node == 25:
                (self.folder / "unrelated").write_text("keep")
                raise TimeoutError("simulation")
            return fake_run(folder, node, seeds, copies)

        with patch.object(one_runner, "simulate", side_effect=fail_later), self.assertRaises(TimeoutError):
            sweep.run(self.folder, [10, 25], 2, 3)
        self.assertEqual(list(self.root.iterdir()), [self.folder])
        self.assertEqual(list(self.folder.iterdir()), [self.folder / "unrelated"])
        self.assertEqual((self.folder / "unrelated").read_text(), "keep")

    def test_missing_seed_cannot_publish(self):
        def incomplete(folder, node, seeds, copies):
            return fake_run(folder, node, 1, copies)
        with patch.object(one_runner, "simulate", side_effect=incomplete), self.assertRaises(ValueError):
            sweep.run(self.folder, [10, 20], 2, 3)
        self.assertFalse(self.folder.exists())

    def test_file_created_during_run_is_not_replaced(self):
        def race(folder, node, seeds, copies):
            self.folder.mkdir()
            (self.folder / "runs.csv").write_text("unrelated")
            return fake_run(folder, node, seeds, copies)
        with patch.object(one_runner, "simulate", side_effect=race), self.assertRaises(OSError):
            sweep.run(self.folder, [10], 1, 4)
        self.assertEqual((self.folder / "runs.csv").read_text(), "unrelated")
        self.assertEqual(list(self.root.iterdir()), [self.folder])

    @unittest.skipUnless((one_runner.SOURCE / "build/core/DTNSim.class").is_file(), "The ONE 컴파일 필요")
    def test_real_paired_conditions(self):
        self.folder.mkdir()
        manifest = sweep.run(self.folder, [10, 12], 2, 4)
        report = metrics.evaluate(manifest, "EpidemicRouter")
        self.assertEqual(report["row_count"], 8)
        self.assertEqual([row["scenario"] for row in report["comparisons"]], ["RWP-10", "RWP-12"])
        for result in report["comparisons"]:
            self.assertEqual(result["candidate"], "SprayAndWaitRouter")
            self.assertEqual(result["seeds"], ["1", "2"])
            self.assertFalse(result["candidate_only"] or result["baseline_only"])


if __name__ == "__main__":
    unittest.main()
