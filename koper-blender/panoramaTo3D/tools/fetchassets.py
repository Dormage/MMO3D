"""Download the free (CC0) Poly Haven surfaces and plants that ue/material_map.json names, for the Unreal scene.

    uv run python -m tools.fetchassets [--dest ~/dev/KoperUE/Koper/SourceAssets/polyhaven] [--res 2k]

Surfaces: base colour, DirectX normal (UE's convention) and roughness as JPG. Models: the glTF with its textures.
Every "polyhaven" id in the map is fetched once; files already there are kept. Licence: CC0 (polyhaven.com).
"""
from __future__ import annotations

import argparse
import json
import urllib.request
from pathlib import Path

from tools.common import ROOT

API = "https://api.polyhaven.com/files/"
MAPS = {"Diffuse": "diff", "nor_dx": "nor_dx", "Rough": "rough"}


def _get(url: str, dest: Path):
    if dest.exists() and dest.stat().st_size:
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "p3d-fetch/1.0"})
    with urllib.request.urlopen(req, timeout=120) as r:
        dest.write_bytes(r.read())


def _files(asset: str) -> dict:
    req = urllib.request.Request(API + asset, headers={"User-Agent": "p3d-fetch/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def wanted(mp: dict) -> tuple[set, set]:
    surfaces = {v["polyhaven"] for v in mp["classes"].values() if v.get("polyhaven")}
    models = {m for v in mp.get("grass", {}).values() for m in v.get("polyhaven", [])}
    return surfaces, models


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--map", default=str(ROOT / "ue" / "material_map.json"))
    ap.add_argument("--dest", default=None)
    ap.add_argument("--res", default="2k")
    a = ap.parse_args(argv)
    mp = json.loads(Path(a.map).read_text())
    dest = Path(a.dest or mp["asset_dir"]).expanduser()
    surfaces, models = wanted(mp)
    for s in sorted(surfaces):
        f = _files(s)
        for key, short in MAPS.items():
            _get(f[key][a.res]["jpg"]["url"], dest / s / f"{s}_{short}_{a.res}.jpg")
        info = dest / s / "info.json"  # real size of one texture tile: dimensions in mm
        if not info.exists():
            _get(f"https://api.polyhaven.com/info/{s}", info)
        print("surface", s)
    for m in sorted(models):
        g = _files(m)["gltf"][a.res]["gltf"]
        _get(g["url"], dest / m / Path(g["url"]).name)
        for rel, inc in g.get("include", {}).items():
            _get(inc["url"], dest / m / rel)
        print("model", m)
    print(dest)


if __name__ == "__main__":
    main()
