"""Store short, project-scoped notes and summaries in the local WSL home."""
import os
import sqlite3
import stat
import unicodedata
from contextlib import closing, contextmanager
from pathlib import Path


def _line(value: str, label: str, maximum: int, *, optional: bool = False) -> str:
    if not isinstance(value, str) or "\0" in value:
        raise ValueError(f"{label}은 널 문자가 없는 문자열이어야 합니다.")
    value = unicodedata.normalize("NFC", value.strip())
    if (not optional and not value) or len(value) > maximum or not value.isprintable():
        raise ValueError(f"{label}은 한 줄로 {maximum}자 이내로 입력하세요.")
    return value


@contextmanager
def _database(root: Path):
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = root / "memory.sqlite3"
    # Create privately before SQLite opens the file or creates a journal.
    fd = os.open(path, os.O_CREAT | os.O_NOFOLLOW | os.O_RDWR, 0o600)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError("일반 파일 하나만 기억 저장소로 사용할 수 있습니다.")
        if stat.S_IMODE(info.st_mode) != 0o600:
            os.fchmod(fd, 0o600)
            if stat.S_IMODE(os.fstat(fd).st_mode) != 0o600:
                raise ValueError("기억 파일에 개인 전용 권한을 지정할 수 없습니다.")
    finally:
        os.close(fd)
    try:
        with closing(sqlite3.connect(path)) as db, db:
            db.row_factory = sqlite3.Row
            db.create_function("casefold", 1, str.casefold, deterministic=True)
            db.execute("PRAGMA secure_delete = ON")
            db.execute("""CREATE TABLE IF NOT EXISTS memory (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project TEXT NOT NULL,
                text TEXT NOT NULL,
                kind TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
                UNIQUE (project, kind, text)
            )""")
            db.execute("CREATE INDEX IF NOT EXISTS by_project ON memory (project, id)")
            yield db
    except sqlite3.Error as exc:
        raise RuntimeError("로컬 기억 저장소를 읽거나 쓸 수 없습니다.") from exc


def remember(root: Path, project: str, text: str, *, kind: str = "note") -> int:
    """Save a user note or a caller-supplied summary, never a run file."""
    project = _line(project, "프로젝트 이름", 120)
    kind = _line(kind, "기록 종류", 32)
    text = _line(text, "기억 내용", 1500)
    if "```" in text:
        raise ValueError("코드 블록 대신 한 줄 요약을 입력하세요.")
    with _database(root) as db:
        params = (project, kind, text)
        db.execute("""INSERT INTO memory (project, kind, text) VALUES (?, ?, ?)
                      ON CONFLICT(project, kind, text) DO NOTHING""", params)
        return db.execute("SELECT id FROM memory WHERE project=? AND kind=? AND text=?", params).fetchone()[0]


def recall(root: Path, project: str, query: str = "", limit: int = 5) -> list[dict]:
    project = _line(project, "프로젝트 이름", 120)
    query = _line(query, "검색어", 256, optional=True)
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 100:
        raise ValueError("조회 개수는 1~100 사이의 정수여야 합니다.")
    with _database(root) as db:
        rows = db.execute("""SELECT id, text, kind, created_at FROM memory
                             WHERE project=? AND (?='' OR instr(casefold(text), ?)>0)
                             ORDER BY id DESC LIMIT ?""", (project, query, query.casefold(), limit))
        return [dict(row) for row in rows]


def forget(root: Path, project: str, entry_id: int) -> bool:
    project = _line(project, "프로젝트 이름", 120)
    if not isinstance(entry_id, int) or isinstance(entry_id, bool) or not 0 < entry_id < 2**63:
        raise ValueError("기록 번호는 유효한 양의 정수여야 합니다.")
    with _database(root) as db:
        return db.execute("DELETE FROM memory WHERE project=? AND id=?", (project, entry_id)).rowcount == 1
