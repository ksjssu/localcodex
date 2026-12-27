"""Project-local simulation snapshots, validated uploads and briefing data."""

import base64
import csv
import json
import re
import subprocess
import sys
import tempfile
from datetime import datetime
from io import BytesIO
from pathlib import Path
from urllib.parse import urlsplit
from zipfile import ZIP_DEFLATED, ZipFile
from zoneinfo import ZoneInfo

import assistant
import memory
import metrics
import one_runner
import sweep
from office import check_office

ROOT = assistant.RUNS
KST = ZoneInfo("Asia/Seoul")
BRIEF_ROOT = assistant.HERE.parent / "AI-통신-브리핑"
SAMPLE = assistant.HERE / "examples" / "one" / "runs.csv"


def project_name(body):
    name = body.get("project", "DTN")
    if not isinstance(name, str) or not name.strip() or len(name) > 64 or not name.isprintable():
        raise ValueError("프로젝트 이름은 1~64자입니다.")
    return name.strip()


def snapshot(path, baseline, key, project, name, case):
    evaluation = metrics.evaluate(path, baseline)
    if len(evaluation["comparisons"]) > 30:
        raise ValueError("한 번에 최대 30개 조건까지 비교할 수 있습니다.")
    series = []
    if case:
        with path.open(encoding="utf8") as src:
            for row in csv.DictReader(src):
                stat = metrics._one_report(path.parent, row["report"], 1)
                series.append({"scenario": row["scenario"], "name": row["protocol"], "seed": int(row["seed"]), **metrics._values(stat, 1)})
    return {"id": key, "project": project, "title": name, "config": case, "data": evaluation,
            "series": series, "date": datetime.now(KST).isoformat(timespec="seconds")}


def results(project, key):
    if key == "one":
        report = snapshot(SAMPLE, "EpidemicRouter", key, project, "The ONE · 기본 실험",
                          {"nodes": 30, "seeds": 3, "copies": 6})
        report["date"] = datetime.fromtimestamp(SAMPLE.stat().st_mtime, KST).isoformat(timespec="seconds")
        return report
    if not isinstance(key, str) or not re.fullmatch(r"lab-[a-z0-9_]{8}", key):
        raise ValueError("유효하지 않은 실험 번호입니다.")
    path = ROOT / key / "report.json"
    if not path.is_file() or path.resolve() != path:
        raise ValueError("실험을 찾을 수 없습니다.")
    report = json.loads(path.read_text(encoding="utf8"))
    if report["project"] != project or report["id"] != key:
        raise ValueError("이 프로젝트에 해당 실험이 없습니다.")
    return report


def history(project):
    summaries = []
    for path in ROOT.glob("lab-*/report.json"):
        try:
            row = results(project, path.parent.name)
        except (OSError, ValueError, KeyError):
            continue
        summaries.append({k: row[k] for k in ("id", "title", "date")})
    return sorted(summaries, key=lambda row: row["date"], reverse=True)[:100]


def experiment_archive(report):
    """Package only known simulator outputs, excluding all other files in the run folder."""
    case = report["config"]
    if not case:
        raise ValueError("The ONE 실험에서만 원본 보고서를 내려받을 수 있습니다.")
    root = SAMPLE.parent if report["id"] == "one" else ROOT / report["id"]
    groups = case["nodes"] if isinstance(case["nodes"], list) else None
    paths = ["runs.csv"]
    if groups:
        paths.append("sweep.json")
    for folder in ([f"RWP-{int(n)}/" for n in groups] if groups else [""]):
        if folder:
            paths.append(folder + "runs.csv")
        paths.append(folder + "experiment.txt")
        for seed in range(1, case["seeds"] + 1):
            for protocol in one_runner.PROTOCOLS:
                paths.append(f"{folder}reports/{protocol}_s{seed}_MessageStatsReport.txt")
    buffer = BytesIO()
    with ZipFile(buffer, "w", compression=ZIP_DEFLATED) as archive:
        for name in paths:
            path = root / name
            if not path.is_file() or path.resolve() != path or path.stat().st_size > 1_048_576:
                raise ValueError("실험 파일이 없거나 올바르지 않습니다.")
            archive.writestr(name, path.read_bytes())
        archive.writestr("analysis.md", metrics.render(report["data"]))
        archive.writestr("settings.json", json.dumps(case, indent=2))
    return buffer.getvalue()


def create(body, from_csv=False):
    project = project_name(body)
    ROOT.mkdir(parents=True, mode=0o700, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        work = Path(tmp)
        if from_csv:
            source, baseline = body["csv"], body["baseline"]
            if (not isinstance(source, str) or len(source) > 500_000 or source.count("\n") > 5000
                    or not isinstance(baseline, str) or not 1 <= len(baseline) <= 100):
                raise ValueError("CSV는 50만 자, 5천 행 이내이고 기준 프로토콜이 필요합니다.")
            path = work / "input.csv"
            path.write_text(source, encoding="utf8")
            try:
                with path.open(encoding="utf-8-sig", newline="") as stream:
                    if set(next(csv.reader(stream), [])) != metrics.FIELDS:
                        raise ValueError("웹에서는 6열 지표 CSV를 사용하세요. 보고서 경로는 CLI에서만 읽습니다.")
            except csv.Error as exc:
                raise ValueError("CSV 헤더를 읽지 못했습니다.") from exc
            case = None
            title = f"CSV · {baseline} 기준"
        else:
            case = {name: body[name] for name in ("nodes", "seeds", "copies")}
            if isinstance(case["nodes"], list):
                path = sweep.run(work, **case)
                counts = ", ".join(map(str, case["nodes"]))
            else:
                path = one_runner.simulate(work, **case)
                counts = str(case["nodes"])
            title = f"The ONE · {counts}노드 · {case['seeds']}시드"
            baseline = "EpidemicRouter"
        report = snapshot(path, baseline, "", project, title, case)
        folder = Path(tempfile.mkdtemp(prefix="lab-", dir=ROOT))
        report["id"] = folder.name
        for child in work.iterdir():
            child.rename(folder / child.name)
        (folder / "report.json").write_text(json.dumps(report, ensure_ascii=False, allow_nan=False), encoding="utf8")
        return report


def inspect_office(body):
    ext = body["type"]
    terms = body.get("terms", [])
    if ext not in ("pptx", "xlsx", "docx") or not isinstance(terms, list) or len(terms) > 20:
        raise ValueError("문서 형식 또는 필수 문구 개수를 확인하세요.")
    if not all(isinstance(t, str) and 0 < len(t) <= 100 for t in terms):
        raise ValueError("필수 문구는 1~100자입니다.")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / f"check.{ext}"
        path.write_bytes(base64.b64decode(body["file"], validate=True))
        return {"result": check_office(path, terms)}


def briefing(selected=""):
    directory = BRIEF_ROOT / "daily"
    dates = sorted((p.stem for p in directory.glob("????-??-??.md")
                    if p.is_file() and not p.is_symlink() and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", p.stem)),
                   reverse=True)
    if not dates:
        return {"dates": [], "date": "", "sections": []}
    day = selected or dates[0]
    if day not in dates:
        raise ValueError("브리핑 날짜를 확인하세요.")
    sections: list[dict] = []
    for line in (directory / f"{day}.md").read_text(encoding="utf8").splitlines():
        if line.startswith("## "):
            sections.append({"title": line[3:], "items": [], "warnings": []})
        elif sections:
            section = sections[-1]
            link = re.match(r"^- \[(.+?)\]\((https://[^)]+)\) · (.+)$", line)
            if link and urlsplit(link[2]).hostname:
                section["items"].append({"title": link[1], "url": link[2], "info": link[3], "notes": []})
            elif line.startswith("  - ") and section["items"]:
                ref = re.search(r"\]\((https://[^)]+)\)", line)
                if ref:
                    section["items"][-1]["ref"] = ref[1]
                else:
                    section["items"][-1]["notes"].append(line[4:])
            elif line.startswith("- "):
                section["warnings"].append(line[2:])
    return {"dates": dates, "date": day, "sections": sections}


def refresh(translate):
    cmd = [sys.executable, "-B", str(BRIEF_ROOT / "digest.py")]
    if translate:
        cmd.append("--translate")
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=210, check=False)
    if proc.returncode:
        raise RuntimeError((proc.stderr.strip() or "수집하지 못했습니다.")[-300:])
    return briefing()


def notes(body):
    project = project_name(body)
    op = body.get("operation", "list")
    if op == "add":
        memory.remember(ROOT, project, body["text"])
    elif op == "delete":
        if not memory.forget(ROOT, project, body["id"]):
            raise ValueError("이미 삭제됐거나 다른 프로젝트의 기록입니다.")
    elif op != "list":
        raise ValueError("지원하지 않는 기억 작업입니다.")
    return {"items": memory.recall(ROOT, project, body.get("search", ""), 100)}
