#!/usr/bin/env bash
set -euo pipefail
region="${1:?usage: run_high3d.sh <region>}"
root="$(cd "$(dirname "$0")/.." && pwd)"
cd "$root"
godot="${GODOT:-$HOME/Downloads/Godot_v4.7.2-stable_linux.x86_64}"
out="$root/.path_audit/review/3d"
mkdir -p "$out"
DISPLAY="${DISPLAY:-:99}" timeout 900 .path_audit/heavy.sh "$godot" --path . --rendering-method forward_plus --rendering-driver vulkan \
  --script .path_audit/render_high3d.gd -- "$region" "res://.path_audit/report/$region/${region}_accepted.json" "res://.path_audit/review/3d" \
  > "$root/.path_audit/review/${region}_high3d.log" 2>&1
grep -E 'CASE3D' "$root/.path_audit/review/${region}_high3d.log" | tail -5
