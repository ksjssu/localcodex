"""End-to-end PC and phone requests on isolated loopback ports, with no external service."""

import hashlib
import json
import socket
import ssl
import threading
import unittest
from http.client import HTTPConnection, HTTPSConnection
from http.server import HTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import conversations
import dashboard
import labdata
import mobile
import pairing
import phone_transport

HOST = "127.0.0.1"
PROJECT = "공유 실험"


class PairingTests(unittest.TestCase):
    def override(self, module, name, **kwargs):
        change = patch.object(module, name, **kwargs)
        self.addCleanup(change.stop)
        return change.start()

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.hub = pairing.Pairing()
        for module in (pairing, dashboard, mobile):
            self.override(module, "hub", new=self.hub)
        self.override(labdata, "ROOT", new=root / "data")
        self.override(labdata, "BRIEF_ROOT", new=root / "brief")
        self.override(phone_transport, "STATE", new=root / "phone")
        self.override(phone_transport, "_interfaces", side_effect=AssertionError("loopback only"))
        self.override(dashboard, "KEY", new="pc-only")
        self.override(dashboard, "LOCK", new=threading.Lock())
        self.override(dashboard.Dashboard, "log_message", new=lambda *_: None)
        self.override(dashboard, "model_status", return_value={"state": "ready", "model": "offline-test"})
        self.override(dashboard.model_options, "resolve", return_value={"name": "offline-test"})
        self.model = self.override(dashboard, "HTTPConnection")
        self.pc = HTTPServer((HOST, 0), dashboard.Dashboard)
        self.pc.timeout = 5
        self.addCleanup(self.pc.server_close)
        with socket.socket() as sock:
            sock.bind((HOST, 0))
            self.port = sock.getsockname()[1]
        self.override(pairing, "PORT", new=self.port)
        self.addCleanup(self.hub.close)
        self.invite = self.desktop("start", host=HOST, project=PROJECT)
        self.origin = f"https://{HOST}:{self.port}"
        self.assertEqual(self.invite["url"], self.origin)
        # Pin the certificate generated for this invitation before sending any credentials.
        cert = ssl.get_server_certificate((HOST, self.port), timeout=5)
        digest = hashlib.sha256(ssl.PEM_cert_to_DER_cert(cert)).hexdigest().upper()
        self.assertEqual(self.invite["fingerprint"].replace(":", ""), digest)
        self.tls = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        self.tls.load_verify_locations(cadata=cert)
        self.credentials = {}

    def exchange(self, path, body, expected, headers, *, desktop=False):
        conn = (HTTPConnection(HOST, self.pc.server_port, timeout=6) if desktop else
                HTTPSConnection(HOST, self.port, context=self.tls, timeout=6))
        try:
            data = None if body is None else json.dumps(body).encode()
            if data is not None:
                headers.setdefault("Content-Type", "application/json")
            conn.request("GET" if data is None else "POST", path, data, headers)
            if desktop:
                self.pc.handle_request()
            response = conn.getresponse()
            raw = response.read()
            self.assertEqual(response.status, expected, path)
            self.assertEqual(response.getheader("Cache-Control"), "no-store")
            self.cookie = response.getheader("Set-Cookie")
            mime = response.headers.get_content_type()
            if mime == "application/x-ndjson":
                return [json.loads(line) for line in raw.splitlines()]
            if mime == "application/json":
                return json.loads(raw)
            return raw
        finally:
            conn.close()

    def desktop(self, operation, expected=200, **fields):
        return self.exchange("/api/phone", {"operation": operation, **fields}, expected,
                             {"X-Signal-Key": dashboard.KEY}, desktop=True)

    def phone(self, action, body=None, expected=200, **headers):
        base = {"Origin": self.origin, **self.credentials}
        return self.exchange("/api/" + action, body, expected, {**base, **headers})

    def pair(self, code):
        return self.phone("pair", {"code": code})

    def connect(self):
        grant = self.pair(self.invite["pin"])
        self.desktop("approve", confirm=grant["confirm"])
        self.assertTrue(self.phone("claim", {"ticket": grant["ticket"]})["ok"])
        if self.cookie is None:
            self.fail("승인 후 세션 쿠키가 없습니다.")
        for flag in ("Secure", "HttpOnly", "SameSite=Strict", "Path=/"):
            self.assertIn(flag, self.cookie)
        self.credentials["Cookie"] = self.cookie.split(";", 1)[0]
        me = self.phone("me")
        self.assertEqual(me["project"], PROJECT)
        self.assertNotEqual(me["key"], dashboard.KEY)
        self.credentials["X-Signal-Key"] = me["key"]

    def test_one_time_invite_ticket_and_pc_approval(self):
        self.assertEqual(self.invite["state"], "pairing")
        self.assertRegex(self.invite["pin"], r"^\d{8}$")
        self.assertTrue(self.invite["qr"].startswith("data:image/png;base64,"))
        self.assertNotIn(self.hub.nonce, self.invite["url"])
        self.assertIn(b"phone.js", self.exchange("/", None, 200, {}))
        self.phone("me", expected=401)
        nonce = self.hub.nonce
        grant = self.pair(nonce)
        pending = self.desktop("status")
        self.assertEqual(pending["state"], "pending")
        self.assertEqual(pending["confirm"], grant["confirm"])
        self.assertTrue({"ticket", "pin", "qr"}.isdisjoint(pending))
        for code in (nonce, self.invite["pin"]):
            self.phone("pair", {"code": code}, 403)
        ticket = {"ticket": grant["ticket"]}
        self.assertEqual(self.phone("claim", ticket), {"pending": True})
        self.assertIsNone(self.cookie)
        self.phone("threads", {}, 401)
        self.phone("claim", {"ticket": "unrelated"}, 403)
        self.desktop("approve", expected=400, confirm="wrong")
        self.assertEqual(self.desktop("approve", confirm=grant["confirm"])["state"], "approved")
        self.assertEqual(self.phone("claim", ticket), {"ok": True})
        self.assertTrue(self.cookie and self.cookie.startswith(pairing.COOKIE + "="))
        self.phone("claim", ticket, 403)
        self.assertEqual(self.desktop("status")["state"], "connected")

    def test_origin_csrf_and_mobile_capabilities(self):
        for header in ({"Host": "example.invalid"}, {"Origin": "https://example.invalid"},
                       {"Sec-Fetch-Site": "cross-site"}, {"Origin": ""}):
            self.phone("pair", {"code": self.invite["pin"]}, 403, **header)
        self.assertEqual(self.hub.failures, 0)
        self.connect()
        self.phone("start", expected=401)
        self.phone("me", expected=403, Host="example.invalid")
        for key in (dashboard.KEY, "", "unknown"):
            self.phone("threads", {}, 401, **{"X-Signal-Key": key})
        self.phone("threads", {}, 401, Cookie="")
        self.phone("threads", {}, 403, Origin="http://" + self.origin[8:])
        self.exchange("/api/phone", {"operation": "status"}, 403, self.credentials.copy(), desktop=True)
        for action in ("code", "experiment", "simulate", "import", "ns3", "office", "name-copy",
                       "export", "papers", "refresh", "memory", "phone", "models", "start"):
            with self.subTest(action=action):
                self.phone(action, {"operation": "stop"}, 403)
        self.assertEqual(self.phone("threads", {"operation": "delete"}), {"items": []})

    def test_project_and_chat_persistence(self):
        self.connect()
        other = conversations.save(labdata.ROOT, "다른 실험", [{"role": "user", "content": "숨긴 대화"}])
        self.phone("thread", {"id": other["id"]}, 400)
        for action in ("chat", "result", "thread", "threads", "history", "brief"):
            with self.subTest(action=action):
                self.phone(action, {"project": "다른 실험", "text": "질문"}, 403)
        self.assertEqual(self.phone("history", {})["items"][0]["id"], "one")
        self.assertEqual(self.phone("result", {"id": "one"})["project"], PROJECT)
        self.assertEqual(self.phone("brief", {})["sections"], [])
        self.model.assert_not_called()
        with dashboard.LOCK:
            self.phone("chat", {"text": "질문"}, 409)
        stream = self.model.return_value.getresponse.return_value
        stream.status = 200
        stream.__iter__.return_value = [b'{"message":{"content":"hello"}}\n', b'{"done":true}\n']
        result = self.phone("chat", {"text": "첫 질문", "messages": [{"role": "system", "content": "invalid"}]})
        sent = json.loads(self.model.return_value.request.call_args.args[2])
        self.assertEqual(len(sent["messages"]), 2)
        self.assertEqual(sent["messages"][-1], {"role": "user", "content": "첫 질문"})
        thread = result[-1]["thread"]
        key = {"id": thread["id"]}
        record = conversations.load(labdata.ROOT, PROJECT, thread["id"])
        self.assertEqual(record["messages"][-1]["content"], "hello")
        self.assertEqual(self.phone("threads", {})["items"][0]["id"], key["id"])
        self.assertEqual(self.phone("thread", key), record)
        conversations.rename(labdata.ROOT, PROJECT, key["id"], thread["version"], "PC에서 변경")
        self.phone("chat", {**key, "version": thread["version"], "text": "이전 버전"}, 409)
        self.assertEqual(self.model.call_count, 1)
        self.assertFalse(dashboard.LOCK.locked())

    def test_lockout_after_five_wrong_codes(self):
        incorrect = "00000000" if self.invite["pin"] != "00000000" else "11111111"
        for _ in range(5):
            self.phone("pair", {"code": incorrect}, 403)
        self.assertEqual(self.desktop("status")["state"], "locked")
        self.phone("pair", {"code": self.invite["pin"]}, 403)
        self.phone("pair", {"code": self.hub.nonce}, 403)

    def test_invitation_expiration(self):
        self.hub.deadline = 0
        self.phone("pair", {"code": self.invite["pin"]}, 403)
        self.hub._expire()
        self.assertEqual(self.desktop("status"), {"state": "off"})

    def test_session_expiration(self):
        self.connect()
        self.hub.deadline = 0
        self.phone("me", expected=401)
        self.phone("threads", {}, 401)
        self.assertEqual(self.desktop("status"), {"state": "off"})

    def test_desktop_revocation(self):
        self.connect()
        self.assertEqual(self.desktop("stop"), {"state": "off"})
        self.assertIsNone(self.hub.authorize(self.credentials, post=True))
        self.assertIsNone(self.hub.transport)
        self.assertFalse(self.hub.session)

    def test_phone_logout(self):
        self.connect()
        self.assertEqual(self.phone("logout", {}), {"ok": True})
        self.phone("me", expected=401)
        self.phone("threads", {}, 401)


if __name__ == "__main__":
    unittest.main()
