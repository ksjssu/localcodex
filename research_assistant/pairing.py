"""Temporary phone access. Secrets are held in memory and never placed in a request URL."""
import secrets
import threading
import time
from http.cookies import CookieError, SimpleCookie

import pair_qr
import phone_transport

PORT = 8766
PAIR_TTL = 180
SESSION_TTL = 8 * 3600
COOKIE = "__Host-signal-lab"


def matches(expected, actual):
    return bool(expected and isinstance(actual, str) and actual.isascii()
                and secrets.compare_digest(expected, actual))


class Pairing:
    def __init__(self):
        self.lock = threading.RLock()
        self.transport = None
        self.timer = None
        self._reset()

    def _reset(self):
        self.project = self.pin = self.nonce = self.qr = self.confirm = ""
        self.ticket = self.session = self.csrf = ""
        self.deadline = self.failures = 0
        self.approved = False

    def _arm(self, duration):
        if self.timer:
            self.timer.cancel()
        self.deadline = time.monotonic() + duration
        self.timer = threading.Timer(duration, self._expire)
        self.timer.daemon = True
        self.timer.start()

    def _expire(self):
        with self.lock:
            if self.transport and time.monotonic() >= self.deadline:
                self.close()

    def close(self):
        with self.lock:
            if self.timer:
                self.timer.cancel()
            transport, self.transport = self.transport, None
            self._reset()
            if transport:
                transport.close()
        return {"state": "off"}

    def _active(self):
        return bool(self.transport and self.transport.healthy() and self.deadline > time.monotonic())

    def start(self, host, project, handler):
        with self.lock:
            if self._active():
                raise ValueError("기존 연결을 먼저 종료하세요.")
            self.close()
            self.transport = phone_transport.open_transport(host, PORT, handler)
            try:
                self.project = project
                self.pin = f"{secrets.randbelow(10**8):08d}"
                self.nonce = secrets.token_urlsafe(16)
                self.qr = pair_qr.data_uri(self.transport.url + "/#p=" + self.nonce)
                self._arm(PAIR_TTL)
            except (ValueError, RuntimeError, OSError):
                self.close()
                raise
            return self.status()

    def status(self):
        with self.lock:
            if self.transport is None or not self._active():
                return self.close()
            info = {"project": self.project, "url": self.transport.url,
                    "fingerprint": self.transport.fingerprint,
                    "remaining": max(0, int(self.deadline - time.monotonic()))}
            if self.session:
                return {**info, "state": "connected"}
            if self.ticket:
                return {**info, "state": "approved" if self.approved else "pending", "confirm": self.confirm}
            if self.failures >= 5:
                return {**info, "state": "locked"}
            return {**info, "state": "pairing", "pin": self.pin, "qr": self.qr}

    def pair(self, code):
        with self.lock:
            if not self._active() or self.ticket or self.session or self.failures >= 5:
                raise PermissionError("연결 요청이 만료됐습니다. PC에서 새로 시작하세요.")
            if not (matches(self.nonce, code) or matches(self.pin, code)):
                self.failures += 1
                raise PermissionError("연결 번호가 일치하지 않습니다.")
            self.pin = self.nonce = self.qr = ""
            self.ticket = secrets.token_urlsafe(32)
            self.confirm = f"{secrets.randbelow(1_000_000):06d}"
            return {"ticket": self.ticket, "confirm": self.confirm}

    def approve(self, confirm):
        with self.lock:
            if not self._active() or not self.ticket or not matches(self.confirm, confirm):
                raise ValueError("현재 두 기기에 표시된 번호를 확인하세요.")
            self.approved = True
            return self.status()

    def claim(self, ticket):
        with self.lock:
            if not self._active() or not matches(self.ticket, ticket):
                raise PermissionError("연결 요청을 다시 시작하세요.")
            if not self.approved:
                return None
            self.ticket = self.confirm = ""
            self.session = secrets.token_urlsafe(32)
            self.csrf = secrets.token_urlsafe(32)
            self._arm(SESSION_TTL)
            return self.session

    def authorize(self, headers, *, post=False):
        cookies = SimpleCookie()
        try:
            cookies.load(headers.get("Cookie", ""))
        except CookieError:
            return None
        cookie = cookies.get(COOKIE)
        with self.lock:
            if not self._active() or not cookie or not matches(self.session, cookie.value):
                return None
            if post and not matches(self.csrf, headers.get("X-Signal-Key")):
                return None
            return self.project, self.csrf

    def logout(self, headers):
        with self.lock:
            if not self.authorize(headers, post=True):
                raise PermissionError("연결이 만료됐습니다.")
            self.session = self.csrf = ""
            self.failures = 5
            self._arm(2)


hub = Pairing()
