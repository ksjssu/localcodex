"""Propose a repair guide on one task, then compare it on untouched tasks."""

import json
from pathlib import Path
from time import monotonic

from harness import load_task
from roles import ask


def read_guide(path: Path) -> str:
    if not path.is_file() or path.stat().st_size > 8192:
        raise ValueError("개선 지침 파일의 크기를 확인하세요.")
    text = path.read_text(encoding="utf8").strip()
    if not text or len(text) > 1800:
        raise ValueError("개선 지침은 1~1,800자로 제한합니다.")
    return text


def compare(learn, holdout, folder, *, model, attempts, timeout, run, api):
    tasks = [load_task(path) for path in [learn, *holdout]]
    if len(tasks) < 2 or len({t.original.strip() for t in tasks}) != len(tasks):
        raise ValueError("개선용 과제와 별도 평가용 과제마다 다른 원본 소스가 필요합니다.")

    def trial(task, name, advice=""):
        dest = folder / name
        dest.mkdir()
        start = monotonic()
        result = run(task, dest, model=model, attempts=attempts, timeout=timeout, guide=advice)
        if result["status"] == "error":
            raise RuntimeError(f"{name} 실행 오류 · {result['error']}")
        return result, {"run": name, "status": result["status"], "task_id": result["task_id"],
                        "repairs": len(result["history"]) - 1, "seconds": round(monotonic() - start, 3)}

    # Generate guidance before running any held-out checks. Keep evaluation data out of the prompt.
    training, summary = trial(tasks[0], "learn")
    failures = [item["checks"][-1] for item in training["history"] if item["checks"][-1]["exit"]]
    if not failures:
        raise ValueError("개선용 과제는 원본이 이미 통과해 학습할 실패가 없습니다.")
    prompt = {"goal": tasks[0].goal, "failures": failures[:3], "status": training["status"]}
    proposed = ask(api, model, "As a harness designer propose a short reusable repair checklist "
                   "based only on observed errors. No task names, solutions, shell commands, "
                   "code or changes to tests or permissions. Write in Korean.",
                   prompt, {"guide": "string"})["guide"].strip()
    (folder / "guide.txt").write_text(proposed + "\n", encoding="utf8")
    pairs = []
    for index, task in enumerate(tasks[1:], 1):
        pair = {}
        for label, guide in (("baseline", ""), ("revised", proposed)):
            _, row = trial(task, f"{index}-{label}", guide)
            pair[label] = row
        pairs.append(pair)
    gains = sum(p["baseline"]["status"] != "passed" and p["revised"]["status"] == "passed"
                for p in pairs)
    regressions = sum(p["baseline"]["status"] == "passed" and p["revised"]["status"] != "passed"
                      for p in pairs)
    result = {"model": model, "learn": summary, "pairs": pairs, "gains": gains,
              "regressions": regressions, "candidate_for_review": bool(gains and not regressions)}
    (folder / "comparison.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                                             encoding="utf8")
    return result
