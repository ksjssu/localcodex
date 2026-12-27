import stat
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from memory import forget, recall, remember


class MemoryTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "state"

    def test_persistence_order_and_permissions(self):
        name = "무선망"
        first = remember(self.root, name, "  첫 실험  ")
        second = remember(self.root, name, "실험 성공", kind="run")
        again = remember(self.root, name, "실험 성공", kind="run")
        self.assertEqual(second, again)
        db = self.root / "memory.sqlite3"
        self.assertEqual(stat.S_IMODE(db.stat().st_mode), 0o600)
        db.chmod(0o644)
        rows = recall(self.root, name)
        self.assertEqual(stat.S_IMODE(db.stat().st_mode), 0o600)
        self.assertEqual([row["id"] for row in rows], [second, first])
        self.assertEqual(rows[0]["kind"], "run")
        self.assertTrue(rows[0]["created_at"].endswith("Z"))
        self.assertEqual(rows[1]["text"], "첫 실험")
        self.assertEqual(recall(self.root, name, limit=1), rows[:1])
        self.assertEqual(list(self.root.iterdir()), [db])

    def test_project_isolation_and_scoped_deletion(self):
        first = remember(self.root, "A", "DTN")
        second = remember(self.root, "B", "DTN")
        self.assertNotEqual(first, second)
        self.assertEqual(recall(self.root, "C"), [])
        self.assertFalse(forget(self.root, "A", second))
        self.assertTrue(forget(self.root, "A", first))
        self.assertFalse(forget(self.root, "A", first))
        self.assertEqual(recall(self.root, "A"), [])
        self.assertEqual(recall(self.root, "B")[0]["id"], second)
        self.assertNotEqual(remember(self.root, "A", "DTN"), first)

    def test_literal_search(self):
        remember(self.root, "A", "WiFi 핸드오버 성공률 86%")
        remember(self.root, "A", "LoRa 라우팅")
        for term in ("WIFI", "핸드", "성공률", "%"):
            with self.subTest(term=term):
                self.assertEqual(len(recall(self.root, "A", term)), 1)
        for term in ("_", "x' OR 1=1 --"):
            self.assertEqual(recall(self.root, "A", term), [])
        self.assertEqual(recall(self.root, "A' OR 1=1 --"), [])

    def test_invalid_inputs_do_not_create_storage(self):
        for value in (" ", "abc\ndef", "x\x00", "a" * 1501, "```secret```"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                remember(self.root, "A", value)
        for limit in (0, -1, 101, True):
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                recall(self.root, "A", limit=limit)
        for entry_id in (0, -1, 2**63, True):
            with self.subTest(entry_id=entry_id), self.assertRaises(ValueError):
                forget(self.root, "A", entry_id)
        with self.assertRaises(ValueError):
            remember(self.root, " ", "내용")
        with self.assertRaises(ValueError):
            remember(self.root, "A", "내용", kind="x" * 33)
        with self.assertRaises(ValueError):
            recall(self.root, "A", "x" * 257)
        self.assertFalse(self.root.exists())

    def test_concurrent_duplicates(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            ids = list(pool.map(lambda _: remember(self.root, "A", "통과", kind="run"), range(10)))
        self.assertEqual(len(set(ids)), 1)
        self.assertEqual(len(recall(self.root, "A")), 1)

    def test_no_symlink_following(self):
        self.root.mkdir()
        target = self.root / "other"
        target.write_text("keep")
        (self.root / "memory.sqlite3").symlink_to(target)
        with self.assertRaises(OSError):
            remember(self.root, "A", "새 메모")
        self.assertEqual(target.read_text(), "keep")


if __name__ == "__main__":
    unittest.main()
