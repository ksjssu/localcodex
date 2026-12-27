"""Phone-only HTTP routes. The desktop management API is never forwarded."""
import json
from pathlib import Path

import conversations
import labdata
from pairing import COOKIE, SESSION_TTL, hub

ASSETS = {
    "/": ("phone.html", "text/html"), "/phone.js": ("phone.js", "text/javascript"),
    "/phone.css": ("phone.css", "text/css"), "/mark.svg": ("mark.svg", "image/svg+xml"),
}
WEB = Path(__file__).resolve().parent / "web"


def phone_handler(base, job_lock, model_status):
    class Mobile(base):
        def log_message(self, *_args):
            # Never log pairing parameters, session material or request paths.
            pass

        def valid(self, post=False):
            authority = self.server.phone_authority
            if self.headers.get("Host") != authority:
                return False
            if not post and self.path == "/":
                return True
            origin = f"https://{authority}"
            return (self.headers.get("Origin", "" if post else origin) == origin
                    and self.headers.get("Sec-Fetch-Site", "none") in ("same-origin", "none"))

        def end_headers(self):
            if cookie := getattr(self, "new_cookie", None):
                self.send_header("Set-Cookie", f"{COOKIE}={cookie}; Path=/; Max-Age={SESSION_TTL}; "
                                 "Secure; HttpOnly; SameSite=Strict")
            super().end_headers()

        def do_GET(self):
            if not self.valid():
                return self.respond({"error": "접근 거부"}, 403)
            if self.path in ASSETS:
                filename, mime = ASSETS[self.path]
                payload = (WEB / filename).read_bytes()
                self.headers_for(mime + "; charset=utf-8", len(payload))
                self.wfile.write(payload)
                return
            auth = hub.authorize(self.headers)
            if self.path != "/api/me" or not auth:
                return self.respond({"error": "연결이 필요합니다."}, 401)
            self.respond({"project": auth[0], "key": auth[1], **model_status()})

        def do_POST(self):
            if not self.valid(True):
                return self.respond({"error": "접근 거부"}, 403)
            try:
                length = int(self.headers.get("Content-Length", "-1"))
                if not 0 < length <= 65536 or self.headers.get_content_type() != "application/json":
                    raise ValueError("요청 크기나 형식을 확인하세요.")
                body = json.loads(self.rfile.read(length))
                if not isinstance(body, dict):
                    raise TypeError("요청 형식을 확인하세요.")
                path = self.path
                if path == "/api/pair":
                    return self.respond(hub.pair(body.get("code")))
                if path == "/api/claim":
                    self.new_cookie = hub.claim(body.get("ticket"))
                    return self.respond({"ok": True} if self.new_cookie else {"pending": True})
                auth = hub.authorize(self.headers, post=True)
                if not auth:
                    return self.respond({"error": "연결이 만료됐습니다."}, 401)
                self.project = auth[0]
                if body.get("project", self.project) != self.project:
                    return self.respond({"error": "공유된 프로젝트만 사용할 수 있습니다."}, 403)
                if path == "/api/logout":
                    hub.logout(self.headers)
                    return self.respond({"ok": True})
                if path == "/api/threads":
                    return self.respond({"items": conversations.listing(labdata.ROOT, self.project)})
                if path == "/api/thread":
                    return self.respond(conversations.load(labdata.ROOT, self.project, body["id"]))
                if path == "/api/history":
                    return self.respond({"items": [*labdata.history(self.project),
                                                   {"id": "one", "title": "The ONE 기본 실험"}]})
                if path == "/api/result":
                    return self.respond(labdata.results(self.project, body["id"]))
                if path == "/api/brief":
                    return self.respond(labdata.briefing())
                if path != "/api/chat":
                    return self.respond({"error": "휴대폰에서 지원하지 않는 작업입니다."}, 403)
                if not job_lock.acquire(blocking=False):
                    return self.respond({"error": "PC에서 다른 작업이 실행 중입니다."}, 409)
                try:
                    self.ask(body)
                finally:
                    job_lock.release()
            except PermissionError as exc:
                self.respond({"error": str(exc)}, 403)
            except conversations.ConflictError as exc:
                self.respond({"error": str(exc)}, 409)
            except (BrokenPipeError, ConnectionResetError):
                return
            except (KeyError, ValueError, TypeError, RuntimeError, OSError) as exc:
                if getattr(self, "streaming", False):
                    self.wfile.write(b'{"error":true}\n')
                else:
                    msg = str(exc) if isinstance(exc, (ValueError, RuntimeError)) else "요청을 처리하지 못했습니다."
                    self.respond({"error": msg[:300]}, 400)

        def ask(self, data):
            self.thread_id = data.get("id") or None
            self.version = data.get("version") if self.thread_id else None
            self.transcript = []
            if self.thread_id:
                record = conversations.load(labdata.ROOT, self.project, self.thread_id)
                if record["version"] != self.version:
                    raise conversations.ConflictError("다른 기기에서 수정한 대화입니다. 다시 열어 주세요.")
                self.transcript = record["messages"]
            if len(self.transcript) >= 199:
                raise ValueError("새 대화를 시작하세요.")
            text = data["text"]
            if not isinstance(text, str) or not 0 < len(text.strip()) <= 12000:
                raise ValueError("질문을 1~12,000자로 입력하세요.")
            self.transcript.append({"role": "user", "content": text.strip()})
            self.answer = {"role": "assistant", "content": ""}
            # Only server-side records and this user's new question reach the model.
            self.chat({"project": self.project, "messages": recent(self.transcript),
                       "report": data.get("report"), "papers": data.get("papers") is True,
                       "recall": data.get("recall") is True})

        def emit(self, item):
            self.streaming = True
            if not hub.authorize(self.headers, post=True):
                raise ConnectionResetError()
            self.answer["content"] += item.get("text", "")
            for field in ("sources", "articles", "model", "edit"):
                if field in item:
                    self.answer[field] = item[field]
            if item.get("done") and not item.get("error"):
                result = conversations.save(labdata.ROOT, self.project, [*self.transcript, self.answer],
                                            thread_id=self.thread_id, version=self.version)
                item["thread"] = {k: result[k] for k in ("id", "version", "title")}
            super().emit(item)

    return Mobile


def recent(messages):
    """Fit prior turns to the same character and message limits as desktop."""
    result = messages[-15:]
    while len(result) > 1 and (any(len(m["content"]) > 12000 for m in result)
                               or sum(len(m["content"]) for m in result) > 27000):
        result = result[min(2, len(result)-1):]
    return result
