"""Compare routing protocols on matched scenario and seed pairs."""
import csv
import html
import math
import re
from pathlib import Path, PureWindowsPath
from statistics import mean, stdev

# Display name, display scale, unit for the paired delta, preferred direction.
METRICS = {
    "delivery_prob": ("전달률 (%)", 100, " %p", 1),
    "latency_avg": ("평균 지연 (초)", 1, "초", -1),
    "overhead_ratio": ("오버헤드 비율", 1, "", -1),
}
FIELDS = {"scenario", "protocol", "seed", *METRICS}
MANIFEST = {"scenario", "protocol", "seed", "report"}


def _one_report(root, filename, line):
    name = Path(filename.strip().replace("\\", "/"))
    if (name.is_absolute() or PureWindowsPath(filename.strip()).drive or ".." in name.parts
            or name.suffix.lower() != ".txt"):
        raise ValueError(f"{line}행에 하위 폴더의 상대 .txt 경로를 지정하세요.")
    path = (root / name).resolve()
    if not path.is_relative_to(root) or path.suffix.lower() != ".txt" or not path.is_file():
        raise ValueError(f"{line}행 보고서가 없거나 허용된 폴더 밖에 있습니다.")
    if path.stat().st_size > 1024 * 1024:
        raise ValueError(f"{line}행의 보고서가 1MiB를 초과했습니다.")
    required = {"created", "delivered", *METRICS}
    stats = {}
    for text in path.read_text(encoding="utf-8-sig").splitlines():
        key, sep, value = text.partition(":")
        key = key.strip()
        if sep and key in required:
            if key in stats:
                raise ValueError(f"{line}행 보고서의 {key}가 중복되었습니다.")
            stats[key] = value.strip()
    if stats.keys() != required or not all(stats[k].isdecimal() for k in ("created", "delivered")):
        raise ValueError(f"{line}행 보고서의 필수 항목과 메시지 수를 확인하세요.")
    created, delivered = int(stats["created"]), int(stats["delivered"])
    if created == 0 or delivered > created:
        raise ValueError(f"{line}행 보고서의 created와 delivered가 올바르지 않습니다.")
    actual = delivered / created
    probability = stats["delivery_prob"]
    digits = len(probability.partition(".")[2])
    tolerance = 0.5 * 10**-digits if digits else 0.0
    shown = float(probability)
    if not 0 <= shown <= 1 or not math.isclose(shown, actual, rel_tol=0, abs_tol=tolerance + 1e-15):
        raise ValueError(f"{line}행 보고서의 delivery_prob와 메시지 수가 일치하지 않습니다.")
    stats["delivery_prob"] = str(actual)
    return stats


def _values(row, line):
    values = {}
    for field in METRICS:
        raw = row[field].strip()
        undefined = field != "delivery_prob" and values["delivery_prob"] == 0
        if undefined and raw.casefold() in {"", "n/a", "nan", "inf", "infinity"}:
            values[field] = None
            continue
        try:
            x = float(raw)
        except ValueError as exc:
            raise ValueError(f"{line}행 {field}에 숫자가 필요합니다.") from exc
        if not math.isfinite(x) or x < 0 or (field == "delivery_prob" and x > 1):
            raise ValueError(f"{line}행 {field}의 값이 허용 범위를 벗어났습니다.")
        values[field] = None if undefined else x
    return values


def _read(path):
    scenarios = {}
    root = path.resolve().parent
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        headers = reader.fieldnames or []
        if set(headers) not in (FIELDS, MANIFEST) or len(headers) != len(set(headers)):
            raise ValueError("CSV에 scenario, protocol, seed와 세 지표 또는 report 열이 필요합니다.")
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"{reader.line_num}행의 열 개수가 잘못되었습니다.")
            case, protocol, seed = (row[k].strip() for k in ("scenario", "protocol", "seed"))
            if not all(text and text.isprintable() for text in (case, protocol, seed)):
                raise ValueError(f"{reader.line_num}행의 시나리오, 프로토콜, 시드를 확인하세요.")
            runs = scenarios.setdefault(case, {}).setdefault(protocol, {})
            if seed in runs:
                raise ValueError(f"{reader.line_num}행에 중복된 시나리오·프로토콜·시드가 있습니다.")
            data = _one_report(root, row["report"], reader.line_num) if "report" in row else row
            runs[seed] = _values(data, reader.line_num)
    return scenarios


def _compare(left, right, seeds, field):
    pairs = [(left[s][field], right[s][field]) for s in seeds
             if left[s][field] is not None and right[s][field] is not None]
    if not pairs:
        return {"n": 0, "direction": "비교 불가"}
    delta = [b - a for a, b in pairs]
    preferred = METRICS[field][3]
    wins = sum(d * preferred > 0 for d in delta)
    ties = delta.count(0)
    change = mean(delta)
    if math.isclose(change, 0.0, abs_tol=1e-14 * max(map(abs, delta))):
        change = 0.0
    return {
        "n": len(pairs), "baseline_mean": mean(a for a, _ in pairs),
        "candidate_mean": mean(b for _, b in pairs), "delta": change,
        "delta_sd": stdev(delta) if len(delta) > 1 else None,
        "wins": wins, "ties": ties, "losses": len(pairs) - wins - ties,
        "direction": "동일" if change == 0 else "개선" if change * preferred > 0 else "악화",
    }


def evaluate(path: Path, baseline: str) -> dict:
    """Evaluate a UTF-8 metric CSV or a The ONE report manifest."""
    try:
        scenarios = _read(path)
    except csv.Error as exc:
        raise ValueError("CSV 형식이 잘못되었습니다.") from exc
    protocols = {name for case in scenarios.values() for name in case}
    if baseline not in protocols or len(protocols) < 2:
        raise ValueError("데이터에 기준 프로토콜과 비교 대상이 모두 필요합니다.")
    comparisons, warnings = [], []
    for name, case in sorted(scenarios.items()):
        left = case.get(baseline, {})
        if not left:
            warnings.append(f"{name}에 기준 프로토콜이 없습니다.")
        elif len(case) == 1:
            warnings.append(f"{name}에 비교 대상이 없습니다.")
        for protocol in sorted(case.keys() - {baseline}):
            right = case[protocol]
            seeds = sorted(left.keys() & right.keys())
            try:
                stats = {f: _compare(left, right, seeds, f) for f in METRICS}
            except OverflowError as exc:
                raise ValueError("통계 계산 범위를 초과했습니다. 단위를 확인하세요.") from exc
            directions = {s["direction"] for s in stats.values()}
            comparisons.append({
                "scenario": name, "candidate": protocol, "seeds": seeds,
                "baseline_only": sorted(left.keys() - right.keys()),
                "candidate_only": sorted(right.keys() - left.keys()),
                "tradeoff": {"개선", "악화"} <= directions, "metrics": stats,
            })
    count = sum(len(runs) for case in scenarios.values() for runs in case.values())
    return {"baseline": baseline, "row_count": count, "comparisons": comparisons, "warnings": warnings}


def _escape(text):
    return re.sub(r"([\\`*_#|\[\]~])", r"\\\1", html.escape(text))


def render(report: dict) -> str:
    """Render paired differences, dispersion and pairing caveats as Korean Markdown."""
    lines = ["# 라우팅 실험 비교", "",
             f"기준 **{_escape(report['baseline'])}** · 입력 {report['row_count']}행",
             "", "시나리오와 시드가 같은 실행끼리 비교했습니다. 변화량은 후보에서 기준을 뺀 값입니다.",
             "전달률은 높을수록, 지연과 오버헤드는 낮을수록 좋습니다. 승·무·패는 후보 기준입니다.",
             "표준편차는 시드별 변화량의 표본 표준편차입니다. 통계적 유의성은 검정하지 않았습니다."]
    lines.extend(f"- 주의 · {_escape(w)}" for w in report["warnings"])
    for row in report["comparisons"]:
        n = len(row["seeds"])
        lines.extend(["", f"## {_escape(row['scenario'])} · {_escape(row['candidate'])} · 공통 시드 {n}개", ""])
        for key, side in (("baseline_only", "기준"), ("candidate_only", "후보")):
            if row[key]:
                lines.append(f"- {side}에만 있어 제외한 시드 · {_escape(', '.join(row[key]))}")
        if not n:
            lines.append("\n공통 시드가 없어 비교할 수 없습니다.")
            continue
        if lines[-1]:
            lines.append("")
        lines.extend(["| 지표 | 쌍 | 기준 평균 | 후보 평균 | 변화량 | 표준편차 | 승/무/패 | 방향 |",
                      "|---|---:|---:|---:|---:|---:|---:|---|"])
        for field, (label, scale, unit, _) in METRICS.items():
            stat = row["metrics"][field]
            if not stat["n"]:
                lines.append(f"| {label} | 0 | — | — | — | — | — | 비교 불가 |")
                continue
            sd = stat["delta_sd"]
            deviation = f"{sd * scale:.5g}{unit}" if sd is not None else "—"
            lines.append(f"| {label} | {stat['n']} "
                         f"| {stat['baseline_mean'] * scale:.5g} | {stat['candidate_mean'] * scale:.5g} "
                         f"| {stat['delta'] * scale:+.5g}{unit} | {deviation} "
                         f"| {stat['wins']}/{stat['ties']}/{stat['losses']} | {stat['direction']} |")
        if row["metrics"]["latency_avg"]["n"] < n:
            lines.append("\n한쪽이라도 전달률이 0인 쌍은 지연·오버헤드 비교에서 제외했습니다.")
        if row["tradeoff"]:
            lines.append("\n개선된 지표와 악화된 지표가 함께 있습니다. 연구 목표에 맞춰 우선순위를 검토하세요.")
    return "\n".join(lines) + "\n"
