"""Close-up of one spot of an area model, for measuring before describing.

    uv run python -m tools.zoom <model> A0 A1 B0 B1 [--px 0.04] [--name corner] [--features] [--no-ids] [--only ortho|lidar]

Writes out/<model>/zoom/<name>.jpg: the orthophoto (left) and the lidar tile (right: terrain shading, kerb
steps red, grass green), both with a 1 m grid labelled every 5 m, the measured kerb candidates (orange, with
ids and the raised side ticked) and the marking candidates' ids drawn on the orthophoto. With
--features the model's FEATURES outlines are drawn too (cyan surfaces/islands, magenta kerbs, white markings).
"""
from __future__ import annotations

import argparse
import json

import numpy as np
from PIL import Image, ImageDraw

from tools.common import ROOT
from tools import groundsheets as gs


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("box", nargs=4, type=float)
    ap.add_argument("--px", type=float, default=0.04)
    ap.add_argument("--name")
    ap.add_argument("--features", action="store_true")
    ap.add_argument("--no-ids", action="store_true")
    ap.add_argument("--only", choices=["ortho", "lidar"], help="one panel only")
    a = ap.parse_args(argv)
    mod, area, _ = gs.load(a.model)
    gs.EXTENT_FRAME = mod.EXTENT
    a0, a1, b0, b1 = a.box
    F, px = mod.FRAME, a.px
    o = Image.fromarray(gs.ortho_tile(area, F, a0, a1, b0, b1, px))
    li = Image.fromarray(gs.lidar_tile(area, F, a0, a1, b0, b1, px))
    o, li = gs.grid_overlay(o, a0, b0, px), gs.grid_overlay(li, a0, b0, px)

    def xy(p):
        return ((p[0] - a0) / px, (p[1] - b0) / px)

    cand = json.loads((ROOT / mod.CAND).read_text()) if hasattr(mod, "CAND") else {}
    inside = lambda p: a0 - 2 < p[0] < a1 + 2 and b0 - 2 < p[1] < b1 + 2
    for im in (o, li):
        d = ImageDraw.Draw(im)
        for k in cand.get("kerbs", []):
            L = np.asarray(k["line"])
            if not any(inside(p) for p in L):
                continue
            d.line([xy(p) for p in L], fill=(255, 140, 0), width=2)
            # tick on the raised side at the middle
            i = len(L) // 2
            t = L[min(i + 1, len(L) - 1)] - L[max(i - 1, 0)]
            t = t / (np.linalg.norm(t) + 1e-9)
            n = np.array([-t[1], t[0]]) * (1 if k["raised"] == "left" else -1)
            d.line([xy(L[i]), xy(L[i] + n * 0.8)], fill=(255, 140, 0), width=3)
            if not a.no_ids:
                d.text(xy(L[i] + n * 1.0), f"{k['id']} h{k.get('height', 0):.2f}", fill=(255, 160, 0),
                       stroke_width=1, stroke_fill=(0, 0, 0))
    if not a.no_ids:
        d = ImageDraw.Draw(o)
        for m in cand.get("markings", []):
            if inside(m["centre"]) and m.get("guess") not in ("speck",):
                d.text(xy(m["centre"]), m["id"][1:], fill=(255, 60, 255), stroke_width=1, stroke_fill=(0, 0, 0))
    if a.features:
        from shapely.geometry import box as sbox

        from p3d.groundgen import shape
        win = sbox(a0, b0, a1, b1)
        d = ImageDraw.Draw(o)
        for s in mod.FEATURES.get("surfaces", []) + mod.FEATURES.get("islands", []):
            g = s["geom"] if "geom" in s else shape({**s, "id": s.get("id", "x")})
            g = g.intersection(win)
            for p in getattr(g, "geoms", [g]):
                if p.geom_type == "Polygon" and not p.is_empty:
                    d.line([xy(c) for c in p.exterior.coords], fill=(0, 255, 255), width=2)
        for k in mod.FEATURES.get("kerbs", []):
            d.line([xy(c) for c in k["line"]], fill=(255, 0, 255), width=3)
        for m in mod.FEATURES.get("markings", []):
            for key in ("line", "outline"):
                if key in m and isinstance(m[key], list):
                    d.line([xy(c) for c in m[key]], fill=(255, 255, 255), width=2)
    if a.only:
        W = o if a.only == "ortho" else li
    else:
        W = Image.new("RGB", (o.width * 2 + 8, o.height), (0, 0, 0))
        W.paste(o, (0, 0))
        W.paste(li, (o.width + 8, 0))
    out = ROOT / "out" / a.model / "zoom"
    out.mkdir(parents=True, exist_ok=True)
    name = a.name or f"z{a0:+.0f}{b0:+.0f}"
    W.save(out / f"{name}.jpg", quality=90)
    print(out / f"{name}.jpg", W.size)


if __name__ == "__main__":
    main()
