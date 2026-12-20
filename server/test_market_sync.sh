#!/bin/bash
set -eu
cd "$(dirname "$0")"
. ./deps.sh
mkdir -p build/classes
find src -name '*.java' >build/market-sources
javac -cp "$CP" --release 21 -d build/classes @build/market-sources
base=$PWD
d=$(mktemp -d)
echo "Auction logs in $d"
mkdir "$d/server"
cp -r maps ./*.json "$d/server/"
ln -s "$base/../data" "$d/data"
port=${PORT:-19621}
cd "$d/server"
java -cp "$base/build/classes:$base/build/lib/*:$base/src/main/resources" com.example.mmo.server.CityFixture "$port" town --auction >"$d/server.log" 2>&1 &
server=$!
relays=()
cleanup() {
    for pid in "${clients[@]}" "${relays[@]}" "$server"; do kill "$pid" 2>/dev/null || true; done
}
trap cleanup EXIT
for i in {1..40}; do grep -q '^READY' "$d/server.log" && break; sleep 1; done
grep -q '^READY' "$d/server.log" || { tail "$d/server.log"; exit 1; }
cd "$base/.."
for role in 0 1 2; do
    endpoint=$port
    extra=()
    if [[ ${1:-} == --impaired ]]; then
        endpoint=$((port+1+role))
        python3 -B tests/auction_link.py "$endpoint" "$port" "$d" "$(awk '/^DB /{print $2}' "$d/server.log")" "$role" >"$d/link$role.log" 2>&1 &
        relays+=($!)
        for i in {1..50}; do [[ -f "$d/link$role.log" ]] && grep -q '^READY' "$d/link$role.log" && break; sleep .1; done
        grep -q '^READY' "$d/link$role.log"
        extra=(--impaired)
    fi
    timeout 120 "${GODOT:-godot}" --headless --max-fps 60 --script tests/test_market_sync.gd -- --online --region=town --server="127.0.0.1:$endpoint" "${extra[@]}" --temporary-bag --role="$role" --sync="$d" >"$d/$role.log" 2>&1 &
    clients+=($!)
done
python3 - "$d" "$(awk '/^DB /{print $2}' "$d/server.log")" <<'PY'
import sqlite3,sys,json
from pathlib import Path
import time
folder=Path(sys.argv[1])
db=sqlite3.connect(sys.argv[2])
for i in range(12):
    path=folder/f'db{i}'
    for _ in range(1000):
        if path.exists() and path.stat().st_size: break
        if any("ERROR:" in log.read_text() for log in folder.glob("[012].log")): sys.exit("Client failed")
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
if [[ ${1:-} == --impaired ]]; then
    grep -hE '^CUT|retries=' "$d"/link*.log
    test "$(grep -h '^CUT after' "$d"/link*.log | wc -l)" -eq 5
    grep -q '^CUT before' "$d/link0.log"
    grep -q '^CUT observe' "$d/link0.log"
fi
grep -E 'STEP|PASS|ERROR|RECOVERED'  "$d"/[012].log
python3 - "$(awk '/^DB /{print $2}' "$d/server.log")" <<'PY'
import sqlite3,sys,json
db=sqlite3.connect(sys.argv[1])
bags=[json.loads(row[0]) for row in db.execute('select snapshot from character_inventory order by character_id')]
assert [(b['gold'],b['slots']['18']['count']) for b in bags]in ([(549,2),(525,7),(426,18)],[(549,2),(532,6),(419,19)])
assert db.execute('select sum(quantity),sum(quantity*price) from auction_fills').fetchone()==(12,93)
assert not db.execute("select 1 from auction_orders where status='OPEN'").fetchone()
print("PASS SQLite")
PY
exit "$result"
