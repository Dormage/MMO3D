#!/usr/bin/env python3
"""Keep the pictures of the world map (M) in step with the maps.

  python3 tools/build_world_map.py            render every region that changed
  python3 tools/build_world_map.py --check    only list what is out of date
  python3 tools/build_world_map.py town       render these regions regardless

tools/prepare_godot.sh runs it before the game, the server and the builds.
A region counts as changed when its scene, a model, texture, script or shader
it uses, or the camera setup differs from the last render. Exits with 0 when
nothing was written, 10 after an update, 1 on failure or (--check) when stale.
Rendering needs a display. Needs no packages beyond Python.
"""
import hashlib, json, os, pathlib, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data/world_map.json"
PICTURES = ROOT / "assets/world_map"
CACHE = ROOT / ".godot/world-map-hashes.json"
# The regions on the map, the same as TILES in scripts/world_chart.gd. Boss
# lairs and mazes are left out on purpose. region_map.gd dresses each region
# with these scripts.
DRESSING = {
    "town": ["town_outskirts", "town_square", "market_finishes"],
    "island": ["island_landscape", "island_crossings", "island_sanctums", "island_rim", "sky_gardens"],
    "pines": ["island_landscape", "island_crossings", "island_sanctums", "island_rim"],
    "graveyard": ["graveyard"],
    "wetlands": ["wetland_landscape", "wetland_spans", "wetland_air", "wetland_flora"],
    "desert": ["bazaar", "bazaar_west_gate"],
    "ruins2": ["second_city", "city_gates"],
    "sobioor": [],
    "cave2": ["lantern_deep"],
}
COMMON = ["scripts/region_map.gd", "scripts/world_chart.gd", "tools/render_world_map.gd"]
REFERENCE = re.compile(r'res://([\w./-]+\.(?:glb|png|jpg|gdshader|gdshaderinc|tres|res|json|bin))')


def sources(region):
    """The region's own files, following references but not into other scripts."""
    queue = [f"scenes/region_{region}.tscn"] + [f"scripts/{name}.gd" for name in DRESSING[region]]
    found = set(COMMON)
    while queue:
        name = queue.pop()
        path = ROOT / name
        # Monster tables sit in the scenes but are not in the picture.
        if name in found or name.endswith("_monsters.json") or not path.is_file():
            continue
        found.add(name)
        if path.suffix in {".tscn", ".gd", ".gdshader", ".gdshaderinc", ".tres"}:
            queue += REFERENCE.findall(path.read_text(encoding="utf-8"))
    return sorted(found)


def digests():
    try:
        cache = json.loads(CACHE.read_text())
    except (OSError, ValueError):
        cache = {}
    fresh, result = {}, {}
    for region in DRESSING:
        total = hashlib.sha256()
        for name in sources(region):
            stat = (ROOT / name).stat()
            key = f"{stat.st_size}:{stat.st_mtime_ns}"
            old = fresh.get(name) or cache.get(name)
            if not old or old[0] != key:
                with open(ROOT / name, "rb") as file:
                    old = [key, hashlib.file_digest(file, "sha256").hexdigest()]
            fresh[name] = old
            total.update(f"{name} {old[1]}\n".encode())
        result[region] = total.hexdigest()
    if CACHE.parent.is_dir():
        CACHE.write_text(json.dumps(fresh))
    return result


def people():
    """Where the server puts NPCs: only the saved layouts, never the defaults."""
    rows = {}
    for region in DRESSING:
        file = ROOT / f"backend_v2/world-edits/{region}-npcs.json"
        if file.is_file():
            rows[region] = [{k: row[k] for k in ("id", "key", "x", "z")} for row in json.loads(file.read_text())]
    return rows


def render(region):
    target = PICTURES / f"{region}.jpg"
    draft = PICTURES / f".{region}.jpg"
    # Own settings, so a player's graphics level does not change the picture.
    home = CACHE.parent / f"world-map-home/{region}"
    home.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, XDG_DATA_HOME=str(home), XDG_CONFIG_HOME=str(home))
    command = [os.environ.get("GODOT", "godot"), "--path", str(ROOT), "--audio-driver", "Dummy",
               "--rendering-method", "gl_compatibility", "--script", "tools/render_world_map.gd",
               "--", f"--region={region}", "--nopop", "--temporary-bag", f"--out={draft}"]
    try:
        run = subprocess.run(command, env=env, capture_output=True, text=True, timeout=240)
        if f"WORLD_MAP {region}" in run.stdout and draft.is_file():
            draft.replace(target)
            return True
        print(f"World map: {region} failed\n{(run.stdout + run.stderr)[-1500:]}", file=sys.stderr)
    except (subprocess.TimeoutExpired, OSError) as error:
        print(f"World map: {region} failed: {error}", file=sys.stderr)
    draft.unlink(missing_ok=True)
    return False


def main():
    asked = [arg for arg in sys.argv[1:] if not arg.startswith("-")]
    unknown = set(asked) - set(DRESSING)
    if unknown:
        sys.exit(f"Unknown region: {', '.join(sorted(unknown))}")
    before = json.loads(DATA.read_text()) if DATA.is_file() else {"digests": {}, "npcs": {}}
    now, folk = digests(), people()
    stale = [r for r in DRESSING
             if r in asked or before["digests"].get(r) != now[r] or not (PICTURES / f"{r}.jpg").is_file()]
    if "--check" in sys.argv:
        print("World map: " + (f"out of date: {', '.join(stale) or 'NPCs'}" if stale or before["npcs"] != folk else "up to date"))
        return 1 if stale or before["npcs"] != folk else 0
    done = []
    if stale and sys.platform.startswith("linux") and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        print(f"World map: {', '.join(stale)} changed, but rendering needs a display. Keeping the old pictures.", file=sys.stderr)
    elif stale:
        print(f"World map: rendering {', '.join(stale)}", flush=True)
        PICTURES.mkdir(exist_ok=True)
        with ThreadPoolExecutor(3) as pool:
            done = [r for r, good in zip(stale, pool.map(render, stale)) if good]
    kept = {r: d for r, d in before["digests"].items() if r in DRESSING}
    after = {"digests": {**kept, **{r: now[r] for r in done}}, "npcs": folk}
    if after != before or done:
        DATA.write_text(json.dumps(after, indent=1) + "\n")
        return 10
    return 0


if __name__ == "__main__":
    sys.exit(main())
