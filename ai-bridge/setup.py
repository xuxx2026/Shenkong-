#!/usr/bin/env python3
"""One-command installer for Shenkong- desktop pet.

Downloads the GitHub zipball (or uses a local zip/repo), extracts only the
requested platform's portable app plus ai-bridge, installs it, creates a
desktop shortcut, optionally launches the pet, and prints a verification
report. Standard library only.

Examples:
  python ai-bridge/setup.py                       # install current platform from GitHub
  python ai-bridge/setup.py --zip Shenkong-main.zip
  python ai-bridge/setup.py --repo . --platform windows --launch
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path
from typing import Any

DEFAULT_ZIP_URL = "https://codeload.github.com/xuxx2026/Shenkong-/zip/refs/heads/main"
ROOT_DOCS = {"LICENSE.md", "NOTICE.txt", "README.md"}


def _download(url: str, dest: Path, retries: int = 3) -> None:
    last = None
    for attempt in range(retries):
        # 第 2 轮起忽略环境变量代理，兼容代理不可用的网络环境
        opener = urllib.request.build_opener() if attempt == 0 else urllib.request.build_opener(
            urllib.request.ProxyHandler({})
        )
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Shenkong-Setup/1.0"})
            with opener.open(req, timeout=60) as src, open(dest, "wb") as dst:
                while True:
                    chunk = src.read(1024 * 1024)
                    if not chunk:
                        break
                    dst.write(chunk)
            if dest.stat().st_size > 100000:
                return
            raise OSError("downloaded file is too small")
        except Exception as exc:  # noqa: BLE001
            last = exc
            print(f"download attempt {attempt + 1}/{retries} failed: {exc}", file=sys.stderr, flush=True)
            time.sleep(1)
    raise RuntimeError(f"Cannot download {url}: {last}")


def _extract_selected(zip_path: Path, work: Path, platform: str) -> Path:
    with zipfile.ZipFile(zip_path) as z:
        names = [i.filename for i in z.infolist()]
        prefixes = {n.split("/")[0] for n in names if "/" in n}
        prefix = next((p for p in prefixes if any(n.startswith(p + "/ai-bridge/") for n in names)), "")
        root_prefix = prefix + "/" if prefix else ""
        app_folder = {"windows": "App-Windows-Portable", "macos": "App-macOS-Portable"}.get(platform)
        if not app_folder:
            raise RuntimeError(f"Unsupported platform for zip install: {platform}")
        app_prefix = f"{root_prefix}{app_folder}/"
        bridge_prefix = f"{root_prefix}ai-bridge/"
        if not any(n.startswith(app_prefix) for n in names):
            raise RuntimeError(f"Zip does not contain {app_prefix}")
        if not any(n.startswith(bridge_prefix) for n in names):
            raise RuntimeError(f"Zip does not contain {bridge_prefix}")

        for info in z.infolist():
            name = info.filename
            if not (name.startswith(app_prefix) or name.startswith(bridge_prefix) or name in {root_prefix + d for d in ROOT_DOCS}):
                continue
            rel = name[len(root_prefix) :] if root_prefix else name
            target = work / rel
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with z.open(info) as src, open(target, "wb") as dst:
                while True:
                    b = src.read(1024 * 1024)
                    if not b:
                        break
                    dst.write(b)
    return work


def _launch(exe: Path, platform: str) -> dict[str, Any]:
    if not exe.is_file():
        return {"launched": False, "error": f"missing {exe}"}
    flags = 0
    if os.name == "nt":
        flags = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    try:
        proc = subprocess.Popen([str(exe)], cwd=str(exe.parent), creationflags=flags)
    except OSError as exc:
        return {"launched": False, "error": str(exc)}
    time.sleep(3)
    alive = proc.poll() is None
    if not alive:
        return {"launched": False, "pid": proc.pid, "exit_code": proc.returncode,
                "error": "process exited shortly after launch"}
    return {"launched": True, "pid": proc.pid, "alive_after_3s": True}


def main() -> int:
    parser = argparse.ArgumentParser(description="Install Shenkong- desktop pet and create a desktop shortcut")
    parser.add_argument("--zip", default=None, help="Local Shenkong- zipball (skips download)")
    parser.add_argument("--url", default=DEFAULT_ZIP_URL, help="GitHub zipball URL")
    parser.add_argument("--repo", default=None, help="Local extracted repository root (skips download/extract)")
    parser.add_argument("--platform", choices=["windows", "macos", "linux"], default=None)
    parser.add_argument("--target", default=None, help="Install directory")
    parser.add_argument("--name", default=None, help="Desktop shortcut name")
    parser.add_argument("--no-shortcut", action="store_true")
    parser.add_argument("--launch", action="store_true", help="Launch the pet after install")
    args = parser.parse_args()

    platform = args.platform or ("windows" if os.name == "nt" else "macos" if sys.platform == "darwin" else "linux")

    with tempfile.TemporaryDirectory(prefix="shenkong-setup-") as tmp:
        tmp_path = Path(tmp)
        if args.repo:
            work = Path(args.repo).expanduser().resolve()
        else:
            zip_path = Path(args.zip).expanduser().resolve() if args.zip else tmp_path / "Shenkong-main.zip"
            if not args.zip:
                print("Downloading Shenkong- from GitHub...", file=sys.stderr, flush=True)
                _download(args.url, zip_path)
            work = _extract_selected(zip_path, tmp_path / "src", platform)
            (work / "ai-bridge").mkdir(exist_ok=True)

        sys.path.insert(0, str(work / "ai-bridge"))
        import install_helper  # type: ignore

        target = Path(args.target).expanduser().resolve() if args.target else install_helper.default_install_dir(platform)
        name = args.name or install_helper.SHORTCUT_NAME
        report: dict[str, Any] = {"setup": True, "platform": platform}
        report["install"] = install_helper.install(
            work, target, platform, make_shortcut=not args.no_shortcut, shortcut_name=name
        )
        if not report["install"].get("ok"):
            print(json.dumps(report, ensure_ascii=False, indent=2))
            return 1
        if args.launch:
            report["launch"] = _launch(install_helper.executable(target, platform), platform)
        report["verify"] = install_helper.verify(target, platform, name)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if report["verify"].get("ok") and report.get("launch", {"launched": True}).get("launched", True) else 1


if __name__ == "__main__":
    raise SystemExit(main())
