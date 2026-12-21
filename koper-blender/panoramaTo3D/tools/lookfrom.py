"""One spot of an area from every source: for deciding WHAT something is, its exact shape, and what hides what.

    uv run python -m tools.lookfrom <model> A B [--r 4] [--n 5] [--name NAME] [--layer kerbs markings ...] [--shapes FILE]
    uv run python -m tools.lookfrom <model> --uprights        (lidar uprights of the whole extent -> layer file)

Writes out/<model>/lookfrom/<name>.jpg, one sheet for the square of half-size r around (A, B):
  top row, all in the same top-down frame (1 m grid, the square outlined):
    ortho      the orthophoto (one view from above, leaning buildings and trees cover the ground)
    lidar      terrain relief, kerb steps red, grass green
    objects    lidar points above the ground coloured by height (blue < 0.3 m kerbs/low walls, green 0.3-1.3 m
               bollards/bins/hydrants/cars, yellow 1.3-3 m signs/people, red > 3 m lamps/trees), with the
               detected uprights (poles, bollards, posts) ringed and labelled
    flat_<id>  each picked panorama projected alone onto the ground (aligned like the street sheets). Grey where
               that panorama cannot see the ground (blocked by a lidar object). Upright things smear AWAY from the
               camera, differently in each panorama: what stays put in all of them is on the ground.
  bottom row: the same panoramas as photos aimed at the spot (field of view fitted to the square), 1 m ground
    grid around the spot, the square outlined, distance and direction in the label.
Shapes from --layer (the model's own LAYERS/<name>.json, else its base layer) or --shapes (any JSON: every list of [a, b] pairs under a
key "line", "outline", "ring", "polygon" or "points", and every "at"/"centre" point) are drawn on ALL panels, so
a shape traced on one source is checked against the others. Draw a candidate shape into a scratch JSON and run
this to see it on the photos.
Panoramas: those 3-35 m away that see most of the square, from directions at least --spread degrees apart.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

from tools import groundsheets as gs
from tools.common import ROOT, layer_dirs, layer_file
from tools.contextviews import project_fn
from tools.render import photo_crop

PANEL = 460
SHAPE_KEYS = {"line": (255, 0, 255), "outline": (0, 255, 255), "ring": (0, 255, 255), "polygon": (0, 255, 255),
              "points": (255, 120, 0)}
POINT_KEYS = ("at", "centre", "center", "xy_ab")


def collect_shapes(obj, out=None):
    """(kind, [[a, b], ...], colour, label) for every drawable thing in a JSON structure."""
    out = [] if out is None else out
    if isinstance(obj, dict):
        label = str(obj.get("id", obj.get("type", "")))[:18]
        for k, v in obj.items():
            if k in SHAPE_KEYS and isinstance(v, list) and v and isinstance(v[0], (list, tuple)) and len(v[0]) >= 2 \
                    and all(isinstance(x, (int, float)) for x in v[0][:2]):
                out.append(("pts" if k == "points" else "line", [p[:2] for p in v], SHAPE_KEYS[k], label))
            elif k in POINT_KEYS and isinstance(v, list) and len(v) >= 2 and all(isinstance(x, (int, float)) for x in v[:2]):
                out.append(("pt", [v[:2]], (255, 120, 0), label))
            else:
                collect_shapes(v, out)
    elif isinstance(obj, list):
        for v in obj:
            collect_shapes(v, out)
    return out


def find_uprights(area, F, box, min_h=0.35):
    """Small upright lidar objects in box (a0, a1, b0, b1): poles, posts, bollards, bins, hydrants, sign posts.

    Non-ground points 'min_h' above the terrain, grouped on a 0.2 m grid; a group whose footprint is small
    (< 1.2 m across) is an upright. kind: 'pole' (> 2.8 m tall, thin), 'post' (1.3-2.8 m: sign posts, poles of
    small signs, people), 'bollard' (< 1.3 m, < 0.45 m across), 'small_object' (< 1.3 m, wider: bins, hydrants,
    boxes). Trees and cars are left out (wide). The lidar is from another day than the photos: people and
    parked cars come and go, so confirm every one in the photos."""
    a0, a1, b0, b1 = box
    L = area.lidar
    ng = L["cls"] != 2
    xyz = L["xyz"][ng]
    ab = F.to_frame(xyz)
    k = (ab[:, 0] > a0 - 1) & (ab[:, 0] < a1 + 1) & (ab[:, 1] > b0 - 1) & (ab[:, 1] < b1 + 1)
    xyz, ab = xyz[k], ab[k]
    if not len(xyz):
        return []
    h = xyz[:, 2] - area.terrain(xyz[:, :2])
    up = (h > min_h) & (h < 12)
    xyz, ab, h = xyz[up], ab[up], h[up]
    res = 0.2
    ij = ((ab[:, :2] - [a0 - 1, b0 - 1]) / res).astype(int)
    shape = (int((b1 - b0 + 2) / res) + 1, int((a1 - a0 + 2) / res) + 1)
    occ = np.zeros(shape, np.uint8)
    occ[ij[:, 1], ij[:, 0]] = 1
    n, lab, stats, _ = cv2.connectedComponentsWithStats(cv2.dilate(occ, np.ones((2, 2), np.uint8)), connectivity=8)
    pl = lab[ij[:, 1], ij[:, 0]]
    out = []
    for c in range(1, n):
        m = pl == c
        if m.sum() < 3:
            continue
        pa = ab[m, :2]
        span = np.ptp(pa, axis=0).max()
        top = float(h[m].max())
        if span > 1.2:
            continue
        # a pole: points spread over its height; a lamp head or sign plate may be wider than the post
        cen = np.median(pa[h[m] < min(top, 1.5) + 0.01], axis=0) if (h[m] < 1.5).any() else pa.mean(0)
        if not (a0 <= cen[0] <= a1 and b0 <= cen[1] <= b1):
            continue
        low = pa[h[m] < 1.2]
        foot = float(np.ptp(low, axis=0).max()) if len(low) >= 2 else 0.0
        if top > 2.8 and foot < 0.6:
            kind = "pole"
        elif top > 1.3:
            kind = "post"
        elif foot < 0.45:
            kind = "bollard"
        else:
            kind = "small_object"
        out.append({"at": [round(float(cen[0]), 2), round(float(cen[1]), 2)], "kind": kind, "height_m": round(top, 2),
                    "footprint_m": round(max(foot, float(span) if kind != "pole" else foot), 2), "points": int(m.sum())})
    return out


def pick_panos(area, F, T, a, b, r, n, dmin=3.0, dmax=35.0, spread=35.0):
    dsm = gs.surface_model(area)
    A, B = np.meshgrid(np.linspace(a - r * 0.8, a + r * 0.8, 5), np.linspace(b - r * 0.8, b + r * 0.8, 5))
    xy = F.to_world(np.c_[A.ravel(), B.ravel(), np.zeros(A.size)])[:, :2]
    P = np.c_[xy, T(xy)]
    cxy = F.to_world(np.array([a, b, 0.0]))[:2]
    scored = []
    for p in area.panos.values():
        d = float(np.linalg.norm(p.centre[:2] - cxy))
        if not dmin <= d <= dmax:
            continue
        vis = float(gs._visible(dsm, np.asarray(p.centre, float), P).mean())
        if vis < 0.3:
            continue
        scored.append((vis * np.exp(-d / 20.0), vis, d, p))
    scored.sort(key=lambda t: -t[0])
    picked, dirs = [], []
    for sc, vis, d, p in scored:
        ang = np.arctan2(*(p.centre[:2] - cxy)[::-1])
        if all(abs((ang - q + np.pi) % (2 * np.pi) - np.pi) > np.radians(spread) for q in dirs):
            picked.append((p, vis, d))
            dirs.append(ang)
        if len(picked) == n:
            break
    return picked


def flat_from(area, F, p, box, px, cache):
    """One panorama alone projected onto the terrain over box, grey where it cannot see the ground."""
    a0, a1, b0, b1 = box
    xy = gs.frame_grid(F, a0, a1, b0, b1, px)
    P = np.dstack([xy, area.terrain(xy)])
    warp = gs.pano_align(area, p, cache)
    sxy = warp(xy)
    img = gs._sample_pano(p, p.image(), np.dstack([sxy, area.terrain(sxy)])).astype(np.float32)
    vis = gs._visible(gs.surface_model(area), np.asarray(p.centre, float), P)
    img[~vis] = img[~vis] * 0.25 + 90
    return np.clip(img, 0, 255).astype(np.uint8)


def objects_panel(area, F, box, px):
    a0, a1, b0, b1 = box
    w, h = int(round((a1 - a0) / px)), int(round((b1 - b0) / px))
    im = Image.new("RGB", (w, h), (24, 26, 30))
    L = area.lidar
    ng = L["cls"] != 2
    ab = F.to_frame(L["xyz"][ng])
    k = (ab[:, 0] > a0) & (ab[:, 0] < a1) & (ab[:, 1] > b0) & (ab[:, 1] < b1)
    xyz, ab = L["xyz"][ng][k], ab[k]
    hh = xyz[:, 2] - area.terrain(xyz[:, :2])
    order = np.argsort(hh)
    d = ImageDraw.Draw(im)
    rad = max(1, int(0.05 / px))
    for i in order:
        z = hh[i]
        if z < 0.04:
            continue
        col = (70, 130, 255) if z < 0.3 else (60, 210, 90) if z < 1.3 else (240, 220, 40) if z < 3 else (240, 70, 50)
        x, y = (ab[i, 0] - a0) / px, (ab[i, 1] - b0) / px
        d.ellipse([x - rad, y - rad, x + rad, y + rad], fill=col)
    return im


def draw_top(im, shapes, box, px, ups=()):
    a0, _, b0, _ = box
    d = ImageDraw.Draw(im)
    xy = lambda p: ((p[0] - a0) / px, (p[1] - b0) / px)
    for kind, pts, col, label in shapes:
        if kind == "line" and len(pts) >= 2:
            d.line([xy(p) for p in pts], fill=col, width=2)
        else:
            for p in pts:
                x, y = xy(p)
                d.ellipse([x - 4, y - 4, x + 4, y + 4], outline=col, width=2)
    for u in ups:
        x, y = xy(u["at"])
        d.ellipse([x - 9, y - 9, x + 9, y + 9], outline=(255, 255, 255), width=2)
        d.text((x + 10, y - 6), f"{u['kind']} {u['height_m']:.1f}", fill=(255, 255, 255), stroke_width=1, stroke_fill=(0, 0, 0))
    return im


def perspective(area, F, T, p, a, b, r, shapes, size):
    cxy = F.to_world(np.array([a, b, 0.0]))[:2]
    tgt = np.array([*cxy, float(T(cxy[None])[0])])
    dist = float(np.linalg.norm(tgt - p.centre))
    fov = float(np.clip(np.degrees(2 * np.arctan(1.6 * r / dist)), 18, 90))
    W, H = size
    img = Image.fromarray(photo_crop(p, p.centre, tgt, fov, W, H))
    P = project_fn(p.centre, tgt, fov, W, H)

    def W3(ab):
        ab = np.asarray(ab, float)
        xy = F.to_world(np.c_[ab, np.zeros(len(ab))])[:, :2]
        return np.c_[xy, T(xy) + 0.03]

    def W3line(ab):
        """Lines lie on steps (kerbs, edges): the low side's height, smoothed along the line, so the drawn line
        does not zigzag between the two levels."""
        from scipy.ndimage import median_filter
        ab = np.asarray(ab, float)
        xy = F.to_world(np.c_[ab, np.zeros(len(ab))])[:, :2]
        z = np.min([T(xy + o) for o in 0.35 * np.array([[1, 0], [-1, 0], [0, 1], [0, -1], [0, 0]])], axis=0)
        z = median_filter(z, size=min(9, len(z) | 1), mode="nearest") if len(z) > 3 else z
        return np.c_[xy, z + 0.03]

    d = ImageDraw.Draw(img, "RGBA")
    span = int(np.ceil(r)) + 2
    for horiz in (False, True):
        for v in range(-span, span + 1):
            line = [(a - span + t, round(b) + v) if horiz else (round(a) + v, b - span + t) for t in np.arange(0, 2 * span + 0.01, 0.25)]
            uv, ok = P(W3(line))
            major = (round(b) + v if horiz else round(a) + v) % 5 == 0
            for i in range(len(uv) - 1):
                if ok[i] and ok[i + 1]:
                    d.line([tuple(uv[i]), tuple(uv[i + 1])], fill=(0, 255, 255, 150 if major else 60), width=1)
    sq = [(a - r, b - r), (a + r, b - r), (a + r, b + r), (a - r, b + r), (a - r, b - r)]
    sq = [q for s, e in zip(sq[:-1], sq[1:]) for q in np.linspace(s, e, 12)]
    uv, ok = P(W3(sq))
    d.line([tuple(q) for q, o in zip(uv, ok) if o], fill=(255, 230, 0, 220), width=2)
    for va in range(round(a) - span, round(a) + span + 1):
        for vb in range(round(b) - span, round(b) + span + 1):
            if va % 2 == 0 and vb % 2 == 0 and abs(va - a) <= r + 1 and abs(vb - b) <= r + 1:
                uv, ok = P(W3([(va, vb)]))
                if ok[0] and 0 < uv[0, 0] < W and 0 < uv[0, 1] < H:
                    d.text(tuple(uv[0] + 2), f"{va},{vb}", fill=(255, 255, 0, 230), stroke_width=2, stroke_fill=(0, 0, 0, 255))
    for kind, pts, col, label in shapes:
        dense = []
        if kind == "line":
            for s, e in zip(pts[:-1], pts[1:]):
                dense += list(np.linspace(s, e, max(2, int(np.hypot(e[0] - s[0], e[1] - s[1]) / 0.2))))
            uv, ok = P(W3line(dense))
            for i in range(len(uv) - 1):
                if ok[i] and ok[i + 1]:
                    d.line([tuple(uv[i]), tuple(uv[i + 1])], fill=(*col, 230), width=2)
        else:
            uv, ok = P(W3(pts))
            for q, o in zip(uv, ok):
                if o:
                    d.ellipse([q[0] - 5, q[1] - 5, q[0] + 5, q[1] + 5], outline=(*col, 255), width=2)
    head = np.degrees(np.arctan2(*(tgt - p.centre)[:2])) % 360
    cam = F.to_frame(p.centre)
    return img, f"{p.pano_id[:6]} {dist:.0f} m from ({cam[0]:.0f},{cam[1]:.0f}) hdg {head:.0f}"


def label(im, text):
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, im.width, 18], fill=(0, 0, 0))
    d.text((4, 3), text, fill=(255, 255, 255))
    return im


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("ab", nargs="*", type=float)
    ap.add_argument("--r", type=float, default=4.0, help="half-size of the square (m)")
    ap.add_argument("--n", type=int, default=5, help="panoramas")
    ap.add_argument("--spread", type=float, default=35.0)
    ap.add_argument("--name")
    ap.add_argument("--layer", nargs="*", default=[])
    ap.add_argument("--shapes", nargs="*", default=[])
    ap.add_argument("--uprights", action="store_true", help="detect uprights over the whole extent")
    ap.add_argument("--uprights-out", help="where to write them (default: the model's LAYERS folder)")
    a = ap.parse_args(argv)
    mod, area, _ = gs.load(a.model)
    F, T = mod.FRAME, area.terrain
    if a.uprights:
        ups = find_uprights(area, F, mod.EXTENT)
        path = Path(a.uprights_out) if a.uprights_out else layer_dirs(mod, write=True)[0] / "uprights.json"
        path.write_text(json.dumps({"source": "tools.lookfrom --uprights (lidar candidates, NOT confirmed)", "uprights": ups}, indent=1))
        from collections import Counter
        print(path, len(ups), dict(Counter(u["kind"] for u in ups)))
        return
    ca, cb = a.ab
    r = a.r
    box = (ca - r, ca + r, cb - r, cb + r)
    px = 2 * r / PANEL
    shapes = []
    for name in a.layer:
        shapes += collect_shapes(json.loads(layer_file(mod, name).read_text()))
    for f in a.shapes:
        shapes += collect_shapes(json.loads(open(f).read()))
    cache = ROOT / "out" / a.model / "sheets" / "pano_align.json"
    if not cache.exists() and Path(mod.AREA).name == "nw-street":
        cache = ROOT / "out" / "nw_street_ground" / "sheets" / "pano_align.json"
    ups = find_uprights(area, F, box)
    top = [("ortho", Image.fromarray(gs.ortho_tile(area, F, *box, px))),
           ("lidar: steps red, grass green", Image.fromarray(gs.lidar_tile(area, F, *box, px))),
           ("objects: blue<0.3 green<1.3 yellow<3 red>3 m", objects_panel(area, F, box, px))]
    picked = pick_panos(area, F, T, ca, cb, r, a.n, spread=a.spread)
    bottom = []
    for p, vis, dist in picked:
        top.append((f"flat {p.pano_id[:6]} ({vis:.0%} seen)", Image.fromarray(flat_from(area, F, p, box, px, cache))))
        bottom.append(perspective(area, F, T, p, ca, cb, r, shapes, (PANEL * 3 // 2, PANEL)))
    tops = []
    for i, (t, im) in enumerate(top):
        im = gs.grid_overlay(im.resize((PANEL, PANEL)), box[0], box[2], px, labels=True)
        im = draw_top(im, shapes, box, px, ups if i in (0, 2) else ())
        tops.append(label(im, t))
    cols = max(len(tops), 1)
    row2 = [label(im, t) for im, t in bottom]
    Wd = max(cols * (PANEL + 6), sum(im.width + 6 for im in row2[:4]) if row2 else 0)
    rows2 = [row2[i:i + 3] for i in range(0, len(row2), 3)]
    Ht = PANEL + 6 + sum(PANEL + 6 for _ in rows2) + 24
    sheet = Image.new("RGB", (Wd, Ht), (255, 255, 255))
    d = ImageDraw.Draw(sheet)
    d.text((6, 6), f"{a.model} around ({ca:g}, {cb:g}) r {r:g} m · uprights: "
           + ", ".join(f"{u['kind']}@{u['at'][0]:.1f},{u['at'][1]:.1f} h{u['height_m']}" for u in ups)[:220], fill=(0, 0, 0))
    for i, im in enumerate(tops):
        sheet.paste(im, (i * (PANEL + 6), 24))
    y = 24 + PANEL + 6
    for row in rows2:
        x = 0
        for im in row:
            sheet.paste(im, (x, y))
            x += im.width + 6
        y += PANEL + 6
    out = ROOT / "out" / a.model / "lookfrom"
    out.mkdir(parents=True, exist_ok=True)
    name = a.name or f"at{ca:+.0f}{cb:+.0f}"
    if sheet.width > 3000:
        sheet = sheet.resize((3000, int(sheet.height * 3000 / sheet.width)))
    sheet.save(out / f"{name}.jpg", quality=88)
    (out / f"{name}.json").write_text(json.dumps({"centre": [ca, cb], "r": r, "uprights": ups,
                                                  "panoramas": [{"pano": p.pano_id, "seen": round(v, 2), "dist_m": round(d_, 1)} for p, v, d_ in picked]}, indent=1))
    print(out / f"{name}.jpg", sheet.size, f"{len(picked)} panoramas, {len(ups)} uprights")


if __name__ == "__main__":
    main()
