import sqlite3
import stat
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import fitz
import papers


def pdf(*texts):
    with fitz.open() as document:
        for text in texts:
            page = document.new_page()
            if text:
                page.insert_text((40, 60), text)
        return document.tobytes()


class PapersTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.root = self.folder / "state"

    def test_real_pdf_and_page_numbers(self):
        content = pdf("Token routing", "", "Routing in ns-3 with 5G NTN")
        doc = papers.add(self.root, "A", "net.PDF", content)
        self.assertEqual(papers.listing(self.root, "A"), [{"id": doc, "name": "net.PDF", "pages": 3}])
        first, second = papers.search(self.root, "A", "routing NS-3")
        self.assertEqual(first["page"], 3)
        self.assertEqual(second["page"], 1)
        self.assertIn("Routing in ns-3", first["text"])
        self.assertEqual(first["name"], "net.PDF")
        db = self.root / "papers.sqlite3"
        self.assertEqual(stat.S_IMODE(db.stat().st_mode), 0o600)
        self.assertNotIn(b"%PDF", db.read_bytes())
        self.assertEqual(list(self.root.iterdir()), [db])

    def test_isolated_project_deletion(self):
        a = papers.add(self.root, "A", "same.txt", b"research Paper A")
        b = papers.add(self.root, "B", "same.txt", b"research Paper B")
        with self.assertRaisesRegex(ValueError, "같은 이름"):
            papers.add(self.root, "A", "same.txt", b"another")
        self.assertFalse(papers.remove(self.root, "B", a))
        self.assertEqual([row["id"] for row in papers.search(self.root, "B", "research")], [b])
        self.assertTrue(papers.remove(self.root, "A", a))
        self.assertEqual(papers.listing(self.root, "A"), [])
        self.assertEqual(papers.search(self.root, "A", "research"), [])
        self.assertFalse(papers.remove(self.root, "A", a))
        with closing(sqlite3.connect(self.root / "papers.sqlite3")) as db:
            self.assertEqual(db.execute("SELECT document FROM passages").fetchall(), [(b,)])

    def test_korean_hyphen_case_and_exact_match(self):
        txt = "5G 위성통신과 핸드오버\f대기열 라우팅 C++ ns‑3 Simulation and training"
        papers.add(self.root, "테스트", "자료.txt", txt.encode("utf-8-sig"))
        for word in ("라우팅을 설명해 줘", "ns-3", "Simulation", "C++"):
            with self.subTest(word=word):
                hits = papers.search(self.root, "테스트", word)
                self.assertEqual([hit["page"] for hit in hits], [2])
        self.assertEqual(papers.search(self.root, "테스트", "위성통신")[0]["page"], 1)
        for word in ("AI", "ns-30", "   ", "!!!", "Epidemic"):
            self.assertEqual(papers.search(self.root, "테스트", word), [])

    def test_snippets_and_limits(self):
        text = "ns-3\f" + ("x" * 2800) + " NS-3 results with DTN\fDTN"
        papers.add(self.root, "A", "report.txt", text.encode())
        hits = papers.search(self.root, "A", "ns-3 DTN", limit=1)
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["page"], 2)
        self.assertLessEqual(len(hits[0]["text"]), 950)
        self.assertIn("NS-3 results with DTN", hits[0]["text"])
        for limit in (True, 0, -1, 21):
            with self.assertRaises(ValueError):
                papers.search(self.root, "A", "DTN", limit)
        with self.assertRaises(ValueError):
            papers.search(self.root, "A", "A" * 12001)

    def test_bad_uploads_leave_no_store(self):
        for filename, data in [("../fake.txt", b"abc"), ("C:\\dir\\test.txt", b"x"),
                               ("/tmp/test.txt", b"y"), ("bad.docx", b"docx"),
                               ("bad.txt", b"\xff"), ("empty.txt", b""), ("binary.txt", b"x\x00x"),
                               ("broken.pdf", b"%PDF-1.7 invalid"), ("scan.pdf", pdf("", "")),
                               ("long.txt", b"hello\f" * 300)]:
            with self.subTest(filename=filename), self.assertRaises(ValueError):
                papers.add(self.root, "A", filename, data)
        with patch("papers._MAX_BYTES", 10), self.assertRaisesRegex(ValueError, "14MiB"):
            papers.add(self.root, "A", "a.txt", b"a" * 11)
        with patch("papers._MAX_CHARS", 10), self.assertRaisesRegex(ValueError, "100"):
            papers.add(self.root, "A", "b.txt", b"123456\f123456")
        self.assertFalse(self.root.exists())

    def test_database_symlink_rejected(self):
        self.root.mkdir()
        outside = self.folder / "private"
        outside.write_text("keep")
        (self.root / "papers.sqlite3").symlink_to(outside)
        with self.assertRaises(ValueError):
            papers.add(self.root, "A", "test.txt", b"test")
        self.assertEqual(outside.read_text(), "keep")


if __name__ == "__main__":
    unittest.main()
