"""Offline multi-client history tests with isolated data directories."""
import os
import stat
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

import conversations as chats


def messages(question="핸드오버를\n비교해 줘", answer="Straße, Protocol_A 10%"):
    return [{"role": "user", "content": question}, {"role": "assistant", "content": answer,
             "sources": [{"name": "문헌.pdf", "page": 4}], "edit": False,
             "model": "qwen3.5:4b", "articles": ["https://example.org/news"]}]


class ConversationTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "전용 기록"
        self.db = self.root / "conversations.sqlite3"

    def test_create_persist_and_whitelist(self):
        rows = messages()
        rows[1]["unexpected"] = "private"
        rows[1]["sources"][0]["file"] = "/private/some-file"
        record = chats.save(self.root, "DTN", rows)
        self.assertRegex(record["id"], r"^[0-9a-f]{32}$")
        self.assertEqual(record["title"], "핸드오버를 비교해 줘")
        self.assertEqual(record["messages"], messages())
        self.assertEqual(record["count"], 2)
        self.assertEqual(record["version"], 1)
        self.assertIs(record["pinned"], False)
        self.assertTrue(record["updated_at"].endswith("Z"))
        self.assertEqual(chats.load(self.root, "DTN", record["id"]), record)
        meta = chats.listing(self.root, "DTN")[0]
        self.assertEqual(meta, {k: v for k, v in record.items() if k != "messages"})

    def test_edit_order_search_and_deletion(self):
        first = chats.save(self.root, "망", messages())
        key = (self.root, "망", first["id"])
        second = chats.save(self.root, "망", messages("다음 실험", "테스트"))
        self.assertEqual(chats.listing(self.root, "망")[0]["id"], second["id"])
        self.assertNotEqual(first["id"], second["id"])
        renamed = chats.rename(*key, 1, " 라우팅 기초 ")
        self.assertEqual(renamed["version"], 2)
        pinned = chats.pin(*key, 2, True)
        self.assertEqual(pinned["version"], 3)
        self.assertEqual(pinned["messages"], first["messages"])
        self.assertIs(pinned["pinned"], True)
        self.assertEqual(chats.listing(self.root, "망")[0]["id"], first["id"])
        for query in ("라우팅", "핸드오버", "STRASSE", "protocol_a", "_", "%"):
            with self.subTest(query=query):
                only, = chats.listing(self.root, "망", query)
                self.assertEqual(only["id"], first["id"])
        for query in ("' OR 1=1", "assistant", "문헌.pdf", "example.org", "qwen"):
            with self.subTest(query=query):
                self.assertFalse(chats.listing(self.root, "망", query))
        updated = chats.save(self.root, "망", messages("새 메시지", "수정"), thread_id=first["id"], version=3)
        self.assertEqual(updated["version"], 4)
        self.assertEqual(updated["title"], "라우팅 기초")
        self.assertIs(updated["pinned"], True)
        self.assertFalse(chats.listing(self.root, "망", "STRASSE"))
        self.assertIs(chats.pin(*key, 4, False)["pinned"], False)
        self.assertTrue(chats.remove(*key, 5))
        self.assertFalse(chats.remove(*key, 5))
        with self.assertRaises(ValueError):
            chats.load(*key)

    def test_wrong_project_never_reads_or_mutates(self):
        original = chats.save(self.root, "A", messages())
        wrong = (self.root, "B", original["id"])
        self.assertEqual(chats.listing(self.root, "B"), [])
        with self.assertRaises(ValueError):
            chats.load(*wrong)
        with self.assertRaises(ValueError):
            chats.save(self.root, "B", messages("변경"), thread_id=original["id"], version=1)
        with self.assertRaises(ValueError):
            chats.rename(*wrong, 1, "변경")
        with self.assertRaises(ValueError):
            chats.pin(*wrong, 1, True)
        self.assertFalse(chats.remove(*wrong, 1))
        self.assertEqual(chats.load(self.root, "A", original["id"]), original)

    def test_stale_revisions_rejected_for_all_mutations(self):
        original = chats.save(self.root, "A", messages())
        key = (self.root, "A", original["id"])
        updated = chats.rename(*key, 1, "먼저 저장함")
        with self.assertRaises(chats.ConflictError):
            chats.pin(*key, 1, True)
        with self.assertRaises(chats.ConflictError):
            chats.rename(*key, 1, "새 제목")
        with self.assertRaises(chats.ConflictError):
            chats.remove(*key, 1)
        with self.assertRaises(chats.ConflictError):
            chats.save(self.root, "A", messages("새 대화"), thread_id=original["id"], version=1)
        self.assertEqual(chats.load(*key), updated)

    def test_race_commits_only_one_writer(self):
        record = chats.save(self.root, "A", messages())

        def update(n):
            try:
                return chats.save(self.root, "A", messages(str(n)), thread_id=record["id"], version=1)
            except chats.ConflictError:
                return None

        with ThreadPoolExecutor(max_workers=6) as pool:
            winner, = [r for r in pool.map(update, range(10)) if r]
        self.assertEqual(chats.load(self.root, "A", record["id"]), winner)
        self.assertEqual(winner["version"], 2)

    def test_invalid_inputs_and_limits(self):
        row = messages()[0]
        for bad in ({"role": "system"}, {"content": ""}, {"content": "abc\0"}, {"content": "x" * 32001},
                    {"sources": [{"name": "test", "page": False}]}, {"sources": [None]},
                    {"articles": ["javascript:run()"]}, {"articles": ["https://"]},
                    {"articles": ["https://user@host/"]}, {"articles": ["http://example.org/"]},
                    {"edit": 1}, {"model": ["x"]}):
            with self.subTest(bad=list(bad)), self.assertRaises(ValueError):
                chats.save(self.root, "A", [{**row, **bad}])
        for bad_rows in ([], [row] * 201, [{"role": "user", "content": "한" * 32000}] * 11):
            with self.assertRaises(ValueError):
                chats.save(self.root, "A", bad_rows)
        with self.assertRaises(ValueError):
            chats.save(self.root, " ", [row])
        self.assertFalse(self.root.exists())
        full = chats.save(self.root, "A", [row] * 200)
        self.assertEqual(full["count"], 200)
        for version in (0, 1.0, True, None, 2**63):
            with self.subTest(version=version), self.assertRaises(ValueError):
                chats.save(self.root, "A", messages(), thread_id=full["id"], version=version)
        for name in (" ", "line\nbreak", "x" * 121):
            with self.assertRaises(ValueError):
                chats.rename(self.root, "A", full["id"], 1, name)
        invalid_flag: Any = 1
        with self.assertRaises(ValueError):
            chats.pin(self.root, "A", full["id"], 1, invalid_flag)
        self.assertEqual(chats.load(self.root, "A", full["id"]), full)

    def test_storage_is_private_and_refuses_links(self):
        chats.save(self.root, "A", messages())
        self.assertEqual(stat.S_IMODE(self.db.stat().st_mode), 0o600)
        self.db.chmod(0o644)
        chats.listing(self.root, "A")
        self.assertEqual(stat.S_IMODE(self.db.stat().st_mode), 0o600)
        alias = self.root / "alias"
        os.link(self.db, alias)
        with self.assertRaises(ValueError):
            chats.listing(self.root, "A")
        self.db.unlink()
        self.db.symlink_to(alias)
        with self.assertRaises(OSError):
            chats.listing(self.root, "A")


if __name__ == "__main__":
    unittest.main()
