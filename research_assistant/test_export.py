import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from export import export_report
from metrics import evaluate
from office import check_office

EXAMPLES = Path(__file__).resolve().parent / "examples"
FORMATS = ["docx", "xlsx", "pptx"]


class ExportTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def save(self, report, fmt, words):
        path = self.folder / ("test." + fmt)
        path.write_bytes(export_report(report, fmt))
        summary = check_office(path, ["라우팅 실험 비교", "공통 시드", "통계적 유의성", *words])
        return path, summary

    def test_real_router_report(self):
        report = evaluate(EXAMPLES / "one/runs.csv", "EpidemicRouter")
        for fmt in FORMATS:
            with self.subTest(fmt=fmt):
                path, _ = self.save(report, fmt, ["EpidemicRouter", "SprayAndWaitRouter", "RWP-30", "악화", "개선"])
                if fmt == "xlsx":
                    with ZipFile(path) as book:
                        sheet = ET.fromstring(book.read("xl/worksheets/sheet1.xml"))
                        self.assertAlmostEqual(float(sheet.findtext('.//{*}c[@r="E5"]/{*}v', "")), 29300 / 366)
                        self.assertAlmostEqual(float(sheet.findtext('.//{*}c[@r="G5"]/{*}v', "")), -4200 / 366)
                        chart = ET.fromstring(book.read("xl/charts/chart1.xml"))
                        self.assertEqual(len(chart.findall(".//{*}ser")), 2)
                else:
                    check_office(path, ["-11.475 %p", "+24.068초", "6.3215"])

    def test_all_comparisons_and_units(self):
        report = evaluate(EXAMPLES / "metrics/synthetic.csv", "Epidemic")
        for fmt in FORMATS:
            with self.subTest(fmt=fmt):
                _, summary = self.save(report, fmt, ["Synthetic-50", "Synthetic-100", "불일치 1개 제외", "%p"])
                if fmt == "pptx":
                    self.assertIn("2장", summary)

    def test_no_paired_data_and_untrusted_text(self):
        path = self.folder / "input.csv"
        name = "https://example.invalid/" + "긴이름" * 150
        path.write_text("scenario,protocol,seed,delivery_prob,latency_avg,overhead_ratio\n"
                        f"{name},base,1,0,,\n{name},=2+5,2,0,,\n")
        report = evaluate(path, "base")
        for fmt in FORMATS:
            with self.subTest(fmt=fmt):
                out, _ = self.save(report, fmt, ["비교 불가", "=2+5", "공통 시드가 없어"])
                with ZipFile(out) as archive:
                    for part in archive.namelist():
                        if part.endswith(".rels"):
                            self.assertNotIn(b'TargetMode="External"', archive.read(part))
                        if part.startswith("xl/worksheets/") and part.endswith(".xml"):
                            self.assertIsNone(ET.fromstring(archive.read(part)).find(".//{*}f"))

    def test_invalid_export(self):
        with self.assertRaises(ValueError):
            export_report({}, "pdf")
        with self.assertRaises(ValueError):
            export_report({"comparisons": []}, "pptx")
