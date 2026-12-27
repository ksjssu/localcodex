"""Run paired The ONE scenarios, validate the reports and publish all exports together."""
import argparse
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile

import labdata
import metrics
from export import export_report
from office import check_office


def run(project="DTN", nodes=None, seeds=3, copies=6) -> dict:
    """Save each experiment to a fresh dashboard entry, then generate its files offline."""
    nodes = [30] if nodes is None else nodes
    report = labdata.create({"project": project, "nodes": nodes, "seeds": seeds, "copies": copies})
    root = labdata.ROOT / report["id"]
    destination = root / "exports"
    data = report["data"]
    required = [data["baseline"], "SprayAndWaitRouter", *(r["scenario"] for r in data["comparisons"])]
    with TemporaryDirectory(prefix=".verify-", dir=root) as temp:
        stage = Path(temp)
        for fmt in ("docx", "xlsx", "pptx"):
            path = stage / f"comparison.{fmt}"
            path.write_bytes(export_report(data, fmt))
            check_office(path, required)
        markdown = metrics.render(data).encode("utf8")
        (stage / "comparison.md").write_bytes(markdown)
        archive = stage / "experiment.zip"
        archive.write_bytes(labdata.experiment_archive(report))
        with ZipFile(archive) as bundle:
            if (bundle.testzip() is not None or bundle.read("analysis.md") != markdown
                    or bundle.read("runs.csv") != (root / "runs.csv").read_bytes()):
                raise ValueError("실험 ZIP의 결과와 원본을 대조할 수 없습니다.")
        paths = {p.suffix[1:]: str(destination / p.name) for p in stage.iterdir()}
        stage.rename(destination)
    summary = (f"{report['title']} · 사본 {copies}개 · 실행 {data['row_count']}회 · "
               f"지표 상충 {sum(c['tradeoff'] for c in data['comparisons'])}건 · 보고서 검증 완료")
    return {"id": report["id"], "files": paths, "summary": summary}


def _nodes(text):
    try:
        return [int(n) for n in text.split(",")]
    except ValueError as exc:
        raise argparse.ArgumentTypeError("노드 수를 10,12처럼 쉼표로 구분하세요.") from exc


def main():
    parser = argparse.ArgumentParser(description="The ONE 실행부터 보고서 검증까지 자동화합니다.")
    parser.add_argument("--project", default="DTN")
    parser.add_argument("--nodes", type=_nodes, default=[30], help="10~100 사이 노드 수 최대 3개, 예: 10,12")
    parser.add_argument("--seeds", type=int, default=3, help="1~5 사이의 시드 개수")
    parser.add_argument("--copies", type=int, default=6, help="2~20 사이의 초기 사본 수")
    args = parser.parse_args()
    try:
        print(json.dumps(run(**vars(args)), ensure_ascii=False, indent=2))
    except (OSError, RuntimeError, ValueError, BadZipFile, KeyError) as exc:
        sys.exit(f"자동 보고서 생성 실패 · {exc}")


if __name__ == "__main__":
    main()
