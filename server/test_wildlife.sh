#!/bin/bash
# Requires imported Godot assets and baked server maps.
set -e
cd "$(dirname "$0")"
. ./deps.sh
mkdir -p build/classes
find src -name '*.java' >build/wildlife-sources
javac -cp "$CP" --release 21 -d build/classes @build/wildlife-sources
base=$PWD
d=$(mktemp -d)
echo "Wildlife logs and fixture in $d"
mkdir "$d/server"
cp -r maps ./*.json "$d/server/"
cp -r ../data "$d/"
for name in assets scenes scripts tools player.tscn; do
    ln -s "$base/../$name" "$d/$name"
done
java -cp "$CP" com.example.mmo.application.WildlifeFixture "$d/server"
port=${PORT:-19311}
cd "$d/server"
java -Dmmo.dashboard.port=$((port+1)) -cp "$base/build/classes:$base/build/lib/*:$base/src/main/resources" \
    com.example.mmo.server.NetworkServer "$port" >"$d/server.log" 2>&1 &
server=$!
trap 'kill "$server" 2>/dev/null || true' EXIT
for i in {1..180}; do
    kill -0 "$server"
    if grep -q 'WebSocket server started' "$d/server.log"; then break; fi
    sleep 1
done
grep -q 'WebSocket server started' "$d/server.log"
cd "$base/.."
for role in lead observer; do
    timeout 320 "${GODOT:-godot}" --headless --max-fps 60 --script tests/test_online_wildlife.gd -- \
        --online --server="127.0.0.1:$port" --temporary-bag "--$role" >"$d/$role" 2>&1 &
    clients+=("$!")
done
wait "${clients[0]}"
wait "${clients[1]}"
for role in lead observer; do
    grep '^PASS wildlife' "$d/$role"
    grep -E '^(WIRE|POSE) ' "$d/$role" >"$d/$role.trace"
    # Visual playback can trail queued packets by a different number of frames.
    grep '^FX ' "$d/$role" >>"$d/$role.trace"
done
diff -u "$d/lead.trace" "$d/observer.trace"
python3 - "$d/server/data/mmo3d.sqlite" <<'PY'
import json, sqlite3, sys
with sqlite3.connect(sys.argv[1]) as db:
    rows = db.execute("SELECT character_id,quest_id,progress_json FROM character_quests WHERE state='active'")
    progress = {(hero, quest): json.loads(data) for hero, quest, data in rows}
    assert progress == {(hero, quest): {key: 1} for hero in (1, 2)
                        for quest, key in [('bee_venom', 'bees'), ('crag_pass', 'bears')]}, progress
PY
echo "Matching combat traces and saved quest credit"
