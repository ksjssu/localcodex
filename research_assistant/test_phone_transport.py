"""Never bind a LAN address. Test both ends of the TLS path exclusively over loopback."""
import hashlib
import ipaddress
import os
import socket
import ssl
import subprocess
import time
import unittest
from http.client import HTTPSConnection
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from unittest.mock import patch

import phone_transport as pt

HOST = "127.0.0.1"


class Hello(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"OK")

    def log_message(self, format, *args):
        pass


def free_port():
    with socket.socket() as sock:
        sock.bind((HOST, 0))
        return sock.getsockname()[1]


class PhoneTransportTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        private = patch.object(pt, "STATE", Path(tmp.name) / "phone")
        private.start()
        self.addCleanup(private.stop)

    def test_private_interfaces_only(self):
        rows = [
            ("lan", "192.168.20.3", "24", True),
            ("lan", "10.1.2.3", 24, True),
            ("lan", "172.31.2.9", 23, True),
            ("lan", "172.32.2.9", 24, True),
            ("lan", "192.168.1.6", 0, True),
            ("lan", HOST, 8, True),
            ("lan", "0.0.0.0", 0, True),
            ("lan", "169.254.5.3", 16, True),
            ("lan", "203.0.113.12", 24, True),
            ("lan", "100.82.4.8", 24, True),
            ("tailscale", "100.82.4.7", 32, True),
            ("tailscale", "100.128.0.1", 32, True),
            ("hotspot", "192.168.137.1", 24, True),
            ("hotspot", "192.168.99.1", 24, True),
            ("unknown", "10.3.4.5", 24, False),
            ("lan", "::1", 64, False),
        ]
        with patch.object(pt, "_windows", return_value=rows), patch.object(pt, "_linux", return_value=rows):
            self.assertEqual(pt.detect(), ["192.168.20.3", "10.1.2.3", "172.31.2.9",
                                           "100.82.4.7", "192.168.137.1"])

    def test_wsl_never_lists_nat_eth0(self):
        output = b"""[{"ifname":"eth0","addr_info":[{"local":"172.20.3.1","prefixlen":20}]},
                      {"ifname":"tailscale0","addr_info":[{"local":"100.82.11.12","prefixlen":32}]}]"""
        with patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 0, stdout=output)):
            self.assertEqual(list(pt._linux(True)), [("tailscale", "100.82.11.12", 32, False)])

    def test_refuse_unknown_or_public_addresses_and_invalid_ports(self):
        with patch.object(pt, "_interfaces", return_value={}), patch.object(pt, "Transport") as start:
            for host in ("0.0.0.0", "127.0.0.2", "172.30.10.3", "100.85.11.12", "example.com", "10.0.0.1;"):
                with self.subTest(host=host), self.assertRaises(ValueError):
                    pt.open_transport(host, 8766, Hello)
            invalid: list[Any] = [0, 80, True, "8766", -1, 65536]
            for port in invalid:
                with self.subTest(port=port), self.assertRaises(ValueError):
                    pt.open_transport(HOST, port, Hello)
            start.assert_not_called()

    def test_tls_identity_concurrent_handshake_and_stop(self):
        port = free_port()
        with patch.object(pt, "_interfaces") as discovery:
            link = pt.open_transport(HOST, port, Hello)
            self.addCleanup(link.close)
            discovery.assert_not_called()
        self.assertTrue(link.healthy())
        self.assertEqual(link.url, f"https://{HOST}:{port}")
        self.assertEqual(link.server.phone_authority, f"{HOST}:{port}")
        self.assertEqual(link.server.context.minimum_version, ssl.TLSVersion.TLSv1_2)
        self.assertFalse(link.server.verify_request(None, ("192.168.10.11", 12345)))
        self.assertTrue(link.server.verify_request(None, (HOST, 12345)))
        self.assertEqual(pt.STATE.stat().st_mode & 0o777, 0o700)
        self.assertEqual(list(pt.STATE.iterdir()), [])
        with socket.create_connection((HOST, port), timeout=3) as stalled:
            pem = ssl.get_server_certificate((HOST, port), timeout=3)
            fingerprint = hashlib.sha256(ssl.PEM_cert_to_DER_cert(pem)).hexdigest().upper()
            self.assertEqual(link.fingerprint.replace(":", ""), fingerprint)
            context = ssl.create_default_context(cadata=pem)
            with context.wrap_socket(socket.create_connection((HOST, port), 3), server_hostname=HOST) as sock:
                peer = sock.getpeercert()
                assert peer
                self.assertIn(("IP Address", HOST), peer["subjectAltName"])
            client = HTTPSConnection(HOST, port, context=context, timeout=3)
            try:
                client.request("GET", "/")
                self.assertEqual(client.getresponse().read(), b"OK")
            finally:
                client.close()
            link.close()
            self.assertFalse(link.healthy())
            self.assertEqual(stalled.recv(1), b"")
        with self.assertRaises(OSError):
            socket.create_connection((HOST, port), timeout=1)

    def test_failed_relay_stops_backend(self):
        with patch.object(pt, "_bridge", side_effect=RuntimeError("test error")) as bridge:
            with self.assertRaisesRegex(RuntimeError, "test error"):
                pt.Transport(HOST, free_port(), Hello, ipaddress.IPv4Network("127.0.0.1/32"), True)
            port = bridge.call_args.args[2]
            with self.assertRaises(OSError):
                socket.create_connection((HOST, port), timeout=1)

    @unittest.skipUnless(os.environ.get("SIGNAL_TEST_WINDOWS_BRIDGE") == "1", "Explicit WSL loopback test")
    def test_windows_local_relay(self):
        # The TLS probe embedded in the bridge authenticates the exclusive WSL backend.
        port = free_port()
        link = pt.Transport(HOST, port, Hello, ipaddress.IPv4Network("127.0.0.1/32"), True)
        try:
            self.assertTrue(link.healthy())
            self.assertEqual(link.server.server_address[0], HOST)
            self.assertNotEqual(port, link.server.server_port)
            result = subprocess.run(["curl.exe", "--noproxy", "*", "-ksSf", "--max-time", "5", link.url],
                                    capture_output=True, timeout=10, check=True)
            self.assertEqual(result.stdout, b"OK")
            assert link.proc is not None and link.proc.stdin is not None
            link.proc.stdin.close()
            deadline = time.monotonic() + 4
            while link.healthy() and time.monotonic() < deadline:
                time.sleep(0.1)
            self.assertFalse(link.healthy())
        finally:
            link.close()


if __name__ == "__main__":
    unittest.main()
