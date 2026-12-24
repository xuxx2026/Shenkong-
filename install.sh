#!/usr/bin/env bash
# One-command installer for Shenkong- desktop pet (macOS).
# Usage: bash install.sh [--launch] [--target DIR] [--no-shortcut]
set -euo pipefail

ZIP_URL="https://codeload.github.com/xuxx2026/Shenkong-/zip/refs/heads/main"
TMP="$(mktemp -d "${TMPDIR:-/tmp}/shenkong-install.XXXXXX")"
trap 'rm -rf "$TMP"' EXIT

ZIP_PATH="$TMP/Shenkong-main.zip"
echo "Downloading Shenkong- from GitHub..."
curl -fL --retry 5 --retry-all-errors --connect-timeout 15 -o "$ZIP_PATH" "$ZIP_URL"

python3 - "$ZIP_PATH" "$TMP" <<'PY'
import sys, zipfile
from pathlib import Path
with zipfile.ZipFile(sys.argv[1]) as z:
    for i in z.infolist():
        n = i.filename
        if not i.is_dir() and "/ai-bridge/" in n and n.endswith(("setup.py", "install_helper.py")):
            (Path(sys.argv[2]) / Path(n).name).write_bytes(z.read(i))
PY

python3 "$TMP/setup.py" --zip "$ZIP_PATH" --platform macos "$@"
echo "Shenkong- installed and verified."
