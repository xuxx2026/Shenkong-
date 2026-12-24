<#
.SYNOPSIS
One-command installer for Shenkong- desktop pet (Windows).

.DESCRIPTION
Downloads the repository zipball from GitHub if needed, installs the portable
app, creates a desktop shortcut, and verifies the installation.
No administrator privileges and no third-party Python packages required.

.EXAMPLE
powershell -ExecutionPolicy Bypass -File install.ps1
powershell -ExecutionPolicy Bypass -File install.ps1 -Launch
#>
param(
    [string]$ZipUrl = "https://codeload.github.com/xuxx2026/Shenkong-/zip/refs/heads/main",
    [string]$ZipPath = "",
    [string]$InstallDir = "",
    [string]$Platform = "windows",
    [string]$Name = "",
    [switch]$NoShortcut,
    [switch]$Launch
)

$ErrorActionPreference = "Stop"
$tmp = Join-Path $env:TEMP "shenkong-install"
New-Item -ItemType Directory -Force -Path $tmp | Out-Null

if ([string]::IsNullOrWhiteSpace($ZipPath)) {
    $ZipPath = Join-Path $tmp "Shenkong-main.zip"
    Write-Host "Downloading Shenkong- from GitHub..."
    & curl.exe -fL --retry 5 --retry-all-errors --connect-timeout 15 -o $ZipPath $ZipUrl
    if ($LASTEXITCODE -ne 0) { throw "Download failed. Check network/proxy or pass -ZipPath <local zip>." }
}

$bridge = Join-Path $tmp "ai-bridge"
New-Item -ItemType Directory -Force -Path $bridge | Out-Null
$extractCode = @'
import sys, zipfile
from pathlib import Path
zip_path, out_dir = Path(sys.argv[1]), Path(sys.argv[2])
with zipfile.ZipFile(zip_path) as z:
    for i in z.infolist():
        n = i.filename
        if not i.is_dir() and "/ai-bridge/" in n and n.endswith(("setup.py", "install_helper.py")):
            target = out_dir / Path(n).name
            target.write_bytes(z.read(i))
'@
$codeFile = Join-Path $tmp "extract_bridge.py"
[System.IO.File]::WriteAllText($codeFile, $extractCode, [System.Text.Encoding]::UTF8)
& python $codeFile $ZipPath $bridge
if ($LASTEXITCODE -ne 0) { throw "Failed to read installer scripts from zip." }

$setup = Join-Path $bridge "setup.py"
$argsList = @($setup, "--zip", $ZipPath, "--platform", $Platform)
if (-not [string]::IsNullOrWhiteSpace($InstallDir)) { $argsList += @("--target", $InstallDir) }
if (-not [string]::IsNullOrWhiteSpace($Name)) { $argsList += @("--name", $Name) }
if ($NoShortcut) { $argsList += "--no-shortcut" }
if ($Launch) { $argsList += "--launch" }
& python @argsList
if ($LASTEXITCODE -ne 0) { throw "Installation verification failed (exit $LASTEXITCODE)." }
Write-Host "Shenkong- installed and verified."
