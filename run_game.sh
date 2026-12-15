#!/usr/bin/env bash
# Extra arguments go to the game after --, e.g. ./run_game.sh --online
set -eu
cd "$(dirname "$0")"
. ./tools/prepare_godot.sh
exec "$GODOT" --path . --rendering-method gl_compatibility -- "$@"
