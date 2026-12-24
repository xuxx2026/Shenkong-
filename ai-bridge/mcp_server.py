#!/usr/bin/env python3
"""Shenkong- MateEngineX-Custom MCP server (stdio, Python standard library only).

Lets AI clients (WorkBuddy, Doubao, GPT, ...) inspect, install, shortcut,
verify and operate the desktop pet bundled in this repository.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import install_helper  # noqa: E402

SERVER_NAME = "shenkong-pet"
SERVER_VERSION = "2.0.0"
PROTOCOL_VERSION = "2024-11-05"


def _safe_root(raw: str | None) -> Path:
    return Path(raw).expanduser().resolve() if raw else Path(__file__).resolve().parent.parent


def _platform(raw: str | None = None) -> str:
    return raw or install_helper.detect_platform()


def _app_root(root: Path, platform: str) -> Path:
    return install_helper.app_dir(root, platform)


def _data_dir(root: Path, platform: str) -> Path:
    base = _app_root(root, platform)
    if platform == "macos":
        return base / "MateEngineX.app" / "Contents" / "Resources" / "Data"
    return base / "MateEngineX_Data"


def _text(data: Any) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False, indent=2)}]}


def _error(msg: str) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": msg}], "isError": True}


def _query_processes() -> list[dict[str, Any]]:
    return install_helper._running_processes()


def _persona_candidates(root: Path, platform: str) -> list[Path]:
    base = _app_root(root, platform)
    return [
        base / "AI_prompt.txt",
        _data_dir(root, platform) / "StreamingAssets" / "AI_prompt.txt",
        Path(os.environ.get("LOCALAPPDATA", "")) / "MateEngineX" / "AI_prompt.txt",
    ]


def _find_persona(root: Path, platform: str) -> Path:
    for p in _persona_candidates(root, platform):
        if p.is_file():
            return p
    return _persona_candidates(root, platform)[0]


def tool_pet_status(root: Path, args: dict[str, Any]) -> dict[str, Any]:
    platform = _platform(args.get("platform"))
    exe = install_helper.executable(_app_root(root, platform), platform)
    data = _data_dir(root, platform)
    procs = _query_processes()
    expected = os.path.normcase(str(exe.resolve())) if exe.is_file() else ""
    owned = [
        {"pid": p.get("Id"), "path": p.get("Path"), "from_this_repo": bool(expected) and
         p.get("Path") and os.path.normcase(str(Path(p["Path"]).resolve())) == expected}
        for p in procs
    ]
    avatars = data / "StreamingAssets" / "CustomAvatars"
    return {
        "root": str(root),
        "platform": platform,
        "executable": str(exe),
        "executable_exists": exe.is_file(),
        "running_count": len(procs),
        "running_from_this_repo": [p for p in owned if p["from_this_repo"]],
        "processes": owned,
        "data_dir_exists": data.is_dir(),
        "vrm_count": len(list(avatars.glob("*.vrm"))) if avatars.is_dir() else 0,
        "duckcat_present": (avatars / "DuckCat.vrm").is_file(),
        "license_exists": (root / "LICENSE.md").is_file(),
        "persona_file": str(_find_persona(root, platform)),
        "persona_exists": _find_persona(root, platform).is_file(),
    }


def tool_pet_start(root: Path, args: dict[str, Any]) -> dict[str, Any]:
    platform = _platform(args.get("platform"))
    exe = install_helper.executable(_app_root(root, platform), platform)
    if not exe.is_file():
        return _error(f"Executable not found: {exe}")
    if _query_processes():
        return _text({"started": False, "already_running": True, "executable": str(exe)})
    flags = 0
    if os.name == "nt":
        flags = 0x00000008 | 0x00000200
    try:
        proc = subprocess.Popen([str(exe)], cwd=str(exe.parent), creationflags=flags)
        return _text({"started": True, "pid": proc.pid, "executable": str(exe)})
    except OSError as exc:
        return _error(f"Failed to start pet: {exc}")


def tool_pet_stop(root: Path, args: dict[str, Any]) -> dict[str, Any]:
    platform = _platform(args.get("platform"))
    exe = install_helper.executable(_app_root(root, platform), platform)
    expected = os.path.normcase(str(exe.resolve())) if exe.is_file() else ""
    targets = [
        int(p["Id"]) for p in _query_processes()
        if p.get("Path") and expected and os.path.normcase(str(Path(p["Path"]).resolve())) == expected
    ]
    if not targets:
        return _text({"stopped": False, "reason": "no running instance from this repository", "pids": []})
    stopped = []
    for pid in targets:
        try:
            subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True, text=True, timeout=15, check=False)
            stopped.append(pid)
        except OSError:
            pass
    return _text({"stopped": bool(stopped), "pids": stopped})


def tool_pet_get_persona(root: Path, args: dict[str, Any]) -> dict[str, Any]:
    platform = _platform(args.get("platform"))
    path = _find_persona(root, platform)
    if not path.is_file():
        return _text({"path": str(path), "exists": False, "content": ""})
    try:
        return _text({"path": str(path), "exists": True, "content": path.read_text(encoding="utf-8")})
    except OSError as exc:
        return _error(f"Failed to read persona: {exc}")


def tool_pet_set_persona(root: Path, args: dict[str, Any]) -> dict[str, Any]:
    content = args.get("content")
    if not isinstance(content, str):
        return _error("Missing required string argument: content")
    platform = _platform(args.get("platform"))
    path = _find_persona(root, platform)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return _text({"written": True, "path": str(path), "length": len(content)})
    except OSError as exc:
        return _error(f"Failed to write persona: {exc}")


def tool_pet_config_info(root: Path, _args: dict[str, Any]) -> dict[str, Any]:
    manifest = root / "ai-bridge" / "manifest.json"
    data = json.loads(manifest.read_text(encoding="utf-8")) if manifest.is_file() else {}
    llm = _data_dir(root, _platform()) / "StreamingAssets" / "LLMManager.json"
    llm_data = {}
    if llm.is_file():
        try:
            llm_data = json.loads(llm.read_text(encoding="utf-8"))
        except ValueError:
            llm_data = {"parse_error": True}
    return _text({
        "builtin_ai": data.get("builtin_ai", {}),
        "config_files": data.get("config_files", {}),
        "llm_manager_path": str(llm),
        "llm_manager": llm_data,
        "security_note": "API keys entered in Settings > AI are DPAPI/Keychain protected; never commit them to git.",
    })


def tool_pet_list_presets(root: Path, _args: dict[str, Any]) -> dict[str, Any]:
    cfg = root / "ai-bridge" / "configs" / "providers.example.json"
    if not cfg.is_file():
        return _error(f"Preset file not found: {cfg}")
    try:
        return _text(json.loads(cfg.read_text(encoding="utf-8")))
    except ValueError as exc:
        return _error(f"Invalid preset JSON: {exc}")


def tool_pet_install(root: Path, args: dict[str, Any]) -> dict[str, Any]:
    platform = _platform(args.get("platform"))
    target = Path(args["target"]).expanduser().resolve() if args.get("target") else install_helper.default_install_dir(platform)
    result = install_helper.install(root, target, platform, make_shortcut=bool(args.get("create_shortcut", True)),
                                    shortcut_name=args.get("name") or install_helper.SHORTCUT_NAME)
    return _text(result) if result.get("ok") else _error(json.dumps(result, ensure_ascii=False))


def tool_pet_create_shortcut(root: Path, args: dict[str, Any]) -> dict[str, Any]:
    platform = _platform(args.get("platform"))
    target = Path(args["target"]).expanduser().resolve() if args.get("target") else install_helper.default_install_dir(platform)
    result = install_helper.create_shortcut(target, platform, args.get("name") or install_helper.SHORTCUT_NAME)
    return _text(result) if result.get("ok") else _error(json.dumps(result, ensure_ascii=False))


def tool_pet_verify(root: Path, args: dict[str, Any]) -> dict[str, Any]:
    platform = _platform(args.get("platform"))
    target = Path(args["target"]).expanduser().resolve() if args.get("target") else install_helper.default_install_dir(platform)
    return _text(install_helper.verify(target, platform, args.get("name") or install_helper.SHORTCUT_NAME))


TOOLS = [
    {"name": "pet_status", "description": "检查桌宠可执行文件、运行状态、VRM 数量与 DuckCat 是否存在。",
     "inputSchema": {"type": "object", "properties": {"platform": {"type": "string", "enum": ["windows", "macos"]}}}},
    {"name": "pet_start", "description": "启动本仓库/安装目录内的桌宠进程（非阻塞）。",
     "inputSchema": {"type": "object", "properties": {"platform": {"type": "string", "enum": ["windows", "macos"]}}}},
    {"name": "pet_stop", "description": "仅终止可执行路径位于本仓库或安装目录内的桌宠进程。",
     "inputSchema": {"type": "object", "properties": {"platform": {"type": "string", "enum": ["windows", "macos"]}}}},
    {"name": "pet_get_persona", "description": "读取桌宠 AI 人设提示词文件 AI_prompt.txt。",
     "inputSchema": {"type": "object", "properties": {"platform": {"type": "string", "enum": ["windows", "macos"]}}}},
    {"name": "pet_set_persona", "description": "写入桌宠 AI 人设提示词（身份、语气、回答风格）。",
     "inputSchema": {"type": "object", "properties": {"content": {"type": "string"}, "platform": {"type": "string"}}, "required": ["content"]}},
    {"name": "pet_config_info", "description": "返回内置 AI 提供方、配置文件位置与 LLMManager.json 当前内容。",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "pet_list_presets", "description": "列出豆包方舟、GPT/OpenAI、WorkBuddy、DeepSeek、Ollama 的接入参数模板（不含密钥）。",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "pet_install", "description": "把当前平台的便携版桌宠安装到目标目录并创建桌面快捷方式（不覆盖用户设置与存档）。",
     "inputSchema": {"type": "object", "properties": {
         "target": {"type": "string", "description": "安装目录，默认本机标准应用目录"},
         "platform": {"type": "string", "enum": ["windows", "macos"]},
         "create_shortcut": {"type": "boolean", "default": True},
         "name": {"type": "string", "description": "桌面快捷方式名称"},
     }}},
    {"name": "pet_create_shortcut", "description": "为已安装的桌宠创建或修复桌面快捷方式。",
     "inputSchema": {"type": "object", "properties": {
         "target": {"type": "string"}, "platform": {"type": "string", "enum": ["windows", "macos"]}, "name": {"type": "string"},
     }}},
    {"name": "pet_verify", "description": "验收安装结果：关键文件、15 个 VRM、DuckCat、桌面快捷方式与运行状态。",
     "inputSchema": {"type": "object", "properties": {
         "target": {"type": "string"}, "platform": {"type": "string", "enum": ["windows", "macos"]}, "name": {"type": "string"},
     }}},
]

HANDLERS = {
    "pet_status": tool_pet_status,
    "pet_start": tool_pet_start,
    "pet_stop": tool_pet_stop,
    "pet_get_persona": tool_pet_get_persona,
    "pet_set_persona": tool_pet_set_persona,
    "pet_config_info": tool_pet_config_info,
    "pet_list_presets": tool_pet_list_presets,
    "pet_install": tool_pet_install,
    "pet_create_shortcut": tool_pet_create_shortcut,
    "pet_verify": tool_pet_verify,
}


def handle_message(msg: dict[str, Any], root: Path) -> dict[str, Any] | None:
    method, mid = msg.get("method"), msg.get("id")
    if method == "initialize":
        return {"jsonrpc": "2.0", "id": mid, "result": {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
        }}
    if method in ("notifications/initialized", "initialized"):
        return None
    if method == "ping":
        return {"jsonrpc": "2.0", "id": mid, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": mid, "result": {"tools": TOOLS}}
    if method == "tools/call":
        params = msg.get("params") or {}
        name, arguments = params.get("name"), params.get("arguments") or {}
        handler = HANDLERS.get(name)
        if handler is None:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": f"Unknown tool: {name}"}}
        return {"jsonrpc": "2.0", "id": mid, "result": handler(root, arguments)}
    if mid is not None:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"Method not found: {method}"}}
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description="Shenkong- pet MCP server")
    parser.add_argument("--root", default=None, help="Repository or install root")
    parser.add_argument("--once", default=None, help="Run a single tool directly and print its result")
    args = parser.parse_args()
    root = _safe_root(args.root)

    if args.once:
        handler = HANDLERS.get(args.once)
        if handler is None:
            print(f"Unknown tool: {args.once}", file=sys.stderr)
            return 2
        print(json.dumps(handler(root, {}), ensure_ascii=False, indent=2))
        return 0

    for stream in (sys.stdin, sys.stdout):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8")
            except (ValueError, OSError):
                pass

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}) + "\n")
            sys.stdout.flush()
            continue
        resp = handle_message(msg, root)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
