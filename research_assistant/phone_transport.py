"""Opt-in HTTPS listener. No LAN ports are opened by discovery or by importing this module."""
import hashlib
import ipaddress
import json
import os
import select
import shutil
import socket
import ssl
import subprocess
import threading
from contextlib import suppress
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory

STATE = Path.home() / ".local/state/signal-lab/phone"
_LOOPBACK = "127.0.0.1"
_LANS = tuple(ipaddress.IPv4Network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))
_TAIL = ipaddress.IPv4Network("100.64.0.0/10")
_POWERSHELL = "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"
_ADAPTERS = r"""
$ErrorActionPreference='Stop'
$addresses = Get-NetIPAddress -AddressFamily IPv4 -AddressState Preferred
foreach ($a in (Get-NetAdapter -IncludeHidden | Where-Object Status -eq 'Up')) {
    $kind = if ($a.Name -eq 'Tailscale' -or $a.InterfaceDescription -eq 'Tailscale Tunnel') {'tailscale'}
            elseif ($a.InterfaceDescription -like 'Microsoft Wi-Fi Direct Virtual Adapter*') {'hotspot'}
            elseif ($a.HardwareInterface) {'lan'}
            else {continue}
    foreach ($ip in $addresses) {
        if ($a.ifIndex -eq $ip.InterfaceIndex) {
            Write-Output ($kind + '|' + $ip.IPAddress + '|' + $ip.PrefixLength)
        }
    }
}
"""


def _powershell():
    return shutil.which("powershell.exe") or _POWERSHELL


def _windows():
    result = subprocess.run([_powershell(), "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", _ADAPTERS],
                            capture_output=True, timeout=12, check=True)
    for row in result.stdout.decode("ascii", "ignore").splitlines():
        values = row.strip().split("|")
        if len(values) == 3:
            yield (*values, True)


def _linux(wsl):
    result = subprocess.run(["ip", "-j", "-4", "address", "show", "up", "scope", "global"],
                            capture_output=True, timeout=3, check=True)
    for entry in json.loads(result.stdout):
        interface = entry["ifname"]
        if interface == "tailscale0":
            kind = "tailscale"
        elif not wsl and (Path("/sys/class/net") / interface / "device").exists():
            kind = "lan"
        else:
            continue
        for addr in entry["addr_info"]:
            if not addr.get("tentative") and not addr.get("deprecated"):
                yield kind, addr["local"], addr["prefixlen"], False


def _network(kind, host, prefix):
    address = ipaddress.IPv4Address(host)
    if kind == "tailscale" and address in _TAIL:
        return _TAIL
    if kind == "hotspot" and host != "192.168.137.1":
        return None
    if kind in ("hotspot", "lan"):
        network = ipaddress.IPv4Network((address, int(prefix)), strict=False)
        if any(network.subnet_of(subnet) for subnet in _LANS):
            return network
    return None


def _interfaces():
    # In WSL, eth0 generally represents a NAT-only address, invisible to a phone.
    wsl = "microsoft" in os.uname().release.lower()
    entries = {}
    for scan in ([_windows] if wsl else []) + [lambda: _linux(wsl)]:
        try:
            for kind, host, prefix, bridge in scan():
                try:
                    network = _network(kind, host, prefix)
                except (ValueError, TypeError):
                    continue
                if network:
                    entries.setdefault(host, (network, bridge))
        except (OSError, subprocess.SubprocessError, ValueError, KeyError):
            continue
    return entries


def detect() -> list[str]:
    return list(_interfaces())


def _context(host):
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    if STATE.is_symlink() or STATE.stat().st_uid != os.getuid():
        raise RuntimeError("휴대폰 인증서 저장소의 소유권을 확인하세요.")
    STATE.chmod(0o700)
    with TemporaryDirectory(dir=STATE) as folder:
        cert = Path(folder) / "server.pem"
        key = Path(folder) / "key.pem"
        try:
            subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-sha256",
                            "-days", "2", "-subj", "/CN=Signal Lab Phone", "-addext", f"subjectAltName=IP:{host}",
                            "-addext", "basicConstraints=critical,CA:FALSE", "-addext", "extendedKeyUsage=serverAuth",
                            "-keyout", str(key), "-out", str(cert)], capture_output=True, check=True, timeout=15)
        except (OSError, subprocess.SubprocessError) as exc:
            raise RuntimeError("임시 TLS 인증서를 만들 수 없습니다. openssl 설치를 확인하세요.") from exc
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        context.load_cert_chain(cert, key)
        der = ssl.PEM_cert_to_DER_cert(cert.read_text(encoding="ascii"))
    return context, hashlib.sha256(der).hexdigest().upper()


class _Server(ThreadingHTTPServer):
    allow_reuse_address = False

    def __init__(self, bind, handler, context, source_network, authority):
        self.phone_authority = authority
        self.context = context
        self.source_network = source_network
        self.slots = threading.BoundedSemaphore(12)
        self.connected = set()
        self.lock = threading.Lock()
        self.closed = False
        super().__init__(bind, handler)

    def verify_request(self, request, client_address):
        return ipaddress.IPv4Address(client_address[0]) in self.source_network

    def process_request(self, request, client_address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except RuntimeError:
            self.slots.release()
            self.shutdown_request(request)

    def process_request_thread(self, request, client_address):
        try:
            # A stalled TLS handshake must not block other clients or the stop button.
            with self.context.wrap_socket(request, server_side=True, do_handshake_on_connect=False) as conn:
                with self.lock:
                    if self.closed:
                        return
                    self.connected.add(conn)
                try:
                    conn.settimeout(8)
                    conn.do_handshake()
                    conn.settimeout(45)
                    self.finish_request(conn, client_address)
                    # Send TLS close_notify for streaming HTTP/1.0 replies without Content-Length.
                    conn.settimeout(0.3)
                    conn.unwrap().close()
                finally:
                    with self.lock:
                        self.connected.discard(conn)
        except OSError:
            pass
        finally:
            self.slots.release()
            request.close()

    def disconnect(self):
        with self.lock:
            self.closed = True
            for conn in self.connected:
                with suppress(OSError):
                    conn.shutdown(socket.SHUT_RDWR)


def _bridge(host, port, backend, network, fingerprint):
    script = Path(__file__).with_name("phone_bridge.ps1").read_text(encoding="ascii")
    # All inputs are validated, canonical addresses, integer ports and a local certificate digest.
    command = script + f"\n[SignalRelay]::Serve('{host}',{port},{backend},'{network.netmask}','{fingerprint}')"
    proc = subprocess.Popen([_powershell(), "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", command],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    assert proc.stdout
    try:
        if not select.select([proc.stdout], [], [], 18)[0] or proc.stdout.readline().strip() != b"READY":
            raise RuntimeError("Windows 전달기를 시작할 수 없습니다. WSL 로컬 연결과 포트를 확인하세요.")
    except (RuntimeError, OSError, KeyboardInterrupt):
        _close_bridge(proc)
        raise
    return proc


def _close_bridge(proc):
    # The child monitors the pipe for EOF, including an unclean parent exit.
    if proc.stdin:
        proc.stdin.close()
    try:
        proc.wait(timeout=3)
    except subprocess.TimeoutExpired:
        proc.terminate()
        proc.wait(timeout=3)
    finally:
        if proc.stdout:
            proc.stdout.close()


class Transport:
    def __init__(self, host, port, handler, network, bridge):
        context, digest = _context(host)
        self.url = f"https://{host}:{port}"
        self.fingerprint = ":".join(digest[i:i + 2] for i in range(0, len(digest), 2))
        bind = (_LOOPBACK, 0) if bridge else (host, port)
        allowed = ipaddress.ip_network("127.0.0.1/32") if bridge else network
        self.server = _Server(bind, handler, context, allowed, f"{host}:{port}")
        self.thread = threading.Thread(target=self.server.serve_forever, args=(0.1,), daemon=True)
        self.proc = None
        self.thread.start()
        if bridge:
            try:
                self.proc = _bridge(host, port, self.server.server_port, network, digest)
            except (OSError, RuntimeError, subprocess.SubprocessError, KeyboardInterrupt):
                self.close()
                raise

    def healthy(self):
        return self.thread.is_alive() and (self.proc is None or self.proc.poll() is None)

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.server.disconnect()
        if self.proc is not None:
            _close_bridge(self.proc)
            self.proc = None
        self.thread.join(timeout=2)


def open_transport(host: str, port: int, handler_class) -> Transport:
    if type(port) is not int or not 1024 <= port <= 65535:
        raise ValueError("휴대폰 포트는 1024~65535 범위의 정수여야 합니다.")
    if host == _LOOPBACK:
        return Transport(host, port, handler_class, ipaddress.ip_network("127.0.0.1/32"), False)
    interfaces = _interfaces()
    if not isinstance(host, str) or host not in interfaces:
        raise ValueError("현재 연결된 사설 네트워크의 주소만 선택할 수 있습니다.")
    network, bridge = interfaces[host]
    return Transport(host, port, handler_class, network, bridge)
