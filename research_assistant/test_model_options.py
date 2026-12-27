"""Model options tests using a local-only Ollama transport fixture."""
import unittest
from unittest.mock import patch

import local_catalog
import model_options as options

DEFAULT = local_catalog.DEFAULT_MODEL


class ModelOptionsTest(unittest.TestCase):
    def setUp(self):
        self.tags = [{"name": "a:small"}, {"name": DEFAULT, "size": 100}]
        self.running = [{"name": DEFAULT, "size_vram": 75, "context_length": 32768}]
        self.info: dict[str, dict] = {
            DEFAULT: {"capabilities": ["completion", "tools", "vision", "thinking"],
                      "model_info": {"general.architecture": "test", "test.context_length": 262144}},
            "a:small": {"capabilities": ["completion"], "model_info": {
                "general.architecture": "tiny", "tiny.context_length": 4096}},
        }

        def request(path, data=None):
            if path == "/api/tags":
                return {"models": self.tags}
            if path == "/api/ps":
                if self.running is None:
                    raise ValueError("not supported")
                return {"models": self.running}
            self.assertEqual(path, "/api/show")
            assert data
            return self.info[data["model"]]

        api = patch.object(local_catalog, "request", side_effect=request)
        self.api = api.start()
        self.addCleanup(api.stop)

    def test_prioritizes_qwen_and_uses_actual_running_limits(self):
        state = options.inventory()
        self.assertEqual((state["state"], state["default"]), ("ready", DEFAULT))
        loaded, unloaded = state["models"]
        self.assertEqual(loaded, {"name": DEFAULT, "tools": True, "vision": True, "thinking": True,
                                  "context": 32768, "size_bytes": 100, "loaded": True, "vram_bytes": 75})
        self.assertEqual(unloaded, {"name": "a:small", "tools": False, "vision": False, "thinking": False,
                                    "context": 4096, "size_bytes": 0, "loaded": False, "vram_bytes": 0})
        self.running = None
        refreshed = options.resolve(DEFAULT)
        self.assertEqual(refreshed["context"], 65536)
        self.assertFalse(refreshed["loaded"])

    def test_filters_explicit_and_hidden_remote_aliases_and_embeddings(self):
        self.tags += [{"name": "proxy", "remote_host": "host"}, {"name": "alias", "remote_model": "remote"},
                      {"name": "host/cloud"}, {"name": "broken"}, {"name": "embed"}, {"name": "remote-show"},
                      {"name": "remote-active"}, {"name": "a:small"}]
        self.info["embed"] = {"capabilities": ["embedding", "thinking"]}
        self.info["remote-show"] = {"capabilities": ["completion"], "remote_model": "remote"}
        self.info["remote-active"] = {"capabilities": ["completion"]}
        assert self.running is not None
        self.running.append({"name": "remote-active", "remote_host": "remote"})
        self.assertEqual([x["name"] for x in options.inventory()["models"]], [DEFAULT, "a:small"])
        for name in ("alias", "proxy", "host/cloud", "broken", "embed", "remote-show", "remote-active",
                     "missing", "bad\n", "bad name", "a/../b", ""):
            with self.subTest(name=name), self.assertRaises(ValueError):
                options.resolve(name)
        self.tags.append({"name": DEFAULT, "remote_host": "other"})
        with self.assertRaises(ValueError):
            options.resolve(DEFAULT)

    def test_exact_selection_and_removal(self):
        self.assertEqual(options.resolve(None, tools=True)["name"], DEFAULT)
        self.assertEqual(options.resolve("a:small")["name"], "a:small")
        with self.assertRaises(ValueError):
            options.resolve("a:small", tools=True)
        self.tags.pop()
        self.assertEqual(options.inventory()["default"], "a:small")
        with self.assertRaises(ValueError):
            options.resolve(DEFAULT)
        with self.assertRaises(ValueError):
            options.resolve(None, tools=True)

    def test_unavailable_is_distinct_from_empty(self):
        self.tags = []
        self.assertEqual(options.inventory(), {"state": "missing", "default": DEFAULT, "models": []})
        self.api.side_effect = ConnectionRefusedError
        self.assertEqual(options.inventory(), {"state": "offline", "default": DEFAULT, "models": []})
        with self.assertRaises(RuntimeError):
            options.resolve(DEFAULT)

    def test_defaults_and_bounds(self):
        self.assertEqual(options.chat_options({}, {}), {
            "think": False, "options": {"temperature": 0.25, "num_predict": 3072}})
        for temp, size in ((0, 128), (1.5, 8192)):
            data = {"temperature": temp, "num_predict": size, "think": True}
            self.assertEqual(options.chat_options({"thinking": True}, data), {
                "think": True, "options": {"temperature": temp, "num_predict": size}})

    def test_rejects_wrong_types_and_unknown_overrides(self):
        for bad in ({"think": True}, {"think": 1}, {"think": "true"}, {"temperature": True},
                    {"temperature": -0.01}, {"temperature": 1.51}, {"temperature": float("nan")},
                    {"temperature": float("inf")}, {"num_predict": 127}, {"num_predict": 8193},
                    {"num_predict": 512.0}, {"options": {}}, {"model": DEFAULT}, {"keep_alive": -1}):
            with self.subTest(settings=bad), self.assertRaises(ValueError):
                options.chat_options({"thinking": False}, bad)


if __name__ == "__main__":
    unittest.main()
