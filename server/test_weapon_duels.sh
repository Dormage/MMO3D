#!/bin/bash
# Run from a checkout with imported Godot assets and cached server maps.
set -e
extra=()
if [[ "${1:-}" == --loss ]]; then extra=(--loss); set -- --latency; fi
cd "$(dirname "$0")"
. ./deps.sh
mkdir -p build/classes
find src -name '*.java' >build/duel-sources
javac -cp "$CP" --release 21 -d build/classes @build/duel-sources
db=$(java -cp "$CP" com.example.mmo.application.BossTest "${1:---weapons}" | tail -1)
test -s "$db/cases.txt"
godot=${GODOT:-godot}
jobs=${JOBS:-1}
port=${PORT:-18935}
[[ $jobs =~ ^[1-9][0-9]*$ && $jobs -le 8 ]] || exit 2
echo "Duel logs and temporary fixtures in $PWD/$db"
run_worker() (
    set -e
    local i=$1 dir="$db/worker-$1" address=$((port+$1))
    mkdir "$dir"
    cp "$db/mmo3d.sqlite" "$dir/"
    java -cp "$CP" com.example.mmo.server.CombatEncounter "$dir" "$address" >"$dir/server.log" 2>&1 &
    pid=$!
    trap 'kill "$pid" 2>/dev/null || true' EXIT
    for attempt in {1..100}; do
        if [[ -f "$dir/server.log" ]] && grep -q 'WebSocket server started' "$dir/server.log"; then break; fi
        sleep .1
    done
    kill -0 "$pid"
    grep -q 'WebSocket server started' "$dir/server.log"
    log="$PWD/$dir/client.log"
    cases="$PWD/$db/cases.txt"
    cd ..
    timeout 800 "$godot" --headless --script tests/test_weapon_duels.gd -- \
        --server="127.0.0.1:$address" --cases="$cases" --temporary-bag "${extra[@]}" --start="$i" --step="$jobs" >"$log" 2>&1
    grep -q '^MATRIX failures=0' "$log"
    if grep -q 'ERROR:' "$log"; then exit 1; fi
)
workers=()
for ((i=0;i<jobs;i++)); do
    run_worker "$i" &
    workers+=("$!")
done
result=0
for worker in "${workers[@]}"; do wait "$worker" || result=1; done
grep -h '^PAIR ' "$db"/worker-*/client.log | sort -nk2
test "$(grep -h '^PAIR .* PASS$' "$db"/worker-*/client.log | wc -l)" -eq "$(wc -l < "$db/cases.txt")"
exit "$result"
