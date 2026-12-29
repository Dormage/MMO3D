#!/usr/bin/env bash
# Build a standalone Linux x86_64 client.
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

out=build/linux/MMOBPG
rm -rf "$out"
mkdir -p "$out"
"$GODOT" --headless --path . --export-release "Linux" "$out/MMOBPG.x86_64"
[ -s "$out/MMOBPG.x86_64" ] && [ -s "$out/MMOBPG.pck" ]
sh tools/check_pack.sh "$out/MMOBPG.pck"
chmod 755 "$out/MMOBPG.x86_64"
sed 's/@PROGRAM@/MMOBPG.x86_64/; /^Windows may/,/^$/d' tools/client-readme.txt > "$out/README.txt"
pack=gzip
command -v pigz >/dev/null && pack=pigz
tar -C build/linux --owner=0 --group=0 -I "$pack" -cf build/linux/MMOBPG-Linux.tar.gz MMOBPG
echo "Built build/linux/MMOBPG-Linux.tar.gz"
