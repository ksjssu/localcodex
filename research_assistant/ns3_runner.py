"""Run the fixed five-node ns-3 routing demonstration inside Codex's Linux sandbox."""

import argparse
import hashlib
import json
import math
import os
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


def _executable(scratch: Path, prepare: bool) -> Path:
    """Only reuse a pinned binary. Other compilers build a transient copy from pinned bytes."""
    source = SOURCE.read_bytes()
    if SOURCE.resolve() != SOURCE or hashlib.sha256(source).hexdigest() != SOURCE_SHA:
        raise RuntimeError("고정 ns-3 예제 소스가 변경되었습니다.")
    if EXE.exists() or EXE.is_symlink():
        if EXE.resolve() != EXE or not EXE.is_file() or hashlib.sha256(EXE.read_bytes()).hexdigest() != EXE_SHA:
            raise RuntimeError("고정 ns-3 실행 파일을 확인하세요. NS3.md를 참고하세요.")
        return EXE
    (scratch / "failover.cc").write_bytes(source)
    cmd = ["g++", "-std=c++17", "-O1", f"-I{INSTALL}/root/usr/include/ns3.35", "failover.cc",
           f"-L{LIB}", f"-Wl,-rpath-link,{LIB}", "-lns3.35-point-to-point", "-lns3.35-internet",
           "-lns3.35-network", "-lns3.35-core", "-o", "failover"]
    try:
        rc, log = command(cmd, scratch, {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "TMPDIR": str(scratch)}, 90)
    except subprocess.TimeoutExpired as exc:
        raise TimeoutError("ns-3 컴파일 제한 시간을 넘었습니다.") from exc
    if rc:
        raise RuntimeError(f"ns-3 컴파일 실패 · {log[-500:].strip()}")
    binary = scratch / "failover"
    if prepare and hashlib.sha256(binary.read_bytes()).hexdigest() == EXE_SHA:
        os.link(binary, EXE)
    return binary


def simulate(*, prepare: bool = False) -> dict:
    """The C++ device traces verify all five links per phase."""
    if not LIB.is_dir():
        raise RuntimeError("ns-3 라이브러리가 없습니다. 저장소의 설치 명령을 다시 실행하세요.")
    codex = shutil.which("codex")
    if not codex:
        raise RuntimeError("ns-3 검증용 Codex 샌드박스를 찾을 수 없습니다.")
    runtime = Path(codex).resolve()
    if runtime.name == "codex.js" and runtime.parent.parent.name == "codex":
        runtime = runtime.parent.parent
    with TemporaryDirectory(prefix="verify-", dir=INSTALL) as tmp:
        exe = _executable(Path(tmp), prepare)
        work = Path(tmp) / "work"
        work.mkdir()
        (Path(tmp) / "config.toml").write_text(
            '[permissions.lab.filesystem]\n":minimal" = "read"\n'
            + "".join(f'{json.dumps(str(root))} = "read"\n' for root in (runtime, LIB, exe))
            + '[permissions.lab.filesystem.":workspace_roots"]\n"." = "read"\n', encoding="utf8")
        env = {"PATH": f"{Path(codex).parent}:/usr/bin:/bin", "HOME": str(work),
               "LANG": "C.UTF-8", "CODEX_HOME": tmp}
        cmd = [codex, "sandbox", "-P", "lab", "--", "/usr/bin/env", f"LD_LIBRARY_PATH={LIB}", str(exe)]
        try:
            rc, log = command(cmd, work, env, 15)
        except subprocess.TimeoutExpired as exc:
            raise TimeoutError("ns-3 검사가 15초를 초과했습니다.") from exc
    if rc:
        raise RuntimeError(f"ns-3 검증 실패 · {log[-400:]}")
    rows = [line for line in log.strip().splitlines() if not line.startswith("WARNING: ")]
    if len(rows) != 3:
        raise RuntimeError("ns-3 측정 구간 수가 잘못되었습니다.")
    phases = []
    tx = rx = 0
    total_delay = 0.0
    for stage, row in zip(("before", "outage", "recovered"), rows, strict=True):
        fields = row.split()
        if len(fields) != 3:
            raise RuntimeError("ns-3 결과의 열 수가 잘못되었습니다.")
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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare", action="store_true", help="검증된 바이너리만 캐시합니다.")
    print(json.dumps(simulate(prepare=parser.parse_args().prepare), ensure_ascii=False, indent=2))
