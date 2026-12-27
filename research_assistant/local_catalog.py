"""Build a Codex model picker exclusively from the local Ollama service."""

import json
import os
import re
import subprocess
import sys
from http.client import HTTPConnection, HTTPException
from pathlib import Path
from tempfile import NamedTemporaryFile

DEFAULT_MODEL = "qwen3.5:4b"
CONTEXT = 65536


def request(endpoint, payload=None):
    conn = HTTPConnection("127.0.0.1", 11434, timeout=8)
    try:
        data = json.dumps(payload).encode() if payload else None
        conn.request("POST" if payload else "GET", endpoint, data, {"Content-Type": "application/json"})
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError(f"Ollama {endpoint} 응답 오류 (HTTP {response.status})")
        result = json.loads(response.read(8_000_000))
        if not isinstance(result, dict):
            raise TypeError("Ollama 응답 형식 오류")
        return result
    finally:
        conn.close()


def local(row):
    name = row.get("name") if isinstance(row, dict) else None
    return (isinstance(name, str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._/:-]{0,255}", name)
            and "cloud" not in name.lower() and not row.get("remote_model") and not row.get("remote_host"))


def installed():
    return list(dict.fromkeys(row["name"] for row in request("/api/tags")["models"] if local(row)))


def entry(name, info, priority):
    caps = info.get("capabilities", [])
    if "tools" not in caps or info.get("remote_model") or info.get("remote_host"):
        return None
    meta = info.get("model_info", {})
    size = meta.get(str(meta.get("general.architecture")) + ".context_length")
    context = min(size, CONTEXT) if type(size) is int and size > 0 else CONTEXT
    levels = [{"effort": "none", "description": "바로 응답"}]
    if "thinking" in caps:
        levels.append({"effort": "high", "description": "추론 사용"})
    return {
        "slug": name, "display_name": name, "description": f"Ollama · 로컬 · {context:,} tokens",
        "visibility": "list", "priority": priority, "supported_in_api": True,
        "context_window": context, "shell_type": "default", "base_instructions": "",
        "default_reasoning_level": "none", "supported_reasoning_levels": levels,
        "supports_reasoning_summaries": False, "supports_parallel_tool_calls": False,
        "support_verbosity": False, "experimental_supported_tools": [],
        "input_modalities": ["text", "image"] if "vision" in caps else ["text"],
        "truncation_policy": {"mode": "bytes", "limit": 10000},
    }


def catalog(selected):
    names = installed()
    if selected not in names:
        raise ValueError(f"설치된 로컬 모델이 없습니다 · {selected}")
    names.remove(selected)
    models = []
    for name in [selected, *names]:
        try:
            info = request("/api/show", {"model": name})
            model = entry(name, info, len(models))
        except (OSError, HTTPException, ValueError, TypeError, KeyError):
            if name == selected:
                raise
            print(f"모델 정보 확인 실패 · {name}", file=sys.stderr)
            continue
        if model:
            models.append(model)
        elif name == selected:
            raise ValueError(f"로컬 도구 호출을 지원하는 모델이 필요합니다 · {name}")
    return {"models": models}


def write_catalog(folder, selected):
    data = catalog(selected)
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    output = folder / "ollama-models.json"
    with NamedTemporaryFile("w", encoding="utf8", dir=folder, delete=False) as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2)
    os.replace(stream.name, output)
    return output


def prepare_default(folder):
    # A failed API request must not be mistaken for a missing model.
    rows = request("/api/tags")["models"]
    matches = [row for row in rows if isinstance(row, dict) and row.get("name") == DEFAULT_MODEL]
    if matches and not all(local(row) for row in matches):
        raise ValueError("기본 모델 이름이 원격 모델에 연결돼 있어 덮어쓰지 않았습니다.")
    if not matches:
        print(f"로컬 AI 모델 다운로드 · {DEFAULT_MODEL} (약 3.3 GB)", flush=True)
        subprocess.run(["ollama", "pull", DEFAULT_MODEL], check=True)
    write_catalog(folder, DEFAULT_MODEL)
    print(f"로컬 AI 및 /model 목록 준비 완료 · {DEFAULT_MODEL}")


if __name__ == "__main__":
    try:
        location = Path.home() / ".local/state/research-assistant/codex-local/.codex"
        if sys.argv[1:] == ["--prepare-default"]:
            prepare_default(location)
        else:
            path = write_catalog(location, sys.argv[1] if len(sys.argv) > 1 else DEFAULT_MODEL)
            print(json.dumps(str(path), ensure_ascii=False))
    except (OSError, HTTPException, ValueError, TypeError, KeyError, subprocess.CalledProcessError) as error:
        sys.exit(f"로컬 모델 목록 오류 · {error}\n저장소에서 bash start.sh를 실행하세요.")
