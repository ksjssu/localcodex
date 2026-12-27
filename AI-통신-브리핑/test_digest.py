import io
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date, datetime, timedelta
from email.message import Message
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.error import HTTPError, URLError

import community
import digest


class DigestTest(unittest.TestCase):
    day = date(2026, 12, 27)

    def row(self, key, age=0, score=1):
        return {"title": key, "url": "https://example.com/" + key, "score": score,
                    "date": self.day - timedelta(days=age), "note": "public"}

    def test_retry_only_failed_request(self):
        with patch.object(digest, "urlopen", side_effect=[
                io.BytesIO(b"first"), URLError(TimeoutError()), io.BytesIO(b"second")]) as fetch:
            self.assertEqual(digest.get("https://example.com/first"), b"first")
            self.assertEqual(digest.get("https://example.com/second"), b"second")
        self.assertEqual([call.args[0].full_url for call in fetch.call_args_list],
                         ["https://example.com/first", "https://example.com/second",
                          "https://example.com/second"])

    def test_retry_limit_and_permanent_failure(self):
        url = "https://example.com/test"
        for status, attempts in [(503, 2), (404, 1), (403, 1)]:
            with self.subTest(status=status), patch.object(
                    digest, "urlopen", side_effect=HTTPError(url, status, "error", Message(), None)) as fetch:
                with self.assertRaises(HTTPError):
                    digest.get(url)
                self.assertEqual(fetch.call_count, attempts)

    def test_incomplete_feed_item_does_not_hide_following_articles(self):
        feed = b"""<rss><channel><item><title>AI broken</title></item>
                  <item><title>AI update</title><link>https://example.org/news</link>
                  <pubDate>Sun, 27 Dec 2026 01:00:00 GMT</pubDate></item></channel></rss>"""
        with patch.object(digest, "get", return_value=feed):
            article, = digest.news("test", digest.AI)
        self.assertEqual(article["title"], "AI update")

    def test_quality_gate(self):
        groups = [[self.row("one")], [], [], [], [], []]
        digest.validate(groups, self.day)
        bad = [
            groups[:-1],
            [[self.row("old", 3)], [], [], [], [], []],
            [[], [], [self.row("future", -1)], [], [], []],
            [[self.row("one")], [self.row("ONE")], [], [], [], []],
            [[self.row("one"), dict(self.row("two"), url="https://example.com/one")], [], [], [], [], []],
            [[dict(self.row("one"), url="http://example.com")], [], [], [], [], []],
            [[], [], [], [], [], [dict(self.row("statement"), note="발언 원문 확인")]],
            [[], [], [], [], [], [dict(self.row("statement"), note="발언 원문 미확인 · 원문 확인 완료")]],
        ]
        for rows in bad:
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                digest.validate(rows, self.day)

    def test_gate_failure_preserves_report(self):
        today = datetime.now(digest.KST).date()
        row = dict(self.row("topic"), date=today, note="원문 확인")
        with TemporaryDirectory() as folder, patch.object(sys, "argv", ["digest", "--output", folder]), \
                patch.object(digest, "news", return_value=[]), patch.object(digest, "papers", return_value=[]), \
                patch.object(digest, "network_papers", return_value=[]), patch.object(digest, "tools", return_value=[]), \
                patch.object(digest, "producthunt", return_value=[]), patch.object(community, "collect", return_value=[row]):
            path = Path(folder) / f"{today}.md"
            path.write_text("keep")
            with self.assertRaisesRegex(SystemExit, "발언"):
                digest.main()
            self.assertEqual(path.read_text(), "keep")

    def test_window_ranking_and_dedup(self):
        rows = [self.row("a"), self.row("a"), self.row("b", 2, 2),
                self.row("old", 3, 9), self.row("future", -1, 10)]
        self.assertEqual([r["title"] for r in digest.select(rows, self.day, 3, set())], ["b", "a"])
        self.assertEqual(digest.kdate("2026-12-26T16:00:00.000Z"), self.day)

    def test_previous_digest(self):
        now = datetime.now(digest.KST)
        with TemporaryDirectory() as folder:
            path = Path(folder) / f"{self.day}.md"
            path.write_text(digest.render([[self.row("hello")]], now, []))
            self.assertIn("https://example.com/hello", digest.history(path.parent, self.day + timedelta(days=7)))
            self.assertFalse(digest.history(path.parent, self.day + timedelta(days=8)))
            self.assertFalse(digest.history(path.parent, self.day))

    def test_markdown_links(self):
        self.assertFalse(digest.safe_url("javascript:example"))
        self.assertFalse(digest.safe_url("https://site.org)\n![img](file:/tmp"))
        self.assertNotIn("]", digest.clean("![](<f>)"))
        self.assertTrue(digest.safe_url("https://example.org/test?a=1&b=2"))

    def test_community_marks_unverified(self):
        source = """<tr class="ub-content" data-no="9"><td class="gall_subject">정보</td>
        <td class="gall_tit"><a>알트만: AI 연구와 추론</a></td>
        <td class="gall_date" title="2026-12-27 11:00:00"></td></tr>""".encode()
        def fetch(url):
            if "lists/" in url:
                return source
            return b'<div class="write_div"><a href="https://x.com/sama/status/123?ref=spam">X</a></div>'
        result = community.collect(fetch)[0]
        self.assertIn("원문 미확인", result["note"])
        self.assertEqual(result["original"], "https://x.com/sama/status/123")
        digest.validate([[], [], [], [], [], [result]], self.day)

    def test_service_mix(self):
        rows = [self.row(str(i), score=i) for i in (4, 3, 2, 1)]
        rows.append(dict(self.row("launch", score=0), launch=True))
        self.assertEqual([r["title"] for r in digest.select(rows, self.day, 7, set())],
                         ["4", "3", "launch"])

    def test_topic_frequency_excludes_stale_and_counts_before_dedup(self):
        rows = [dict(self.row("a"), topics=["위성", "무선"]),
                dict(self.row("b"), topics=["위성"]),
                dict(self.row("old", 7), topics=["무선"])]
        first, = digest.select(rows, self.day, 7, {"b"})
        self.assertIn("위성 2편, 무선 1편", first["note"])

    def test_translation_does_not_supply_links(self):
        rows = [self.row("A"), self.row("B")]
        with patch.object(digest, "build_opener") as opener:
            opener.return_value.open.return_value = io.StringIO(
                '{"response":"[\\"한글 제목\\",\\"https://unsafe.invalid\\"]"}')
            digest.summarize(rows, "qwen3.5:9b")
        self.assertEqual(rows[0]["ko"], "한글 제목")
        self.assertNotIn("ko", rows[1])
        self.assertEqual(rows[0]["url"], "https://example.com/A")

    def test_unavailable_feeds_and_preservation(self):
        with TemporaryDirectory() as folder, redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()), \
                patch.object(sys, "argv", ["digest", "--output", folder]), \
                patch.object(digest, "get", side_effect=TimeoutError):
            with self.assertRaises(SystemExit):
                digest.main()
            self.assertFalse(list(Path(folder).glob("*.md")))
            row = dict(self.row("ok"), date=datetime.now(digest.KST).date())
            with patch.object(digest, "papers", return_value=[row]):
                digest.main()
                path, = Path(folder).glob("*.md")
                self.assertIn("TimeoutError", path.read_text())
                path.write_text("keep")
                with self.assertRaises(SystemExit):
                    digest.main()
                self.assertEqual(path.read_text(), "keep")


if __name__ == "__main__":
    unittest.main()
