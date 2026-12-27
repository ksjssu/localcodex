"""Discover local chat models without loading them or contacting an external provider."""

from http.client import HTTPException

import local_catalog

_ERRORS = (OSError, HTTPException, ValueError, TypeError, KeyError)


def _count(value):
    return value if type(value) is int and value > 0 else 0


def _local(row):
    return (local_catalog.local(row) and all(part not in ("", ".", "..")
                                            for part in row["name"].split("/")))


def _rows(endpoint):
    rows = local_catalog.request(endpoint)["models"]
    if not isinstance(rows, list):
        raise TypeError("Ollama 모델 목록 형식 오류")
    return [row for row in rows if isinstance(row, dict) and isinstance(row.get("name"), str)]


def _available(selected=None):
    installed = _rows("/api/tags")
    # Never trust a positive match if the same alias also has a remote entry.
    blocked = {row["name"] for row in installed if not _local(row)}
    try:
        active = _rows("/api/ps")
    except _ERRORS:
        active = []  # Running-model stats are optional on older servers.
    blocked.update(row["name"] for row in active if not _local(row))
    running = {row["name"]: row for row in active}
    results = {}
    for row in installed:
        name = row["name"]
        if name in blocked or name in results or (selected is not None and name != selected):
            continue
        try:
            info = local_catalog.request("/api/show", {"model": name})
        except _ERRORS:
            continue
        caps = info.get("capabilities")
        if (not isinstance(caps, list) or "completion" not in caps
                or info.get("remote_host") or info.get("remote_model")):
            continue
        meta = info.get("model_info")
        maximum = 0
        if isinstance(meta, dict):
            maximum = _count(meta.get(f"{meta.get('general.architecture')}.context_length"))
        loaded = running.get(name, {})
        context = min(local_catalog.CONTEXT, maximum or local_catalog.CONTEXT,
                      _count(loaded.get("context_length")) or local_catalog.CONTEXT)
        results[name] = {
            "name": name, "context": context, "vision": "vision" in caps,
            "thinking": "thinking" in caps, "tools": "tools" in caps,
            "size_bytes": _count(row.get("size")), "loaded": name in running,
            "vram_bytes": _count(loaded.get("size_vram")),
        }
    return sorted(results.values(), key=lambda m: (m["name"] != local_catalog.DEFAULT_MODEL, m["name"]))


def inventory() -> dict:
    try:
        models = _available()
    except _ERRORS:
        return {"state": "offline", "models": [], "default": local_catalog.DEFAULT_MODEL}
    return {"state": "ready" if models else "missing", "models": models,
            "default": models[0]["name"] if models else local_catalog.DEFAULT_MODEL}


def resolve(name: str | None, *, tools=False) -> dict:
    """Re-check the exact alias before use. Never silently replace an explicit choice."""
    if name is not None and not _local({"name": name}):
        raise ValueError("올바른 로컬 모델 이름을 선택하세요.")
    try:
        models = _available(name)
    except _ERRORS as exc:
        raise RuntimeError("로컬 Ollama에 연결할 수 없습니다.") from exc
    if not models:
        raise ValueError("설치된 로컬 대화 모델을 확인하세요.")
    for item in models:
        if not tools or item["tools"]:
            return item
    raise ValueError("이 작업에는 도구 호출을 지원하는 로컬 모델이 필요합니다.")


def chat_options(model_dict: dict, data: dict) -> dict:
    """Translate only the three supported UI settings into an Ollama chat request."""
    if not isinstance(data, dict) or data.keys() - {"think", "temperature", "num_predict"}:
        raise ValueError("지원하지 않는 모델 설정입니다.")
    think = data.get("think", False)
    temperature = data.get("temperature", 0.25)
    predict = data.get("num_predict", 3072)
    if type(think) is not bool or (think and not model_dict.get("thinking")):
        raise ValueError("이 모델의 추론 설정을 확인하세요.")
    if type(temperature) not in (int, float) or not 0 <= temperature <= 1.5:
        raise ValueError("온도는 0~1.5 사이 숫자여야 합니다.")
    if type(predict) is not int or not 128 <= predict <= 8192:
        raise ValueError("최대 출력 길이는 128~8192 사이 정수여야 합니다.")
    return {"think": think, "options": {"temperature": float(temperature), "num_predict": predict}}
