"""Run paired The ONE experiments and publish the complete set in one rename."""

import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import metrics
import one_runner

_FIELDS = ("scenario", "protocol", "seed", "report")


def _combine(manifest, node):
    folder = manifest.parent
    if not (folder / "experiment.txt").is_file():
        raise ValueError(f"{node}노드 실험 설정 파일이 없습니다.")
    with manifest.open(encoding="utf8", newline="") as src:
        reader = csv.DictReader(src, strict=True)
        if reader.fieldnames != list(_FIELDS):
            raise ValueError("시뮬레이션 결과 목록의 열을 확인하세요.")
        for row in reader:
            if row["scenario"] != f"RWP-{node}" or not row["report"]:
                raise ValueError(f"{node}노드 결과 목록에 다른 조건이나 누락된 보고서가 있습니다.")
            row["report"] = f"{folder.name}/{row['report']}"
            yield row


def run(folder: Path, nodes: list[int], seeds: int, copies: int) -> Path:
    """Compare one to three node counts, keeping movement seeds and copies fixed."""
    if (not isinstance(nodes, list) or not 1 <= len(nodes) <= 3
            or any(type(n) is not int or not 10 <= n <= 100 for n in nodes)
            or len(set(nodes)) != len(nodes)):
        raise ValueError("노드 수는 10~100 사이의 서로 다른 정수 1~3개로 지정하세요.")
    if type(seeds) is not int or not 1 <= seeds <= 5:
        raise ValueError("시드 수는 1~5 사이의 정수여야 합니다.")
    if type(copies) is not int or not 2 <= copies <= 20:
        raise ValueError("사본 수는 2~20 사이의 정수여야 합니다.")

    folder = Path(folder).absolute()
    if folder.is_symlink() or (folder.exists() and (not folder.is_dir() or any(folder.iterdir()))):
        raise ValueError("새 폴더나 비어 있는 결과 폴더를 지정하세요.")
    folder.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    nodes = list(nodes)
    seed_values = list(range(1, seeds + 1))
    scenarios = []
    with TemporaryDirectory(prefix=".sweep-", dir=folder.parent) as tmp:
        stage = Path(tmp)
        merged = stage / "runs.csv"
        with merged.open("x", encoding="utf8", newline="") as stream:
            writer = csv.DictWriter(stream, _FIELDS, lineterminator="\n")
            writer.writeheader()
            for node in nodes:
                name = f"RWP-{node}"
                manifest = one_runner.simulate(stage / name, node, seeds, copies)
                writer.writerows(_combine(manifest, node))
                scenarios.append({"name": name, "nodes": node, "settings": f"{name}/experiment.txt",
                                  "manifest": f"{name}/runs.csv"})

        baseline, candidate = one_runner.PROTOCOLS
        checked = metrics.evaluate(merged, baseline)
        pairs = checked["comparisons"]
        expected = [str(seed) for seed in seed_values]
        if (checked["warnings"] or checked["row_count"] != 2 * len(nodes) * seeds
                or len(pairs) != len(nodes)
                or any(p["candidate"] != candidate or p["seeds"] != expected for p in pairs)):
            raise ValueError("모든 노드 조건에서 동일한 프로토콜과 시드 쌍이 필요합니다.")
        config = {"nodes": nodes, "seeds": seeds, "copies": copies, "seed_values": seed_values,
                  "protocols": one_runner.PROTOCOLS, "template_sha256": one_runner.TEMPLATE_SHA256,
                  "scenarios": scenarios}
        (stage / "sweep.json").write_text(json.dumps(config, indent=2) + "\n", encoding="utf8")
        # POSIX refuses to replace a directory that gained files while the sweep ran.
        stage.replace(folder)
    return folder / "runs.csv"
