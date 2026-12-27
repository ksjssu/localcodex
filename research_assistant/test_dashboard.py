"""Exercise one loopback request at a time without a live model or user data."""
import base64
import json
import unittest
from http.client import HTTPConnection
from http.server import HTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import dashboard
import labdata

CSV = ("scenario,protocol,seed,delivery_prob,latency_avg,overhead_ratio\n"
       "작은망,base,1,0.5,12,3\n작은망,candidate,1,0.75,15,2\n")


class DashboardTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for obj, name, value in [(labdata, "ROOT", self.root / "state"),
                                 (labdata, "BRIEF_ROOT", self.root / "briefs"),
                                 (dashboard.Dashboard, "log_message", lambda *_: None)]:
            override = patch.object(obj, name, value)
            override.start()
            self.addCleanup(override.stop)
        self.http = HTTPServer(("127.0.0.1", 0), dashboard.Dashboard)
        self.addCleanup(self.http.server_close)
        self.http.timeout = 3

    def request(self, action, body=None, status=200, **headers):
        conn = HTTPConnection("127.0.0.1", self.http.server_port, timeout=5)
        try:
            if body is None:
                conn.request("GET", "/api/" + action, headers=headers)
            else:
                headers.setdefault("Content-Type", "application/json")
                headers.setdefault("X-Signal-Key", dashboard.KEY)
                conn.request("POST", "/api/" + action, json.dumps(body).encode(), headers)
            self.http.handle_request()
            response = conn.getresponse()
            raw = response.read()
            self.assertEqual(response.status, status, raw[:150])
            self.assertEqual(response.getheader("Cache-Control"), "no-store")
            self.headers = response.headers
            return json.loads(raw) if self.headers.get_content_type() == "application/json" else raw
        finally:
            conn.close()

    def test_origin_token_and_model(self):
        with patch.object(dashboard.assistant, "ollama", return_value={"models": [
                {"name": dashboard.MODEL, "remote_model": "cloud"}]}) as ollama:
            for key, value in (("Host", "example.org"), ("Origin", "https://example.org"),
                               ("Sec-Fetch-Site", "cross-site")):
                self.request("start", status=403, **{key: value})
            self.request("health", {}, 403, **{"X-Signal-Key": ""})
            self.request("health", {}, 400, **{"Content-Type": "text/plain"})
            ollama.assert_not_called()
            start = self.request("start")
            self.assertEqual(start["key"], dashboard.KEY)
            self.assertNotEqual(start["state"], "ready")

    def test_import_history_and_project_isolation(self):
        report = self.request("import", {"csv": CSV, "baseline": "base", "project": "A"})
        key = report["id"]
        self.assertEqual(self.request("result", {"project": "A", "id": key}), report)
        self.assertEqual(self.request("history", {"project": "A"})["items"][0]["id"], key)
        self.assertFalse(self.request("history", {"project": "B"})["items"])
        self.request("result", {"project": "B", "id": key}, 400)
        self.request("result", {"project": "A", "id": "../outside"}, 400)
        self.request("export", {"project": "B", "id": key, "format": "xlsx"}, 400)
        self.request("chat", {"project": "B", "report": key,
                               "messages": [{"role": "user", "content": "비교"}]}, 400)

    def test_manifest_not_accepted_on_web(self):
        manifest = "scenario,protocol,seed,report\nA,base,1,file.txt\n"
        with patch.object(labdata.metrics, "evaluate") as evaluate:
            self.request("import", {"csv": manifest, "baseline": "base"}, 400)
            evaluate.assert_not_called()
        self.assertFalse(self.request("history", {})["items"])

    def test_papers_references_are_retrieved_locally(self):
        content = base64.b64encode(b"intro\fDTN routing results").decode()
        result = self.request("papers", {"operation": "add", "name": "report.txt", "file": content})
        row, = result["items"]
        self.assertEqual(row["pages"], 2)
        self.assertFalse(self.request("papers", {"project": "other"})["items"])
        sources = []
        body = {"papers": True, "messages": [{"role": "user", "content": "DTN"}]}
        prompt = dashboard.chat_context(body, sources)
        self.assertIn("DTN routing results", prompt[0]["content"])
        self.assertEqual(sources, [{"name": "report.txt", "page": 2}])
        self.request("papers", {"operation": "remove", "id": row["id"]})
        self.assertFalse(self.request("papers", {"operation": "search", "query": "DTN"})["items"])

    def test_export_then_office_check(self):
        row = self.request("import", {"csv": CSV, "baseline": "base"})
        data = self.request("export", {"id": row["id"], "format": "xlsx"})
        self.assertEqual(self.headers.get_content_type(), dashboard.MIME["xlsx"])
        self.assertIn(row["id"] + ".xlsx", self.headers.get("Content-Disposition", ""))
        payload = {"type": "xlsx", "file": base64.b64encode(data).decode(), "terms": ["작은망"]}
        self.assertIn("통과", self.request("office", payload)["result"])
        self.request("office", {**payload, "terms": ["없는 문구"]}, 400)
        self.request("export", {"id": row["id"], "format": "zip"}, 400)

    def test_memory_and_context_are_scoped_and_optional(self):
        row, = self.request("memory", {"project": "A", "operation": "add", "text": "구간 7"})["items"]
        self.request("memory", {"project": "B", "operation": "delete", "id": row["id"]}, 400)
        chat = {"project": "A", "messages": [{"role": "user", "content": "질문"}]}
        self.assertNotIn("구간 7", dashboard.chat_context(chat)[0]["content"])
        self.assertIn("구간 7", dashboard.chat_context({**chat, "recall": True})[0]["content"])
        self.assertFalse(self.request("memory", {"project": "B"})["items"])
        self.assertFalse(self.request("memory", {"project": "A", "operation": "delete", "id": row["id"]})["items"])
        self.request("chat", {"messages": [{"role": "system", "content": "question"}]}, 400)

    def test_brief_sections_links_dates_and_warnings(self):
        folder = self.root / "briefs" / "daily"
        folder.mkdir(parents=True)
        (folder / "2026-12-26.md").write_text("## 이전\n")
        (folder / "2026-12-27.md").write_text(
            "## AI 뉴스\n- [뉴스](https://example.org/item) · 날짜\n  - 한글 번역\n"
            "  - [게시글 출처](https://example.org/source)\n## 수집 오류\n- timeout\n")
        data = self.request("brief", {})
        self.assertEqual(data["date"], "2026-12-27")
        first, second = data["sections"]
        item, = first["items"]
        self.assertEqual(item["notes"], ["한글 번역"])
        self.assertEqual(item["ref"], "https://example.org/source")
        self.assertEqual(second["warnings"], ["timeout"])
        self.assertEqual(self.request("brief", {"date": "2026-12-26"})["sections"][0]["title"], "이전")
        self.request("brief", {"date": "../other"}, 400)

    def test_chat_stream_and_job_lock(self):
        question = {"messages": [{"role": "user", "content": "실험"}]}
        with dashboard.LOCK:
            self.request("chat", question, 409)
        with patch.object(dashboard, "model_status", return_value={"state": "ready"}), \
                patch.object(dashboard, "HTTPConnection") as client:
            stream = client.return_value.getresponse.return_value
            stream.status = 200
            stream.__iter__.return_value = [b'{"message":{"content":"ok"}}\n', b'{"done":true}\n']
            raw = self.request("chat", question)
            self.assertEqual(self.headers.get_content_type(), "application/x-ndjson")
            self.assertEqual([json.loads(line) for line in raw.splitlines()],
                             [{"text": "ok", "done": False}, {"text": "", "done": True}])
            client.return_value.close.assert_called_once()
        self.assertFalse(dashboard.LOCK.locked())


if __name__ == "__main__":
    unittest.main()
