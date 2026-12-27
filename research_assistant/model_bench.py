"""Three reproducible local smoke checks. No downloads or cloud requests."""
import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import monotonic

import assistant
import harness
import model_options

OUTPUT = Path.home() / ".local/state/signal-lab/models/bench.json"
TOOL = {"type": "function", "function": {
    "name": "compare_delivery",
    "description": "두 라우팅 프로토콜의 전달률을 주어진 노드 수에서 비교합니다.",
    "parameters": {"type": "object", "properties": {"nodes": {"type": "integer"}},
                   "required": ["nodes"], "additionalProperties": False},
}}
TEST = """from solution import positive_sum
assert positive_sum([2, -5, 1]) == 3
assert positive_sum([]) == 0
assert positive_sum([-9, 0]) == 0
assert positive_sum([8, 9, -4]) == 17
print('VERIFIED')
"""
TASK = harness.Task("양수만 합산하기", "solution.py", "def positive_sum(xs): return sum(xs)",
                    {"check.py": TEST}, [["python3", "-B", "check.py"]])


def memory_split(name):
    """Ollama /api/ps reports placement, not GPU compute utilization."""
    for row in assistant.ollama("/api/ps")["models"]:
        if row.get("name") == name:
            total, gpu = row.get("size"), row.get("size_vram")
            if isinstance(total, int) and isinstance(gpu, int) and 0 <= gpu <= total and total:
                ratio = round(100 * gpu / total)
                return ratio, 100 - ratio
    return None, None


def measure(name: str) -> dict:
    info = model_options.resolve(name)
    start = monotonic()
    counts = []

    def query(text, **kwargs):
        payload = {"model": name, "messages": [{"role": "user", "content": text}],
                   "stream": False, "options": {"seed": 42, "temperature": 0, "num_predict": 256},
                   **kwargs}
        if info["thinking"]:
            payload["think"] = False
        reply = assistant.ollama("/api/chat", payload)
        if reply.get("eval_duration", 0) > 0 and reply.get("eval_count", 0) > 0:
            counts.append((reply["eval_count"], reply["eval_duration"]))
        return reply["message"]

    answer = query("세 노드의 전달률은 각각 ‘가’ 87%, ‘나’ 81%, ‘다’ 84%입니다. "
                   "전달률이 두 번째로 높은 노드의 이름을 한 글자로만 답하세요.")
    korean = answer["content"].strip() == "다"
    tools = None
    if info["tools"]:
        reply = query("노드 37개에서 전달률을 비교하는 도구를 한 번 호출하세요.", tools=[TOOL])
        calls = reply.get("tool_calls") or []
        func = calls[0].get("function", {}) if len(calls) == 1 else {}
        tools = func.get("name") == "compare_delivery" and func.get("arguments") == {"nodes": 37}
    reply = query("다음 Python 함수를 양의 정수만 더하도록 수정하세요. 함수명은 유지하고 "
                  "source에 코드 전문만 반환하세요.\n" + TASK.original,
                  format={"type": "object", "properties": {"source": {"type": "string"}},
                          "required": ["source"], "additionalProperties": False})
    gpu, cpu = memory_split(name)
    coding = False
    try:
        candidate = json.loads(reply["content"])["source"]
    except (TypeError, KeyError, ValueError):
        candidate = None
    if isinstance(candidate, str) and 0 < len(candidate) < 4096:
        check = harness.verify(TASK, candidate, 10)[-1]
        coding = check["exit"] == 0 and check["output"].strip().endswith("VERIFIED")
    tps = round(1e9 * sum(n for n, _ in counts) / sum(d for _, d in counts), 2) if counts else None
    return {"model": name, "tested_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "korean": korean, "tools": tools, "coding": coding, "tokens_per_second": tps,
            "gpu_pct": gpu, "cpu_pct": cpu, "seconds": round(monotonic() - start, 2)}


def run(model=None):
    names = [row["name"] for row in model_options.inventory()["models"]]
    if model is not None:
        if model not in names:
            raise ValueError("설치된 로컬 대화 모델을 선택하세요.")
        names = [model]
    if not names:
        raise ValueError("실행 중인 Ollama와 로컬 대화 모델을 확인하세요.")
    OUTPUT.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if OUTPUT.is_symlink():
        raise ValueError("결과 파일은 일반 파일이어야 합니다.")
    results = {}
    if OUTPUT.is_file():
        results = {row["model"]: row for row in json.loads(OUTPUT.read_text())["results"]}
    labels = {True: "통과", False: "실패", None: "미지원"}
    for name in names:
        print(f"{name} 평가 중…", flush=True)
        row = measure(name)
        results[name] = row
        with NamedTemporaryFile("w", dir=OUTPUT.parent, encoding="utf8", delete=False) as temp:
            json.dump({"results": list(results.values())}, temp, indent=2, ensure_ascii=False)
        os.replace(temp.name, OUTPUT)
        split = f"GPU {row['gpu_pct']}% / CPU {row['cpu_pct']}%" if row["gpu_pct"] is not None else "배치 미확인"
        print(f"{name} · 한국어 {labels[row['korean']]} · 도구 {labels[row['tools']]} · "
              f"코딩 {labels[row['coding']]} · {row['tokens_per_second'] or '—'} 토큰/초 · "
              f"{split} · 전체 {row['seconds']}초", flush=True)
    return {"results": [results[name] for name in names]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", help="생략하면 설치된 로컬 대화 모델 전체를 순차 평가합니다.")
    try:
        run(parser.parse_args().model)
        print(OUTPUT)
    except assistant.ERRORS as exc:
        raise SystemExit(f"모델 평가 실패 · {exc}") from exc
