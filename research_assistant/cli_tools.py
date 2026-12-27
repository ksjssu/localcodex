"""Local CLI tools exposed both directly and via newline-delimited MCP stdio."""

import argparse
import json
import os
import re
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import live_news

PROFILE = Path.home() / ".local/state/research-assistant/presenter.txt"
PROTOCOLS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")


def presenter(value, profile):
    if value in (None, "", "내 이름", "my name"):
        if profile.is_symlink() or not profile.is_file():
            raise ValueError("저장된 이름이 없습니다. WSL에서 codex-local set-name 명령으로 본인 이름을 등록하세요.")
        value = profile.read_text(encoding="utf8").strip()
    if not isinstance(value, str) or not re.fullmatch(r"[\w .·'-]{1,60}", value) or not value.strip(" .'-"):
        raise ValueError("이름은 경로 기호 없이 한 줄로 지정하세요.")
    return value.strip()


def set_name(value):
    if not value or value in ("내 이름", "my name"):
        raise ValueError("실제 사용할 이름을 지정하세요.")
    name = presenter(value, PROFILE)
    PROFILE.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with NamedTemporaryFile("w", dir=PROFILE.parent, delete=False, encoding="utf8") as stream:
        stream.write(name + "\n")
    os.replace(stream.name, PROFILE)
    return {"status": "saved", "name": name}


def workspace_file(root, raw, suffix):
    if not isinstance(raw, str) or len(raw) > 4096:
        raise ValueError("파일 경로를 확인하세요.")
    raw = raw.strip().strip('"').replace("\\", "/")
    if re.match(r"^[A-Za-z]:/", raw):
        raw = "/mnt/" + raw[0].lower() + raw[2:]
    root = root.resolve()
    path = root / raw
    if (not path.is_relative_to(root) or path.resolve() != path or path.suffix.lower() != suffix
            or any(part.startswith(".") for part in path.relative_to(root).parts)):
        raise ValueError(f"시작한 폴더 안에 있는 {suffix} 파일만 허용됩니다. 파일이 있는 폴더에서 다시 실행하세요.")
    if not path.is_file():
        raise ValueError(f"파일이 없습니다 · {path.name}")
    return path


def add_name(root, profile, arguments, suffix):
    path = workspace_file(root, arguments["path"], suffix)
    name = presenter(arguments.get("name"), profile)
    if suffix == ".pptx":
        from cover import add_presenter as edit
    else:
        from hangul import fill_name as edit
    for i in range(1, 101):
        label = name if i == 1 else f"{name}_{i}"
        output = path.with_name(path.stem + "_" + label + suffix)
        try:
            return edit(path, name, output)
        except FileExistsError:
            continue
    raise ValueError("출력 이름을 정할 수 없습니다. 기존 사본을 확인하세요.")


def definitions(read_only):
    news = {"name": "latest_news",
            "description": "최신 AI·통신 뉴스 조회. Returns real recent news from public feeds, timestamps and URLs.",
            "inputSchema": {"type": "object", "additionalProperties": False,
                            "properties": {"topic": {"type": "string", "enum": ["ai", "telecom"]},
                                           "limit": {"type": "integer", "minimum": 1, "maximum": 10}}},
            "annotations": {"readOnlyHint": True, "openWorldHint": True}}
    tools = [news]
    if not read_only:
        for tool, description in [
                ("pptx_add_presenter", "PPTX 첫 페이지에 발표자 이름 넣기. Save a new .pptx with presenter name on cover."),
                ("hwp_fill_name", "한글 HWP 5.x 양식 이름 칸에 기입한 사본 만들기. Limited support for empty name cells.")]:
            tools.append({"name": tool, "description": description + " 내 이름 전용. Uses the saved local name only. Supply only path.",
                          "inputSchema": {"type": "object", "required": ["path"], "additionalProperties": False,
                                          "properties": {"path": {"type": "string", "description": "Filename or path within the working folder. Windows drive paths accepted."}}},
                          "annotations": {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False}})
    return tools


def call(root, profile, read_only, tool, args):
    if not isinstance(args, dict):
        raise TypeError("인자 형식이 잘못되었습니다.")
    if tool == "latest_news" and not args.keys() - {"topic", "limit"}:
        return live_news.latest_news(**args)
    # The model must never supply the user's identity. Explicit names are only
    # accepted from the direct CLI command or the upload form.
    if not read_only and tool in ("pptx_add_presenter", "hwp_fill_name") and set(args) == {"path"}:
        return add_name(root, profile, args, ".pptx" if tool == "pptx_add_presenter" else ".hwp")
    raise ValueError("현재 권한 또는 인자로 요청할 수 없는 작업입니다.")


def rpc(req, root, profile, read_only):
    if "id" not in req:
        return None
    out = {"jsonrpc": "2.0", "id": req["id"]}
    method, params = req.get("method"), req.get("params") or {}
    if method == "initialize":
        version = params.get("protocolVersion")
        result = {"protocolVersion": version if version in PROTOCOLS else PROTOCOLS[0],
                  "capabilities": {"tools": {}}, "serverInfo": {"name": "signal_lab", "version": "1.0.0"}}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": definitions(read_only)}
    elif method == "tools/call":
        try:
            value = call(root, profile, read_only, params["name"], params.get("arguments", {}))
            text = (live_news.display(value) if params["name"] == "latest_news"
                    else json.dumps(value, ensure_ascii=False))
            failed = False
        except (OSError, ValueError, KeyError, RuntimeError, TypeError, ImportError) as exc:
            text, failed = f"작업 실패 · {exc}", True
        result = {"content": [{"type": "text", "text": text}], "isError": failed}
    else:
        return {**out, "error": {"code": -32601, "message": "Method not found"}}
    return {**out, "result": result}


def serve(args):
    for line in sys.stdin:
        try:
            request = json.loads(line)
            answer = rpc(request, args.root, args.profile, args.read_only)
        except (ValueError, TypeError, KeyError, AttributeError):
            answer = {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid request"}}
        if answer is not None:
            print(json.dumps(answer, ensure_ascii=False), flush=True)


def config(read_only):
    cmd = ["-I", "-B", str(Path(__file__).resolve()), "serve", "--root", str(Path.cwd()), "--profile", str(PROFILE)]
    if read_only:
        cmd.append("--read-only")
    return ("mcp_servers.signal_lab={command=" + json.dumps(sys.executable, ensure_ascii=False)
            + ",args=" + json.dumps(cmd, ensure_ascii=False) + ",startup_timeout_sec=12,tool_timeout_sec=40}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="operation", required=True)
    for op in ("serve", "config"):
        cmd = commands.add_parser(op)
        cmd.add_argument("--read-only", action="store_true")
        if op == "serve":
            cmd.add_argument("--root", type=Path, required=True)
            cmd.add_argument("--profile", type=Path, required=True)
    commands.add_parser("set-name").add_argument("name")
    commands.add_parser("forget-name")
    news = commands.add_parser("news")
    news.add_argument("topic", nargs="?", default="ai")
    news.add_argument("--limit", type=int, default=4)
    for op in ("cover", "hwp-name"):
        cmd = commands.add_parser(op)
        cmd.add_argument("path")
        cmd.add_argument("name", nargs="?")
    args = parser.parse_args()
    if args.operation == "config":
        print(config(args.read_only))
    elif args.operation == "serve":
        serve(args)
    elif args.operation == "set-name":
        print(json.dumps(set_name(args.name), ensure_ascii=False))
    elif args.operation == "forget-name":
        PROFILE.unlink(missing_ok=True)
    elif args.operation == "news":
        feed = live_news.latest_news(args.topic, args.limit)
        print(live_news.display(feed))
        for warning in feed["warnings"]:
            print(warning, file=sys.stderr)
        if not feed["items"]:
            sys.exit(1)
    else:
        suffix = ".pptx" if args.operation == "cover" else ".hwp"
        print(json.dumps(add_name(Path.cwd(), PROFILE, vars(args), suffix), ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, ImportError, RuntimeError) as error:
        sys.exit(f"작업 실패 · {error}")
