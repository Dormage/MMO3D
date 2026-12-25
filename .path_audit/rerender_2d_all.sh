#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for r in town island pines graveyard wetlands desert ruins2 sobioor dragon_lair; do
  echo "== render $r =="
  python3 .path_audit/render_cases.py "$r" > ".path_audit/${r}_render.log" 2>&1
  python3 .path_audit/write_report.py "$r" > ".path_audit/${r}_report.log" 2>&1
done
echo "== consolidate =="
python3 .path_audit/consolidate.py
