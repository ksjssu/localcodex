"""Small local verification loop for routing code, Office files and daily research."""
import argparse
import difflib
import hashlib
import json
import subprocess
import sys
from dataclasses import asdict
from http.client import HTTPConnection, HTTPException
from pathlib import Path
from tempfile import mkdtemp

import experiments
import memory
import metrics
import roles
from harness import MAX_SOURCE, load_task, read_source, verify
from office import check_office

HERE = Path(__file__).resolve().parent
RUNS = Path.home() / ".local" / "state" / "research-assistant"
ERRORS = (OSError, HTTPException, ValueError, RuntimeError, KeyError, TypeError)


def ollama(path, payload=None):
    connection = HTTPConnection("127.0.0.1", 11434, timeout=120)
    try:
        body = json.dumps(payload, ensure_ascii=False).encode() if payload else None
        connection.request("POST" if body else "GET", path, body, {"Content-Type": "application/json"})
        response = connection.getresponse()
        if response.status != 200:
            raise RuntimeError(f"Ollama 요청 실패 (HTTP {response.status})")
        data = json.loads(response.read(1_000_000))
        if not isinstance(data, dict):
            raise TypeError("Ollama 응답 형식 오류")
        return data
    except ConnectionRefusedError as exc:
        raise RuntimeError("WSL의 127.0.0.1:11434에서 Ollama가 응답하지 않습니다.") from exc
    finally:
        connection.close()


def propose(task, current, failure, model, *, trace=None, multi=False, notes=(), guide=""):
    return roles.repair(ollama, model, task, current, failure, trace=trace if trace is not None else [],
                        multi=multi, notes=notes, guide=guide)


def save(folder, report):
    temp = folder / "result.tmp"
    temp.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    temp.replace(folder / "result.json")


def run(task, folder, *, candidates=(), model=None, attempts=3, timeout=60, resume=None,
        multi=False, project=None, guide=""):
    if (multi or guide) and not model:
        raise ValueError("역할별 검토와 개선 지침은 --ollama로 모델을 지정해야 합니다.")
    if not 1 <= attempts <= 10 or not 1 <= timeout <= 600:
        raise ValueError("수정 횟수는 1~10회, 회차별 검사 시간은 1~600초로 지정하세요.")
    fingerprint = hashlib.sha256(json.dumps(asdict(task), sort_keys=True).encode()).hexdigest()
    report = {"goal": task.goal, "target": task.target, "model": model, "task_id": fingerprint,
              "limit": attempts, "timeout": timeout, "status": "running", "history": []}
    report.update(multi=multi, project=project, guide=guide)
    notes = []
    if project is not None:
        entries = memory.recall(RUNS, project)
        notes = [row["text"] for row in entries]
        report["memory_ids"] = [row["id"] for row in entries]
    save(folder, report)
    source = task.original
    seen = set()
    try:
        if resume is not None:
            previous = json.loads((resume / "result.json").read_text(encoding="utf8"))
            if previous["task_id"] != fingerprint or not previous["history"]:
                raise ValueError("작업이나 입력이 변경됐거나 재검증할 기록이 없습니다.")
            settings = (previous.get("multi", False), previous.get("project"), previous.get("guide", ""))
            if settings != (multi, project, guide):
                raise ValueError("이전 실행의 검토 방식, 프로젝트, 개선 지침과 같아야 합니다.")
            source = read_source(resume / f"attempt-{len(previous['history']) - 1}.txt")
            report["resumed_from"] = str(resume.resolve())
        for index in range(attempts + 1):
            if not isinstance(source, str) or not source.strip() or "\0" in source or len(source.encode()) > MAX_SOURCE:
                raise ValueError("비어 있거나 잘못된 소스 또는 48KB를 초과한 수정안입니다.")
            if source in seen:
                report["status"] = "repeated"
                break
            seen.add(source)
            name = f"attempt-{index}.txt"
            (folder / name).write_text(source, encoding="utf8")
            results = verify(task, source, timeout)
            record = {"snapshot": name, "checks": results, "roles": []}
            report["history"].append(record)
            save(folder, report)
            failure = results[-1] if results[-1]["exit"] else None
            if not failure and multi and source != task.original:
                verdict = roles.review(ollama, model, task, source)
                record["roles"].append({"role": "reviewer", **verdict})
                if not verdict["approved"]:
                    failure = {"review": verdict["feedback"]}
            if not failure:
                if source != task.original:
                    patch = difflib.unified_diff(task.original.splitlines(), source.splitlines(),
                                                 "a/" + task.target, "b/" + task.target, lineterm="")
                    (folder / "change.diff").write_text("\n".join(patch) + "\n", encoding="utf8")
                report["status"] = "passed"
                break
            if index == attempts:
                report["status"] = "limit"
                break
            if model:
                source = propose(task, source, failure, model, trace=record["roles"],
                                 multi=multi, notes=notes, guide=guide)
                save(folder, report)
            elif index < len(candidates):
                source = read_source(candidates[index])
            else:
                report["status"] = "needs_fix"
                break
    except KeyboardInterrupt:
        report["status"] = "interrupted"
        raise
    except ERRORS as exc:
        report.update(status="error", error=str(exc))
    finally:
        save(folder, report)
    if project is not None:
        summary = (f"코드 검증 {fingerprint[:12]} · {report['status']} · 검사 {len(report['history'])}회"
                   f" · {folder.name}")
        memory.remember(RUNS, project, summary, kind="run")
    return report


def memory_command(args):
    if args.add is not None:
        print("기록 번호", memory.remember(RUNS, args.project, args.add))
    elif args.forget is not None:
        if not memory.forget(RUNS, args.project, args.forget):
            raise ValueError("이 프로젝트에 해당 기록이 없습니다.")
        print("기록 삭제 완료", args.forget)
    else:
        rows = memory.recall(RUNS, args.project, args.search, args.limit)
        for row in rows:
            print(row["id"], row["created_at"], row["kind"], row["text"])
        if not rows:
            print("일치하는 기록이 없습니다.")


def evaluate_command(args):
    evaluation = metrics.evaluate(args.csv, args.baseline)
    markdown = metrics.render(evaluation)
    if args.output:
        with args.output.open("x", encoding="utf8") as out:
            out.write(markdown)
        print("평가 보고서", args.output)
    else:
        print(markdown, end="")
    if args.project:
        rows = evaluation["comparisons"]
        paired = sum(len(row["seeds"]) for row in rows)
        tradeoffs = sum(row["tradeoff"] for row in rows)
        summary = (f"라우팅 평가 · 기준 {args.baseline[:80]} · {evaluation['row_count']}행 · "
                   f"비교 {len(rows)}건 · 공통 시드 {paired}쌍 · 지표 상충 {tradeoffs}건")
        memory.remember(RUNS, args.project, summary, kind="evaluation")


def experiment_command(args, folder):
    result = experiments.compare(args.learn, args.holdout, folder, model=args.ollama,
                                 attempts=args.attempts, timeout=args.timeout, run=run, api=ollama)
    for n, pair in enumerate(result["pairs"], 1):
        print(f"평가 {n} · 기존 {pair['baseline']['status']} · 변경 {pair['revised']['status']}")
    decision = "검토 후보" if result["candidate_for_review"] else "기존 지침 유지"
    summary = (f"하네스 실험 · 개선 {result['gains']}건 · 퇴보 {result['regressions']}건 · "
               f"{decision} · {folder.name}")
    print(summary)
    if args.project:
        memory.remember(RUNS, args.project, summary, kind="experiment")


def main():
    parser = argparse.ArgumentParser(description="로컬 연구 비서의 검증 도구")
    commands = parser.add_subparsers(dest="command", required=True)
    code = commands.add_parser("code", help="코드 원본과 수정안을 차례로 검증")
    code.add_argument("task", type=Path)
    source = code.add_mutually_exclusive_group()
    source.add_argument("--candidate", action="append", type=Path, default=[])
    source.add_argument("--ollama", nargs="?", const="qwen3.5:4b", metavar="MODEL")
    code.add_argument("--attempts", type=int, default=3)
    code.add_argument("--timeout", type=int, default=60)
    code.add_argument("--resume", type=Path, help="이전 실행 폴더의 마지막 수정안부터 재검증")
    code.add_argument("--multi-agent", action="store_true", help="계획, 구현, 검토를 독립적으로 호출")
    code.add_argument("--guide", type=Path, help="직접 검토한 개선 지침 파일")
    code.add_argument("--project", help="최근 기억을 읽고 실행 요약을 남길 프로젝트")
    memo = commands.add_parser("memory", help="프로젝트별 장기 기억 저장·조회·삭제")
    memo.add_argument("project")
    action = memo.add_mutually_exclusive_group()
    action.add_argument("--add", metavar="NOTE")
    action.add_argument("--forget", type=int, metavar="ID")
    action.add_argument("--search", default="", metavar="TEXT")
    memo.add_argument("--limit", type=int, default=10)
    evaluation = commands.add_parser("evaluate", help="시나리오와 시드별 라우팅 성능 비교")
    evaluation.add_argument("csv", type=Path)
    evaluation.add_argument("--baseline", required=True)
    evaluation.add_argument("--output", type=Path)
    evaluation.add_argument("--project")
    experiment = commands.add_parser("experiment", help="별도 과제에서 개선 지침의 효과 비교")
    experiment.add_argument("--learn", type=Path, required=True)
    experiment.add_argument("--holdout", type=Path, action="append", required=True)
    experiment.add_argument("--ollama", default="qwen3.5:4b", metavar="MODEL")
    experiment.add_argument("--attempts", type=int, default=3)
    experiment.add_argument("--timeout", type=int, default=60)
    experiment.add_argument("--project", help="실험 결과만 기록할 프로젝트")
    office = commands.add_parser("office", help="Office 파일 구조와 필수 문구 검사")
    office.add_argument("file", type=Path)
    office.add_argument("--require", action="append", default=[])
    brief = commands.add_parser("brief", help="AI·통신 뉴스 수집 및 검사")
    brief.add_argument("--translate", action="store_true")
    brief.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.command == "memory":
        memory_command(args)
        return 0
    if args.command == "evaluate":
        evaluate_command(args)
        return 0
    if args.command == "office":
        print(check_office(args.file, args.require))
        return 0
    if args.command == "brief":
        cmd = [sys.executable, "-B", str(HERE.parent / "AI-통신-브리핑" / "digest.py")]
        if args.translate:
            cmd.append("--translate")
        if args.output:
            cmd.extend(["--output", str(args.output)])
        return subprocess.call(cmd)
    RUNS.mkdir(mode=0o700, parents=True, exist_ok=True)
    folder = Path(mkdtemp(prefix=args.command + "-", dir=RUNS))
    print("실행 기록", folder, flush=True)
    if args.command == "experiment":
        experiment_command(args, folder)
        return 0
    task = load_task(args.task)
    report = run(task, folder, candidates=args.candidate, model=args.ollama,
                 attempts=args.attempts, timeout=args.timeout, resume=args.resume,
                 project=args.project, multi=args.multi_agent,
                 guide=experiments.read_guide(args.guide) if args.guide else "")
    for index, record in enumerate(report["history"]):
        rejected = any(r.get("approved") is False for r in record["roles"])
        outcome = "검토 반려" if rejected else ("검사 실패" if record["checks"][-1]["exit"] else "검사 통과")
        print(f"{index}회차", outcome, *[r["role"] for r in record["roles"]])
    print("종료 상태", report["status"], report.get("error", ""))
    return {"passed": 0, "error": 2}.get(report["status"], 1)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except ERRORS as error:
        sys.exit(str(error))
