#!/usr/bin/env python3
"""Install, shortcut and verification helper for Shenkong- desktop pet.

Zero third-party dependencies. Used by install.ps1 / install.sh and by the MCP
server so that any AI client (Doubao, WorkBuddy, GPT, ...) can run the same
verified install flow.
"""

from __future__ import annotations

import argparse
import base64
import datetime as _dt
import json
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path
from typing import Any

SHORTCUT_NAME = "Shenkong- 桌宠"
# 用户数据只应保护程序根目录的运行时配置，绝不按文件名误伤子目录里
# Unity Addressables 的 StreamingAssets/aa/settings.json（缺失会导致语言包加载失败）。
ROOT_USER_DATA_NAMES = {
    "settings.json",
    "AI_prompt.txt",
    "save.json",
    "Saves",
    "Persistent",
    "Local Storage",
    "userData",
}
LOG_NAMES = {"debug.log", "output_log.txt", "Player.log"}


def detect_platform() -> str:
    if os.name == "nt":
        return "windows"
    if sys.platform == "darwin":
        return "macos"
    return "linux"


def default_install_dir(platform: str | None = None) -> Path:
    platform = platform or detect_platform()
    if platform == "windows":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "Programs" / "Shenkong-"
    if platform == "macos":
        return Path.home() / "Applications" / "Shenkong-"
    return Path.home() / ".local" / "opt" / "Shenkong-"


def app_dir(repo_root: Path, platform: str) -> Path:
    # 已安装的扁平目录（直接包含 MateEngineX.exe / MateEngineX.app）
    flat_exe = (
        repo_root / "MateEngineX.exe"
        if platform == "windows"
        else repo_root / "MateEngineX.app" / "Contents" / "MacOS" / "MateEngineX"
    )
    if flat_exe.is_file():
        return repo_root
    if platform == "windows":
        for name in ("App-Windows-Portable", "MateEngineX-Custom"):
            cand = repo_root / name
            if cand.is_dir():
                return cand
        return repo_root / "App-Windows-Portable"
    if platform == "macos":
        for name in ("App-macOS-Portable", "App-macOS"):
            cand = repo_root / name
            if cand.is_dir():
                return cand
        return repo_root / "App-macOS-Portable"
    return repo_root / f"App-{platform}-Portable"


def required_files(platform: str) -> list[str]:
    if platform == "windows":
        return [
            "MateEngineX.exe",
            "UnityPlayer.dll",
            "MateEngineX_Data/sharedassets0.assets",
            "MateEngineX_Data/StreamingAssets/aa/settings.json",
            "MateEngineX_Data/StreamingAssets/aa/catalog.bin",
            "MateEngineX_Data/StreamingAssets/aa/StandaloneWindows64/localization-string-tables-chinese(simplified)(zh)_assets_all.bundle",
            "MateEngineX_Data/StreamingAssets/CustomAvatars/DuckCat.vrm",
            "MateEngineX_Data/StreamingAssets/CustomAvatars/Thumbnails/DuckCat_thumb.png",
        ]
    if platform == "macos":
        return [
            "MateEngineX.app/Contents/MacOS/MateEngineX",
            "MateEngineX.app/Contents/Info.plist",
            "MateEngineX.app/Contents/Resources/Data/StreamingAssets/aa/settings.json",
            "MateEngineX.app/Contents/Resources/Data/StreamingAssets/aa/catalog.bin",
            "MateEngineX.app/Contents/Resources/Data/StreamingAssets/aa/StandaloneOSX/localization-string-tables-chinese(simplified)(zh)_assets_all.bundle",
            "MateEngineX.app/Contents/Resources/Data/StreamingAssets/CustomAvatars/DuckCat.vrm",
            "MateEngineX.app/Contents/Resources/Data/StreamingAssets/CustomAvatars/Thumbnails/DuckCat_thumb.png",
        ]
    return []


def executable(target: Path, platform: str) -> Path:
    if platform == "windows":
        return target / "MateEngineX.exe"
    if platform == "macos":
        return target / "MateEngineX.app" / "Contents" / "MacOS" / "MateEngineX"
    return target / "MateEngineX"


def _ps_quote(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def _decode_console(data: bytes) -> str:
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("gb18030", errors="replace")


def _run_powershell(script: str, timeout: int = 30) -> subprocess.CompletedProcess[str]:
    encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    raw = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
        capture_output=True,
        timeout=timeout,
        check=False,
    )
    return subprocess.CompletedProcess(
        raw.args, raw.returncode, _decode_console(raw.stdout), _decode_console(raw.stderr)
    )


def _shortcut_path(target: Path, platform: str, name: str) -> Path:
    if platform == "windows":
        p = _run_powershell("[Environment]::GetFolderPath('Desktop')")
        desktop = Path(p.stdout.strip()) if p.returncode == 0 and p.stdout.strip() else Path.home() / "Desktop"
        return desktop / (name + ".lnk")
    if platform == "macos":
        return Path.home() / "Desktop" / (name + ".app")
    return Path.home() / "Desktop" / name


def create_shortcut(target: Path, platform: str | None = None, name: str = SHORTCUT_NAME) -> dict[str, Any]:
    platform = platform or detect_platform()
    exe = executable(target, platform)
    if not exe.is_file():
        return {"ok": False, "error": f"Executable not found: {exe}"}
    link = _shortcut_path(target, platform, name)

    if platform == "windows":
        link.parent.mkdir(parents=True, exist_ok=True)
        script = f"""
$ErrorActionPreference = 'Stop'
$desk = [Environment]::GetFolderPath('Desktop')
$lnk = Join-Path $desk ({_ps_quote(name + '.lnk')})
$ws = New-Object -ComObject WScript.Shell
$sc = $ws.CreateShortcut($lnk)
$sc.TargetPath = {_ps_quote(str(exe.resolve()))}
$sc.WorkingDirectory = {_ps_quote(str(exe.parent.resolve()))}
$sc.IconLocation = {_ps_quote(str(exe.resolve()) + ',0')}
$sc.Description = 'Shenkong- MateEngineX Desktop Pet'
$sc.Save()
Write-Output $lnk
"""
        try:
            done = _run_powershell(script)
        except (OSError, subprocess.SubprocessError) as exc:
            return {"ok": False, "error": f"PowerShell shortcut failed: {exc}"}
        if done.returncode != 0:
            return {"ok": False, "error": f"PowerShell shortcut failed: {done.stderr.strip()[-400:]}"}
        return {"ok": link.is_file(), "shortcut": str(link), "target": str(exe)}

    if platform == "macos":
        app = target / "MateEngineX.app"
        link.parent.mkdir(parents=True, exist_ok=True)
        if link.is_symlink() or link.exists():
            if link.is_symlink() or link.is_file():
                link.unlink()
            else:
                shutil.rmtree(link)
        os.symlink(app.resolve(), link)
        # 清除从 GitHub 下载带来的隔离属性，避免 Gatekeeper 阻止打开
        subprocess.run(["xattr", "-rd", "com.apple.quarantine", str(target)], capture_output=True, check=False)
        return {"ok": link.is_symlink(), "shortcut": str(link), "target": str(app)}

    return {"ok": False, "error": f"Shortcut creation unsupported on {platform}"}


def _ignore_user_data(root: Path):
    """Return a copytree ignore callback that protects only top-level user files."""

    def _ignore(directory: str, names: list[str]) -> set[str]:
        try:
            is_root = Path(directory).resolve() == root.resolve()
        except OSError:
            is_root = False
        ignored = set(LOG_NAMES)
        if is_root:
            ignored |= ROOT_USER_DATA_NAMES
        return {n for n in names if n in ignored}

    return _ignore


def install(
    repo_root: Path,
    target: Path | None = None,
    platform: str | None = None,
    make_shortcut: bool = True,
    shortcut_name: str = SHORTCUT_NAME,
) -> dict[str, Any]:
    platform = platform or detect_platform()
    target = Path(target).expanduser().resolve() if target else default_install_dir(platform).resolve()
    src_app = app_dir(repo_root, platform)
    if not src_app.is_dir():
        return {"ok": False, "error": f"Platform app directory missing: {src_app}"}

    missing_src = [r for r in required_files(platform) if not (src_app / r).is_file()]
    if missing_src:
        return {"ok": False, "error": f"Source incomplete: {missing_src}"}

    target.mkdir(parents=True, exist_ok=True)
    try:
        shutil.copytree(src_app, target, dirs_exist_ok=True, ignore=_ignore_user_data(src_app))
    except OSError as exc:
        return {"ok": False, "error": f"Copy failed: {exc}"}

    for doc in ("LICENSE.md", "NOTICE.txt", "README.md"):
        src_doc = repo_root / doc
        if src_doc.is_file():
            shutil.copy2(src_doc, target / doc)

    if platform != "windows":
        for p in target.rglob("*"):
            mode = p.stat().st_mode
            if mode & 0o111 or p.suffix in (".sh", ".app"):
                try:
                    p.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
                except OSError:
                    pass
        if platform == "macos":
            # 原始 zip 在 Windows 下打包，可能丢失 Mach-O 可执行位，安装时补齐
            for p in [executable(target, platform)] + list(
                (target / "MateEngineX.app" / "Contents" / "Frameworks").glob("*")
                if (target / "MateEngineX.app" / "Contents" / "Frameworks").is_dir() else []
            ):
                if p.is_file():
                    try:
                        p.chmod(p.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
                    except OSError:
                        pass

    report: dict[str, Any] = {
        "ok": True,
        "platform": platform,
        "source": str(src_app),
        "install_dir": str(target),
        "executable": str(executable(target, platform)),
    }
    if make_shortcut:
        report["shortcut"] = create_shortcut(target, platform, shortcut_name)
        report["ok"] = bool(report["shortcut"].get("ok"))

    (target / "install-info.json").write_text(
        json.dumps(
            {
                "name": "Shenkong-",
                "platform": platform,
                "installed_at": _dt.datetime.now().isoformat(timespec="seconds"),
                "source": str(src_app),
                "shortcut": report.get("shortcut", {}).get("shortcut"),
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    return report


def _running_processes() -> list[dict[str, Any]]:
    if os.name != "nt":
        return []
    script = (
        "Get-Process -Name MateEngineX -ErrorAction SilentlyContinue | "
        "Select-Object Id,Path | ConvertTo-Json -Compress"
    )
    try:
        done = _run_powershell(script, timeout=15)
        raw = done.stdout.strip()
        if not raw:
            return []
        items = json.loads(raw)
        return items if isinstance(items, list) else [items]
    except (ValueError, OSError, subprocess.SubprocessError):
        return []


def verify(target: Path | None = None, platform: str | None = None, shortcut_name: str = SHORTCUT_NAME) -> dict[str, Any]:
    platform = platform or detect_platform()
    target = Path(target).expanduser().resolve() if target else default_install_dir(platform).resolve()
    missing = [r for r in required_files(platform) if not (target / r).is_file()]
    avatars_dir = (
        target / "MateEngineX_Data" / "StreamingAssets" / "CustomAvatars"
        if platform == "windows"
        else target / "MateEngineX.app" / "Contents" / "Resources" / "Data" / "StreamingAssets" / "CustomAvatars"
    )
    vrms = sorted(p.name for p in avatars_dir.glob("*.vrm")) if avatars_dir.is_dir() else []
    link = _shortcut_path(target, platform, shortcut_name)
    shortcut_ok = link.is_file() or link.is_symlink()
    exe = executable(target, platform)
    running = [
        p for p in _running_processes()
        if p.get("Path") and os.path.normcase(str(Path(p["Path"]).resolve())) == os.path.normcase(str(exe.resolve()))
    ]
    ok = not missing and shortcut_ok and "DuckCat.vrm" in vrms
    return {
        "ok": ok,
        "platform": platform,
        "install_dir": str(target),
        "executable": str(exe),
        "executable_exists": exe.is_file(),
        "missing_required_files": missing,
        "vrm_count": len(vrms),
        "duckcat_present": "DuckCat.vrm" in vrms,
        "old_model_removed": "祁煜QQ人.vrm" not in vrms,
        "shortcut": str(link),
        "shortcut_exists": shortcut_ok,
        "running_pids": [p.get("Id") for p in running],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Shenkong- install / shortcut / verify")
    parser.add_argument("action", choices=["install", "shortcut", "verify"])
    parser.add_argument("--root", default=None, help="Repository root (default: parent of ai-bridge)")
    parser.add_argument("--target", default=None, help="Install directory")
    parser.add_argument("--platform", choices=["windows", "macos", "linux"], default=None)
    parser.add_argument("--name", default=SHORTCUT_NAME, help="Desktop shortcut name")
    parser.add_argument("--no-shortcut", action="store_true", help="Do not create a desktop shortcut")
    args = parser.parse_args()

    repo_root = Path(args.root).expanduser().resolve() if args.root else Path(__file__).resolve().parent.parent
    target = Path(args.target).expanduser().resolve() if args.target else default_install_dir(args.platform)
    platform = args.platform or detect_platform()

    if args.action == "install":
        result = install(repo_root, target, platform, make_shortcut=not args.no_shortcut, shortcut_name=args.name)
    elif args.action == "shortcut":
        result = create_shortcut(target, platform, args.name)
    else:
        result = verify(target, platform, args.name)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
