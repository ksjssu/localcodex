"""Serial Ollama downloads with local smoke checks and persistent progress."""
import argparse
import json
import os
import shutil
import sys
import time
from http.client import HTTPConnection, HTTPException
from pathlib import Path
from tempfile import NamedTemporaryFile

import model_options

ROOT = Path.home() / ".local/state/signal-lab/models"
SIZES = {"qwen3.5:9b": 6551000000, "gemma4:12b": 8022000000, "bonsai-2:9b": 3181000000}
RESERVE = 6_000_000_000


def read(name, default):
    try:
        return json.loads((ROOT / name).read_text(encoding="utf8"))
    except (OSError, ValueError):
        return default


def write(name, value):
    with NamedTemporaryFile("w", dir=ROOT, delete=False) as f:
        json.dump(value, f, ensure_ascii=False)
    os.replace(f.name, ROOT / name)


def status():
    installed = {row["name"] for row in model_options.inventory()["models"]}
    progress = read("queue.json", {})
    rows = []
    for name, size in SIZES.items():
        data = progress.get(name, {})
        state = "ready" if name in installed else data.get("state", "missing")
        if name not in installed and state == "ready":
            state = "missing"
        if state == "pulling" and time.time() - data.get("updated", 0) > 180:
            state = "paused"
        rows.append({"name": name, "bytes": size, "state": state,
                     "done": size if state == "ready" else min(size, data.get("done", 0))})
    return {"models": rows, "bench": read("bench.json", {}).get("results", []),
            "free": shutil.disk_usage(Path.home()).free}


def pull(name, update):
    con = HTTPConnection("127.0.0.1", 11434, timeout=180)
    sizes = {}
    previous = 0
    try:
        con.request("POST", "/api/pull", json.dumps({"model": name, "stream": True}),
                    {"Content-Type": "application/json"})
        response = con.getresponse()
        if response.status != 200:
            raise RuntimeError(f"Ollama HTTP {response.status}")
        for line in response:
            record = json.loads(line)
            if record.get("error"):
                raise RuntimeError(record["error"][:200])
            if record.get("status") == "success":
                return
            if record.get("digest"):
                sizes[record["digest"]] = int(record.get("completed", 0))
            if time.monotonic() - previous >= 2:
                update("pulling", sum(sizes.values()))
                previous = time.monotonic()
        raise RuntimeError("다운로드 도중 연결이 종료됐습니다.")
    finally:
        con.close()


def install(names):
    import model_bench

    ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    progress = read("queue.json", {})
    for name in names:
        progress[name] = {"state": "waiting"}
    write("queue.json", progress)

    def update(name, state, done=0):
        progress[name] = {"state": state, "done": done, "updated": time.time()}
        write("queue.json", progress)

    failed = False
    for name in names:
        if name in {m["name"] for m in model_options.inventory()["models"]}:
            update(name, "ready")
            continue
        if shutil.disk_usage(Path.home()).free < SIZES[name] + RESERVE:
            update(name, "space")
            failed = True
            continue
        for attempt in range(3):
            try:
                print(f"{name} · 다운로드 중", flush=True)
                pull(name, lambda state, done, model=name: update(model, state, done))
                model_options.resolve(name)
                update(name, "ready")
                break
            except (OSError, HTTPException, ValueError, RuntimeError) as exc:
                print(f"{name} · {exc}", file=sys.stderr)
                if attempt < 2:
                    time.sleep(8)
        else:
            update(name, "failed")
            failed = True
            continue
        try:
            model_bench.run(name)
        except (OSError, HTTPException, KeyError, TypeError, ValueError, RuntimeError) as exc:
            print(f"{name} 평가 실패 · {exc}", file=sys.stderr)
    return int(failed)


if __name__ == "__main__":
    import fcntl

    parser = argparse.ArgumentParser()
    parser.add_argument("--install", action="store_true", help="로컬 모델 3개를 순서대로 받고 간단히 평가")
    parser.add_argument("--only", choices=list(SIZES))
    args = parser.parse_args()
    if args.install:
        ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
        with (ROOT / "queue.lock").open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                sys.exit("이미 다운로드 중입니다.")
            sys.exit(install([args.only] if args.only else list(SIZES)))
    print(json.dumps(status(), ensure_ascii=False, indent=2))
