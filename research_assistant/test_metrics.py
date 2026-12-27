import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from metrics import evaluate, render

EXAMPLE = Path(__file__).resolve().parent / "examples" / "metrics" / "synthetic.csv"
HEADER = "scenario,protocol,seed,delivery_prob,latency_avg,overhead_ratio\n"
REPORT = """Message stats for scenario A
sim_time: 100.0000
created: 3
delivered: 2
delivery_prob: 0.6667
latency_avg: 12.25
overhead_ratio: 1.5
"""


class MetricsTest(unittest.TestCase):
    def test_one_report_manifest(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "reports").mkdir()
            (root / "reports/base.txt").write_text(REPORT, encoding="utf-8-sig")
            (root / "test.txt").write_text("created: 3\ndelivered: 0\ndelivery_prob: 0.0000\n"
                                           "latency_avg: NaN\noverhead_ratio: NaN\n")
            manifest = root / "input.csv"
            manifest.write_text("scenario,protocol,seed,report\nA,base,1,reports/base.txt\nA,test,1,test.txt\n")
            stats = evaluate(manifest, "base")["comparisons"][0]["metrics"]
            self.assertEqual(stats["delivery_prob"]["baseline_mean"], 2 / 3)
            self.assertEqual(stats["delivery_prob"]["candidate_mean"], 0)
            self.assertEqual(stats["latency_avg"]["n"], 0)

    def test_one_report_validation(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            manifest = root / "input.csv"
            manifest.write_text("scenario,protocol,seed,report\nA,base,1,base.txt\nA,test,1,test.txt\n")
            (root / "base.txt").write_text(REPORT)
            for bad in [REPORT.replace("created: 3", "created: 0"), REPORT.replace("delivered: 2", "delivered: 4"),
                        REPORT.replace("0.6667", "0.9000"), REPORT.replace("12.25", "NaN"),
                        REPORT.replace("latency_avg", "missing"), REPORT + "created: 4\n"]:
                (root / "test.txt").write_text(bad)
                with self.subTest(text=bad), self.assertRaises(ValueError):
                    evaluate(manifest, "base")

    def test_one_paths_confined_to_manifest_directory(self):
        with TemporaryDirectory() as folder:
            root = Path(folder) / "reports"
            root.mkdir()
            manifest = root / "input.csv"
            outside = root.parent / "outside.txt"
            outside.write_text(REPORT)
            (root / "escape.txt").symlink_to(outside)
            (root / "base.txt").write_text(REPORT)
            (root / "other.csv").write_text(REPORT)
            for path in [str(outside), str(root / "base.txt"), "../outside.txt", "..\\outside.txt",
                         "escape.txt", "other.csv", "absent.txt", "C:\\outside.txt"]:
                manifest.write_text("scenario,protocol,seed,report\nA,base,1,base.txt\n"
                                    f"A,test,1,{path}\n")
                with self.subTest(path=path), self.assertRaises(ValueError):
                    evaluate(manifest, "base")

    def compare(self, rows, header=HEADER):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "test.csv"
            path.write_text(header + rows, encoding="utf-8-sig")
            report = evaluate(path, "base")
            json.dumps(report, allow_nan=False)
            return report

    def test_synthetic_paired_results(self):
        report = evaluate(EXAMPLE, "Epidemic")
        self.assertEqual(report["row_count"], 11)
        cases = {x["scenario"]: x for x in report["comparisons"]}
        complete = cases["Synthetic-50"]
        self.assertTrue(complete["tradeoff"])
        delivery = complete["metrics"]["delivery_prob"]
        self.assertAlmostEqual(delivery["delta"], 0.1)
        self.assertAlmostEqual(delivery["delta_sd"], 0.1)
        self.assertEqual([delivery[k] for k in ("wins", "ties", "losses")], [2, 1, 0])
        self.assertEqual(complete["metrics"]["latency_avg"]["direction"], "악화")
        self.assertEqual(complete["metrics"]["overhead_ratio"]["direction"], "개선")
        partial = cases["Synthetic-100"]
        self.assertEqual(partial["baseline_only"], ["3"])
        self.assertEqual(partial["metrics"]["delivery_prob"]["n"], 2)
        self.assertEqual(partial["metrics"]["latency_avg"]["n"], 1)
        self.assertIsNone(partial["metrics"]["latency_avg"]["delta_sd"])
        self.assertIn("+10 %p", render(report))

    def test_zero_delivery_preserves_delivery_comparison(self):
        report = self.compare("A,base,01,0,NaN,Infinity\nA,test,01,0.3,10,1\n")
        pair = report["comparisons"][0]["metrics"]
        self.assertEqual(pair["delivery_prob"]["delta"], 0.3)
        self.assertEqual(pair["latency_avg"]["n"], 0)
        self.assertEqual(pair["overhead_ratio"]["n"], 0)
        self.assertIn("비교 불가", render(report))

    def test_no_cross_scenario_or_seed_matching(self):
        report = self.compare("A,base,01,1,1,1\nA,test,1,1,1,1\nB,base,1,1,1,1\nC,test,1,1,1,1\n")
        rows = report["comparisons"]
        self.assertEqual(len(report["warnings"]), 2)
        self.assertEqual(rows[0]["baseline_only"], ["01"])
        self.assertEqual(rows[0]["candidate_only"], ["1"])
        self.assertTrue(all(not row["seeds"] for row in rows))
        self.assertIn("공통 시드가 없어", render(report))

    def test_opposite_changes_cancel(self):
        report = self.compare("A,base,1,0.1,1,1\nA,test,1,0.2,1,1\nA,base,2,0.3,1,1\nA,test,2,0.2,1,1\n")
        self.assertEqual(report["comparisons"][0]["metrics"]["delivery_prob"]["direction"], "동일")

    def test_validation(self):
        base = "A,base,1,0.8,20,3\n"
        normal = "A,test,1,0.9,20,2\n"
        for row in ["", "A,test,1,1.1,2,2", "A,test,1,NaN,1,1", "A,test,1,0.5,inf,2",
                    "A,test,1,1,-2,1", "A,test,1,1,1,-2", "A,test,,1,1,1",
                    "A,test,1,0.2,,2", "A,test,1,1,1", "A,test,1,1,2,3,4", normal * 2]:
            with self.subTest(row=row), self.assertRaises(ValueError):
                self.compare(base + row)
        with self.assertRaises(ValueError):
            self.compare(normal)
        with self.assertRaises(ValueError):
            self.compare(base + normal, header=HEADER.replace("latency_avg", "delivery_prob"))
        with self.assertRaises(ValueError):
            self.compare('A,base,1,1,1,1\nA,test,1,0.5,"broken')

    def test_overflow_rejected(self):
        with self.assertRaises(ValueError):
            self.compare("A,base,1,1,0,1\nA,test,1,1,1.7e308,1\n"
                         "A,base,2,1,1.7e308,1\nA,test,2,1,0,1\n")


if __name__ == "__main__":
    unittest.main()
