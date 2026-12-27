"""Fetch dated headlines from fixed public RSS feeds without a search API or model."""
import html
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from http.client import HTTPException, HTTPSConnection
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import monotonic
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET

KST = timezone(timedelta(hours=9))
CACHE = Path.home() / ".cache/signal-lab/news"
_WINDOW = timedelta(hours=72)
_MAX_BYTES = 1_000_000
_SOURCES = {
    "ai": (("AI타임스", "www.aitimes.com", "/rss/allArticle.xml"),
           ("전자신문", "rss.etnews.com", "/04046.xml"),
           ("TechCrunch", "techcrunch.com", "/category/artificial-intelligence/feed/")),
    "telecom": (("전자신문", "rss.etnews.com", "/03033.xml"),
                ("Light Reading", "www.lightreading.com", "/rss.xml")),
}
_TOPIC = {
    "ai": re.compile(r"인공지능|생성형|에이전트|딥러닝|챗GPT|클로드|제미나이|엔비디아|휴머노이드|"
                     r"(?<![a-z])(ai|llms?|gpt|openai|claude|gemini|qwen)(?![a-z])", re.IGNORECASE),
    "telecom": re.compile(r"통신|위성|네트워크|이통사|주파수|무선|기지국|광케이블|전파|로밍|5G|6G|SKT|KT|유플러스",
                         re.IGNORECASE),
}


def _fetch(host, path):
    conn = HTTPSConnection(host, timeout=5)
    try:
        conn.request("GET", path, headers={"User-Agent": "ResearchDigest/0.1 (personal RSS reader)"})
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError("RSS 요청 실패")
        data = bytearray()
        deadline = monotonic() + 5
        while chunk := response.read1(65536):
            data.extend(chunk)
            if len(data) > _MAX_BYTES or monotonic() > deadline:
                raise ValueError("RSS 크기 또는 시간 제한 초과")
        return bytes(data)
    finally:
        conn.close()


def _stamp(value):
    try:
        stamp = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        stamp = parsedate_to_datetime(value)
    return stamp.astimezone(KST) if stamp.tzinfo else stamp.replace(tzinfo=KST)


def _plain(value):
    return " ".join(re.sub(r"<[^>]*>", " ", html.unescape(value[:2048])).split())


def _read(source, topic):
    label, host, path = source
    raw = _fetch(host, path)
    if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
        raise ValueError("지원하지 않는 XML 형식")
    root = ET.fromstring(raw)
    if root.find("channel") is None:
        raise ValueError("RSS 항목 없음")
    rows = []
    for item in root.findall("channel/item")[:100]:
        title = _plain(item.findtext("title", ""))
        if not title or (host == "rss.etnews.com" and not _TOPIC[topic].search(title)):
            continue
        try:
            stamp = _stamp(item.findtext("pubDate", ""))
        except (TypeError, ValueError, OverflowError):
            continue
        text = _plain(item.findtext("description", ""))
        first = re.split(r"(?<=[.!?])\s+", text, maxsplit=1)[0]
        short = first if first.endswith((".", "?", "!")) and len(first.split()) <= 24 and len(first) <= 175 else ""
        rows.append({"title": title[:200], "date": stamp.isoformat(), "source": label,
                     "url": item.findtext("link", "").strip(), "summary": short})
    return rows


def _select(rows, topic, now):
    hosts = {label: host.replace("rss.etnews.com", "www.etnews.com") for label, host, _ in _SOURCES[topic]}
    candidates = []
    for row in rows:
        try:
            title, source, link, summary = (row[k] for k in ("title", "source", "url", "summary"))
            if not all(isinstance(s, str) for s in (title, source, link, summary)):
                continue
            url = urlsplit(link)
            if (not title.strip() or not link.startswith("https://") or url.netloc != hosts.get(source)
                    or len(link) > 500 or re.search(r"[\s<>()\[\]\\\x00-\x1f]", link)):
                continue
            stamp = datetime.fromisoformat(row["date"]).astimezone(KST)
            if timedelta(0) <= now - stamp <= _WINDOW:
                candidates.append((stamp, row))
        except (KeyError, ValueError, TypeError, OverflowError):
            continue
    seen = set()
    result = []
    for _, row in sorted(candidates, key=lambda x: x[0], reverse=True):
        title = re.sub(r"\W+", "", row["title"]).casefold()
        url = row["url"].split("#")[0]
        if not title or url in seen or title in seen:
            continue
        seen.update((title, url))
        result.append(row)
    return result


def _save(path, now, items):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with NamedTemporaryFile("w", dir=path.parent, delete=False, encoding="utf8") as tmp:
        json.dump({"fetched": now.isoformat(), "items": items[:30]}, tmp, ensure_ascii=False)
    os.replace(tmp.name, path)


def _time(stamp):
    return stamp.strftime("%Y-%m-%d %H:%M KST")


def display(feed, *, links=True):
    source = {"live": "실시간 조회", "cached": "이전 수집본", "unavailable": "조회 불가"}[feed["status"]]
    lines = [f"{source} · {feed['as_of']}"]
    for index, row in enumerate(feed["items"], start=1):
        title = row["title"].replace("[", "［").replace("]", "］")
        article = f"[{title}]({row['url']})" if links else title
        lines.append(f"{index}. {article} · {row['source']} · {row['date']}")
    if not feed["items"]:
        lines.append("최근 72시간 이내에 확인된 기사가 없습니다.")
    return "\n".join(lines)


def latest_news(topic: str = "ai", limit: int = 4) -> dict:
    """Return only verifiable recent items. A cache hit is never presented as a live result."""
    if not isinstance(topic, str) or type(limit) is not int or not 1 <= limit <= 10:
        raise ValueError("분야와 기사 수(1~10)를 확인하세요.")
    topic = topic.strip().lower()
    topic = {"인공지능": "ai", "통신": "telecom"}.get(topic, topic)
    if topic not in _SOURCES:
        raise ValueError("뉴스 분야는 ai 또는 telecom입니다.")
    rows, warnings = [], []
    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs = [(src[0], pool.submit(_read, src, topic)) for src in _SOURCES[topic]]
        for label, job in jobs:
            try:
                rows.extend(job.result())
            except (OSError, HTTPException, ET.ParseError, LookupError, ValueError):
                warnings.append(f"{label} 조회 실패")
    now = datetime.now(KST)
    items = _select(rows, topic, now)
    path = CACHE / f"{topic}.json"
    status = "live" if items else "unavailable"
    fetched = now
    if items:
        try:
            _save(path, now, items)
        except OSError:
            warnings.append("뉴스 캐시 저장 실패")
    elif warnings:
        try:
            if path.is_file() and not path.is_symlink() and path.stat().st_size <= _MAX_BYTES:
                saved = json.loads(path.read_text(encoding="utf8"))
                stamp = datetime.fromisoformat(saved["fetched"]).astimezone(KST)
                if timedelta(0) <= now - stamp <= _WINDOW:
                    items = _select(saved["items"], topic, now)
                    if items:
                        status, fetched = "cached", stamp
                        warnings.append("실시간 확인 불가 · 이전에 수집된 기사입니다.")
        except (OSError, ValueError, TypeError, KeyError, OverflowError):
            warnings.append("이전 수집 자료를 읽을 수 없습니다.")
    if not items:
        warnings.append("최근 72시간 내 원문과 발행 시각을 확인할 수 있는 기사가 없습니다.")
    return {"as_of": _time(fetched), "topic": topic, "status": status, "warnings": warnings,
            "items": [{**item, "date": _time(datetime.fromisoformat(item["date"]).astimezone(KST))}
                      for item in items[:limit]]}
