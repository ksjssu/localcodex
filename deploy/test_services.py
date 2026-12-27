"""Exercise detached launch and stop in temporary homes on ephemeral loopback ports."""
import json
import os
import socket
import stat
import subprocess
import sys
import unittest
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
LAUNCH = """
import os, services, sys
services.ENDPOINTS = {k:(int(os.environ['TEST_PORT']),v[1]) for k,v in services.ENDPOINTS.items()}
services._command = lambda name: [sys.executable, '-B', os.environ['FAKE_SCRIPT']]
services.main()
"""
FAKE = """
from http.server import HTTPServer, BaseHTTPRequestHandler
import json, os
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        response = {
            '/api/tags': {'models': []},
            '/api/start': {'key':'test','state':'ready','cases':{'route':{},'spray':{}}},
            '/test': {k:v for k,v in os.environ.items() if k.startswith("OLLAMA_")},
        }
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(response[self.path]).encode())
HTTPServer(('127.0.0.1', int(os.environ['TEST_PORT'])), Handler).serve_forever()
"""


class ServicesTest(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory(prefix="Signal Lab 테스트 ")
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.state = self.home / ".local/state/signal-lab"
        self.script = self.home / "test server.py"
        self.script.write_text(FAKE, encoding="utf8")
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            self.port = sock.getsockname()[1]
        self.addCleanup(self.launch, "stop")

    def launch(self, name, *, ok=True):
        env = {**os.environ, "HOME": str(self.home), "TEST_PORT": str(self.port),
               "FAKE_SCRIPT": str(self.script), "OLLAMA_NO_CLOUD": "0",
               "OLLAMA_HOST": "0.0.0.0", "OLLAMA_ORIGINS": "*"}
        result = subprocess.run([sys.executable, "-B", "-c", LAUNCH, name], cwd=HERE,
                                env=env, capture_output=True, text=True, timeout=12, check=False)
        self.assertEqual(result.returncode == 0, ok, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def inspect(self):
        client = HTTPConnection("127.0.0.1", self.port, timeout=2)
        try:
            client.request("GET", "/test")
            return json.loads(client.getresponse().read())
        finally:
            client.close()

    def test_detached_loopback_server_and_idempotent_launch(self):
        self.launch("ollama")
        owner = self.state / "ollama.pid"
        initial = owner.read_text()
        env = self.inspect()
        self.assertEqual(env["OLLAMA_HOST"], "127.0.0.1:11434")
        self.assertEqual(env["OLLAMA_NO_CLOUD"], "1")
        self.assertEqual(env["OLLAMA_CONTEXT_LENGTH"], "65536")
        self.assertNotIn("OLLAMA_ORIGINS", env)
        self.launch("ollama")
        self.assertEqual(initial, owner.read_text())
        for path in (owner, self.state / "ollama.log"):
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        self.launch("stop")
        self.assertFalse(owner.exists())
        with self.assertRaises(ConnectionRefusedError):
            self.inspect()

    def test_other_server_and_stale_pid_are_not_owned(self):
        self.launch("dashboard")
        path = self.state / "dashboard.pid"
        initial = path.read_text()
        try:
            path.write_text(initial.split()[0] + " " + "0" * 48)
            self.launch("stop")
            self.inspect()
            path.unlink()
            self.launch("dashboard")
            self.assertFalse(path.exists())
            self.launch("stop")
            self.inspect()
        finally:
            path.write_text(initial)

    def test_wrong_app_rejected(self):
        self.script.write_text(FAKE.replace("'models': []", "'unrelated': True"))
        self.assertIn("다른 서비스", self.launch("ollama", ok=False))
        with self.assertRaises(ConnectionRefusedError):
            self.inspect()

    def test_crash_does_not_leave_owned_pid(self):
        self.script.write_text("raise SystemExit(3)")
        self.assertIn("dashboard.log", self.launch("dashboard", ok=False))
        self.assertFalse((self.state / "dashboard.pid").exists())
