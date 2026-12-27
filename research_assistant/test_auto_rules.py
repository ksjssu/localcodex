import unittest

from auto_rules import choose, classify


class AutoRulesTest(unittest.TestCase):
    def setUp(self):
        self.gemma = {"name": "gemma4:12b", "thinking": True, "vision": True}
        self.small = {"name": "qwen3.5:4b", "vision": True}
        self.coder = {"name": "qwen3.5:9b", "thinking": True}
        self.models = [self.gemma, self.coder, self.small]

    def test_bilingual_requests(self):
        for question, expected in [
            ("안녕", "quick"), ("latest AI news", "quick"), ("decode", "quick"),
            ("이 논문의 실험을 비교해 줘", "research"), ("Analyze this PDF", "research"),
            ("ns-3 라우팅 구현해줘", "code"), ("C++로 실험해 보자", "code"),
            ("debug this Python code", "code"), ("compile", "code"),
        ]:
            with self.subTest(question=question):
                self.assertEqual(classify(question), expected)

    def test_preferences_and_fallbacks(self):
        self.assertIs(choose("hi", self.models), self.small)
        self.assertIs(choose("report", self.models), self.gemma)
        self.assertIs(choose("코드", self.models), self.coder)
        self.assertIs(choose("버그", [self.small, self.gemma]), self.gemma)
        self.assertIs(choose("분석", [self.small, self.coder]), self.coder)
        self.assertIs(choose("실험", [self.small]), self.small)
        other = {"name": "local:unknown"}
        self.assertIs(choose("연구", [other]), other)

    def test_capabilities_before_preference(self):
        self.assertIs(choose("hi", self.models, thinking=True), self.coder)
        self.assertIs(choose("python", self.models, image=True, thinking=True), self.gemma)
        with self.assertRaises(ValueError):
            choose("hi", [self.small, self.coder], image=True, thinking=True)

    def test_never_choose_remote_or_unavailable(self):
        invalid = [{"name": "model:cloud"}, {"name": "qwen3.5:9b", "remote_host": "test"},
                   {"name": "gemma4:12b", "remote_model": "test"}, {}]
        self.assertIs(choose("code", invalid + [self.small]), self.small)
        for models in [invalid, []]:
            with self.assertRaises(ValueError):
                choose("hello", models)


if __name__ == "__main__":
    unittest.main()
