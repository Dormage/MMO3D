#!/bin/sh
# Build and run the Rust backend. Works from any directory. Pass port, --bind,
# --root, --db, --dashboard-port, or --online. Bare --online selects the LAN
# address the way the old server launcher did.
set -eu
cd "$(dirname "$0")/.."
if [ "${1:-}" = "--online" ] && [ "$#" -eq 1 ]; then
    lan_ip=$(ip -4 route get 192.0.2.1 2>/dev/null |
        awk 'NR == 1 {for (i=1;i<NF;i++) if ($i=="src") print $(i+1)}')
    if [ -z "$lan_ip" ]; then
        echo "Cannot select a LAN address. Use --online --bind <private-IPv4> or --online --bind 127.0.0.1." >&2
        exit 1
    fi
    echo "Hosting on $lan_ip:8088"
    set -- --online --bind "$lan_ip"
fi
# Navigation cache misses run the Godot exporter. Match the Java launcher so
# GODOT points at the installed editor and the imported assets are ready.
. ./tools/prepare_godot.sh
exec "${CARGO:-$HOME/.cargo/bin/cargo}" run --manifest-path backend_v2/Cargo.toml --release -- "$@"
