"""Re-render the model half of an existing set of check views (same cameras), e.g. after a rebuild.

    uv run python -m tools.rerender <model> <views folder> [--with other models] [--grid-model nw_street_ground]

The folder holds shots.json and index.json from tools.checkviews --split (plus any views added to them by hand).
Only <view>_model.jpg files are rewritten; the photos stay. Renders in parallel (P3D_RENDER_JOBS, tools.common).
"""
from __future__ import annotations

import argparse
import importlib
import json

import numpy as np
from PIL import Image

from p3d.area import Area
from tools.common import ROOT, render_shots
from tools.contextviews import project_fn
from tools.lookat import draw_grid
from tools.renderarea import combined_glb


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("folder")
    ap.add_argument("--with", dest="others", nargs="*", default=[])
    ap.add_argument("--grid-model", default=None, help="model file giving FRAME/AREA for the grid (default: model)")
    a = ap.parse_args(argv)
    out = ROOT / a.folder
    mod = importlib.import_module(f"models.{a.grid_model or a.model}")
    area = Area(ROOT / mod.AREA)
    F, T = mod.FRAME, area.terrain
    shots = json.loads((out / "shots.json").read_text())
    index = {e["name"]: e for e in json.loads((out / "index.json").read_text())}
    others = []
    for o in a.others:
        man = json.loads((ROOT / "out" / o / "manifest.json").read_text())
        others.append((ROOT / "out" / o / man["glb"], man["origin_e_n_h"]))
    man = json.loads((ROOT / "out" / a.model / "manifest.json").read_text())
    scene = out / "scene.glb"
    combined_glb(ROOT / "out" / a.model / man["glb"], others, area.origin, scene)
    log = render_shots(scene, out / "shots.json", out, ["--no-ground-plane"])
    done = sum(ln.startswith("rendered") for ln in log.splitlines())
    if done != len(shots):
        print(log[-3000:])
        raise SystemExit(f"Blender rendered {done} of {len(shots)} views")
    for s in shots:
        W, H = s["size"]
        png = out / f"{s['name']}.png"
        im = Image.open(png).convert("RGB").resize((W, H))
        png.unlink()
        e = index.get(s["name"], {})
        if e.get("kind") != "zoom":
            eye = np.asarray(s["eye"], float)
            im = draw_grid(im, project_fn(eye, np.asarray(s["target"], float), s["fov_deg"], W, H), F, T, eye)
        im.save(out / e.get("model", f"{s['name']}_model.jpg"), quality=88)
    print(f"{len(shots)} model views re-rendered in {out}")


if __name__ == "__main__":
    main()
