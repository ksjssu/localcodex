"""Project-scoped document text and lexical retrieval. Never persist uploaded bytes."""

import heapq
import os
import re
import sqlite3
import stat
import threading
import unicodedata
from contextlib import closing, contextmanager
from pathlib import Path

import fitz

_MAX_BYTES = 14 * 1024 * 1024
_MAX_CHARS = 1_000_000
_PDF_LOCK = threading.Lock()  # The HTTP server accepts uploads on multiple threads.
_WORDS = re.compile(r"[a-z0-9]+(?:[.\-][a-z0-9]+)*(?:\+\+)?|[가-힣]{2,}", re.IGNORECASE)
_SKIP = {"the", "with", "from", "that", "are", "and", "for", "please", "what", "how",
         "논문", "대해", "관련", "설명", "설명해", "알려줘", "요약해", "비교해", "해줘", "주세요"}


def _label(value, length):
    if not isinstance(value, str) or not value.strip() or not value.isprintable() or len(value) > length:
        raise ValueError("프로젝트 이름 또는 파일 이름을 확인하세요.")
    return unicodedata.normalize("NFC", value.strip())


@contextmanager
def _database(root):
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = root / "papers.sqlite3"
    try:
        fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise ValueError("일반 파일만 문헌 저장소로 사용할 수 있습니다.")
            os.fchmod(fd, 0o600)
            if stat.S_IMODE(os.fstat(fd).st_mode) != 0o600:
                raise ValueError("문헌 저장소에 사용자 전용 권한을 설정할 수 없습니다.")
        finally:
            os.close(fd)
        with closing(sqlite3.connect(path)) as db, db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys = ON")
            db.execute("PRAGMA secure_delete = ON")
            db.execute("""CREATE TABLE IF NOT EXISTS documents (
                         id INTEGER PRIMARY KEY AUTOINCREMENT,
                         project TEXT NOT NULL, name TEXT NOT NULL,
                         pages INTEGER NOT NULL, UNIQUE(project,name))""")
            db.execute("""CREATE TABLE IF NOT EXISTS passages (
                         document INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                         page INTEGER NOT NULL, text TEXT NOT NULL, PRIMARY KEY(document,page))""")
            yield db
    except (OSError, sqlite3.Error) as exc:
        raise ValueError("로컬 문헌 저장소를 열거나 변경할 수 없습니다.") from exc


def _extract(ext, content):
    if not isinstance(content, bytes) or not 0 < len(content) <= _MAX_BYTES:
        raise ValueError("비어 있지 않은 14MiB 이하의 문서만 추가할 수 있습니다.")
    if ext == ".txt":
        try:
            data = content.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValueError("TXT는 UTF-8로 저장해서 추가하세요.") from exc
        if "\0" in data:
            raise ValueError("TXT 파일의 본문을 확인하세요.")
        if data.count("\f") >= 300:
            raise ValueError("문서는 최대 300쪽까지 지원합니다.")
        yield from data.split("\f")
    elif ext == ".pdf":
        try:
            with _PDF_LOCK, fitz.open(stream=content, filetype="pdf") as pdf:
                if not pdf.is_pdf or pdf.needs_pass:
                    raise ValueError("암호를 해제한 PDF가 필요합니다.")
                if not 1 <= pdf.page_count <= 300:
                    raise ValueError("PDF는 1~300쪽까지 지원합니다.")
                for page in pdf:
                    yield page.get_text("text")
        except (RuntimeError, OSError, IndexError) as exc:
            raise ValueError("PDF 본문을 읽을 수 없습니다. 파일 손상 여부를 확인하세요.") from exc
    else:
        raise ValueError("PDF 또는 UTF-8 TXT 파일만 지원합니다.")


def add(root: Path, project: str, name: str, content: bytes) -> int:
    project, name = _label(project, 120), _label(name, 240)
    if any(c in name for c in "/\\:"):
        raise ValueError("경로를 제외한 파일 이름이 필요합니다.")
    pages = []
    total = 0
    with closing(_extract(Path(name).suffix.lower(), content)) as source:
        for raw in source:
            total += len(raw)
            if total > _MAX_CHARS:
                raise ValueError("문서 본문이 100만 자를 넘습니다.")
            pages.append(unicodedata.normalize("NFC", " ".join(raw.replace("\0", " ").split())))
    if not any(pages):
        raise ValueError("텍스트를 추출할 수 없습니다. 스캔 문서는 먼저 OCR 처리가 필요합니다.")
    with _database(root) as db:
        try:
            cursor = db.execute("INSERT INTO documents(project,name,pages) VALUES(?,?,?)",
                                (project, name, len(pages)))
        except sqlite3.IntegrityError as exc:
            raise ValueError("이 프로젝트에 같은 이름의 문서가 있습니다.") from exc
        doc_id = cursor.lastrowid
        if doc_id is None:
            raise ValueError("문서 번호를 할당하지 못했습니다.")
        db.executemany("INSERT INTO passages VALUES(?,?,?)",
                       ((doc_id, i, text) for i, text in enumerate(pages, 1) if text))
        return doc_id


def listing(root: Path, project: str) -> list[dict]:
    project = _label(project, 120)
    with _database(root) as db:
        return [dict(row) for row in db.execute(
            "SELECT id, name, pages FROM documents WHERE project=? ORDER BY id DESC", (project,))]


def remove(root: Path, project: str, doc_id: int) -> bool:
    project = _label(project, 120)
    if type(doc_id) is not int or not 0 < doc_id < 2**63:
        raise ValueError("유효한 문서 번호가 필요합니다.")
    with _database(root) as db:
        return db.execute("DELETE FROM documents WHERE project=? AND id=?", (project, doc_id)).rowcount == 1


def _terms(query):
    parts = []
    for token in _WORDS.findall(unicodedata.normalize("NFC", query.lower())):
        korean = "가" <= token[0] <= "힣"
        if korean:
            token = re.sub(r"(?<=..)(?:에서|으로|에는|은|는|이|가|을|를|에|의|와|과)$", "", token)
        if token in _SKIP or len(token) < 2 or token.isdecimal() or len(token) > 80:
            continue
        word = re.escape(token).replace(r"\-", "[-‐‑–]")
        pattern = word if korean else rf"(?<![a-z0-9]){word}(?![a-z0-9])"
        if pattern not in parts:
            parts.append(pattern)
        if len(parts) == 24:
            break
    return re.compile("|".join(parts), re.IGNORECASE) if parts else None


def _matches(rows, pattern):
    for row in rows:
        text = row["text"]
        # Overlap adjacent excerpts so matches on a window boundary retain context.
        best = None
        for offset in range(0, len(text), 750):
            start = max(0, offset - 100)
            end = min(start + 950, len(text))
            terms = [m.group().lower() for m in pattern.finditer(text, start, min(end + 1, len(text)))
                     if m.end() <= end]
            if terms:
                score = (len(set(terms)), len(terms), row["id"], -row["page"])
                if not best or score > best[0]:
                    best = (score, {**row, "text": text[start:end]})
            if end == len(text):
                break
        if best:
            yield best


def search(root: Path, project: str, query: str, limit: int = 4) -> list[dict]:
    project = _label(project, 120)
    if type(limit) is not int or not 1 <= limit <= 20:
        raise ValueError("문헌 검색 결과 수는 1~20건으로 지정하세요.")
    if not isinstance(query, str) or len(query) > 12000:
        raise ValueError("검색어는 12,000자 이내로 입력하세요.")
    pattern = _terms(query)
    if not pattern:
        return []
    with _database(root) as db:
        rows = db.execute("""SELECT id,name,page,text FROM documents
                             JOIN passages ON documents.id=passages.document WHERE project=?""",
                          (project,))
        return [item for _, item in heapq.nlargest(limit, _matches(rows, pattern), key=lambda pair: pair[0])]
