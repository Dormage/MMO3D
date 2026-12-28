#!/bin/sh
# Sourced by the game and server launchers from the project root.
if [ -z "${GODOT:-}" ]; then
    GODOT="$HOME/Downloads/Godot_v4.7.2-stable_linux.x86_64"
    if [ ! -x "$GODOT" ]; then GODOT=godot; fi
fi
if ! command -v "$GODOT" >/dev/null 2>&1; then
    echo "Install Godot 4.7.2 or set GODOT to the executable path." >&2
    exit 1
fi
export GODOT
. ./tools/prepare_assets.sh

# A checkout contains import settings but no .godot directory. An interrupted
# import can leave the class cache present before the scenes are ready.
godot_cache_ready() {
    cache=.godot/global_script_class_cache.cfg
    [ -s "$cache" ] && grep -q '"PopulationActor"' "$cache" &&
        grep -q '"MonsterActor"' "$cache" &&
        [ -s "$(sed -n 's|^path="res://\(.*\)"$|\1|p' assets/models/player/regalia.glb.import)" ]
}

prepare_godot() {
    stamp=.godot/mmo-import-complete
    if [ "$assets_restored" = 0 ] && [ -f "$stamp" ] && godot_cache_ready &&
        [ -z "$(find assets scripts shaders project.godot -type f -newer "$stamp" -print -quit)" ]; then
        return
    fi
    echo "Preparing Godot assets and script classes. The first import can take several minutes."
    if [ "${MMO_IMPORT_WINDOW:-0}" = 1 ] && [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then
        bash tools/import_window.sh || exit 1
    else
        "$GODOT" --headless --path . --import
    fi
    if ! godot_cache_ready; then
        echo "Godot import incomplete. Check the import output above and verify the checkout." >&2
        exit 1
    fi
    touch "$stamp"
}
prepare_godot

# The world map (M) shows pictures of the maps. Take new ones of maps that
# changed. An old picture must never stop the game or the server.
prepare_world_map() {
    command -v python3 >/dev/null 2>&1 || return 0
    world_map=0
    python3 tools/build_world_map.py || world_map=$?
    if [ "$world_map" = 10 ]; then
        "$GODOT" --headless --path . --import >/dev/null 2>&1 || echo "Importing the new world map failed." >&2
        touch .godot/mmo-import-complete
    fi
    return 0
}
prepare_world_map
