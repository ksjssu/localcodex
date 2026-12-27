"""Load an explicit, trusted task and verify one source snapshot in WSL."""
import json
import os
import shutil
import signal
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import TemporaryDirectory, TemporaryFile
from time import monotonic

MAX_SOURCE = 48_000


def read_source(path):
    if not path.is_file() or path.stat().st_size > MAX_SOURCE:
        raise ValueError(f"입력 파일이 없거나 48KB를 초과합니다 · {path.name}")
    return path.read_text(encoding="utf8")


@dataclass
class Task:
    goal: str
    target: str
    original: str
    inputs: dict[str, str]
    checks: list[list[str]]
    context: list[str] = field(default_factory=list)


def load_task(path):
    spec = json.loads(read_source(path))
    if not isinstance(spec, dict) or set(spec) - {"context"} != {"goal", "target", "inputs", "checks"}:
        raise ValueError("작업 정의에 goal, target, inputs, checks가 필요합니다.")
    goal, target, inputs, checks = (spec[k] for k in ("goal", "target", "inputs", "checks"))
    if not isinstance(goal, str) or not goal.strip() or not isinstance(inputs, list):
        raise ValueError("목표와 입력 파일 목록을 확인하세요.")
    if not isinstance(checks, list) or not 1 <= len(checks) <= 10:
        raise ValueError("검증 명령이 1~10개 필요합니다.")
    for cmd in checks:
        if not isinstance(cmd, list) or not cmd or not all(isinstance(s, str) and s for s in cmd):
            raise ValueError("검증 명령은 비어 있지 않은 인자 배열이어야 합니다.")
    root = path.resolve().parent
    sources = {}
    for name in [target, *inputs]:
        if (not isinstance(name, str) or not Path(name).parts or Path(name).as_posix() != name
                or Path(name).is_absolute() or name in sources or Path(name).parts[0] == "build"
                or any(part.startswith(".") for part in Path(name).parts)):
            raise ValueError(f"허용하지 않는 입력 경로 · {name}")
        file = root / name
        if file.resolve() != file:
            raise ValueError("심볼릭 링크는 입력으로 사용할 수 없습니다.")
        sources[name] = read_source(file)
        if sum(map(len, sources.values())) > 100_000:
            raise ValueError("전체 입력은 10만 자 이내로 지정하세요.")
    original = sources.pop(target)
    context = spec.get("context", [])
    if not isinstance(context, list) or not all(isinstance(f, str) and f in sources for f in context):
        raise ValueError("context에는 inputs에 포함된 파일만 지정할 수 있습니다.")
    return Task(goal, target, original, sources, checks, context)


def command(args, cwd, env, seconds):
    with TemporaryFile() as log:
        with subprocess.Popen(args, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=log,
                              stderr=subprocess.STDOUT, start_new_session=True) as proc:
            try:
                proc.wait(timeout=seconds)
            except (subprocess.TimeoutExpired, KeyboardInterrupt):
                if proc.poll() is None:
                    os.killpg(proc.pid, signal.SIGKILL)
                raise
        log.seek(max(0, log.tell() - 4000))
        return proc.returncode, log.read().decode("utf8", errors="replace")


def verify(task, candidate, timeout):
    """Start from an empty build directory on every attempt. Never run outside the sandbox."""
    exe = shutil.which("codex")
    if not exe:
        raise RuntimeError("Codex CLI 샌드박스를 찾을 수 없습니다.")
    runtime = Path(exe).resolve()
    if runtime.name == "codex.js" and runtime.parent.parent.name == "codex":
        runtime = runtime.parent.parent
    cache = Path.home() / ".cache"
    cache.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="research-", dir=cache) as scratch:
        workspace = Path(scratch) / "workspace"
        build = workspace / "build"
        build.mkdir(parents=True)
        config = Path(scratch) / "config"
        config.mkdir()
        (config / "config.toml").write_text(
            '[permissions.lab.filesystem]\n":minimal" = "read"\n'
            f'{json.dumps(str(runtime))} = "read"\n'
            '[permissions.lab.filesystem.":workspace_roots"]\n"." = "read"\n"build" = "write"\n'
        )
        for name, text in {**task.inputs, task.target: candidate}.items():
            dst = workspace / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text(text, encoding="utf8")
        env = {"PATH": f"{Path(exe).parent}:/usr/bin:/bin", "LANG": "C.UTF-8",
               "HOME": str(build), "TMPDIR": str(build), "CODEX_HOME": str(config)}
        results = []
        deadline = monotonic() + timeout
        for check in task.checks:
            args = [exe, "sandbox", "-P", "lab", "--", "/usr/bin/prlimit",
                    "--fsize=67108864", "--", *check]
            try:
                code, output = command(args, workspace, env, max(0, deadline - monotonic()))
            except subprocess.TimeoutExpired as exc:
                raise TimeoutError(f"검증이 {timeout}초를 넘었습니다.") from exc
            if code and (output.startswith("bwrap:") or "unknown permission profile" in output):
                raise RuntimeError(output[:500])
            results.append({"command": check, "exit": code, "output": output})
            if code:
                break
        return results
