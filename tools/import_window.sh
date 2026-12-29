#!/usr/bin/env bash
# A fresh checkout cannot run the game's autoloads until --import completes.
set -euo pipefail
tmp=$(mktemp -d)
cleanup() {
    rm -f "$tmp/progress"
    if [[ -n ${viewer:-} ]]; then wait "$viewer" || true; fi
    rm -rf -- "$tmp"
}
trap cleanup EXIT
cp scripts/splash.gd "$tmp/"
mkdir -p "$tmp/shaders"
cp shaders/loading_magic.gdshader shaders/splash_backdrop.gdshader "$tmp/shaders/"
cat > "$tmp/project.godot" <<'PROJECT'
config_version=5
[application]
run/main_scene="res://cache.tscn"
[display]
window/size/viewport_width=1600
window/size/viewport_height=900
window/size/window_width_override=1280
window/size/window_height_override=720
window/stretch/mode="canvas_items"
window/stretch/aspect="expand"
PROJECT
cat > "$tmp/cache.tscn" <<'SCENE'
[gd_scene format=3]
[ext_resource type="Script" path="res://splash.gd" id="1"]
[node name="Cache" type="CanvasLayer"]
script = ExtResource("1")
SCENE
echo 0 > "$tmp/progress"
"$GODOT" --path "$tmp" --rendering-method gl_compatibility --max-fps 30 -- \
    --import-display "$PWD/assets/ui/splash.png" "$tmp/progress" "$PWD/assets/audio/legacy/lobby/The Realm Awakens.mp3" &
viewer=$!
# Godot reports independent percentages per phase. Ignore nested scene
# imports and repeated passes so progress never moves backwards.
"$GODOT" --headless --path . --import 2>&1 | (
    last=0
    while IFS= read -r line; do
        printf '%s\n' "$line"
        [[ $line =~ ^\[\ *([0-9]+)% ]] || continue
        p=${BASH_REMATCH[1]}
        case "$line" in
            *first_scan_files*) n=$((p / 20)) ;;
            *update_scripts_classes*) n=$((5 + p / 20)) ;;
            *reimport*) n=$((10 + p * 85 / 100)) ;;
            *loading_editor_layout*) n=$((95 + p / 20)) ;;
            *) continue ;;
        esac
        if (( n > last )); then
            echo "$n" > "$tmp/progress"
            last=$n
        fi
    done
)
echo 100 > "$tmp/progress"
