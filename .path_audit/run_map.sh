#!/usr/bin/env bash
# Read-only per-map audit pipeline. Writes only under .path_audit/.
set -euo pipefail
region="${1:?usage: run_map.sh <region> [stage]}"
stage="${2:-all}"
root="$(cd "$(dirname "$0")/.." && pwd)"
cd "$root"
godot="${GODOT:-$HOME/Downloads/Godot_v4.7.2-stable_linux.x86_64}"
cargo="$HOME/.cargo/bin/cargo"
out="$root/.path_audit"
mkdir -p "$out/navmesh"

if [ "$stage" = all ] || [ "$stage" = navmesh ]; then
  echo "== $region navmesh (production flags) =="
  PATH_AUDIT_OUT="$out/navmesh" .path_audit/heavy.sh "$godot" --headless --path . --fixed-fps 60 \
    --script .path_audit/export_navmesh.gd -- --temporary-bag --region="$region" \
    --rebake --no-nav-cache --no-stitch-cache > "$out/${region}_navmesh_export.log" 2>&1
fi
if [ "$stage" = all ] || [ "$stage" = physical ]; then
  echo "== $region physical grid =="
  bounds="$(python3 .path_audit/bounds.py "$region")"
  echo "$bounds" > "$out/${region}_bounds.txt"
  AUDIT_BOUNDS="$bounds" AUDIT_PHYS_OUT="$out/${region}_physical.tsv" .path_audit/heavy.sh "$godot" --headless --path . --fixed-fps 60 \
    --script .path_audit/physical_grid.gd -- --region="$region" --temporary-bag \
    > "$out/${region}_physical.log" 2>&1
fi
if [ "$stage" = all ] || [ "$stage" = analyze ]; then
  echo "== $region coverage diff and candidates =="
  python3 .path_audit/analyze.py "$region" > "$out/${region}_coverage.log"
  python3 .path_audit/find_cases.py "$region" > "$out/${region}_candidates.log"
  python3 .path_audit/structure.py "$region" > "$out/${region}_structure.log"
  python3 - "$region" <<'PY'
import json,sys
r=sys.argv[1]
d=json.load(open(f'.path_audit/{r}_candidates.json'))
json.dump({'region':r,'cases':d['cases']},open(f'.path_audit/{r}_validate.json','w'))
print('candidates',len(d['cases']))
PY
fi
if [ "$stage" = all ] || [ "$stage" = validate ]; then
  echo "== $region direct client walk validation =="
  AUDIT_CASES="$out/${region}_validate.json" AUDIT_WALK_OUT="$out/${region}_walk_all.json" \
    .path_audit/heavy.sh "$godot" --headless --path . --fixed-fps 60 --script .path_audit/validate_walk.gd -- \
    --region="$region" --temporary-bag > "$out/${region}_validate.log" 2>&1
  echo "== $region production server routes =="
  (cd backend_v2 && "$cargo" run --release --example nav_audit -- "$region" \
    "$out/${region}_validate.json" "$out/${region}_server_routes.json") \
    > "$out/${region}_server_routes.log" 2>&1
  echo "== $region case cards =="
  python3 .path_audit/render_cases.py "$region" > "$out/${region}_render.log" 2>&1
  .path_audit/heavy.sh "$godot" --headless --path . --fixed-fps 60 --script .path_audit/classify_missing.gd -- \
    --region="$region" --temporary-bag > "$out/${region}_missing_probe.log" 2>&1
fi
if [ "$stage" = all ] || [ "$stage" = report ]; then
  python3 .path_audit/write_report.py "$region" > "$out/${region}_report.log" 2>&1
fi
echo "== $region done =="
