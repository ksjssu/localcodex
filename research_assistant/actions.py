"""Dashboard actions restricted to the two shipped, sandboxed routing cases."""

from pathlib import Path
from tempfile import mkdtemp

import assistant
import experiments
import memory
from harness import MAX_SOURCE, load_task, read_source

_TASKS = {name: assistant.HERE / "examples" / name / "task.json" for name in ("route", "spray")}
_COMMON = {"case", "project", "attempts"}


def cases() -> dict:
    result = {}
    for name, path in _TASKS.items():
        task = load_task(path)
        result[name] = {"goal": task.goal, "source": task.original, "target": task.target}
    return result


def _options(data, allowed):
    if not isinstance(data, dict) or data.keys() - allowed:
        raise ValueError("지원하지 않는 실행 옵션입니다.")
    case = data.get("case")
    if not isinstance(case, str) or case not in _TASKS:
        raise ValueError("라우팅 예제를 선택하세요.")
    project = data.get("project", "DTN")
    if not isinstance(project, str) or not project.strip() or len(project) > 120 or not project.isprintable():
        raise ValueError("프로젝트 이름은 한 줄로 1~120자까지 입력하세요.")
    attempts = data.get("attempts", 2)
    if type(attempts) is not int or not 1 <= attempts <= 3:
        raise ValueError("수정 횟수는 1~3 사이 정수여야 합니다.")
    return case, project.strip(), attempts


def _folder(prefix):
    assistant.RUNS.mkdir(mode=0o700, parents=True, exist_ok=True)
    return Path(mkdtemp(dir=assistant.RUNS, prefix=prefix))


def _step(record):
    checks = record["checks"]
    roles = record["roles"]
    output = "\n".join(c["output"].strip() for c in checks if c["output"].strip())
    return {
        "passed": all(c["exit"] == 0 for c in checks) and all(r.get("approved", True) for r in roles),
        "output": output[-2400:],
        "roles": [r["role"] for r in roles],
        "feedback": "\n".join(r.get("feedback", r.get("plan", "")) for r in roles
                              if r.get("feedback") or r.get("plan")),
    }


def code(data: dict, model: str) -> dict:
    case, project, attempts = _options(data, _COMMON | {"mode", "source", "goal"})
    mode = data.get("mode")
    if mode not in ("verify", "example", "repair", "multi"):
        raise ValueError("검증 방식을 선택하세요.")
    inference = mode in ("repair", "multi")
    if inference and not model:
        raise ValueError("코드 수정에 사용할 로컬 모델이 필요합니다.")
    path = _TASKS[case]
    task = load_task(path)
    source = data.get("source", task.original)
    if not isinstance(source, str) or not source.strip() or "\0" in source or len(source.encode()) > MAX_SOURCE:
        raise ValueError("소스는 비어 있지 않은 UTF-8 텍스트로 48KB까지 입력하세요.")
    goal = data.get("goal", "")
    if not isinstance(goal, str) or len(goal) > 1500 or any(
            not (c.isprintable() or c in "\t\n\r") for c in goal):
        raise ValueError("추가 지시사항은 1,500자 이내의 일반 텍스트로 입력하세요.")
    task.original = source
    if goal.strip():
        task.goal += "\n추가 지시사항\n" + goal.strip()
    candidates = [path.parent / ("fixed.cpp" if case == "route" else "fixed.java")] if mode == "example" else []
    folder = _folder("code-")
    result = assistant.run(task, folder, candidates=candidates, model=model if inference else None,
                           attempts=attempts, multi=mode == "multi", project=project)
    steps = [_step(record) for record in result["history"]]
    diff = folder / "change.diff"
    return {
        "run_id": folder.name, "status": result["status"], "history": steps,
        "source": read_source(folder / f"attempt-{len(steps)-1}.txt") if steps else source,
        "diff": diff.read_text(encoding="utf8") if diff.is_file() else "",
        "error": result.get("error", ""),
    }


def experiment(data: dict, model: str) -> dict:
    case, project, attempts = _options(data, _COMMON)
    if not model:
        raise ValueError("하네스 실험에 사용할 로컬 모델이 필요합니다.")
    other = "spray" if case == "route" else "route"
    folder = _folder("experiment-")
    result = experiments.compare(_TASKS[case], [_TASKS[other]], folder, model=model, attempts=attempts,
                                 timeout=60, run=assistant.run, api=assistant.ollama)
    summary = f"하네스 실험 · 개선 {result['gains']}건 · 퇴보 {result['regressions']}건 · {folder.name}"
    memory.remember(assistant.RUNS, project, summary, kind="experiment")
    return {**result, "run_id": folder.name, "guide": experiments.read_guide(folder / "guide.txt")}
