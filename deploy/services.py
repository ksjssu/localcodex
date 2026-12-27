"""Start the local WSL services without depending on a systemd user session."""

import argparse
import fcntl
import json
import os
import secrets
import select
import shutil
import signal
import subprocess
import sys
import time
from http.client import HTTPConnection, HTTPException
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATE = Path.home() / ".local/state/signal-lab"
ENDPOINTS = {"ollama": (11434, "/api/tags"), "dashboard": (8765, "/api/start")}
LABEL = {"ollama": "Ollama", "dashboard": "Signal Lab"}
OLLAMA_ENV = {
    "OLLAMA_HOST": "127.0.0.1:11434", "OLLAMA_NO_CLOUD": "1", "OLLAMA_CONTEXT_LENGTH": "65536",
    "OLLAMA_NUM_PARALLEL": "1", "OLLAMA_MAX_LOADED_MODELS": "1", "OLLAMA_KEEP_ALIVE": "10m",
    "OLLAMA_KV_CACHE_TYPE": "q8_0", "OLLAMA_FLASH_ATTENTION": "1",
}


def _ready(name):
    port, endpoint = ENDPOINTS[name]
    connection = HTTPConnection("127.0.0.1", port, timeout=3)
    try:
        connection.request("GET", endpoint)
        response = connection.getresponse()
        if response.status == 200:
            data = json.loads(response.read(2_000_000))
            if isinstance(data, dict):
                if name == "ollama" and isinstance(data.get("models"), list):
                    return True
                if (name == "dashboard" and isinstance(data.get("key"), str)
                        and data.get("state") in ("ready", "offline", "missing")
                        and isinstance(data.get("cases"), dict) and {"route", "spray"} <= data["cases"].keys()):
                    return True
    except ConnectionRefusedError:
        return False
    except (OSError, HTTPException, ValueError) as exc:
        raise RuntimeError(f"127.0.0.1:{port}에서 {LABEL[name]}의 응답을 확인할 수 없습니다.") from exc
    finally:
        connection.close()
    raise RuntimeError(f"127.0.0.1:{port} 포트를 다른 서비스가 사용 중입니다. {LABEL[name]}을 시작할 수 없습니다.")


def _command(name):
    if name == "dashboard":
        return [sys.executable, "-B", str(ROOT / "research_assistant/dashboard.py")]
    exe = shutil.which("ollama")
    if not exe:
        raise RuntimeError("Ollama 실행 파일을 찾지 못했습니다. 설치를 다시 실행하세요.")
    return [exe, "serve"]


def _owned(name, path):
    """Pin a live PID before checking the per-launch marker, protecting against PID reuse."""
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise RuntimeError(f"잘못된 상태 파일입니다. {path}")
    if not path.exists():
        return None
    try:
        pid_text, token = path.read_text(encoding="ascii").split()
        pid = int(pid_text)
        if not 1 < pid < 2**31 or len(token) != 48 or not token.isalnum():
            return None
    except ValueError:
        return None
    try:
        fd = os.pidfd_open(pid)
    except ProcessLookupError:
        return None
    try:
        proc = Path("/proc") / pid_text
        marker = f"SIGNAL_LAB_OWNER={name}-{token}".encode()
        if (proc.stat().st_uid == os.getuid() and os.getsid(pid) == pid
                and marker in (proc / "environ").read_bytes().split(b"\0")):
            return fd
    except (FileNotFoundError, ProcessLookupError, PermissionError):
        pass
    os.close(fd)
    return None


def stop(name):
    path = STATE / f"{name}.pid"
    fd = _owned(name, path)
    if fd is None:
        print(f"{LABEL[name]} · 이 실행기로 시작한 서비스가 없습니다.")
        return
    try:
        signal.pidfd_send_signal(fd, signal.SIGTERM)
        poller = select.poll()
        poller.register(fd, select.POLLIN)
        if not poller.poll(10_000):
            raise RuntimeError(f"{LABEL[name]} 종료를 기다리고 있습니다. 잠시 뒤 다시 확인하세요.")
    except ProcessLookupError:
        pass
    finally:
        os.close(fd)
    path.unlink(missing_ok=True)
    print(f"{LABEL[name]} 종료 완료")


def start(name, timeout=60):
    if _ready(name):
        print(f"{LABEL[name]} · 기존 서비스 연결 완료")
        return
    path = STATE / f"{name}.pid"
    fd = _owned(name, path)
    if fd is not None:
        os.close(fd)
        raise RuntimeError(f"{LABEL[name]} 프로세스가 실행 중이나 응답이 없습니다. 중지 후 다시 시작하세요.")
    token = secrets.token_hex(24)
    env = {**os.environ, **OLLAMA_ENV, "SIGNAL_LAB_OWNER": f"{name}-{token}"}
    env.pop("OLLAMA_ORIGINS", None)
    log = STATE / f"{name}.log"
    command = _command(name)
    with os.fdopen(os.open(log, os.O_APPEND | os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW, 0o600), "ab") as output:
        proc = subprocess.Popen(command, cwd=ROOT, env=env, start_new_session=True,
                                stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT)
    try:
        fd = os.open(path, os.O_CREAT | os.O_WRONLY | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "w", encoding="ascii") as file:
            file.write(f"{proc.pid} {token}\n")
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                break
            if _ready(name) and proc.poll() is None:
                print(f"{LABEL[name]} 시작 완료")
                return
            time.sleep(0.3)
        raise RuntimeError(f"{LABEL[name]} 시작에 실패했습니다. 로그 파일을 확인하세요. {log}")
    except (Exception, KeyboardInterrupt):
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        path.unlink(missing_ok=True)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=[*ENDPOINTS, "stop"])
    args = parser.parse_args()
    os.umask(0o077)
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    if STATE.is_symlink() or STATE.stat().st_uid != os.getuid():
        raise RuntimeError(f"실행 상태 폴더의 소유권을 확인하세요. {STATE}")
    STATE.chmod(0o700)
    lock = os.open(STATE, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if args.action == "stop":
            stop("dashboard")
            stop("ollama")
        else:
            start(args.action)
    finally:
        os.close(lock)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError) as error:
        sys.exit(f"서비스 오류 · {error}")
