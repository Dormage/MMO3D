"""One self-contained, engine-neutral package of an area, for another project to place into a larger scene.

    uv run python -m tools.package [--area nw-street] [--out out/package] [--no-textures]

Collects what the models of the area are (tools.ueexport's scene.json decides which: ground, vegetation,
buildings) into out/package/<area>/ and writes package.json, the one file a consumer reads first:

  package.json        format version, area id, CRS (EPSG:3794) and origin_e_n_h, axes, the area's extent in the
                      local frame, every model (kind, glb, manifest, offset_m, triangles, checks), every other file
                      with what it is, the sources' git revision and the build checks. Positions everywhere are
                      metres from origin_e_n_h (x east, y north, z up); glTF files use +x east, +y up, -z north.
  models/<name>/      <name>.glb + manifest.json (+ instances.json, signs.json, trees.json, textures/*_height.png)
  world.json          engine-neutral meaning: areas (surface polygons with type / use), markings, kerbs, signs,
                      instances, buildings (tools.worldjson)
  scatter/            grass.json (points per grass class: e, n, h, yaw, scale, r, g, b, fit) and
                      grass_colour.png / .json (lawn colour map, sRGB, west / north edge and size in m);
                      grass meshes grass_*.glb (tools.grassclump, Nanite-friendly)
  engine/unreal/      scene.json (models, material classes, trees, signs, cameras, sun), material_map.json,
                      plant_map.json, build_scene.py + shot.py (UE 5.8 Python: builds the level from scene.json),
                      polyhaven/ (CC0 surface textures the map names, with means.json), README
  layers/             the recognition overlays (tools.uelayers), for debugging in an engine

To make a larger scene from several packages: place each model at (package origin_e_n_h - world origin) + offset_m.
Neighbouring ground areas meet exactly on their extents (docs/integration.md "Rules that make the pieces fit").
Everything here is derived from Street View and other private sources: keep the package local / private (never
commit or publish it).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from tools.common import ROOT

FORMAT = "koper-area-package/1"


def _sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--area", default="nw-street")
    ap.add_argument("--out", default=str(ROOT / "out" / "package"))
    ap.add_argument("--no-textures", action="store_true", help="leave the Poly Haven textures out (fetch them again)")
    a = ap.parse_args(argv)
    ue = ROOT / "out" / "ue" / a.area
    scene = json.loads((ue / "scene.json").read_text())
    dst = Path(a.out) / a.area
    if dst.exists():
        shutil.rmtree(dst)
    (dst / "models").mkdir(parents=True)
    files = []

    def put(src: Path, rel: str, what: str):
        if not src.exists():
            return None
        out = dst / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        if src.is_dir():
            shutil.copytree(src, out)
            files.append({"path": rel + "/", "what": what})
        else:
            shutil.copy2(src, out)
            files.append({"path": rel, "what": what, "bytes": out.stat().st_size, "sha256_16": _sha(out)})
        return out

    models = []
    for m in scene["models"]:
        glb = Path(m["glb"])
        name = m["name"]
        put(glb, f"models/{name}/{glb.name}", f"{m['kind']} model (glTF binary)")
        man = None
        for extra, what in (("manifest.json", "model manifest (frame, bbox, checks, materials, nodes by use)"),
                            ("instances.json", "placed things: signs, furniture, trees (positions, collision, meaning)"),
                            ("signs.json", "signs for 3dkp"), ("trees.json", "trees for 3dkp")):
            p = put(glb.parent / extra, f"models/{name}/{extra}", what)
            if extra == "manifest.json" and p:
                man = json.loads(p.read_text())
        if (glb.parent / "textures").exists() and any((glb.parent / "textures").glob("*_height.png")):
            for h in (glb.parent / "textures").glob("*_height.png"):
                put(h, f"models/{name}/textures/{h.name}", "height map for parallax (manifest height_maps)")
        models.append({"name": name, "kind": m["kind"], "glb": f"models/{name}/{glb.name}",
                       "manifest": f"models/{name}/manifest.json" if man else None, "offset_m": m["offset_m"],
                       "triangles": (man or {}).get("triangles"),
                       "checks": {k: (man or {}).get(k) for k in ("overlapping_faces", "overlapping_paint_faces",
                                                                    "coverage", "inward_faces_total") if man and k in man}})

    # engine-neutral meaning
    subprocess.run(["uv", "run", "-q", "python", "-m", "tools.worldjson"], cwd=ROOT, check=False)
    put(ROOT / "out" / "world" / a.area / "world.json", "world.json",
        "engine-neutral meaning: areas, markings, kerbs, signs, instances, buildings")
    # scatter
    put(ue / "grass.json", "scatter/grass.json", "grass points per class: e, n, h, yaw_deg, scale, r, g, b (linear), fit")
    put(ue / "grass_colour.png", "scatter/grass_colour.png", "lawn colour map (sRGB), sampled by world position")
    put(ue / "grass_colour.json", "scatter/grass_colour.json", "colour map placement: west_m, north_m, width_m, height_m")
    mm = json.loads((ROOT / "ue" / "material_map.json").read_text())
    for cls, spec in mm.get("grass", {}).items():
        if isinstance(spec, dict):
            for g in spec.get("glb", []):
                put(ROOT / g, f"scatter/{Path(g).name}", f"grass mesh ({cls}; tools.grassclump)")
    # engine: Unreal
    put(ue / "scene.json", "engine/unreal/scene.json", "Unreal scene description (tools.ueexport)")
    for f, what in (("material_map.json", "surface class -> Unreal material"), ("plant_map.json", "plant swaps"),
                    ("build_scene.py", "UE 5.8 editor script: builds the level from scene.json"),
                    ("shot.py", "UE editor script: renders a camera / position to PNG")):
        put(ROOT / "ue" / f, f"engine/unreal/{f}", what)
    put(ue / "layers", "layers", "recognition overlays (debug)")
    tex = Path(mm.get("asset_dir", "")).expanduser()
    if not a.no_textures and tex.exists():
        used = {s.get(k) for s in mm["classes"].values() if isinstance(s, dict) for k in ("polyhaven", "polyhaven2")} - {None}
        for pid in sorted(used):
            put(tex / pid, f"engine/unreal/polyhaven/{pid}", "CC0 Poly Haven surface (diff, nor_dx, rough 2k)")
        put(tex / "means.json", "engine/unreal/polyhaven/means.json", "mean linear colour per texture (detail mode)")
    # make the Unreal files portable: model and grass paths relative to scene.json, textures relative to the map
    sp = dst / "engine" / "unreal" / "scene.json"
    sj = json.loads(sp.read_text())
    for m in sj["models"]:
        m["glb"] = f"../../models/{m['name']}/{Path(m['glb']).name}"
    sp.write_text(json.dumps(sj))
    mp = dst / "engine" / "unreal" / "material_map.json"
    mj = json.loads(mp.read_text())
    mj["asset_dir"] = "polyhaven"
    for spec in mj.get("grass", {}).values():
        if isinstance(spec, dict) and spec.get("glb"):
            spec["glb"] = [f"../../scatter/{Path(g).name}" for g in spec["glb"]]
    mp.write_text(json.dumps(mj, indent=1))
    for f in ("grass.json", "grass_colour.png", "grass_colour.json"):  # build_scene reads them next to scene.json
        if (dst / "scatter" / f).exists():
            shutil.copy2(dst / "scatter" / f, dst / "engine" / "unreal" / f)
    (dst / "engine" / "unreal" / "README.md").write_text(UE_README)

    rev = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    dirty = bool(subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout.strip())
    ground = next((m for m in models if m["kind"] == "ground"), None)
    gman = json.loads((dst / ground["manifest"]).read_text()) if ground and ground["manifest"] else {}
    pkg = {
        "format": FORMAT, "area": a.area, "crs": scene["crs"], "origin_e_n_h": scene["origin_e_n_h"],
        "axes": "metres from origin_e_n_h: x east, y north, z up (glTF files: +x east, +y up, -z north)",
        "ground_bbox_local_xyz": gman.get("bbox_local_xyz"),
        "placement": "world position = origin_e_n_h - your world origin + model offset_m (x east, y north, z up)",
        "models": models, "sun": scene.get("sun"), "cameras": scene.get("cameras"),
        "files": files, "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": {"project": "panoramaTo3D", "git": rev + ("+uncommitted" if dirty else ""),
                   "docs": "docs/integration.md (frame, rules for fitting areas together, semantics)"},
        "private": "derived from Street View and private data: keep local, never commit or publish",
    }
    (dst / "package.json").write_text(json.dumps(pkg, indent=1))
    size = sum(f.get("bytes", 0) for f in files)
    print(f"{dst}: {len(models)} models, {len(files)} entries, {size / 1e6:.0f} MB; read package.json first")


UE_README = """# Unreal (UE 5.8)

Build the level of this area in an open editor (Python remote execution on):

    build_scene.py scene.json [--level /Game/<Map>] [--map material_map.json] [--plants plant_map.json]

All paths in scene.json and material_map.json are relative to this folder, so the package runs anywhere:
    build_scene.py scene.json --map material_map.json --plants plant_map.json
Several areas in one level: run it per
area with the same --level after removing its "destroy all actors" step, or build each area as a sub-level and add
them to a World Partition map; offsets come from each package.json origin_e_n_h relative to your world origin
(1 m = 100 UE units, UE X = east, UE Y = south, Z = up).

Look decisions (keep them when extending): ground surfaces use M_KoperDetail3 (the GLB's own colour x its vertex
colours x Poly Haven detail, anti-tiling macro layer); grime overlays multiply (M_KoperGrime); grass is Nanite
lawn patches coloured from scatter/grass_colour.png (M_KoperGrass2, no self-shadow); fixed exposure and a sky
light captured once after the build (material_map.json "lighting"); sign faces 1 mm/px with a metallic sheen,
galvanised metal for posts / poles / plate backs.
"""


if __name__ == "__main__":
    main()
