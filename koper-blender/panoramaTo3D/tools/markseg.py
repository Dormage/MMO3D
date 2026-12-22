"""Road markings from the panorama ground view: the paint as it lies, for ground model D.

    uv run python -m tools.markseg <model>

Paint is a thin bright, colourless band on the road: in the ground view (tools.groundedit render, 2.5 cm) it is what
stands out above its surroundings within ~0.4 m (white top-hat of the brightness), is not coloured, lies on road or
pavement (the panorama labels, tools.kerbseg) and not on a kerb stone (kerbs layer of D). The paint mask is cleaned,
traced into polygons and kept when it looks like paint (narrower than 0.9 m, solid, 0.03-8 m2). Only where a camera
is near (14 m, as for kerbs and surfaces); farther away the previous markings layer stays. Each polygon takes the
meaning of the old marking it overlaps (stop line, zebra, give-way, edge line ...) or "paint".

Layer folders from the model file (tools.common.layer_dirs): reads its own surfaces / kerbs, the old markings from
its base layer (none: none kept), writes its own LAYERS/markings.json (nw-street: nw_street_ground_d, layers_d) and
out/markseg/<area>/paint.png (mask over the ground view).
"""
from __future__ import annotations

import argparse
import importlib
import json

import cv2
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union

from p3d.area import Area
from tools.common import ROOT, layer_dirs
from tools.kerbseg import CLASS, LABEL_REACH, PX, ROAD, SIDE, clean, colour_fix


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("model", help="ground model (models/<model>.py); its LAYERS/markings.json is written")
    a = ap.parse_args(argv)
    mod = importlib.import_module(f"models.{a.model}")
    OUT_LAYERS, OLD = layer_dirs(mod, write=True)  # own (read surfaces / kerbs, written), base (old markings)
    area = Area(ROOT / mod.AREA)
    F = mod.FRAME
    A0, A1, B0, B1 = mod.EXTENT
    a0, b0 = A0 - 5, B0 - 5
    gv = ROOT / "out" / "groundview" / area.dir.name / "edit"
    rgb = np.asarray(Image.open(gv / "groundview.jpg").convert("RGB"))
    lab = np.asarray(Image.open(gv / "labels.png"))
    from scipy.spatial import cKDTree
    seen = lab != 255
    cams = F.to_frame(np.asarray([p.centre for p in area.panos.values()]))[:, :2]
    gy, gx = np.mgrid[0:lab.shape[0]:4, 0:lab.shape[1]:4]
    dist, _ = cKDTree(cams).query(np.c_[a0 + (gx.ravel() + 0.5) * PX, b0 + (gy.ravel() + 0.5) * PX])
    near = cv2.resize((dist.reshape(gx.shape) < LABEL_REACH).astype(np.uint8), (lab.shape[1], lab.shape[0]),
                      interpolation=cv2.INTER_NEAREST) > 0
    seen &= near
    raw = np.zeros(lab.shape, np.uint8)
    for k, v in CLASS.items():
        raw[lab == k] = v
    cls = clean(colour_fix(raw, rgb), seen)
    L = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)[..., 0].astype(np.float32)
    sat = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)[..., 1].astype(np.float32)
    r = int(0.4 / PX)
    se = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
    small = lambda x: cv2.resize(x, (x.shape[1] // 2, x.shape[0] // 2), interpolation=cv2.INTER_AREA)
    Ls = small(L)
    tophat = Ls - cv2.morphologyEx(Ls, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (r + 1, r + 1)))
    tophat = cv2.resize(tophat, (L.shape[1], L.shape[0]), interpolation=cv2.INTER_LINEAR)
    bg = cv2.resize(cv2.morphologyEx(Ls, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (r + 1, r + 1))),
                    (L.shape[1], L.shape[0]), interpolation=cv2.INTER_LINEAR)
    # brighter than the road around it by a fifth (so it works in shade too), colourless, on road
    paint = (tophat > 10) & (L > 1.2 * bg) & (sat < 95) & (cls == ROAD) & seen  # (paint in shade is light blue)
    # not on setts or pavers (bright stones among dark joints read as paint)
    Sd = json.loads((OUT_LAYERS / "surfaces.json").read_text())
    stones = np.zeros(L.shape, np.uint8)
    for rg in Sd["regions"]:
        if rg["type"] in ("setts", "concrete_pavers", "paving", "grass_pavers", "concrete", "concrete_steps"):
            q = np.round((np.asarray(rg["outline"], float) - [a0, b0]) / PX * 4).astype(np.int32)
            cv2.fillPoly(stones, [q], 1, shift=2)
    paint &= stones == 0
    # not on kerb stones (they are bright and narrow too)
    K = json.loads((OUT_LAYERS / "kerbs.json").read_text())
    kb = np.zeros(L.shape, np.uint8)
    for k in K["kerbs"]:
        q = np.round((np.asarray(k["line"], float) - [a0, b0]) / PX * 4).astype(np.int32)
        cv2.polylines(kb, [q], False, 1, int(0.5 / PX), shift=2)
    paint &= kb == 0
    paint = cv2.morphologyEx(paint.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    paint = cv2.morphologyEx(paint, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    out = ROOT / "out" / "markseg" / area.dir.name
    out.mkdir(parents=True, exist_ok=True)
    vis = rgb.copy()
    vis[paint > 0] = (255, 0, 200)
    Image.fromarray(vis[::2, ::2]).save(out / "paint.png")
    # trace
    cs, hier = cv2.findContours(paint, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    toab = lambda p: np.c_[a0 + (p[:, 0] + 0.5) * PX, b0 + (p[:, 1] + 0.5) * PX]
    old = json.loads((OLD / "markings.json").read_text()) if (OLD / "markings.json").exists() else {"markings": []}
    old_geom = []
    for m in old["markings"]:
        g = m.get("outline") or m.get("line")
        if not g or len(g) < 2:
            continue
        geom = Polygon(g) if "outline" in m and len(g) >= 3 else LineString(g).buffer(max(0.06, float(m.get("width") or 0.12) / 2))
        old_geom.append((m, geom.buffer(0)))
    marks = []
    for i, c in enumerate(cs):
        if hier[0][i][3] != -1 or len(c) < 3:
            continue
        holes = [toab(cs[h][:, 0, :]) for h in range(len(cs)) if hier[0][h][3] == i and len(cs[h]) >= 3]
        P = Polygon(toab(c[:, 0, :]), [h for h in holes if len(h) >= 3]).buffer(0).simplify(0.015)
        for poly in getattr(P, "geoms", [P]):
            if poly.is_empty or not (0.03 <= poly.area <= 8.0):
                continue
            rect = cv2.minAreaRect(np.asarray(poly.exterior.coords, np.float32))
            width = min(rect[1])
            if width > 0.9 or poly.area / max(poly.convex_hull.area, 1e-9) < 0.5:
                continue  # a bright patch of concrete or a sunlit blob, not paint
            meaning, mid = "paint", None
            best = 0.0
            for m, g in old_geom:
                ov = poly.intersection(g).area if poly.intersects(g) else 0.0
                if ov > best:
                    best, meaning, mid = ov, m.get("meaning") or m["type"], m.get("id")
            marks.append({"id": f"paint_{len(marks) + 1}", "type": "polygon",
                          "outline": np.round(np.asarray(poly.exterior.coords), 3).tolist(),
                          "colour": "white", "meaning": meaning, "area_m2": round(poly.area, 3),
                          "width_m": round(float(width), 3), "confidence": 0.7,
                          "evidence": "tools.markseg: paint in the panorama ground view" + (f" (old marking {mid})" if mid else "")})
    # where no camera is near: the old markings stay
    trusted = None
    tr = (seen > 0).astype(np.uint8)[::8, ::8]
    tcs, _ = cv2.findContours(tr, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    polys = [Polygon(np.c_[a0 + (c[:, 0, 0] * 8 + 4) * PX, b0 + (c[:, 0, 1] * 8 + 4) * PX]).buffer(0) for c in tcs if len(c) >= 3]
    trusted = unary_union(polys) if polys else None
    kept = 0
    for m, g in old_geom:
        if trusted is None or g.intersection(trusted).area < 0.2 * max(g.area, 1e-9):
            marks.append({**m, "evidence": (m.get("evidence") or "") + "; kept: no camera near (tools.markseg)"})
            kept += 1
    old["markings"] = marks
    old["source"] = "paint traced from the panorama ground view (tools.markseg); previous layer where no camera is near"
    OUT_LAYERS.mkdir(parents=True, exist_ok=True)
    (OUT_LAYERS / "markings.json").write_text(json.dumps(old, indent=1, ensure_ascii=False))
    print(f"{len(marks) - kept} painted shapes traced, {kept} old markings kept far from cameras; {OUT_LAYERS / 'markings.json'}; "
          f"review {out / 'paint.png'}")


if __name__ == "__main__":
    main()
