import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

from docx import Document
from office import check_office
from pptx import Presentation
from xlsxwriter import Workbook


class OfficeTest(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def test_word_split_runs_and_missing_text(self):
        path = self.folder / "결과.DOCX"
        doc = Document()
        doc.add_paragraph("평균 ").add_run("전달률").bold = True
        doc.core_properties.title = "메타데이터"
        doc.save(str(path))
        self.assertIn("본문", check_office(path, ["평균 전달률"]))
        with self.assertRaisesRegex(ValueError, "필수 문구"):
            check_office(path, ["메타데이터"])
        with patch("office._MAX_PART", 1), self.assertRaisesRegex(ValueError, "한도"):
            check_office(path, [])

    def test_presentation_and_broken_slide(self):
        path = self.folder / "brief.pptx"
        deck = Presentation()
        deck.slides.add_slide(deck.slide_layouts[0]).shapes.title.text = "위성통신"
        deck.save(str(path))
        self.assertIn("1장", check_office(path, ["위성통신"]))
        broken = self.folder / "broken.pptx"
        with ZipFile(path) as original, ZipFile(broken, "w") as output:
            for name in original.namelist():
                if name != "ppt/slides/slide1.xml":
                    output.writestr(name, original.read(name))
        with self.assertRaises(ValueError):
            check_office(broken, [])

    def test_excel_shared_and_inline_strings(self):
        path = self.folder / "stats.xlsx"
        for inline in (False, True):
            with Workbook(str(path), {"constant_memory": inline}) as book:
                sheet = book.add_worksheet()
                sheet.write(0, 0, "지연시간")
                sheet.write(0, 1, 42)
                hidden = book.add_worksheet()
                hidden.write(0, 0, "숨긴 시트")
                hidden.hide()
            self.assertIn("2개", check_office(path, ["지연시간", "42"]))
            with self.assertRaisesRegex(ValueError, "누락"):
                check_office(path, ["숨긴 시트"])

    def test_corrupt_and_unsupported(self):
        for name in ("not-office.doc", "bad.xlsx", "missing.pptx"):
            with self.assertRaises(ValueError):
                check_office(self.folder / name, [])
        path = self.folder / "broken.docx"
        for xml in ("<document>", "<!DOCTYPE document><document><body/></document>"):
            with ZipFile(path, "w") as archive:
                archive.writestr("[Content_Types].xml", "<Types/>")
                archive.writestr("word/document.xml", xml)
            with self.assertRaises(ValueError):
                check_office(path, [])


if __name__ == "__main__":
    unittest.main()
