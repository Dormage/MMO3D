#!/bin/sh
# Build and run the Rust backend. Works from any directory. Pass port, --bind,
# --root, --db, --dashboard-port, or the tolerated --online flag.
set -eu
cd "$(dirname "$0")/.."
# Navigation cache misses run the Godot exporter. Match the Java launcher so
# GODOT points at the installed editor and the imported assets are ready.
. ./tools/prepare_godot.sh
exec "${CARGO:-$HOME/.cargo/bin/cargo}" run --manifest-path backend_v2/Cargo.toml --release -- "$@"
