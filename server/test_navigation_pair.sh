#!/bin/bash
# Run after server/test.sh to generate the route files and compile CityFixture.
set -eu
cd "$(dirname "$0")"
base=$PWD
city=$1
port=$2
d=$(mktemp -d)
echo "$city $d"
mkdir "$d/server"
cp -r maps ./*.json "$d/server/"
ln -s "$base/../data" "$d/data"
python3 - "$city" "$d/server" <<'PY'
import json,sys,pathlib,re
city=sys.argv[1]
folder=pathlib.Path(sys.argv[2])
config=folder/'monsters.json'
groups=json.loads(config.read_text())
groups[city]=[]
config.write_text(json.dumps(groups))
legs=[]
for line in pathlib.Path('build',city+'.routes').read_text().splitlines():
    name=line.split()[0]
    if name.endswith('-back') or re.fullmatch(r'(pine-deck|bridge)-\d+-1', name): continue
    if city=='town' and name not in ['west-gate','east-gate','north','south','east','west']: continue
    if city=='wetlands' and not name.startswith('bridge-'): continue
    if city=='graveyard' and name in ('lake-approach','western-moor'): continue
    if city=='ruins2' and name=='summit': continue
    legs.append(line)
assert legs
(folder/'legs').write_text('\n'.join(legs))
PY
cd "$d/server"
java -cp "$base/build/classes:$base/build/lib/*:$base/src/main/resources" com.example.mmo.server.CityFixture "$port" "$city" --routes >"$d/server.log" 2>&1 &
server=$!
clients=()
trap 'kill "$server" "${clients[@]}" 2>/dev/null || true' EXIT
for i in {1..100}; do
    if grep -q '^READY' "$d/server.log"; then break; fi
    kill -0 "$server" || { tail "$d/server.log"; exit 1; }
    sleep .2
done
grep -q '^READY' "$d/server.log"
cd "$base/.."
for role in lead observer; do
    timeout 480 "${GODOT:-godot}" --headless --max-fps 60 --script tests/test_navigation_pair.gd -- --region="$city" --temporary-bag --online --server="127.0.0.1:$port" --folder="$d/server" "--$role" >"$d/$role" 2>&1 &
    clients+=("$!")
done
for pid in "${clients[@]}"; do wait "$pid"; done
python3 tests/compare_navigation_pair.py "$d"
