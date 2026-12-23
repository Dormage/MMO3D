#!/bin/bash
set -eu
cd "$(dirname "$0")"
base=$PWD
backend=${BACKEND:-java}
port=${PORT:-19621}
bench=${BENCH:-}
d=$(mktemp -d)
echo "Auction logs in $d"
server=
relays=()
clients=()
cleanup() {
    for pid in ${clients[@]+"${clients[@]}"} ${relays[@]+"${relays[@]}"} ${server:+"$server"}; do
        kill "$pid" 2>/dev/null || true
    done
}
trap cleanup EXIT
case $backend in
    java|rust) ;;
    *) echo "BACKEND must be java or rust" >&2; exit 2 ;;
esac
db=
dashboard_url=
if [[ $backend == java ]]; then
    . ./deps.sh
    mkdir -p build/classes
    find src -name '*.java' >build/market-sources
    javac -cp "$CP" --release 21 -d build/classes @build/market-sources
    mkdir "$d/server"
    cp -r maps ./*.json "$d/server/"
    ln -s "$base/../data" "$d/data"
    cd "$d/server"
    java -cp "$base/build/classes:$base/build/lib/*:$base/src/main/resources" com.example.mmo.server.CityFixture "$port" town --auction >"$d/server.log" 2>&1 &
    server=$!
    for i in {1..40}; do grep -q '^READY' "$d/server.log" && break; sleep 1; done
    grep -q '^READY' "$d/server.log" || { tail "$d/server.log"; exit 1; }
    db=$(awk '/^DB /{print $2}' "$d/server.log")
else
    cargo=${CARGO:-$HOME/.cargo/bin/cargo}
    if ! "$cargo" build --release --manifest-path "$base/../backend_v2/Cargo.toml" >"$d/build.log" 2>&1; then
        tail -n 60 "$d/build.log"
        exit 1
    fi
    dashboard_port=${DASH_PORT:-$((port+100))}
    db="$d/rust.sqlite"
    dashboard_url=
    "$base/../backend_v2/target/release/backend_v2" --root "$base/.." --db "$db" \
        --bind 127.0.0.1 --dashboard-port "$dashboard_port" "$port" >"$d/server.log" 2>&1 &
    server=$!
    for i in {1..120}; do
        grep -Fq 'MMO3D backend listening' "$d/server.log" && grep -Fq 'Dashboard: ' "$d/server.log" && break
        kill -0 "$server" 2>/dev/null || break
        sleep 1
    done
    grep -Fq 'MMO3D backend listening' "$d/server.log" || { tail "$d/server.log"; exit 1; }
    dashboard_url=$(awk '/^Dashboard: /{print $2; exit}' "$d/server.log")
    dashboard_url=${dashboard_url%/admin}
    dashboard_url=${dashboard_url/localhost/127.0.0.1}
    test -n "$dashboard_url" || { tail "$d/server.log"; exit 1; }
    python3 - "$dashboard_url" "$db" <<'PY'
import json
import sqlite3
import sys
import urllib.request

base = sys.argv[1]

def post(path, body):
    request = urllib.request.Request(
        base + path,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        data = json.load(response)
    if not data.get("ok"):
        raise SystemExit(f"{path} failed: {data}")

for role in range(3):
    post(
        "/api/create-account",
        {
            "username": f"town{role}",
            "password": "arena_test",
            "characterName": f"town{role}",
        },
    )
with urllib.request.urlopen(base + "/api/accounts", timeout=30) as response:
    accounts = json.load(response)
characters = []
for role in range(3):
    rows = [row for row in accounts if row.get("username") == f"town{role}"]
    if len(rows) != 1:
        raise SystemExit(f"account town{role} not found")
    characters.append(rows[0]["character_id"])
    post("/api/give-gold", {"characterId": rows[0]["character_id"], "amount": 500})

# CityFixture places market clients on the navigation point nearest service 104.
# New Rust accounts spawn at the town entrance, so apply that fixture position.
db = sqlite3.connect(sys.argv[2], timeout=10)
for character in characters:
    db.execute(
        """UPDATE characters SET region='town',x=31250,z=4750,height=-2,
           end_x=31250,end_z=4750,end_height=-2,progress=0 WHERE id=?""",
        (character,),
    )
db.commit()
db.close()
PY
fi
cd "$base/.."
if [[ -n $bench ]]; then
    # Start just after a metrics bucket boundary so the one-second sample
    # buckets cover the client run instead of the admin seeding before it.
    sleep "$(awk -v t="$(date +%s.%N)" 'BEGIN { printf "%.3f", 1 - (t - int(t)) + 0.01 }')"
    scenario_start=$(date +%s.%N)
    cpu_before=$(awk '{print $14+$15}' "/proc/$server/stat")
    if [[ -n $dashboard_url ]]; then
        curl -fsS "$dashboard_url/api/status" >"$d/status.before.json"
    fi
fi
for role in 0 1 2; do
    endpoint=$port
    extra=()
    if [[ ${1:-} == --impaired ]]; then
        endpoint=$((port+1+role))
        python3 -B tests/auction_link.py "$endpoint" "$port" "$d" "$db" "$role" >"$d/link$role.log" 2>&1 &
        relays+=($!)
        for i in {1..50}; do [[ -f "$d/link$role.log" ]] && grep -q '^READY' "$d/link$role.log" && break; sleep .1; done
        grep -q '^READY' "$d/link$role.log"
        extra=(--impaired)
    fi
    timeout 120 "${GODOT:-godot}" --headless --max-fps 60 --script tests/test_market_sync.gd -- --online --region=town --server="127.0.0.1:$endpoint" "${extra[@]}" --temporary-bag --role="$role" --sync="$d" >"$d/$role.log" 2>&1 &
    clients+=($!)
done
python3 - "$d" "$db" <<'PY'
import sqlite3,sys,json
from pathlib import Path
import time
folder=Path(sys.argv[1])
db=sqlite3.connect(sys.argv[2])
def failed(text):
    for line in text.splitlines():
        if "user://logs" in line:
            continue
        if line.startswith("ERROR:") or line.startswith("SCRIPT ERROR:"):
            return True
    return False
for i in range(12):
    path=folder/f'db{i}'
    for _ in range(1000):
        if path.exists() and path.stat().st_size: break
        if any(failed(log.read_text()) for log in folder.glob("[012].log")): sys.exit("Client failed")
        time.sleep(.05)
    gold,items,orders,units,paid=json.loads(path.read_text())
    bags=[json.loads(r[0]) for r in db.execute('select snapshot from character_inventory order by character_id')]
    assert [b['gold'] for b in bags]==gold, i
    assert [b['slots']['18']['count'] for b in bags]==items, i
    assert [list(r) for r in db.execute("select id,owner-1,remaining,price,sell from auction_orders where status='OPEN' order by id")]==orders, i
    assert db.execute('select coalesce(sum(quantity),0),coalesce(sum(quantity*price),0) from auction_fills').fetchone()==(units,paid), i
    (folder/f'ok{i}').touch()
PY

result=0
for pid in "${clients[@]}"; do wait "$pid" || result=1; done
clients=()
if [[ -n $bench ]]; then
    scenario_end=$(date +%s.%N)
    cpu_after=$(awk '{print $14+$15}' "/proc/$server/stat")
fi
if [[ ${1:-} == --impaired ]]; then
    grep -hE '^CUT|retries=' "$d"/link*.log
    test "$(grep -h '^CUT after' "$d"/link*.log | wc -l)" -eq 5
    grep -q '^CUT before' "$d/link0.log"
    grep -q '^CUT observe' "$d/link0.log"
fi
grep -E 'STEP|PASS|ERROR|RECOVERED' "$d"/[012].log | grep -v -E 'user://logs|at: copy \(|at: rotate_file \(' || true
python3 - "$db" <<'PY'
import sqlite3,sys,json
db=sqlite3.connect(sys.argv[1])
bags=[json.loads(row[0]) for row in db.execute('select snapshot from character_inventory order by character_id')]
assert [(b['gold'],b['slots']['18']['count']) for b in bags] in ([(549,2),(525,7),(426,18)],[(549,2),(532,6),(419,19)])
assert db.execute('select sum(quantity),sum(quantity*price) from auction_fills').fetchone()==(12,93)
assert not db.execute("select 1 from auction_orders where status='OPEN'").fetchone()
print("PASS SQLite")
PY
if [[ -n $bench ]]; then
    if [[ -n $dashboard_url ]]; then
        curl -fsS "$dashboard_url/api/status" >"$d/status.after.json" || true
        sleep 1
        curl -fsS "$dashboard_url/api/metrics" >"$d/metrics.after.json" || true
    fi
    python3 - "$d" "$scenario_start" "$scenario_end" "$cpu_before" "$cpu_after" "$backend" "$server" <<'PY'
import json
import os
import sys
from pathlib import Path

folder = Path(sys.argv[1])
start = float(sys.argv[2])
end = float(sys.argv[3])
cpu_before = int(sys.argv[4])
cpu_after = int(sys.argv[5])
backend = sys.argv[6]
pid = sys.argv[7]
wall = end - start
cpu = (cpu_after - cpu_before) / os.sysconf("SC_CLK_TCK")
rss = 0
peak = 0
for line in Path(f"/proc/{pid}/status").read_text().splitlines():
    if line.startswith("VmRSS:"):
        rss = int(line.split()[1])
    if line.startswith("VmHWM:"):
        peak = int(line.split()[1])
recovered = 0
for path in folder.glob("[012].log"):
    recovered += sum(line.startswith("RECOVERED") for line in path.read_text().splitlines())
print(
    f"BENCH clients=3 wall_seconds={wall:.2f} cpu_seconds={cpu:.2f} "
    f"cpu_percent={100 * cpu / wall if wall else 0:.1f} "
    f"rss_mb={rss / 1024:.1f} peak_rss_mb={peak / 1024:.1f} recovered={recovered}"
)
if backend == "rust":
    metrics_path = folder / "metrics.after.json"
    status_before_path = folder / "status.before.json"
    status_after_path = folder / "status.after.json"
    if metrics_path.exists() and status_before_path.exists() and status_after_path.exists():
        metrics = json.loads(metrics_path.read_text())
        before = json.loads(status_before_path.read_text())["summary"]
        after = json.loads(status_after_path.read_text())["summary"]
        low = int(start * 1000) // 1000 * 1000
        high = int(end * 1000) // 1000 * 1000
        buckets = [b for b in metrics["buckets"] if low <= b["start_ms"] <= high]
        handlers = sum(b["overall"]["count"] for b in buckets)
        total = sum(b["overall"]["total_duration_ms"] for b in buckets)
        errors = sum(b["overall"]["error_count"] for b in buckets)
        max_ms, max_event = max(
            (
                (stats["max_duration_ms"], name)
                for b in buckets
                for name, stats in b["event_types"].items()
            ),
            default=(0, "none"),
        )
        average = total / handlers if handlers else 0
        ticks = after["simulation_tick"] - before["simulation_tick"]
        print(
            f"BENCH_SERVER players={after['online_players']} ticks={ticks} "
            f"tick_rate={ticks / wall if wall else 0:.1f} handlers={handlers} "
            f"handlers_per_second={handlers / wall if wall else 0:.0f} "
            f"handler_avg_ms={average:.4f} handler_max_ms={max_ms:.4f} "
            f"handler_max_event={max_event} handler_errors={errors} "
            f"uptime_seconds={after['uptime_seconds']}"
        )
PY
fi
exit "$result"
