"""Exercise local tools without reading personal files or calling a live provider."""
import base64
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import cli_tools as tools
import dashboard
from pptx import Presentation


class LocalToolsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.profile = self.root / "profile.txt"
        self.src = self.root / "presentation.pptx"
        deck = Presentation()
        deck.slides.add_slide(deck.slide_layouts[0]).shapes.title.text = "실험 결과"
        deck.save(str(self.src))

    def invoke(self, name, arguments, readonly=False):
        return tools.rpc({"id": 7, "method": "tools/call",
                          "params": {"name": name, "arguments": arguments}},
                         self.root, self.profile, readonly)["result"]

    def test_profile_missing_and_added(self):
        args = {"path": self.src.name}
        self.assertTrue(self.invoke("pptx_add_presenter", args)["isError"])
        with patch.object(tools, "PROFILE", self.profile):
            tools.set_name("테스트")
        self.assertEqual(self.profile.stat().st_mode & 0o077, 0)
        before = self.src.read_bytes()
        for suffix in ("", "_2"):
            result = self.invoke("pptx_add_presenter", args)
            self.assertFalse(result["isError"], result)
            file = Path(json.loads(result["content"][0]["text"])["output"])
            self.assertEqual(file.name, f"presentation_테스트{suffix}.pptx")
            self.assertEqual(Presentation(str(file)).slides[0].shapes[-1].text, "테스트")
        self.assertEqual(self.src.read_bytes(), before)

    def test_readonly_never_exposes_writers(self):
        listed = tools.rpc({"method": "tools/list", "id": 1}, self.root, self.profile, True)
        self.assertEqual([s["name"] for s in listed["result"]["tools"]], ["latest_news"])
        self.profile.write_text("예시")
        forbidden = self.invoke("pptx_add_presenter", {"path": self.src.name}, True)
        self.assertTrue(forbidden["isError"])
        self.assertTrue(self.invoke("latest_news", {"url": "https://example.invalid"})["isError"])

    def test_generated_name_cannot_override_local_identity(self):
        self.profile.write_text("예시")
        self.assertTrue(self.invoke("pptx_add_presenter", {"path": self.src.name, "name": "네"})["isError"])
        self.assertEqual(list(self.root.glob("*.pptx")), [self.src])
        self.assertTrue(all("name" not in t["inputSchema"]["properties"] for t in tools.definitions(False)))

    def test_path_restrictions_and_drive_conversion(self):
        (self.root / "alias.pptx").symlink_to(self.src)
        for raw in ("../file.pptx", "alias.pptx", "/other/a.pptx", ".git/name.pptx", "other.zip"):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                tools.workspace_file(self.root, raw, ".pptx")
        with patch.object(Path, "is_file", return_value=True):
            root = Path("/mnt/c/sandbox")
            file = tools.workspace_file(root, r"C:\sandbox\한글 이름.pptx", ".pptx")
            self.assertEqual(file, root / "한글 이름.pptx")
        for bad in ("../name", "x\\y", "a\nb"):
            with self.assertRaises(ValueError):
                tools.presenter(bad, self.profile)

    def test_news_cards_preserve_verified_fields(self):
        article = {"title": "로컬 모델", "source": "보도", "url": "https://example.org/test",
                   "date": "2026-12-27 08:00 KST"}
        feed = {"status": "live", "as_of": article["date"], "items": [article]}
        with patch.object(tools.live_news, "latest_news", return_value=feed) as fetch:
            answer = self.invoke("latest_news", {"topic": "ai"}, True)
            fetch.assert_called_once_with(topic="ai")
            for value in article.values():
                self.assertIn(value, answer["content"][0]["text"])
        self.assertTrue(dashboard.simple_news("최신 ai 뉴스 좀"))
        self.assertTrue(dashboard.simple_news("오늘의 통신 소식 알려줘"))
        self.assertFalse(dashboard.simple_news("뉴스 앱 테스트를 작성해줘"))

    def test_web_upload_no_server_path(self):
        original = self.src.read_bytes()
        _, copy = dashboard.named_copy({"type": "pptx", "name": "테스트",
                                        "file": base64.b64encode(original).decode()})
        self.assertEqual(Presentation(io.BytesIO(copy)).slides[0].shapes[-1].text, "테스트")
        self.assertEqual(self.src.read_bytes(), original)
        with self.assertRaises(ValueError):
            dashboard.named_copy({"type": "pptx", "name": "", "file": ""})

    def test_mcp_handshake(self):
        req = {"id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}}
        result = tools.rpc(req, self.root, self.profile, False)
        self.assertEqual(result["result"]["protocolVersion"], "2025-06-18")
        self.assertIsNone(tools.rpc({"method": "notifications/initialized"}, self.root, self.profile, False))


if __name__ == "__main__":
    unittest.main()
