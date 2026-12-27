"""Local chat history shared by authorized clients, with per-project write conflicts."""

import json
import os
import re
import secrets
import sqlite3
import stat
import unicodedata
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

_MAX_BYTES = 1024 * 1024
_FIELDS = "id, title, updated_at, version, message_count AS count, pinned"


class ConflictError(ValueError):
    """The caller is working from an earlier revision of this conversation."""


def _line(value, limit, *, optional=False):
    if not isinstance(value, str) or len(value) > limit or not value.isprintable():
        raise ValueError(f"한 줄로 {limit}자 이내의 텍스트가 필요합니다.")
    text = unicodedata.normalize("NFC", value.strip())
    if not text and not optional:
        raise ValueError("빈 이름은 사용할 수 없습니다.")
    return text


def _url(value):
    link = _line(value, 2048)
    parsed = urlsplit(link)
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username is not None
            or parsed.port == 0 or re.search(r'[\s<>"\\]', link)):
        raise ValueError("기사 링크는 유효한 HTTPS 주소여야 합니다.")
    return link


def _message(row):
    if not isinstance(row, dict) or row.get("role") not in ("user", "assistant"):
        raise ValueError("사용자와 AI 메시지만 저장할 수 있습니다.")
    text = row.get("content")
    if not isinstance(text, str) or not text.strip() or "\0" in text or len(text) > 32000:
        raise ValueError("메시지 내용은 1~32,000자로 입력하세요.")
    msg = {"role": row["role"], "content": text}
    if "sources" in row:
        if not isinstance(row["sources"], list):
            raise ValueError("출처 목록이 필요합니다.")
        sources = []
        for source in row["sources"]:
            page = source.get("page") if isinstance(source, dict) else None
            if type(page) is not int or not 1 <= page <= 2**31 - 1:
                raise ValueError("문헌의 쪽 번호를 확인하세요.")
            sources.append({"name": _line(source.get("name"), 240), "page": page})
        msg["sources"] = sources
    if "articles" in row:
        if not isinstance(row["articles"], list):
            raise ValueError("기사 링크 목록이 필요합니다.")
        msg["articles"] = [_url(link) for link in row["articles"]]
    if "edit" in row:
        if type(row["edit"]) is not bool:
            raise ValueError("문서 편집 표시가 올바르지 않습니다.")
        msg["edit"] = row["edit"]
    if "model" in row:
        msg["model"] = _line(row["model"], 256)
    return msg


def _encode(messages):
    if not isinstance(messages, list) or not 1 <= len(messages) <= 200:
        raise ValueError("한 대화에 메시지를 1~200개까지 저장할 수 있습니다.")
    clean = [_message(row) for row in messages]
    encoded = json.dumps(clean, ensure_ascii=False, separators=(",", ":"))
    if len(encoded.encode("utf8")) > _MAX_BYTES:
        raise ValueError("한 대화의 저장 용량은 최대 1MiB입니다.")
    question = next((m for m in clean if m["role"] == "user"), clean[0])
    title = " ".join(question["content"].split())
    return encoded, "".join(c for c in title if c.isprintable())[:60] or "새 대화"


def _fold(text):
    return unicodedata.normalize("NFC", text).casefold()


@contextmanager
def _database(root: Path):
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = root / "conversations.sqlite3"
    fd = os.open(path, os.O_CREAT | os.O_NOFOLLOW | os.O_RDWR, 0o600)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_uid != os.getuid():
            raise ValueError("대화 저장소 경로를 확인하세요.")
        os.fchmod(fd, 0o600)
        if stat.S_IMODE(os.fstat(fd).st_mode) != 0o600:
            raise ValueError("대화 저장소의 개인 전용 권한을 설정할 수 없습니다.")
    finally:
        os.close(fd)
    try:
        with closing(sqlite3.connect(path)) as db, db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA secure_delete = ON")
            db.execute("""CREATE TABLE IF NOT EXISTS conversations (
                id TEXT PRIMARY KEY, project TEXT NOT NULL, title TEXT NOT NULL,
                updated_at TEXT NOT NULL, version INTEGER NOT NULL DEFAULT 1,
                pinned INTEGER NOT NULL DEFAULT 0, message_count INTEGER NOT NULL,
                messages TEXT NOT NULL)""")
            db.execute("CREATE INDEX IF NOT EXISTS by_project ON conversations (project, updated_at)")
            yield db
    except sqlite3.Error as exc:
        raise RuntimeError("대화 저장소를 읽거나 쓸 수 없습니다.") from exc


def _record(row):
    if row is None:
        raise ValueError("이 프로젝트에서 대화를 찾지 못했습니다.")
    record = dict(row)
    record["pinned"] = bool(record["pinned"])
    if "messages" in record:
        record["messages"] = json.loads(record["messages"])
    return record


def listing(root: Path, project: str, query: str = "") -> list[dict]:
    project = _line(project, 64)
    term = _fold(_line(query, 256, optional=True))
    with _database(root) as db:
        # Search actual content, not the JSON keys, article URLs or document names.
        db.create_function("matches", 2, lambda title, payload: term in _fold(title) or
                           any(term in _fold(m["content"]) for m in json.loads(payload)))
        rows = db.execute(f"""SELECT {_FIELDS} FROM conversations
                            WHERE project=? AND (?='' OR matches(title,messages))
                            ORDER BY updated_at DESC, rowid DESC""", (project, term))
        return [_record(row) for row in rows]


def _key(project, thread_id):
    if not isinstance(thread_id, str) or not re.fullmatch(r"[0-9a-f]{32}", thread_id):
        raise ValueError("유효한 대화 ID가 필요합니다.")
    return _line(project, 64), thread_id


def _read(db, key):
    return _record(db.execute(f"SELECT {_FIELDS}, messages FROM conversations WHERE project=? AND id=?",
                              key).fetchone())


def load(root: Path, project: str, thread_id: str) -> dict:
    key = _key(project, thread_id)
    with _database(root) as db:
        return _read(db, key)


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def _change(root, project, thread_id, version, *, title=None, pinned=None, data=None, count=None, delete=False):
    key = _key(project, thread_id)
    if type(version) is not int or not 1 <= version < 2**63 - 1:
        raise ValueError("기존 대화를 변경하려면 버전 번호가 필요합니다.")
    with _database(root) as db:
        # Lock before checking so two clients cannot both commit the same base version.
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT version FROM conversations WHERE project=? AND id=?", key).fetchone()
        if row is None:
            if delete:
                return False
            raise ValueError("이 프로젝트에서 대화를 찾지 못했습니다.")
        if version != row["version"]:
            raise ConflictError("다른 기기에서 대화를 변경했습니다. 최신 대화를 다시 열어 주세요.")
        if delete:
            db.execute("DELETE FROM conversations WHERE project=? AND id=?", key)
            return True
        db.execute("""UPDATE conversations SET version=version+1, updated_at=?,
                   title=COALESCE(?,title), pinned=COALESCE(?,pinned),
                   messages=COALESCE(?,messages), message_count=COALESCE(?,message_count)
                   WHERE project=? AND id=?""", (_now(), title, pinned, data, count, *key))
        return _read(db, key)


def save(root: Path, project: str, messages: list, *, thread_id=None, version=None) -> dict:
    project = _line(project, 64)
    data, title = _encode(messages)
    if thread_id is not None:
        return _change(root, project, thread_id, version, data=data, count=len(messages))
    if version is not None:
        raise ValueError("새 대화에는 버전 번호를 지정하지 마세요.")
    thread_id = secrets.token_hex(16)
    with _database(root) as db:
        db.execute("""INSERT INTO conversations (id,project,title,updated_at,message_count,messages)
                      VALUES (?,?,?,?,?,?)""", (thread_id, project, title, _now(), len(messages), data))
        return _read(db, (project, thread_id))


def rename(root: Path, project: str, thread_id: str, version: int, title: str) -> dict:
    return _change(root, project, thread_id, version, title=_line(title, 120))


def pin(root: Path, project: str, thread_id: str, version: int, pinned: bool) -> dict:
    if type(pinned) is not bool:
        raise ValueError("고정 여부를 확인하세요.")
    return _change(root, project, thread_id, version, pinned=pinned)


def remove(root: Path, project: str, thread_id: str, version: int) -> bool:
    return _change(root, project, thread_id, version, delete=True)
