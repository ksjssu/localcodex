"""Offline, paired The ONE simulations in a dedicated Codex sandbox."""
import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

from harness import command

INSTALL = Path.home() / ".local/share/research-assistant/the-one"
SOURCE = INSTALL / "source"
TEMPLATE = Path(__file__).resolve().parent / "examples/one/experiment.txt"
TEMPLATE_SHA256 = "1fb946f972b40e6a73195be450cac2a675aec58b2d9f21b844eaba1e1f9f5a99"
PROTOCOLS = ("EpidemicRouter", "SprayAndWaitRouter")
JARS = [str(SOURCE / "lib" / jar) for jar in ("ECLA.jar", "DTNConsoleConnection.jar")]


def _execute(work: Path, args: list[str], timeout: float) -> None:
    codex = shutil.which("codex")
    if not codex:
        raise RuntimeError("The ONE 실행에는 Codex CLI 샌드박스가 필요합니다.")
    runtime = Path(codex).resolve()
    if runtime.name == "codex.js" and runtime.parent.parent.name == "codex":
        runtime = runtime.parent.parent
    build = work / "build"
    build.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="config-", dir=INSTALL) as tmp:
        roots = [runtime] if work == SOURCE else [runtime, SOURCE / "build", SOURCE / "lib"]
        (Path(tmp) / "config.toml").write_text(
            '[permissions.lab.filesystem]\n":minimal" = "read"\n'
            + "".join(f'{json.dumps(str(root))} = "read"\n' for root in roots)
            + '[permissions.lab.filesystem.":workspace_roots"]\n"." = "read"\n"build" = "write"\n',
            encoding="utf8")
        env = {"LANG": "C.UTF-8", "CODEX_HOME": tmp, "HOME": str(build), "TMPDIR": str(build),
               "PATH": f"{Path(codex).parent}:/usr/bin:/bin"}
        cmd = [codex, "sandbox", "-P", "lab", "--", "/usr/bin/prlimit", "--fsize=67108864", "--", *args]
        try:
            rc, log = command(cmd, work, env, timeout)
        except subprocess.TimeoutExpired as exc:
            raise TimeoutError("The ONE 실행 제한 시간을 넘었습니다.") from exc
        if rc:
            raise RuntimeError(f"The ONE {args[0]} 실행 실패 · {log[-600:].strip()}")


def prepare() -> None:
    """Compile the preinstalled pinned release, without fetching or launching a GUI."""
    if not (SOURCE / "src/core/DTNSim.java").is_file():
        raise RuntimeError("고정 버전의 The ONE 소스를 먼저 준비하세요. ONE.md를 참고하세요.")
    packages = ("core", "movement", "report", "routing", "gui", "input", "applications", "interfaces")
    files = [str(p.relative_to(SOURCE)) for pkg in packages for p in sorted((SOURCE / "src" / pkg).glob("*.java"))]
    _execute(SOURCE, ["javac", "-encoding", "UTF-8", "-sourcepath", "src", "-d", "build",
                      "-cp", ":".join(JARS), *files], 90)


def simulate(folder: Path, nodes: int, seeds: int, copies: int) -> Path:
    """Run both protocols with the same movement seeds and return the report manifest."""
    for key, value, low, high in (("노드 수", nodes, 10, 100), ("시드 수", seeds, 1, 5),
                                  ("사본 수", copies, 2, 20)):
        if type(value) is not int or not low <= value <= high:
            raise ValueError(f"{key}는 {low}~{high} 사이의 정수여야 합니다.")
    if not (SOURCE / "build/core/DTNSim.class").is_file():
        raise RuntimeError("The ONE 컴파일이 필요합니다. one_runner.py --prepare를 실행하세요.")
    folder = Path(folder)
    if folder.is_symlink() or (folder.exists() and (not folder.is_dir() or any(folder.iterdir()))):
        raise ValueError("실행 결과를 저장할 새 폴더나 비어 있는 폴더를 지정하세요.")
    settings = TEMPLATE.read_text(encoding="utf8")
    if hashlib.sha256(settings.encode()).hexdigest() != TEMPLATE_SHA256:
        raise ValueError("검증된 The ONE 실험 설정 파일이 변경되었습니다.")
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    settings = settings.replace("Group.nrofHosts = 30", f"Group.nrofHosts = {nodes}")
    settings = settings.replace("Events1.hosts = 0, 30", f"Events1.hosts = 0, {nodes}")
    settings = settings.replace("SprayAndWaitRouter.nrofCopies = 6", f"SprayAndWaitRouter.nrofCopies = {copies}")
    manifest = ["scenario,protocol,seed,report"]
    reports = []
    deadline = monotonic() + 180
    with TemporaryDirectory(prefix="run-", dir=INSTALL) as tmp:
        work = Path(tmp)
        shutil.copyfile(SOURCE / "default_settings.txt", work / "default_settings.txt")
        (work / "experiment.txt").write_text(settings, encoding="utf8")
        classpath = ":".join([str(SOURCE / "build"), *JARS])
        for seed in range(1, seeds + 1):
            for protocol in PROTOCOLS:
                name = f"{protocol}_s{seed}"
                (work / "run.txt").write_text(
                    f"Scenario.name = {name}\nMovementModel.rngSeed = {seed}\nGroup.router = {protocol}\n",
                    encoding="utf8")
                _execute(work, ["java", "-Xmx512M", "-cp", classpath, "core.DTNSim", "-b", "1",
                                "experiment.txt", "run.txt"], max(0, min(45, deadline - monotonic())))
                filename = f"reports/{name}_MessageStatsReport.txt"
                report = work / "build" / filename
                if not report.is_file() or report.resolve() != report:
                    raise RuntimeError("The ONE이 예상한 통계 보고서를 생성하지 않았습니다.")
                reports.append(filename)
                manifest.append(f"RWP-{nodes},{protocol},{seed},{filename}")
        (folder / "reports").mkdir(mode=0o700)
        for name in reports:
            shutil.copyfile(work / "build" / name, folder / name)
    (folder / "experiment.txt").write_text(settings, encoding="utf8")
    path = folder / "runs.csv"
    path.write_text("\n".join(manifest) + "\n", encoding="utf8")
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare", action="store_true")
    parser.add_argument("output", nargs="?", type=Path)
    parser.add_argument("--nodes", type=int, default=30)
    parser.add_argument("--seeds", type=int, default=3)
    parser.add_argument("--copies", type=int, default=6)
    args = parser.parse_args()
    if args.prepare:
        prepare()
    if args.output is not None:
        print(simulate(args.output, args.nodes, args.seeds, args.copies))
    elif not args.prepare:
        parser.error("실행 결과를 저장할 폴더가 필요합니다.")


if __name__ == "__main__":
    main()
