import json
import tempfile
import unittest
from datetime import datetime, timedelta
from email.utils import format_datetime
from pathlib import Path
from unittest.mock import patch

import live_news


def _item(title, stamp, url, summary=""):
    return (f"<item><title>{title}</title><link>{url}</link><pubDate>{stamp}</pubDate>"
            f"<description>{summary}</description></item>")


def _feed(*items):
    return ("<rss><channel>" + "".join(items) + "</channel></rss>").encode()


class LiveNewsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        cache = patch.object(live_news, "CACHE", Path(tmp.name))
        cache.start()
        self.addCleanup(cache.stop)
        self.now = datetime.now(live_news.KST).replace(second=0, microsecond=0)
        self.url = "https://www.aitimes.com/news/articleView.html?idxno=1"

    def test_latest_order_clean_fields_dedup_and_clocks(self):
        old = self.now - timedelta(hours=1)
        def fetch(host, path):
            if host == "www.aitimes.com":
                return _feed(
                    _item("AI 둘", old.isoformat(), self.url + "2"),
                    _item("AI 하나", self.now.replace(tzinfo=None).isoformat(" "), self.url,
                          "&lt;b&gt;새 모델이다.&lt;/b&gt; 두 번째 문장이다."),
                    _item("AI 중복", old.isoformat(), self.url + "#x"),
                    _item("AI 하나!", old.isoformat(), self.url + "3"),
                    _item("AI 날짜 누락", "bad-date", self.url + "4"),
                    _item("AI 오래됨", (self.now - timedelta(hours=73)).isoformat(), self.url + "5"),
                    _item("AI 미래", (self.now + timedelta(hours=1)).isoformat(), self.url + "6"),
                    _item("AI 외부", self.now.isoformat(), "https://evil.invalid/malicious"),
                    _item("AI 주소 누락", self.now.isoformat(), ""),
                )
            if host == "rss.etnews.com":
                stamp = format_datetime(old - timedelta(minutes=1))
                return _feed(_item("무관한 소식", stamp, "https://www.etnews.com/a"),
                             _item("챗GPT 업데이트", stamp, "https://www.etnews.com/b"))
            return _feed()
        with patch.object(live_news, "_fetch", fetch):
            reply = live_news.latest_news("AI")
        self.assertEqual(reply["status"], "live")
        self.assertEqual([x["title"] for x in reply["items"]], ["AI 하나", "AI 둘", "챗GPT 업데이트"])
        self.assertEqual(reply["items"][0]["summary"], "새 모델이다.")
        self.assertEqual(reply["items"][0]["date"], self.now.strftime("%Y-%m-%d %H:%M KST"))

    def test_live_cache_then_expiry_and_topic_isolation(self):
        first = _feed(_item("AI 소식", self.now.isoformat(), self.url))
        with patch.object(live_news, "_fetch", return_value=first):
            stored = live_news.latest_news("인공지능", 1)
        with patch.object(live_news, "_fetch", side_effect=TimeoutError):
            answer = live_news.latest_news()
            self.assertEqual(answer["status"], "cached")
            self.assertEqual(answer["items"], stored["items"])
            self.assertTrue(answer["warnings"])
            self.assertEqual(live_news.latest_news("telecom")["status"], "unavailable")
            path = live_news.CACHE / "ai.json"
            old = json.loads(path.read_text())
            old["items"][0]["date"] = (self.now - timedelta(days=4)).isoformat()
            path.write_text(json.dumps(old))
            self.assertEqual(live_news.latest_news()["items"], [])
            path.write_text("not json")
            self.assertEqual(live_news.latest_news()["status"], "unavailable")

    def test_partial_failure_and_limit(self):
        def fetch(host, path):
            if host == "rss.etnews.com":
                self.assertEqual(path, "/03033.xml")
                return _feed(*(_item(f"6G {i}", self.now.isoformat(), f"https://www.etnews.com/{i}")
                               for i in range(4)))
            return b'<!DOCTYPE rss><rss/>'
        with patch.object(live_news, "_fetch", fetch):
            data = live_news.latest_news("통신", 2)
        self.assertEqual(data["status"], "live")
        self.assertEqual(len(data["items"]), 2)
        self.assertEqual(data["warnings"], ["Light Reading 조회 실패"])

    def test_reject_arbitrary_request_inputs(self):
        with patch.object(live_news, "_fetch") as fetch:
            for topic, limit in [("https://localhost", 1), ("", 2), ("ai", True), ("ai", 0), ("ai", 11)]:
                with self.subTest(topic=topic, limit=limit), self.assertRaises(ValueError):
                    live_news.latest_news(topic, limit)
            fetch.assert_not_called()

    def test_bounded_get_no_redirects(self):
        with patch.object(live_news, "HTTPSConnection") as client:
            response = client.return_value.getresponse.return_value
            response.status = 302
            with self.assertRaises(ValueError):
                live_news._fetch("rss.etnews.com", "/03033.xml")
            self.assertEqual(client.call_count, 1)
            response.status = 200
            response.read1.side_effect = [b"x" * 65536] * 16
            with self.assertRaises(ValueError):
                live_news._fetch("rss.etnews.com", "/03033.xml")
            self.assertEqual(client.return_value.close.call_count, 2)


if __name__ == "__main__":
    unittest.main()
