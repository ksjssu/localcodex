"""특이점이 온다 추천글에서 발언 확인 후보만 찾는다."""
import re
from datetime import date
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

BOARD = "https://gall.dcinside.com/mgallery/board/"
PEOPLE = {
    "샘 올트먼": "알트만|올트먼|올트만|altman", "일론 머스크": "머스크|musk",
    "얀 르쿤": "르쿤|러쿤|lecun", "데미스 허사비스": "허사비스|하사비스|hassabis",
    "안드레이 카파시": "카파시|카르파티|karpathy", "제프리 힌턴": "힌튼|힌턴|hinton",
    "다리오 아모데이": "아모데이|amodei", "일리야 수츠케버": "수츠케버|일리야|sutskever",
    "젠슨 황": "젠슨황|젠슨 황", "레이 커즈와일": "커즈와일|kurzweil",
    "앤드루 응": "앤드루 응|앤드류 응", "요슈아 벤지오": "벤지오|bengio",
}
TOPICS = {
    "Grok 개발": "그록|grok", "초지능·AGI 전망": "초지능|초인공지능|agi|인공일반지능",
    "AI와 일자리": "일자리|노동|직업|하고 싶은 일", "학습·추론": "학습|추론",
    "AI 안전": "위험|안전|정렬", "AI 연구": "인공지능|AI|지능|모델|LLM|로봇",
}


def _source(html):
    for link in BeautifulSoup(html, "html.parser").select(".write_div a[href]"):
        href = str(link["href"])
        if not re.fullmatch(r"https://[\w./?&%:=#_-]+", href):
            continue
        url = urlsplit(href)
        host = url.netloc.lower().removeprefix("www.")
        if host in {"x.com", "twitter.com"} and re.fullmatch(r"/\w+/status/\d+", url.path):
            return href.split("?")[0]
        if host in {"aitimes.com", "reuters.com", "techcrunch.com", "openai.com",
                    "anthropic.com", "deepmind.google", "youtube.com", "youtu.be"} and len(url.path) > 1:
            return href
    return None


def collect(get):
    html = get(BOARD + "lists/?id=thesingularity&exception_mode=recommend")
    rows = BeautifulSoup(html, "html.parser").select("tr.ub-content[data-no]")
    if not rows:
        raise ValueError("특이점이 온다 추천글 목록을 읽을 수 없습니다")
    items = []
    for row in rows:
        subject, title, stamp = (row.select_one(css) for css in
                                 (".gall_subject", ".gall_tit a", ".gall_date[title]"))
        number = str(row["data-no"])
        if not (subject and title and stamp and number.isdigit()):
            continue
        text = title.get_text(strip=True)
        if "공지" in subject.text or re.search("루머|썰|찌라시|카더라|근황|ㅋㅋ|차단|조롱", text):
            continue
        if "정보" not in subject.text and not re.search('[“":]|발언|인터뷰|강연', text):
            continue
        person = next((k for k, v in PEOPLE.items() if re.search(v, text, re.IGNORECASE)), None)
        topic = next((k for k, v in TOPICS.items() if re.search(v, text, re.IGNORECASE)), None)
        if not person or not topic:
            continue
        try:
            day = date.fromisoformat(str(stamp["title"])[:10])
        except ValueError:
            continue
        url = BOARD + "view/?id=thesingularity&no=" + number
        item = {"title": f"{person} · {topic}", "url": url, "date": day, "score": 0,
                    "headline": text if len(text) <= 80 and len(text.split()) <= 18 else "",
                    "note": "특이점이 온다 추천글 · 게시일 기준 · 발언 원문 미확인"}
        try:
            source = _source(get(url))
            if source:
                item.update(original=source, score=1)
        except (OSError, ValueError):
            item["note"] = f"{item['note']} · 게시글 본문 조회 실패"
        items.append(item)
        if len(items) == 3:
            break
    return items
