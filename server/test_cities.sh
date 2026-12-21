#!/bin/bash
set -eu
cd "$(dirname "$0")"
# Combat sync with loss simulation: LINK_PORT=19382 bash server/test_cities.sh combat
# Graveyard rapid Tab + Rend test: TAB_SKILL=peer LINK_PORT=19382 RENDER=1 bash server/test_cities.sh graveyard
# Repeat with TAB_SKILL=mob for the serpent or TAB_SKILL=basic for a normal attack.
# Optional argument pines or sobioor runs a bridge pair. RENDER=1 displays the lead.
# Set LINK_PORT to an unused loopback port to introduce latency and retransmissions.
regions=(first second)
test=test_city_pair
case "${1:-}" in
    redirects) test=test_network_movement; set -- town ;;
    inspect-live) test=test_inspect_live; set -- town ;;
    party-ui) test=test_party_ui; set -- town --party ;;
    combat) regions=(graveyard); test=test_combat_sync; set -- graveyard --targeting ;;
    graveyard) regions=(graveyard); test=test_tab_pair; set -- graveyard --targeting ;;
    pines|sobioor) regions=("$1"); test=test_crossings_pair ;;
    "") ;;
    *) echo "Usage: $0 [pines|sobioor|graveyard|combat|party-ui|inspect-live|redirects]" >&2; exit 2 ;;
esac
. ./deps.sh
mkdir -p build/classes
find src -name '*.java' >build/city-sources
javac -cp "$CP" --release 21 -d build/classes @build/city-sources
base=$PWD
d=$(mktemp -d)
echo "City logs in $d"
mkdir "$d/server"
cp -r maps ./*.json "$d/server/"
if [[ $test == test_tab_pair || $test == test_combat_sync ]]; then
    mkdir "$d/data"
    cp ../data/*.json "$d/data/"
    python3 - "$d" "$test" <<'PYTHON'
import json, pathlib, sys
root = pathlib.Path(sys.argv[1])
groups = root / "server/monsters.json"
sites = root / "data/monster_sites.json"
config = json.loads(groups.read_text())
serpent = next(g for g in config["graveyard"] if g["species"] == "crystal_serpent")
serpent.update(count=2 if sys.argv[2]=="test_combat_sync" else 1, wander=.1, respawnSeconds=60)
if sys.argv[2]=="test_combat_sync": serpent["aggro"]=10
config["graveyard"] = [serpent]
groups.write_text(json.dumps(config))
layout = json.loads(sites.read_text())
layout["crystal_serpent"] = [[20.75, -14.25], [20.75, -11.75]]
if sys.argv[2]=="test_combat_sync": layout["crystal_serpent"].append([18.75, -14.25])
sites.write_text(json.dumps(layout))
PYTHON
else
    ln -s "$base/../data" "$d/data"
fi
if [[ $test == test_city_pair ]]; then
    java -cp "$CP" com.example.mmo.application.WildlifeFixture "$d/server"
fi
port=${PORT:-19381}
cd "$d/server"
java -cp "$base/build/classes:$base/build/lib/*:$base/src/main/resources" com.example.mmo.server.CityFixture "$port" "$@" >"$d/server.log" 2>&1 &
server=$!
cleanup() {
    if [[ -n ${relay:-} ]]; then kill "$relay" 2>/dev/null || true; fi
    kill "$server" 2>/dev/null || true
}
trap cleanup EXIT
for i in {1..60}; do
    kill -0 "$server" || { tail "$d/server.log"; exit 1; }
    if grep -q '^READY' "$d/server.log"; then break; fi
    sleep 1
done
grep -q '^READY' "$d/server.log"
cd "$base/.."
if [[ -n ${LINK_PORT:-} ]]; then
    python3 tests/latency_link.py "$LINK_PORT" "$port" >"$d/link.log" 2>&1 &
    relay=$!
    port=$LINK_PORT
    for i in {1..50}; do
        kill -0 "$relay" || { cat "$d/link.log"; exit 1; }
        if grep -q '^READY' "$d/link.log"; then break; fi
        sleep .1
    done
    grep -q '^READY' "$d/link.log"
fi
if [[ $test == test_network_movement ]]; then
    # The script starts a second connection as the observer.
    timeout 90 "${GODOT:-godot}" --headless --max-fps 60 --script tests/test_network_movement.gd -- \
        --region=town --temporary-bag --online --server="127.0.0.1:$port" --redirects >"$d/movement" 2>&1
    grep '^PASS ' "$d/movement"
    if grep -E '^(SCRIPT ERROR|ERROR):' "$d/movement"; then exit 1; fi
    exit 0
fi
if [[ $test == test_party_ui || $test == test_inspect_live ]]; then
    roles=(1 2 3 4 0)
    if [[ $test == test_inspect_live ]]; then roles=(observer lead); fi
    for role in "${roles[@]}"; do
        display=(--headless)
        if [[ $role == 0 || $role == lead ]]; then display=(--rendering-method gl_compatibility --windowed); fi
        arg="--role=$role"
        if [[ $test == test_inspect_live ]]; then arg="--$role"; fi
        timeout 100 "${GODOT:-godot}" "${display[@]}" --max-fps 30 --script "tests/$test.gd" -- \
            --region=town --temporary-bag --online --server="127.0.0.1:$port" "$arg" >"$d/$role" 2>&1 &
        clients+=("$!")
    done
    for pid in "${clients[@]}"; do wait "$pid"; done
    for role in "${roles[@]}"; do
        grep -E "^(PARTY_UI $role failures=0|PASS live inspect )" "$d/$role"
        if grep -E '^(SCRIPT ERROR|ERROR):' "$d/$role"; then exit 1; fi
    done
    exit 0
fi
for city in "${regions[@]}"; do
    region=()
    if [[ $test == test_tab_pair || $test == test_combat_sync ]]; then region=(--region=graveyard "--clear=$d/server/clear-target"); fi
    if [[ $test == test_crossings_pair ]]; then region=("--region=$city" --trace-motion); fi
    for role in lead observer; do
        display=(--headless --max-fps 60)
        if [[ ${RENDER:-0} == 1 && $role == lead ]]; then
            display=(--disable-vsync --rendering-method gl_compatibility)
        fi
        timeout 360 "${GODOT:-godot}" "${display[@]}" --script "tests/$test.gd" -- \
            --online --server="127.0.0.1:$port" --temporary-bag "--$city" "--$role" "${region[@]}" >"$d/$city-$role" 2>&1 &
        clients+=("$!")
    done
done
for pid in "${clients[@]}"; do wait "$pid"; done
for city in "${regions[@]}"; do
    for role in lead observer; do
        grep '^PASS ' "$d/$city-$role"
        grep -E '^(ROSTER|TALK|JOIN|SYNC) ' "$d/$city-$role" | sort >"$d/$city-$role.trace"
    done
    grep -E "^(VIEW|FPS) " "$d/$city-lead" || true
    if [[ $test == test_crossings_pair ]]; then
        python3 tests/compare_crossings.py "$d/$city-lead" "$d/$city-observer"
    fi
    diff -u "$d/$city-lead.trace" "$d/$city-observer.trace"
done
