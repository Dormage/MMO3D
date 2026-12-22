"""Phase 1a: extract candidate ground features from the measurements, so phase 1 reviews instead of guessing.

    uv run python -m tools.extract <model>

From the orthophoto (positions are reliable there) it finds road markings: bright, unsaturated blobs on a darker
local background, vectorised and typed by shape (dash, line, stripe, square, dot, arrow, triangle, other).
From the lidar ground points it finds grass (NDVI) and kerb steps. Writes out/<model>/candidates.json
(ids, type guess, geometry in the model frame, measurements) and candidates_*.jpg: overview and per-tile
overlays with ids, for review. The model's FEATURES then takes markings from candidates by id
({"type": "candidates", "ids": [...]} or {"type": "candidates", "all_except": [...]}), with corrections.
Also reports how far the street mosaic is shifted against the orthophoto per tile (a check on the poses).
"""
from __future__ import annotations

import argparse
import json

import cv2
import numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import Polygon

from tools.groundsheets import load, ortho_tile
import tools.groundsheets as _gs


def grid_overlay(*a, **k):
    return _gs.grid_overlay(*a, **k)

PX = 0.05


def markings_mask(o):
    g = o.astype(np.float32).mean(2)
    sat = cv2.cvtColor(o, cv2.COLOR_RGB2HSV)[..., 1].astype(np.float32)
    bg = cv2.medianBlur(g.astype(np.uint8), 41).astype(np.float32)
    m = ((g - bg) > 30) & (sat < 70) & (g > 120)
    m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    return cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))


def classify(poly: Polygon, rect):
    (cx, cy), (w, h), ang = rect
    L, W = max(w, h) * PX, min(w, h) * PX
    fill = poly.area / max(L * W, 1e-9)
    if poly.area < 0.03:
        return "speck"
    if fill > 0.72:
        if W < 0.3 and L > 6:
            return "line"
        if W < 0.3 and L >= 0.8:
            return "dash"
        if 0.3 <= W <= 0.75 and L >= 1.5:
            return "stripe"
        if L < 0.8 and W > 0.25:
            return "square"
        return "rect"
    hull = poly.convex_hull
    if poly.area / hull.area < 0.65 and L > 3:
        return "arrow"
    if len(hull.simplify(0.15).exterior.coords) <= 5 and 1.5 < L < 4:
        return "triangle"
    if L < 0.8:
        return "dot"
    return "other"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    a = ap.parse_args(argv)
    mod, area, out = load(a.model)
    import tools.groundsheets as gs

    F = mod.FRAME
    gs.EXTENT_FRAME = mod.EXTENT
    A0, A1, B0, B1 = gs.context_extent(mod)
    o = ortho_tile(area, F, A0, A1, B0, B1, PX)
    m = markings_mask(o)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
    cands = []
    for i in range(1, n):
        if stats[i, cv2.CC_STAT_AREA] < 12:
            continue
        cs, _ = cv2.findContours((lab == i).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        c = max(cs, key=cv2.contourArea)
        if len(c) < 3:
            continue
        pts = c[:, 0, :].astype(float)
        ab = np.c_[A0 + (pts[:, 0] + 0.5) * PX, B0 + (pts[:, 1] + 0.5) * PX]
        poly = Polygon(ab).buffer(0)
        if poly.is_empty or poly.geom_type != "Polygon":
            continue
        rect = cv2.minAreaRect(c)
        kind = classify(poly, rect)
        if kind == "speck":
            continue
        (cx, cy), (w, h), ang = rect
        box = cv2.boxPoints(rect)
        box_ab = np.c_[A0 + (box[:, 0] + 0.5) * PX, B0 + (box[:, 1] + 0.5) * PX]
        cands.append({"id": f"m{A0 + cx * PX:+06.1f}{B0 + cy * PX:+06.1f}", "guess": kind, "centre": [round(A0 + cx * PX, 2), round(B0 + cy * PX, 2)],
                      "length": round(max(w, h) * PX, 2), "width": round(min(w, h) * PX, 2),
                      "angle_deg": round(float(np.degrees(np.arctan2(*(box_ab[1] - box_ab[0])[::-1]))) % 180, 1),
                      "rect": np.round(box_ab, 2).tolist(), "outline": np.round(np.array(poly.simplify(0.04).exterior.coords), 2).tolist()})
    # street mosaic shift against the ortho, per tile (phase correlation on the marking masks)
    tiles = json.loads((out / "tiles.json").read_text())
    shifts = {}
    for name, a0, a1, b0, b1 in tiles:
        sp = out / f"{name}_street.jpg"
        if not sp.exists():
            continue
        st = np.asarray(Image.open(sp).convert("RGB").resize((int((a1 - a0) / PX), int((b1 - b0) / PX))))
        om = m[int((b0 - B0) / PX):int((b1 - B0) / PX), int((a0 - A0) / PX):int((a1 - A0) / PX)].astype(np.float32)
        sm = markings_mask(st).astype(np.float32)[:om.shape[0], :om.shape[1]]
        if om.sum() < 200 or sm.sum() < 200:
            continue
        (dx, dy), resp = cv2.phaseCorrelate(cv2.GaussianBlur(om, (0, 0), 2), cv2.GaussianBlur(sm, (0, 0), 2))
        shifts[name] = {"da": round(dx * PX, 2), "db": round(dy * PX, 2), "confidence": round(resp, 2)}
    kerbs, grass = lidar_features(mod, area, A0, A1, B0, B1)

    print(f"{len(kerbs)} kerb lines, {len(grass)} grass areas from the lidar")
    paved = paved_regions(mod, area, A0, A1, B0, B1, kerbs, grass, cands)
    global kerbs_drawn, grass_drawn, paved_drawn
    kerbs_drawn, grass_drawn, paved_drawn = kerbs, grass, paved
    print(f"{len(paved)} paved regions: {sum(p['kind'] == 'road' for p in paved)} roads, {sum(p['kind'] == 'path' for p in paved)} paths")
    data = json.dumps({"source": "orthophoto + lidar", "px": PX, "markings": cands, "kerbs": kerbs, "grass": grass, "paved": paved,
                       "street_mosaic_shift_vs_ortho": shifts}, indent=0)
    (out / "candidates.json").write_text(data)
    # the reviewed copy the model file reads: phase 1 output belongs with the model
    from tools.common import ROOT
    (ROOT / "models" / "data").mkdir(exist_ok=True)
    (ROOT / "models" / "data" / f"{a.model}.candidates.json").write_text(data)
    # overlays
    col = {"line": (255, 80, 80), "dash": (255, 200, 0), "stripe": (0, 220, 255), "square": (180, 120, 255), "arrow": (60, 255, 60),
           "triangle": (255, 0, 255), "dot": (255, 140, 0), "rect": (255, 255, 255), "other": (255, 255, 255)}

    def overlay(img, a0, b0, px, ids=True):
        im = grid_overlay(Image.fromarray(img), a0, b0, px, every=5.0 if px > 0.06 else 1.0)
        d = ImageDraw.Draw(im)
        for c in cands:
            P = [((x - a0) / px, (y - b0) / px) for x, y in c["outline"]]
            d.line(P + [P[0]], fill=col[c["guess"]], width=2)
            if ids:
                d.text(((c["centre"][0] - a0) / px + 4, (c["centre"][1] - b0) / px - 4), c["id"], fill=col[c["guess"]], stroke_width=2, stroke_fill=(0, 0, 0))
        try:
            for k in kerbs_drawn:
                P = [((x - a0) / px, (y - b0) / px) for x, y in k["line"]]
                d.line(P, fill=(255, 0, 0), width=3)
                if ids:
                    d.text(P[len(P) // 2], k["id"], fill=(255, 120, 120), stroke_width=2, stroke_fill=(0, 0, 0))
            for p_ in paved_drawn:
                P = [((x - a0) / px, (y - b0) / px) for x, y in p_["outline"]]
                d.line(P, fill=(90, 160, 255) if p_["kind"] == "road" else (255, 200, 120), width=2)
            for g_ in grass_drawn:
                P = [((x - a0) / px, (y - b0) / px) for x, y in g_["outline"]]
                d.line(P, fill=(0, 255, 0), width=2)
                if ids:
                    c = np.mean(g_["outline"], axis=0)
                    d.text(((c[0] - a0) / px, (c[1] - b0) / px), g_["id"], fill=(120, 255, 120), stroke_width=2, stroke_fill=(0, 0, 0))
        except NameError:
            pass
        return im

    overlay((o * 0.7).astype(np.uint8), A0, B0, PX, ids=False).resize((int((A1 - A0) * 10), int((B1 - B0) * 10))).save(out / "candidates_overview.jpg", quality=88)
    for name, a0, a1, b0, b1 in tiles:
        sub = o[int((b0 - B0) / PX):int((b1 - B0) / PX), int((a0 - A0) / PX):int((a1 - A0) / PX)]
        overlay((sub * 0.75).astype(np.uint8), a0, b0, PX).save(out / f"{name}_candidates.jpg", quality=88)
    from collections import Counter
    print(f"{len(cands)} marking candidates: {dict(Counter(c['guess'] for c in cands))}")
    print("street mosaic shift vs ortho (m):", shifts)



# --- kerbs and grass from the lidar ------------------------------------------------------------------------
def thin(img):
    """Zhang-Suen thinning of a 0/1 image to one-pixel lines."""
    img = img.copy().astype(np.uint8)
    while True:
        changed = False
        for step in (0, 1):
            P = np.pad(img, 1)
            p2, p3, p4, p5 = P[:-2, 1:-1], P[:-2, 2:], P[1:-1, 2:], P[2:, 2:]
            p6, p7, p8, p9 = P[2:, 1:-1], P[2:, :-2], P[1:-1, :-2], P[:-2, :-2]
            nb = [p2, p3, p4, p5, p6, p7, p8, p9]
            B = sum(n.astype(int) for n in nb)
            A = sum(((nb[k] == 0) & (nb[(k + 1) % 8] == 1)).astype(int) for k in range(8))
            if step == 0:
                c = (p2 * p4 * p6 == 0) & (p4 * p6 * p8 == 0)
            else:
                c = (p2 * p4 * p8 == 0) & (p2 * p6 * p8 == 0)
            rm = (img == 1) & (B >= 2) & (B <= 6) & (A == 1) & c
            if rm.any():
                img[rm] = 0
                changed = True
        if not changed:
            return img


def trace_lines(sk):
    """Walk a skeleton into polylines (pixel coordinates), splitting at junctions."""
    H, W = sk.shape
    nbrs = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]
    deg = np.zeros_like(sk, int)
    ys, xs = np.nonzero(sk)
    for dy, dx in nbrs:
        sh = np.zeros_like(sk)
        sh[max(0, dy):H + min(0, dy), max(0, dx):W + min(0, dx)] = sk[max(0, -dy):H + min(0, -dy), max(0, -dx):W + min(0, -dx)]
        deg += sh
    deg *= sk
    seen = np.zeros_like(sk, bool)
    lines = []
    starts = [(y, x) for y, x in zip(ys, xs) if deg[y, x] != 2] + [(y, x) for y, x in zip(ys, xs)]
    for y0, x0 in starts:
        if seen[y0, x0]:
            continue
        path = [(y0, x0)]
        seen[y0, x0] = True
        y, x = y0, x0
        while True:
            nxt = None
            for dy, dx in nbrs:
                yy, xx = y + dy, x + dx
                if 0 <= yy < H and 0 <= xx < W and sk[yy, xx] and not seen[yy, xx]:
                    nxt = (yy, xx)
                    break
            if nxt is None or deg[y, x] > 2 and len(path) > 1:
                break
            seen[nxt] = True
            path.append(nxt)
            y, x = nxt
        if len(path) >= 6:
            lines.append(path)
    return lines


def lidar_features(mod, area, A0, A1, B0, B1, res=0.25):
    """Kerb lines (with the raised side) and grass polygons, in the model frame."""
    from shapely.geometry import LineString as LS
    from shapely.geometry import Polygon as PG

    F = mod.FRAME
    A = np.arange(A0, A1, res) + res / 2
    B = np.arange(B0, B1, res) + res / 2
    aa, bb = np.meshgrid(A, B)
    xy = F.to_world(np.stack([aa, bb, np.zeros_like(aa)], -1))[..., :2]
    T = area.terrain
    z = cv2.medianBlur(T(xy).astype(np.float32), 5)
    mx, mn = cv2.dilate(z, np.ones((3, 3))), cv2.erode(z, np.ones((3, 3)))
    step = (((mx - mn) > 0.08) & ((mx - mn) < 0.35)).astype(np.uint8)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(step, connectivity=8)
    step = np.isin(lab, np.nonzero(stats[:, cv2.CC_STAT_AREA] >= 14)[0][1:]).astype(np.uint8)
    sk = thin(step)
    kerbs = []
    for path in trace_lines(sk):
        pts = np.array([(A0 + (x + 0.5) * res, B0 + (y + 0.5) * res) for y, x in path])
        L = LS(pts).simplify(0.12)
        if L.length < 2.5:
            continue
        # raised side: compare terrain 0.4 m either side along the line
        mids = np.array([L.interpolate(s).coords[0] for s in np.linspace(0.2, L.length - 0.2, 8)])
        t = np.gradient(mids, axis=0)
        t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-9
        left = np.c_[-t[:, 1], t[:, 0]]
        zl = T(F.to_world(np.c_[mids + left * 0.45, np.zeros(len(mids))])[:, :2])
        zr = T(F.to_world(np.c_[mids - left * 0.45, np.zeros(len(mids))])[:, :2])
        dz = float(np.median(zl - zr))
        if abs(dz) < 0.05:
            continue
        kerbs.append({"id": f"k{L.centroid.x:+06.1f}{L.centroid.y:+06.1f}", "line": np.round(np.array(L.coords), 2).tolist(),
                      "raised": "left" if dz > 0 else "right", "height": round(abs(dz), 2), "length": round(L.length, 1)})
    # grass: NDVI of ground points
    Lp = area.lidar
    g = Lp["cls"] == 2
    fr = F.to_frame(np.c_[Lp["xyz"][g, :2], np.zeros(g.sum())])
    ij = ((fr[:, :2] - [A0, B0]) / res).astype(int)
    k = (ij[:, 0] >= 0) & (ij[:, 1] >= 0) & (ij[:, 0] < len(A)) & (ij[:, 1] < len(B))
    veg = np.full((len(B), len(A)), -1.0, np.float32)
    np.maximum.at(veg, (ij[k, 1], ij[k, 0]), Lp["ndvi"][g][k])
    m = (veg > 0.05).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    cs, hier = cv2.findContours(m, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    grass = []
    for i, c in enumerate(cs):
        if hier[0][i][3] != -1 or cv2.contourArea(c) * res * res < 3.0:
            continue
        ring = [(A0 + (p[0][0] + 0.5) * res, B0 + (p[0][1] + 0.5) * res) for p in c]
        holes = [[(A0 + (p[0][0] + 0.5) * res, B0 + (p[0][1] + 0.5) * res) for p in cs[j]]
                 for j in range(len(cs)) if hier[0][j][3] == i and cv2.contourArea(cs[j]) * res * res > 2.0]
        P = PG(ring, holes).buffer(0).simplify(0.15)
        for q in getattr(P, "geoms", [P]):
            if q.area >= 3.0:
                grass.append({"id": f"g{q.centroid.x:+06.1f}{q.centroid.y:+06.1f}", "area": round(q.area, 1),
                              "outline": np.round(np.array(q.exterior.coords), 2).tolist(),
                              "holes": [np.round(np.array(h.coords), 2).tolist() for h in q.interiors]})
    return kerbs, grass



def paved_regions(mod, area, A0, A1, B0, B1, kerbs, grass, marks, res=0.25):
    """Split everything paved (not grass, not a building) at the lidar kerb lines into regions and call each
    a road or a path by what is painted on it: carriageways carry lane dashes, arrows and stripes, paths do not.
    No OSM: its road positions are metres off here."""
    from matplotlib.path import Path as MP
    from shapely.geometry import Polygon as PG

    W, H = int((A1 - A0) / res), int((B1 - B0) / res)
    toPx = lambda pts: np.round((np.asarray(pts, float) - [A0, B0]) / res * 4).astype(np.int32)
    blocked = np.zeros((H, W), np.uint8)
    for g in grass:
        cv2.fillPoly(blocked, [toPx(g["outline"])], 1, shift=2)
    for b in area.buildings:
        ring = mod.FRAME.to_frame(np.c_[b["ring"], np.zeros(len(b["ring"]))])[:, :2]
        cv2.fillPoly(blocked, [toPx(ring)], 2, shift=2)
    for k in kerbs:
        cv2.polylines(blocked, [toPx(k["line"])], False, 3, thickness=2, shift=2)
    paved = (blocked == 0).astype(np.uint8)
    # road level vs raised: carriageways are the local low ground, footways and paths sit a kerb (10-20 cm) above.
    # Fragmented kerb lines alone do not separate them, the relative height does.
    aa, bb = np.meshgrid(A0 + (np.arange(W) + 0.5) * res, B0 + (np.arange(H) + 0.5) * res)
    xy = mod.FRAME.to_world(np.stack([aa, bb, np.zeros_like(aa)], -1))[..., :2]
    z = cv2.medianBlur(area.terrain(xy).astype(np.float32), 5)
    zp = np.where(paved > 0, z, 99).astype(np.float32)
    low = cv2.erode(zp, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (41, 41)))  # lowest paved ground within 5 m
    low = cv2.GaussianBlur(np.where(low > 50, z, low), (0, 0), 6)
    rel = z - low
    level = ((rel < 0.075) & (paved > 0)).astype(np.uint8)
    level = cv2.morphologyEx(level, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    raised = (paved > 0) & (level == 0)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(level, connectivity=4)
    roadish = [m for m in marks if m["guess"] in ("dash", "arrow", "stripe", "line") or (m["guess"] == "rect" and m["length"] > 1.0)]
    votes = np.zeros(n, int)
    for m in roadish:
        i, j = int((m["centre"][1] - B0) / res), int((m["centre"][0] - A0) / res)
        if 0 <= i < H and 0 <= j < W:
            votes[lab[i, j]] += 1
    out = []
    # raised paved ground: paths
    n2, lab2, stats2, _ = cv2.connectedComponentsWithStats(raised.astype(np.uint8), connectivity=4)
    for c in range(1, n2):
        if stats2[c, cv2.CC_STAT_AREA] * res * res < 4.0:
            continue
        cs, _ = cv2.findContours((lab2 == c).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        ring = [(A0 + (p[0][0] + 0.5) * res, B0 + (p[0][1] + 0.5) * res) for p in max(cs, key=cv2.contourArea)]
        P = PG(ring).buffer(0).simplify(0.12)
        dt = cv2.distanceTransform((lab2 == c).astype(np.uint8), cv2.DIST_L2, 5)
        width = 2 * float(np.percentile(dt[lab2 == c], 95)) * res
        kind2 = "road" if width > 5.5 else "path"  # a raised but wide surface is a road on a slope, not a footway
        for q in getattr(P, "geoms", [P]):
            if q.area > 3:
                out.append({"id": f"p{q.centroid.x:+06.1f}{q.centroid.y:+06.1f}", "kind": kind2, "paint_votes": 0, "width": round(width, 1),
                            "area": round(q.area, 1), "outline": np.round(np.array(q.exterior.coords), 2).tolist()})
    for c in range(1, n):
        if stats[c, cv2.CC_STAT_AREA] * res * res < 4.0:
            continue
        m = cv2.dilate((lab == c).astype(np.uint8), np.ones((3, 3), np.uint8))  # close the kerb-line gap
        cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cnt = max(cs, key=cv2.contourArea)
        ring = [(A0 + (p[0][0] + 0.5) * res, B0 + (p[0][1] + 0.5) * res) for p in cnt]
        P = PG(ring).buffer(0).simplify(0.12)
        if P.is_empty:
            continue
        area_m2 = stats[c, cv2.CC_STAT_AREA] * res * res
        dt = cv2.distanceTransform((lab == c).astype(np.uint8), cv2.DIST_L2, 5)
        width = 2 * float(np.percentile(dt[lab == c], 95)) * res
        kind = "road" if votes[c] >= 2 or width > 4.5 else "path"
        for q in getattr(P, "geoms", [P]):
            if q.area > 3:
                out.append({"id": f"p{q.centroid.x:+06.1f}{q.centroid.y:+06.1f}", "kind": kind, "paint_votes": int(votes[c]),
                            "area": round(q.area, 1), "outline": np.round(np.array(q.exterior.coords), 2).tolist()})
    return out


if __name__ == "__main__":
    main()
