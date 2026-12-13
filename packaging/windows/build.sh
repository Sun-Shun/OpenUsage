#!/usr/bin/env bash
# Cross-build on macOS with Zig, GLib and an extracted MSYS2 UCRT64 prefix.
set -euo pipefail
cd "$(dirname "$0")/../.."
prefix="${1:?Pass the UCRT64 runtime prefix}"
mkdir -p build/windows
sips -s format ico -Z 256 assets/openusage.png --out build/windows/OpenUsage.ico
echo '1 ICON "OpenUsage.ico"' >build/windows/app.rc
zig rc /I build/windows /FO build/windows/app.res build/windows/app.rc
zig cc -target x86_64-windows-gnu -municode -Wl,--subsystem,windows -Os -s \
  packaging/windows/launcher.c build/windows/app.res -o build/windows/OpenUsage.exe
python3 packaging/windows/build.py "$prefix" build/windows/OpenUsage.exe
