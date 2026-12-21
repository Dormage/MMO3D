"""Kerb lines refitted on the panorama ground view, the photo first and the lidar only as a hint.

    uv run python -m tools.kerbimage <model> [--apply]   (its own LAYERS/kerbs.json: tools.common.layer_dirs)

The kerbs layer (models/data/layers/kerbs.json) was fitted to steps in the lidar ground points. Where a kerb is
dropped or flush (crossings, driveways, where it merges with the pavement) there is no step, and lidar steps are
noisy anyway (25-30 points per m2, a kerb face is 12-15 cm wide), so the lines wander there. The ground view
(tools.groundedit render: every spot from the nearest panorama, 2.5 cm) shows the kerb stone itself.

Along each kerb, every 0.2 m, the brightness across the line (+-0.6 m, averaged over 0.3 m along it) is searched for
the strongest edge (white paint replaced by the road around it first, so zebra stripe ends are no edge),
preferring an edge that gets brighter towards the raised side (asphalt -> kerb stone) and one
close to the current line; a lidar step there adds a little. The offsets are then made smooth along the kerb
(robust: outliers dropped, gaps bridged), so one shadow or crack cannot pull the line. Where the ground view comes
from the orthophoto (no panorama sees it) or the edge is weak, the line stays where it was.

Writes out/kerbimage/<area>/: kerbs_image.json (the refitted lines, per kerb how far they moved and how sure), and
review tiles (old line red, new green) on the ground view. --apply writes the new lines into the kerbs layer (the
old one stays in git), with the evidence noted per kerb.
"""
from __future__ import annotations

import argparse
import importlib
import json

import cv2
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import map_coordinates, median_filter

from p3d.area import Area
from tools.common import ROOT, layer_dirs

STEP = 0.2  # m between samples along a kerb
REACH = 0.6  # m searched to either side
PRIOR = 0.3  # m: how far from the current line an edge may be before it is doubted


def resample(line, step):
    line = np.asarray(line, float)
    seg = np.linalg.norm(np.diff(line, axis=0), axis=1)
    s = np.r_[0, np.cumsum(seg)]
    t = np.arange(0, s[-1] + 1e-9, step)
    if s[-1] - t[-1] > step / 2:
        t = np.r_[t, s[-1]]  # keep the end point
    elif len(t) > 1:
        t[-1] = s[-1]  # (moved onto it rather than a sliver of a segment next to it)
    pts = np.c_[np.interp(t, s, line[:, 0]), np.interp(t, s, line[:, 1])]
    return pts, t


def normals(pts):
    """Tangent and left normal, the directions taken from a lightly smoothed copy (a corner of the line turns its
    normal gradually, so offsets along it do not kink the line; the corner itself stays where it is)."""
    if len(pts) > 5:
        g = np.exp(-0.5 * (np.arange(-4, 5) / 1.5) ** 2)
        g /= g.sum()
        pts = np.c_[np.convolve(np.pad(pts[:, 0], 4, mode="edge"), g, "valid"), np.convolve(np.pad(pts[:, 1], 4, mode="edge"), g, "valid")]
    d = np.gradient(pts, axis=0)
    d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
    return d, np.c_[-d[:, 1], d[:, 0]]  # tangent, left normal (rotate +90 deg in (a, b) maths)


def fit_kerb(k, img, seen, extent, grid, F, terrain, free=(False, False)):
    a0, b0, px = grid
    pts, t = resample(k["line"], STEP)
    if len(pts) < 4:
        return None
    tan, nl = normals(pts)
    up = nl if k.get("raised", "left") == "left" else -nl  # towards the raised side
    offs = np.arange(-REACH, REACH + 1e-9, 0.01)
    along = np.array([-0.15, -0.075, 0.0, 0.075, 0.15])
    P = pts[:, None, None, :] + offs[None, :, None, None] * up[:, None, None, :] + along[None, None, :, None] * tan[:, None, None, :]
    rr, cc = (P[..., 1] - b0) / px - 0.5, (P[..., 0] - a0) / px - 0.5
    lum = map_coordinates(img, [rr, cc], order=1, mode="nearest").mean(-1)  # (n, offs)
    sv = map_coordinates(seen, [rr[..., 2], cc[..., 2]], order=0, mode="constant").mean(-1)  # how much panorama
    D = np.gradient(cv2.GaussianBlur(lum.astype(np.float32), (1, 0), sigmaX=1.5, sigmaY=0), axis=1)
    pol = np.where(D > 0, 1.0, 0.6)  # brighter towards the raised side: asphalt -> kerb stone
    prior = np.exp(-0.5 * (offs / PRIOR) ** 2)
    score = np.abs(D) * pol * prior[None]
    # lidar step: where the ground rises most across the line (a hint, not the answer)
    W = F.to_world(np.c_[P[:, :, 2].reshape(-1, 2), np.zeros(P.shape[0] * P.shape[1])])[:, :2]
    z = terrain(W).reshape(P.shape[0], P.shape[1])
    dz = np.gradient(cv2.GaussianBlur(z.astype(np.float32), (1, 0), sigmaX=3, sigmaY=0), axis=1) / 0.01
    step = z[:, -10:].mean(1) - z[:, :10].mean(1)
    lid = np.clip(dz, 0, None) / np.maximum(dz.max(1, keepdims=True), 1e-6) * (step[:, None] > 0.05)
    score = score * (1 + 0.3 * lid)
    best = score.argmax(1)
    o = offs[best]
    strength = score.max(1)
    s2 = np.sort(score, axis=1)[:, -15]  # a typical other candidate, not the next pixel of the same edge
    conf = (strength - s2) / np.maximum(strength, 1e-6)
    strong = (strength > np.percentile(strength, 30)) & (conf > 0.25) & (sv > 0.6)
    # smooth along the kerb, robust
    good = strong.copy()
    for _ in range(3):
        if good.sum() < 4:
            break
        oi = np.interp(t, t[good], o[good])
        med = median_filter(oi, size=15, mode="nearest")  # 3 m
        good = strong & (np.abs(o - med) < 0.08)
    if good.sum() < max(4, 0.2 * len(t)):
        return {"id": k["id"], "moved": False, "why": "too few clear edges", "samples": int(len(t)),
                "clear": int(good.sum())}
    oi = np.interp(t, t[good], o[good])
    # far from any clear edge, fade back to the old line; then smooth (a kerb bends gently) and limit the slope
    dist = np.array([np.min(np.abs(t[good] - ti)) for ti in t])
    oi = oi * np.clip(1.5 - dist / 1.0, 0, 1)
    sig = 1.0 / STEP
    w = np.exp(-0.5 * (np.arange(-3 * sig, 3 * sig + 1) / sig) ** 2)
    sm = np.convolve(np.pad(oi, len(w) // 2, mode="edge"), w / w.sum(), mode="valid")
    lim = 0.15 * STEP  # at most 15 cm of sideways change per metre along the kerb
    for _ in range(50):
        d = np.diff(sm)
        if np.abs(d).max() <= lim + 1e-9:
            break
        sm[1:] = sm[:-1] + np.clip(d, -lim, lim)
        sm[:-1] = sm[1:] - np.clip(np.diff(sm), -lim, lim)
    # the ends stay put where they meet other kerbs, and so does what runs out of the model: the model cuts it
    # at its edge, and a moved cut leaves slivers there
    # (a free end, meeting no other kerb, moves with its stones)
    sm = sm * np.clip(np.minimum(np.where(free[0], 1e9, t), np.where(free[1], 1e9, t[-1] - t)) / 1.0, 0, 1)
    E0, E1, F0, F1 = extent
    inside = np.minimum.reduce([pts[:, 0] - E0, E1 - pts[:, 0], pts[:, 1] - F0, F1 - pts[:, 1]])
    sm = sm * np.clip((inside - 0.5) / 1.5, 0, 1)
    new = pts + sm[:, None] * up
    return {"id": k["id"], "moved": True, "line": np.round(new, 3).tolist(), "old_line": np.round(pts, 3).tolist(),
            "offset_m": {"median": round(float(np.median(np.abs(sm))), 3), "p90": round(float(np.percentile(np.abs(sm), 90)), 3),
                         "max": round(float(np.abs(sm).max()), 3)},
            "samples": int(len(t)), "clear": int(good.sum()), "from_panoramas": round(float((sv > 0.6).mean()), 2)}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("model", help="ground model (models/<model>.py); its LAYERS/kerbs.json is refitted")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args(argv)
    mod = importlib.import_module(f"models.{a.model}")
    LAYERS = layer_dirs(mod, write=a.apply)[0]  # the model's own kerbs layer (nw-street D: layers_d)
    area = Area(ROOT / mod.AREA)
    F = mod.FRAME
    A0, A1, B0, B1 = mod.EXTENT
    gv = ROOT / "out" / "groundview" / area.dir.name / "edit"
    rgb = np.asarray(Image.open(gv / "groundview.jpg").convert("RGB"))
    seen = (np.asarray(Image.open(gv / "winner.png").convert("RGB")).sum(-1) > 0).astype(np.float32)
    px = 0.025
    a0, b0 = A0 - 5, B0 - 5  # tools.groundedit grid (context 5 m)
    from tools.kerbjoin import ground_luminance
    img = ground_luminance(rgb)  # white paint replaced by the road around it: zebra ends are not kerb edges
    K = json.loads((LAYERS / "kerbs.json").read_text())
    from shapely.geometry import LineString, Point
    lines = {k["id"]: LineString(k["line"]) for k in K["kerbs"] if len(k["line"]) > 1}
    out = ROOT / "out" / "kerbimage" / area.dir.name
    (out / "tiles").mkdir(parents=True, exist_ok=True)
    res = []
    for k in K["kerbs"]:
        q = k["line"]
        free = tuple(len(q) > 1 and all(g.distance(Point(e)) > 0.3 for i, g in lines.items() if i != k["id"])
                     for e in (q[0], q[-1]))
        r = fit_kerb(k, img, seen, (A0, A1, B0, B1), (a0, b0, px), F, area.terrain, free)
        if r:
            res.append(r)
            print(f"  {k['id'][:28]:28s} {k['type']:9s} " + (f"moved median {r['offset_m']['median'] * 100:4.1f} cm, "
                  f"p90 {r['offset_m']['p90'] * 100:4.1f}, max {r['offset_m']['max'] * 100:4.1f}; clear edges "
                  f"{r['clear']}/{r['samples']}, panoramas {r['from_panoramas']:.0%}" if r["moved"] else r["why"]), flush=True)
    (out / "kerbs_image.json").write_text(json.dumps(res, indent=0))
    # review tiles: old red, new green
    im = Image.fromarray(rgb)
    d = ImageDraw.Draw(im)
    P = lambda line: [((x - a0) / px, (y - b0) / px) for x, y in line]
    for r in res:
        if r.get("moved"):
            d.line(P(r["old_line"]), fill=(255, 40, 40), width=2)
            d.line(P(r["line"]), fill=(40, 255, 80), width=2)
    tp = int(20 / px)
    for y in range(0, im.height, tp):
        for x in range(0, im.width, tp):
            ta, tb = a0 + x * px, b0 + y * px
            if not any(r.get("moved") and any(ta <= p[0] < ta + 20 and tb <= p[1] < tb + 20 for p in r["line"]) for r in res):
                continue
            im.crop((x, y, x + tp, y + tp)).save(out / "tiles" / f"{ta:+.0f}_{tb:+.0f}.jpg", quality=88)
    print(f"{sum(r.get('moved', False) for r in res)} of {len(res)} kerbs refitted; {out}")
    if a.apply:
        by = {r["id"]: r for r in res if r.get("moved")}
        for k in K["kerbs"]:
            r = by.get(k["id"])
            if r:
                from shapely.geometry import LineString
                closed = np.linalg.norm(np.subtract(k["line"][0], k["line"][-1])) < 0.01
                if len(k["line"]) <= 3:  # a straight piece stays a straight piece: moved sideways as a whole
                    old = np.asarray(k["line"], float)
                    d = old[-1] - old[0]
                    nrm = np.array([-d[1], d[0]]) / max(np.linalg.norm(d), 1e-9)
                    shift = float(np.median((np.asarray(r["line"]) - np.asarray(r["old_line"])) @ nrm))
                    k["line"] = np.round(old + shift * nrm, 3).tolist()
                else:  # evenly every 0.3 m, like the arcs of the old layer (the kerb mesh follows every vertex)
                    pts, _ = resample(r["line"], 0.3)
                    k["line"] = [[round(float(x), 3), round(float(y), 3)] for x, y in pts]
                if closed:
                    k["line"][-1] = k["line"][0]
                k.pop("segments", None)  # the old line/arc segments no longer describe it; the polyline does
                k["image_fit"] = {"source": "tools.kerbimage on the panorama ground view (lidar step only a hint)",
                                  **r["offset_m"], "clear_edges": f"{r['clear']}/{r['samples']}"}
        K["source"] = K.get("source", "") + "; kerb lines refitted on the panorama ground view (tools.kerbimage)"
        (LAYERS / "kerbs.json").write_text(json.dumps(K, indent=1, ensure_ascii=False))
        print("applied to", LAYERS / "kerbs.json")


if __name__ == "__main__":
    main()
