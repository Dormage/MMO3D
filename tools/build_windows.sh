#!/usr/bin/env bash
# Build a standalone Windows client.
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

out=build/windows/MMOBPG
rm -rf "$out"
mkdir -p "$out"
"$GODOT" --headless --path . --export-release "Windows Desktop" "$out/MMOBPG.exe"
[ -s "$out/MMOBPG.exe" ] && [ -s "$out/MMOBPG.pck" ]
sh tools/check_pack.sh "$out/MMOBPG.pck"
sed 's/@PROGRAM@/MMOBPG.exe/; s/$/\r/' tools/client-readme.txt > "$out/README.txt"
rm -f build/windows/MMOBPG-Windows.zip
(cd build/windows && python3 -m zipfile -c MMOBPG-Windows.zip MMOBPG)
echo "Built build/windows/MMOBPG-Windows.zip"
