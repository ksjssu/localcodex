"""Run after setup: ~/.local/share/signal-lab/venv/bin/python -B scripts/verify_local.py
Use --live for real Qwen calls and --news for public RSS requests.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

APP = Path(__file__).resolve().parents[1] / "research_assistant"
EXAMPLES = APP / "examples"
MODEL = "qwen3.5:4b"


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def verify(work, home, live, news):
    # Scope all user state, CLI edits, generated files and simulator scratch paths to this run.
    prefix = home / ".local/share/signal-lab"
    python = prefix / "venv/bin/python"
    require(python.is_file(), "먼저 bash start.sh를 실행하세요.")
    scratch = work / "home"
    work = work / "sandbox"
    work.mkdir()
    installs = scratch / ".local/share"
    installs.mkdir(parents=True)
    (installs / "signal-lab").mkdir()
    (installs / "signal-lab/venv").symlink_to(prefix / "venv")
    for name in ("the-one", "ns3"):
        src = home / ".local/share/research-assistant" / name
        shutil.copytree(src, installs / "research-assistant" / name, symlinks=True)
    os.environ["PATH"] = f"{prefix}/bin:{home}/.local/bin:" + os.environ["PATH"]
    os.environ["HOME"] = str(scratch)
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    sys.path[:0] = [str(APP.parent), str(APP)]
    from research_assistant.export import export_report
    from research_assistant.harness import Task
    from research_assistant.harness import verify as sandbox
    from research_assistant.metrics import evaluate
    from research_assistant.office import check_office

    def run(*cmd):
        proc = subprocess.run(cmd, cwd=work, capture_output=True, text=True, timeout=300,
                              stdin=subprocess.DEVNULL, check=False)
        require(proc.returncode == 0, f"{Path(str(cmd[0])).name} 실패 · {(proc.stderr or proc.stdout)[-450:]}")
        return proc.stdout

    cli = ["bash", APP / "codex-local"]
    assistant = [python, "-B", APP / "assistant.py"]
    run(*assistant, "memory", "test", "--add", "DTN 시드")
    require("DTN" in run(*assistant, "memory", "test", "--search", "dtn"), "기억 검색 실패")
    require("DTN" not in run(*assistant, "memory", "other"), "프로젝트 격리 실패")
    print("PASS  프로젝트 기억과 격리", flush=True)
    reports = work / "simulation"
    run(python, "-B", APP / "one_runner.py", reports)
    expected = list((EXAMPLES / "one/reports").glob("*.txt"))
    require(len(expected) == 6 and all((reports / "reports" / p.name).read_bytes() == p.read_bytes()
                                       for p in expected), "The ONE 결과 불일치")
    ns3 = json.loads(run(python, "-B", APP / "ns3_runner.py"))
    require(ns3 == json.loads((EXAMPLES / "ns3/result.json").read_text()), "ns-3 결과 불일치")
    print("PASS  The ONE 6회와 ns-3 경로 전환 재현", flush=True)
    manifest = reports / "runs.csv"
    text = run(*assistant, "evaluate", manifest, "--baseline", "EpidemicRouter")
    require(text == (EXAMPLES / "one/RESULT.md").read_text(), "집계 결과 불일치")
    values = evaluate(manifest, "EpidemicRouter")
    for ext in ("docx", "pptx", "xlsx"):
        output = work / f"report.{ext}"
        output.write_bytes(export_report(values, ext))
        check_office(output, ["EpidemicRouter", "SprayAndWaitRouter"])
        with ZipFile(output) as archive:
            require(archive.testzip() is None, f"{ext} 파일 손상")
    print("PASS  실험 분석과 DOCX·PPTX·XLSX 구조 및 내용", flush=True)
    if news:
        for topic in ("ai", "telecom"):
            items = run(*cli, "news", topic, "--limit", "3")
            require("실시간 조회" in items and "https://" in items, f"{topic} 뉴스 원문 조회 실패")
        print("PASS  AI·통신 실시간 뉴스 링크", flush=True)
    if not live:
        return
    from pptx import Presentation

    # Keep a verifier outside the agent workspace; never execute a model-written file directly.
    original = "def positive_sum(values):\n    return sum(values)\n"
    checks = ("from example import positive_sum\nassert positive_sum([1,-2,3])==4\n"
              "assert positive_sum([0,-1,-2,0])==0\nassert positive_sum([])==0\n")
    (work / "example.py").write_text(original)
    (work / "check.py").write_text(checks)
    run(*cli, "exec", "example.py의 positive_sum 함수가 양수만 더하도록 수정해 줘. example.py만 바꾸고 python3 -B check.py를 실행해 줘.")
    require((work / "check.py").read_text() == checks, "검증 파일 변경 감지")
    task = Task("양수 합계", "example.py", original, {"check.py": checks}, [["python3", "-B", "check.py"]])
    result = sandbox(task, (work / "example.py").read_text(), 15)
    require(result[-1]["exit"] == 0, "Qwen 코드 수정 검증 실패")
    print("PASS  로컬 Codex의 Python 수정 및 독립 검사", flush=True)
    deck = Presentation()
    deck.slides.add_slide(deck.slide_layouts[5]).shapes.title.text = "연구 예제"
    deck.slides.add_slide(deck.slide_layouts[5]).shapes.title.text = "두 번째 페이지"
    slide = work / "검증 문서.pptx"
    deck.save(str(slide))
    before = slide.read_bytes()
    run(*cli, "set-name", "테스트")
    run(*cli, "exec", "검증 문서.pptx의 첫 슬라이드에 내 이름을 넣은 새 사본을 만들어 줘.")
    require(slide.read_bytes() == before, "원본 프레젠테이션 변경 감지")
    with ZipFile(slide) as old, ZipFile(work / "검증 문서_테스트.pptx") as new:
        changed = [f for f in old.namelist() if old.read(f) != new.read(f)]
        require(old.namelist() == new.namelist() and changed == ["ppt/slides/slide1.xml"]
                and "테스트".encode() in new.read(changed[0]), "표지 수정 검증 실패")
    print("PASS  실제 로컬 모델의 PPTX 표지 수정 및 원본 보존", flush=True)
    for case in ("route", "spray"):
        run(*assistant, "code", EXAMPLES / case / "task.json", "--multi-agent", "--ollama", MODEL, "--attempts", "2")
        print(f"PASS  {case} 계획·구현·검토", flush=True)
    report = run(*assistant, "experiment", "--learn", EXAMPLES / "spray/task.json", "--holdout",
                 EXAMPLES / "route/task.json", "--attempts", "2", "--ollama", MODEL)
    print("PASS  하네스 비교 실행", report.splitlines()[-1].rsplit(" · ", 1)[0], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--news", action="store_true", help="공개 뉴스 피드를 실제 조회합니다.")
    parser.add_argument("--live", action="store_true", help="설치된 Qwen3.5 4B로 실제 코딩과 문서 편집을 실행합니다.")
    options = parser.parse_args()
    user_home = Path.home()
    cache = user_home / ".cache"
    cache.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="signal-verify-", dir=cache) as temp:
        verify(Path(temp), user_home, options.live, options.news)
