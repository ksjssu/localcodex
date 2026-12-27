"""Run the fixed five-node ns-3 routing demonstration inside Codex's Linux sandbox."""

import hashlib
import json
import math
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from harness import command

INSTALL = Path.home() / ".local/share/research-assistant/ns3"
SOURCE = Path(__file__).resolve().parent / "examples/ns3/failover.cc"
LIB = INSTALL / "root/usr/lib/x86_64-linux-gnu"
EXE = INSTALL / "failover"
EXE_SHA = "bffa1359041422c60a6ebab80b1b8db947e5912a721741eb794ab9cc3ad07505"
SOURCE_SHA = "24e8d9900f3c37a31c564abf1fd8bf02a5f2a61198cae66327c2c04d4ae7eb0e"


def simulate() -> dict:
    """Run the approved binary only. The C++ device traces verify all five links per phase."""
    for file, expected in ((EXE, EXE_SHA), (SOURCE, SOURCE_SHA)):
        if (not file.is_file() or file.resolve() != file
                or hashlib.sha256(file.read_bytes()).hexdigest() != expected):
            raise RuntimeError("고정 ns-3 예제 또는 실행 파일을 확인하세요. NS3.md를 참고하세요.")
    codex = shutil.which("codex")
    if not codex:
        raise RuntimeError("ns-3 검증용 Codex 샌드박스를 찾을 수 없습니다.")
    runtime = Path(codex).resolve()
    if runtime.name == "codex.js" and runtime.parent.parent.name == "codex":
        runtime = runtime.parent.parent
    with TemporaryDirectory(prefix="verify-", dir=INSTALL) as tmp:
        work = Path(tmp) / "work"
        work.mkdir()
        (Path(tmp) / "config.toml").write_text(
            '[permissions.lab.filesystem]\n":minimal" = "read"\n'
            + "".join(f'{json.dumps(str(root))} = "read"\n' for root in (runtime, LIB, EXE))
            + '[permissions.lab.filesystem.":workspace_roots"]\n"." = "read"\n', encoding="utf8")
        env = {"PATH": f"{Path(codex).parent}:/usr/bin:/bin", "HOME": str(work),
               "LANG": "C.UTF-8", "CODEX_HOME": tmp}
        cmd = [codex, "sandbox", "-P", "lab", "--", "/usr/bin/env", f"LD_LIBRARY_PATH={LIB}", str(EXE)]
        try:
            rc, log = command(cmd, work, env, 15)
        except subprocess.TimeoutExpired as exc:
            raise TimeoutError("ns-3 검사가 15초를 초과했습니다.") from exc
    if rc:
        raise RuntimeError(f"ns-3 검증 실패 · {log[-400:]}")
    rows = log.strip().splitlines()
    if len(rows) != 3:
        raise RuntimeError("ns-3 측정 구간 수가 잘못되었습니다.")
    phases = []
    tx = rx = 0
    total_delay = 0.0
    for stage, row in zip(("before", "outage", "recovered"), rows, strict=True):
        fields = row.split()
        sent, received, delay = int(fields[0]), int(fields[1]), float(fields[2])
        if sent != 10 or received != 10 or not math.isfinite(delay) or delay <= 0:
            raise RuntimeError("ns-3 전달률 또는 지연시간을 확인하세요.")
        tx += sent
        rx += received
        total_delay += delay * received
        phases.append({"stage": stage, "route": "0→2→3→4" if stage == "outage" else "0→1→3→4",
                       "sent": sent, "received": received, "mean_delay_ms": delay})
    return {"version": "3.35", "sent": tx, "received": rx, "delivery_pct": 100 * rx / tx,
            "mean_delay_ms": round(total_delay / rx, 6),
            "phases": phases}


if __name__ == "__main__":
    print(json.dumps(simulate(), ensure_ascii=False, indent=2))
