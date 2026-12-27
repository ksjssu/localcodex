import json
import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

import auto_report
import labdata
from office import check_office


class AutoReportTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for obj, attr, value in [(labdata, "ROOT", self.root), (labdata.one_runner, "simulate", self.simulate)]:
            change = patch.object(obj, attr, value)
            change.start()
            self.addCleanup(change.stop)

    def simulate(self, folder, nodes, seeds, copies):
        self.assertEqual((nodes, seeds, copies), (30, 3, 6))
        shutil.copytree(labdata.SAMPLE.parent, folder, dirs_exist_ok=True)
        return folder / "runs.csv"

    def test_report_bundle_is_reproducible_and_separate(self):
        first = auto_report.run()
        second = auto_report.run()
        self.assertNotEqual(first["id"], second["id"])
        self.assertEqual(len(labdata.history("DTN")), 2)
        self.assertFalse(labdata.history("other"))
        self.assertEqual(set(first["files"]), {"docx", "xlsx", "pptx", "md", "zip"})
        for fmt in ("docx", "xlsx", "pptx"):
            check_office(Path(first["files"][fmt]), ["RWP-30"])
        with ZipFile(first["files"]["zip"]) as bundle:
            self.assertEqual(bundle.read("analysis.md"), Path(first["files"]["md"]).read_bytes())
            self.assertEqual(json.loads(bundle.read("sweep.json"))["nodes"], [30])

    def test_failed_verification_preserves_raw_run_only(self):
        with patch.object(auto_report, "check_office", side_effect=ValueError("broken")), \
                self.assertRaisesRegex(ValueError, "broken"):
            auto_report.run()
        entry, = labdata.history("DTN")
        run = self.root / entry["id"]
        self.assertTrue((run / "runs.csv").exists())
        self.assertFalse((run / "exports").exists())
        self.assertFalse(list(run.glob(".verify-*")))

    def test_reject_duplicate_scenarios(self):
        with self.assertRaises(ValueError):
            auto_report.run(nodes=[10, 10])
        self.assertFalse(labdata.history("DTN"))


if __name__ == "__main__":
    unittest.main()
