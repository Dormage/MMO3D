#!/usr/bin/env bash
# Build a standalone Linux x86_64 test client.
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

mkdir -p build/linux
"$GODOT" --headless --path . --export-release "Linux" build/linux/DragonInspection.x86_64

cat > build/linux/Play\ Offline.sh <<'EOF'
#!/bin/sh
cd "$(dirname "$0")"
exec ./DragonInspection.x86_64 "$@"
EOF

cat > build/linux/Play\ Online.sh <<'EOF'
#!/bin/sh
cd "$(dirname "$0")"
if [ "$#" -gt 0 ]; then
    exec ./DragonInspection.x86_64 -- --online --server="$1"
fi
exec ./DragonInspection.x86_64 -- --online
EOF

chmod 755 build/linux/Play\ Offline.sh build/linux/Play\ Online.sh
cp tools/linux-client-readme.txt build/linux/README.txt
chmod 644 build/linux/README.txt
echo "Built build/linux/DragonInspection.x86_64 and DragonInspection.pck"
