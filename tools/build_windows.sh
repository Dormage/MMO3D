#!/usr/bin/env bash
# Build a standalone Windows test client.
#
# Requires Godot 4.7.2 and its matching export templates. Set GODOT to the
# Godot 4.7.2 executable if it is not in ~/Downloads.
set -euo pipefail
cd "$(dirname "$0")/.."

GODOT="${GODOT:-$HOME/Downloads/Godot_v4.7.2-stable_linux.x86_64}"
if [ ! -x "$GODOT" ]; then
    echo "Godot 4.7.2 not found at $GODOT; set GODOT to its executable path." >&2
    exit 1
fi
export GODOT

if [ -z "${XDG_DATA_HOME:-}" ] && [ -d "$PWD/_runtime/xdg/godot/export_templates/4.7.2.stable" ]; then
    export XDG_DATA_HOME="$PWD/_runtime/xdg"
fi
if [ -z "${XDG_CONFIG_HOME:-}" ]; then
    export XDG_CONFIG_HOME="$PWD/_runtime/godot-config"
fi

. ./tools/prepare_godot.sh

mkdir -p build/windows
"$GODOT" --headless --path . --export-release "Windows Desktop" build/windows/DragonInspection.exe

cat > "build/windows/Play Offline.bat" <<'EOF'
@echo off
start "" "%~dp0DragonInspection.exe"
EOF
sed -i 's/$/\r/' "build/windows/Play Offline.bat"

cat > "build/windows/Play Online.bat" <<'EOF'
@echo off
if "%~1"=="" (
  start "" "%~dp0DragonInspection.exe" -- --online
) else (
  start "" "%~dp0DragonInspection.exe" -- --online --server=%~1
)
EOF
sed -i 's/$/\r/' "build/windows/Play Online.bat"

echo "Built build/windows/DragonInspection.exe and DragonInspection.pck"
