import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

from cover import add_presenter
from PIL import Image
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches


class CoverTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / "발표 원본.pptx"
        self.output = self.root / "표지 수정.pptx"

    def deck(self, reorder=False):
        deck = Presentation()
        deck.slide_width = Inches(13.333)
        deck.slide_height = Inches(7.5)
        for title in ["주제", "상세"]:
            slide = deck.slides.add_slide(deck.slide_layouts[6])
            box = slide.shapes.add_textbox(Inches(0.85), Inches(2.85), Inches(11.63), Inches(1.35))
            box.text = title
            slide.notes_slide.notes_text_frame.text = "발표자 노트"
        poster = BytesIO()
        Image.new("RGB", (10, 10)).save(poster, "PNG")
        deck.slides[1].shapes.add_movie(BytesIO(b"movie fixture"), Inches(1), Inches(5), Inches(1), Inches(1),
                                      poster_frame_image=poster, mime_type="video/mp4")
        if reorder:
            ids = deck._element.sldIdLst
            assert ids is not None
            ids.insert(0, ids[1])
        deck.save(str(self.source))

    def test_byline_position_and_all_other_parts_preserved(self):
        self.deck()
        original = self.source.read_bytes()
        result = add_presenter(self.source, "발표자", self.output)
        self.assertEqual(self.source.read_bytes(), original)
        self.assertEqual(result["status"], "added")
        with ZipFile(self.source) as before, ZipFile(self.output) as after:
            self.assertEqual(before.namelist(), after.namelist())
            self.assertTrue(any(p.endswith(".mp4") for p in before.namelist()))
            self.assertTrue(any("notesSlides/" in p for p in before.namelist()))
            self.assertEqual([p for p in before.namelist() if before.read(p) != after.read(p)],
                             ["ppt/slides/slide1.xml"])
        deck = Presentation(str(self.output))
        title, box = deck.slides[0].shapes
        self.assertEqual(box.text, "발표자")
        self.assertEqual(box.text_frame.paragraphs[0].alignment, PP_ALIGN.CENTER)
        self.assertEqual(box.text_frame.paragraphs[0].font.size.pt, 21)
        self.assertLessEqual(abs(box.left * 2 + box.width - deck.slide_width), 1)
        self.assertGreaterEqual(box.top, title.top + title.height)
        self.assertAlmostEqual(box.top / Inches(1), 4.2, places=4)

    def test_reordered_presentation_and_escaped_text(self):
        self.deck(reorder=True)
        result = add_presenter(self.source, "A & B", self.output)
        self.assertEqual(result["slide_part"], "ppt/slides/slide2.xml")
        deck = Presentation(str(self.output))
        self.assertEqual(deck.slides[0].shapes[-1].text, "A & B")
        self.assertEqual(len(deck.slides[1].shapes), 1)

    def test_existing_name_and_replacement(self):
        self.deck()
        add_presenter(self.source, "발표자", self.output)
        same = self.root / "same.pptx"
        self.assertEqual(add_presenter(self.output, "발표자", same)["status"], "unchanged")
        self.assertEqual(self.output.read_bytes(), same.read_bytes())
        updated = self.root / "new.pptx"
        self.assertEqual(add_presenter(same, "수정", updated)["status"], "updated")
        deck = Presentation(str(updated))
        self.assertEqual([box.text for box in deck.slides[0].shapes], ["주제", "수정"])
        duplicate = self.root / "already.pptx"
        self.assertEqual(add_presenter(self.source, "주제", duplicate)["status"], "unchanged")
        self.assertEqual(self.source.read_bytes(), duplicate.read_bytes())

    def test_existing_outputs_and_failure_cleanup(self):
        self.deck()
        for bad in ("", "  ", "A\nB", "a" * 81):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                add_presenter(self.source, bad, self.output)
        with self.assertRaises(FileExistsError):
            add_presenter(self.source, "발표자", self.source)
        with patch("cover._MAX_SIZE", 1), self.assertRaises(ValueError):
            add_presenter(self.source, "발표자", self.output)
        with patch("cover.check_office", side_effect=["ok", ValueError("invalid")]), self.assertRaises(ValueError):
            add_presenter(self.source, "발표자", self.output)
        self.assertEqual(list(self.root.iterdir()), [self.source])
        self.output.write_bytes(b"old")
        with self.assertRaises(FileExistsError):
            add_presenter(self.source, "발표자", self.output)
        self.assertEqual(self.output.read_bytes(), b"old")

    def test_rejects_full_and_corrupt_covers(self):
        deck = Presentation()
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(10), Inches(7.5))
        deck.save(str(self.source))
        with self.assertRaisesRegex(ValueError, "빈 공간"):
            add_presenter(self.source, "발표자", self.output)
        self.source.write_bytes(b"not-a-presentation")
        with self.assertRaises(ValueError):
            add_presenter(self.source, "발표자", self.output)
        self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
