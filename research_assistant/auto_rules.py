"""Deterministic routing over a caller-supplied Ollama inventory."""

import re

import local_catalog

_CODE = re.compile(
    r"코딩|코드|디버깅|컴파일|구현|버그|리팩터|리팩토|파이썬|자바스크립트|\x60{3}|"
    r"(?<![a-z0-9])(?:code|coding|debug(?:ging)?|compile[rs]?|implement(?:ation)?|bug|refactor(?:ing)?|"
    r"traceback|python|java(?:script)?|typescript|c\+\+|sql|pytest|unit tests?)(?![a-z0-9])", re.IGNORECASE)
_RESEARCH = re.compile(
    r"논문|연구|보고서|문헌|실험|수식|통계|비교|분석|시뮬레|그래프|"
    r"(?<![a-z0-9])(?:papers?|research|reports?|literature|experiments?|equations?|statistics|"
    r"compar(?:e|ison)|analys[ei]s|analy[sz]e|simulat(?:e|ion)s?|arxiv|pdf|ns-?3)(?![a-z0-9])", re.IGNORECASE)
_SMALL, _CODE_MODEL, _RESEARCH_MODEL = "qwen3.5:4b", "qwen3.5:9b", "gemma4:12b"
_ORDER = {
    "quick": (_SMALL, _CODE_MODEL, _RESEARCH_MODEL),
    "code": (_CODE_MODEL, _RESEARCH_MODEL, _SMALL),
    "research": (_RESEARCH_MODEL, _CODE_MODEL, _SMALL),
}


def classify(text: str) -> str:
    if not isinstance(text, str):
        raise TypeError("질문은 문자열이어야 합니다.")
    if _CODE.search(text):
        return "code"
    return "research" if _RESEARCH.search(text) else "quick"


def choose(text: str, models: list[dict], *, image: bool = False, thinking: bool = False) -> dict:
    """Prioritize compatible local models; otherwise keep the inventory's stable order."""
    order = _ORDER[classify(text)]
    eligible = [m for m in models if local_catalog.local(m)
                and (not image or m.get("vision") is True)
                and (not thinking or m.get("thinking") is True)]
    if not eligible:
        raise ValueError("요청한 기능을 지원하는 설치된 로컬 모델이 없습니다.")
    by_name = {m["name"]: m for m in eligible}
    return next((by_name[name] for name in order if name in by_name), eligible[0])
