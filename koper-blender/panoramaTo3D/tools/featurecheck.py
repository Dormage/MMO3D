"""Phase 1 check: draw a ground model's FEATURES over its sheets, before anything is built in 3D.

    uv run python -m tools.featurecheck <model> [--only T01]

Writes out/<model>/sheets/<tile>_features_{ortho,street}.jpg: surfaces as coloured outlines with their id,
kerbs red (tick marks on the raised side), islands orange, markings white, details (manholes, grates,
cracks, patches, worn lines) magenta, props cyan. Look at each tile: every outline should sit on what
the image shows. Fix the features and run again; only then build (phase 2).
"""
from __future__ import annotations

import argparse
import json

import numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import LineString, Polygon

from p3d.groundgen import shape
from tools.groundsheets import load

COL = {"asphalt_road": (90, 160, 255), "asphalt_path": (120, 200, 255), "grass": (60, 230, 60), "pavers": (200, 230, 90),
       "concrete": (240, 240, 240)}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("--only")
    a = ap.parse_args(argv)
    mod, area, out = load(a.model)
    tiles = json.loads((out / "tiles.json").read_text())
    feats = mod.FEATURES
    for name, a0, a1, b0, b1 in tiles:
        if a.only and name != a.only:
            continue
        for kind, px in (("ortho", 0.05), ("street", 0.025)):
            src = out / f"{name}_{kind}.jpg"
            if not src.exists():
                continue
            im = Image.open(src).convert("RGB")
            d = ImageDraw.Draw(im)
            P = lambda pts: [((p[0] - a0) / px, (p[1] - b0) / px) for p in pts]
            for s in feats.get("surfaces", []):
                g = shape(s)
                for poly in getattr(g, "geoms", [g]):
                    d.line(P(poly.exterior.coords), fill=COL.get(s["type"].split("_road")[0] if "road" in s["type"] else s["type"], (255, 255, 0)), width=2)
                c = g.representative_point()
                d.text(P([c.coords[0]])[0], s["id"], fill=(255, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0))
            for isl in feats.get("islands", []):
                g = shape({"outline": isl["outline"], "round": isl.get("round", 0)})
                d.line(P(g.exterior.coords), fill=(255, 150, 0), width=3)
            for k in feats.get("kerbs", []):
                L = LineString(k["line"])
                d.line(P(L.coords), fill=(255, 40, 40), width=3)
                side = 1 if k.get("raised", "left") == "left" else -1
                for s_ in np.arange(0, L.length, 2.0):
                    p = np.array(L.interpolate(s_).coords[0])
                    q = np.array(L.interpolate(min(L.length, s_ + 0.1)).coords[0])
                    t = (q - p) / (np.linalg.norm(q - p) + 1e-9)
                    n = np.array([-t[1], t[0]]) * side
                    d.line(P([p, p + n * 0.5]), fill=(255, 40, 40), width=2)
            for m in feats.get("markings", []):
                pts = m.get("line") or ([m["start"], m["end"]] if "start" in m else None) or (m.get("outline") if isinstance(m.get("outline"), list) else None)
                if pts:
                    d.line(P(pts), fill=(255, 255, 255), width=1)
                if m["type"] == "arrow":
                    tip = np.array(m["tip"])
                    d.line(P([tip, tip - np.array(m["direction"]) * m.get("length", 5.0)]), fill=(255, 255, 255), width=2)
            for det in feats.get("details", []):
                if "at" in det:
                    r = det.get("d", det.get("size", 0.65)) / 2 / px
                    (x, y), = P([det["at"]])
                    d.ellipse([x - r, y - r, x + r, y + r], outline=(255, 0, 255), width=2)
                elif "line" in det:
                    d.line(P(det["line"]), fill=(255, 0, 255), width=2)
                elif "outline" in det:
                    d.line(P(list(det["outline"]) + [det["outline"][0]]), fill=(255, 0, 255), width=2)
            for p in feats.get("props", []):
                (x, y), = P([p["at"]])
                d.ellipse([x - 6, y - 6, x + 6, y + 6], outline=(0, 255, 255), width=3)
                d.text((x + 8, y - 6), p["type"], fill=(0, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0))
            im.save(out / f"{name}_features_{kind}.jpg", quality=88)
    print(f"wrote {out}/*_features_*.jpg")


if __name__ == "__main__":
    main()
