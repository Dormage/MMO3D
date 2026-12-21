"""Look at the model through one panorama: the photo and the model side by side, both with the ground grid.

    uv run python -m tools.lookat <model> "<Google Maps Street View URL>" [--with other models]
    uv run python -m tools.lookat <model> <pano_id> <heading_deg> [<pitch_deg>] [--with ...]

A Street View link carries the panorama id (!1s...), the heading (...h) and the tilt (...t, 90 = level).
The panorama must be in the area job. Writes out/<model>/lookat_<pano>_<heading>.jpg.
"""
from __future__ import annotations

import argparse
import importlib
import json
import re
import subprocess

import numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import LineString

from p3d.area import Area
from tools.common import ROOT, blender
from tools.contextviews import project_fn
from tools.render import photo_crop
from tools.renderarea import combined_glb

W, H, FOV = 1400, 950, 75.0


def draw_grid(im, P, F, T, eye):
    """Ground grid every 5 m (labelled a,b) projected into a view; P from tools.contextviews.project_fn."""
    def W3(ab):
        ab = np.asarray(ab, float)
        xy = F.to_world(np.c_[ab, np.zeros(len(ab))])[:, :2]
        return np.c_[xy, T(xy) + 0.03]

    d = ImageDraw.Draw(im, "RGBA")
    c = F.to_frame(eye)
    ra, rb = range(int(c[0]) - 40, int(c[0]) + 41), range(int(c[1]) - 40, int(c[1]) + 41)
    w, h = im.size
    for horiz in (False, True):
        for v in (rb if horiz else ra):
            if v % 5:
                continue
            L = LineString([(ra[0], v), (ra[-1], v)] if horiz else [(v, rb[0]), (v, rb[-1])])
            uv, ok = P(W3([L.interpolate(s).coords[0] for s in np.arange(0, L.length, 0.4)]))
            for i in range(len(uv) - 1):
                if ok[i] and ok[i + 1]:
                    d.line([tuple(uv[i]), tuple(uv[i + 1])], fill=(0, 255, 255, 120), width=1)
    for va in ra:
        for vb in rb:
            if va % 5 == 0 and vb % 5 == 0:
                uv, ok = P(W3([(va, vb)]))
                if ok[0] and 0 < uv[0, 0] < w and 0 < uv[0, 1] < h:
                    d.text(tuple(uv[0] + 3), f"{va},{vb}", fill=(255, 255, 0, 255), stroke_width=2, stroke_fill=(0, 0, 0, 255))
    return im


def parse_view(u):
    """(pano id, heading deg, pitch deg) from a Google Maps Street View link (!1s<id>, <h>h, <t>t with 90 = level)."""
    pano = re.search(r"!1s([A-Za-z0-9_-]{22})", u).group(1)
    heading = float(re.search(r",([\d.]+)h", u).group(1))
    tilt = re.search(r",([\d.]+)t", u)
    return pano, heading, (float(tilt.group(1)) - 90 if tilt else 0.0)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("view", nargs="+")
    ap.add_argument("--with", dest="others", nargs="*", default=[])
    a = ap.parse_args(argv)
    if a.view[0].startswith("http"):
        pano, heading, pitch = parse_view(a.view[0])
    else:
        pano, heading = a.view[0], float(a.view[1])
        pitch = float(a.view[2]) if len(a.view) > 2 else -8.0
    mod = importlib.import_module(f"models.{a.model}")
    area = Area(ROOT / mod.AREA)
    F, T = mod.FRAME, area.terrain
    if pano not in area.panos:
        raise SystemExit(f"panorama {pano} is not in the area job {mod.AREA}")
    p = area.panos[pano]
    h, pt = np.radians(heading), np.radians(pitch)
    eye = p.centre
    tgt = eye + 20 * np.array([np.sin(h) * np.cos(pt), np.cos(h) * np.cos(pt), np.sin(pt)])
    out = ROOT / "out" / a.model
    name = f"lookat_{pano[:6]}_{heading:.0f}"
    photo = Image.fromarray(photo_crop(p, eye, tgt, FOV, W, H))
    others = []
    for o in a.others:
        man = json.loads((ROOT / "out" / o / "manifest.json").read_text())
        others.append((ROOT / "out" / o / man["glb"], man["origin_e_n_h"]))
    scene = out / "renders" / "scene_lookat.glb"
    scene.parent.mkdir(exist_ok=True)
    combined_glb(out / f"{a.model}.glb", others, area.origin, scene)
    shots = out / "renders" / f"{name}.json"
    shots.write_text(json.dumps([{"name": name, "eye": eye.tolist(), "target": tgt.tolist(), "fov_deg": FOV, "size": [W, H]}]))
    subprocess.run([blender(), "-b", "-P", str(ROOT / "tools" / "blender_render.py"), "--", str(scene), str(shots), str(out / "renders"),
                    "--no-ground-plane"], capture_output=True, text=True)
    render = Image.open(out / "renders" / f"{name}.png").convert("RGB")
    P = project_fn(eye, tgt, FOV, W, H)

    both = Image.new("RGB", (W, 2 * H + 8), "white")
    both.paste(draw_grid(photo, P, F, T, eye), (0, 0))
    both.paste(draw_grid(render.resize((W, H)), P, F, T, eye), (0, H + 8))
    both.save(out / f"{name}.jpg", quality=88)
    print(f"camera at a, b = {F.to_frame(eye)[:2].round(1)}; wrote {out / (name + '.jpg')}")


if __name__ == "__main__":
    main()
