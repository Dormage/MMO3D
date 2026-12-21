"""Ground sheets for an area model: what the ground looks like, tile by tile, in the model's frame.

    uv run python -m tools.groundsheets <model> [--tile 25] [--only T3]

The model file (models/<model>.py) defines AREA (area job folder), FRAME and EXTENT = (A0, A1, B0, B1).
Per tile out/<model>/sheets/<tile>_{ortho,street,lidar}.jpg, all on one grid (yellow a every metre, cyan b):
  ortho   the orthophoto (16 cm, resampled to 5 cm)
  street  the panoramas projected onto the lidar terrain (2.5 cm): each spot from the nearest panorama whose line of
          sight is not blocked by any lidar object (no smeared poles, trees, walls); no averaging, so no ghosting;
          black = no panorama sees it.
          Cars and people standing there are smeared across the ground; read the ground around them.
  lidar   terrain shading, kerb steps (red, 6-30 cm jumps), vegetation in the ground points (green, NDVI)
plus overview_{ortho,lidar}.jpg of the whole extent with the tile names.
"""
from __future__ import annotations

import argparse
import importlib
import json

import cv2
import numpy as np
from matplotlib.path import Path as MplPath
from PIL import Image, ImageDraw

from p3d.area import Area
from tools.common import ROOT


def load(name):
    mod = importlib.import_module(f"models.{name}")
    area = Area(ROOT / mod.AREA)
    out = ROOT / "out" / name / "sheets"
    out.mkdir(parents=True, exist_ok=True)
    return mod, area, out


def context_extent(mod):
    """The build EXTENT grown by CONTEXT metres (default 15) on every side: sheets show the surroundings too,
    so features that cross the edge are read whole; the build extent is drawn as a yellow frame."""
    c = getattr(mod, "CONTEXT", 15.0)
    A0, A1, B0, B1 = mod.EXTENT
    return A0 - c, A1 + c, B0 - c, B1 + c


EXTENT_FRAME = None  # (A0, A1, B0, B1) of the build extent, drawn by grid_overlay when set


def grid_overlay(im: Image.Image, a0, b0, px, labels=True, every=1.0):
    im = im.convert("RGBA")
    ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    if EXTENT_FRAME is not None:
        E0, E1, F0, F1 = EXTENT_FRAME
        d.rectangle([(E0 - a0) / px, (F0 - b0) / px, (E1 - a0) / px, (F1 - b0) / px], outline=(255, 230, 0, 255), width=4)
    for v in np.arange(np.ceil(a0 / every) * every, a0 + im.width * px, every):
        x = (v - a0) / px
        major = int(round(v)) % 5 == 0
        d.line([(x, 0), (x, im.height)], fill=(255, 255, 0, 160 if major else 45), width=2 if major else 1)
        if major and labels:
            d.text((x + 3, 2), f"a{int(round(v))}", fill=(255, 255, 0, 255), stroke_width=1, stroke_fill=(0, 0, 0, 255))
    for v in np.arange(np.ceil(b0 / every) * every, b0 + im.height * px, every):
        y = (v - b0) / px
        major = int(round(v)) % 5 == 0
        d.line([(0, y), (im.width, y)], fill=(0, 255, 255, 160 if major else 45), width=2 if major else 1)
        if major and labels:
            d.text((2, y + 2), f"b{int(round(v))}", fill=(0, 255, 255, 255), stroke_width=1, stroke_fill=(0, 0, 0, 255))
    return Image.alpha_composite(im, ov).convert("RGB")


def frame_grid(F, a0, a1, b0, b1, px):
    A = np.arange(a0, a1, px) + px / 2
    B = np.arange(b0, b1, px) + px / 2
    aa, bb = np.meshgrid(A, B)
    return F.to_world(np.stack([aa, bb, np.zeros_like(aa)], -1))[..., :2]


def ortho_tile(area, F, a0, a1, b0, b1, px=0.05):
    img, _ = area.ortho
    c, r = area.ortho_px(frame_grid(F, a0, a1, b0, b1, px))
    return cv2.remap(img, (c - 0.5).astype(np.float32), (r - 0.5).astype(np.float32), cv2.INTER_CUBIC)


def building_mask(area, res=0.25):
    lo, hi = area.lo - 40, area.hi + 40
    shape = (np.ceil((hi - lo) / res).astype(int) + 1)[::-1]
    yy, xx = np.mgrid[0:shape[0], 0:shape[1]]
    pts = np.c_[lo[0] + (xx.ravel() + 0.5) * res, lo[1] + (yy.ravel() + 0.5) * res]
    m = np.zeros(len(pts), bool)
    for b in area.buildings:
        m |= MplPath(b["ring"]).contains_points(pts)
    return m.reshape(shape), lo, res


def _sample_pano(p, img, P):
    u, v, _ = p.project(P, (img.shape[1], img.shape[0]))
    return cv2.remap(img, (u - 0.5).astype(np.float32), (v - 0.5).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)


def _paint(img):
    g = img.astype(np.float32).mean(2)
    sat = cv2.cvtColor(img, cv2.COLOR_RGB2HSV)[..., 1].astype(np.float32)
    bg = cv2.medianBlur(np.clip(g, 0, 255).astype(np.uint8), 41).astype(np.float32)
    return (((g - bg) > 30) & (sat < 70) & (g > 110)).astype(np.float32)


_ALIGN: dict = {}


def _features(img):
    """Lighting-independent ground features: road paint (bright, unsaturated, brighter than its surroundings)
    and grass (excess green), blurred a little. Shadows differ between the orthophoto and each panorama, these do not."""
    f = img.astype(np.float32)
    exg = (2 * f[..., 1] - f[..., 0] - f[..., 2]) / (f.sum(2) + 1)
    grass = np.clip((exg - 0.05) * 8, 0, 1)
    return cv2.GaussianBlur(_paint(img) + 0.6 * grass, (0, 0), 2.0).astype(np.float32)


def pano_align(area, p, cache_path=None, radius=16.0, px=0.05):
    """Where this panorama's ground projection really belongs: a rigid 2D transform (shift and turn about the
    camera) that maps the true ground position X to the position the panorama shows it at, found by fitting
    the projected panorama onto the orthophoto (ECC, euclidean) on paint and grass between 4 and 16 m.
    Returns a function xy -> xy to sample the panorama at."""
    import json as _json

    from p3d.area import pose_file

    # panoramas whose pose was fitted to the lidar kerbs (tools.posefit) are already where the lidar is; the
    # orthophoto sits ~0.3 m off the lidar, so aligning them to it again would undo that
    # An area with a pose file is one whose poses tools.groundedit fits (lidar, panoramas made to agree): there the
    # orthophoto never moves a panorama's ground (it is 16 cm and ~0.3 m off the lidar; build-ground: no orthophoto
    # for positions where a panorama sees), fitted or not, and --savepose never folds an orthophoto shift into a pose.
    # Studio tiles share one LiDAR datum. Local orthophoto fits would move cameras at seams.
    if getattr(area, "meta", {}).get("studio_ground"):
        return lambda xy: xy
    if getattr(area, "corrected", False) and pose_file(area.dir).exists():
        return lambda xy: xy

    if not [k for k in _ALIGN if k != "_posefit"] and cache_path is not None and cache_path.exists():
        _ALIGN.update(_json.loads(cache_path.read_text()))
    c = np.asarray(p.centre[:2], float)
    old = _ALIGN.get(p.pano_id)
    if old is not None and np.linalg.norm(np.asarray(old.get("centre", [1e9, 1e9, 1e9])) - p.centre) > 0.01:
        del _ALIGN[p.pano_id]  # fitted for another pose of this panorama
    if p.pano_id not in _ALIGN:
        n = int(2 * radius / px)
        X, Y = np.meshgrid(c[0] - radius + (np.arange(n) + 0.5) * px, c[1] + radius - (np.arange(n) + 0.5) * px)
        xy = np.dstack([X, Y])
        P = np.dstack([xy, area.terrain(xy)])
        r = np.hypot(X - c[0], Y - c[1])
        proj = _sample_pano(p, p.image(), P)
        oimg, _ = area.ortho
        oc, orow = area.ortho_px(xy)
        ortho = cv2.remap(oimg, (oc - 0.5).astype(np.float32), (orow - 0.5).astype(np.float32), cv2.INTER_LINEAR)
        vis = _visible(surface_model(area), np.asarray(p.centre, float), P)
        mask = (((r > 4) & (r < radius - 1) & vis) * 255).astype(np.uint8)
        A, B = _features(ortho), _features(proj)
        W = np.eye(2, 3, dtype=np.float32)
        rec = {"warp": W.tolist(), "cc": 0.0, "ok": False}
        if (B * (mask > 0)).sum() > 500 and A.sum() > 500:
            try:
                crit = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 200, 1e-5)
                cc, W = cv2.findTransformECC(A, B, W, cv2.MOTION_EUCLIDEAN, crit, mask, 5)
                ang = np.degrees(np.arctan2(W[1, 0], W[0, 0]))
                # translation of the camera point itself, in metres
                cpix = np.array([n / 2, n / 2, 1.0])
                d = (W @ cpix - cpix[:2]) * px
                ok = cc > 0.3 and abs(ang) < 4 and np.hypot(*d) < 3.0
                rec = {"warp": W.tolist(), "cc": round(float(cc), 3), "ok": bool(ok), "turn_deg": round(float(ang), 2),
                       "shift_m": [round(float(d[0]), 2), round(float(-d[1]), 2)]}
            except cv2.error:
                pass
        rec["grid"] = [float(c[0] - radius), float(c[1] + radius), px]
        rec["centre"] = [float(v) for v in p.centre]
        _ALIGN[p.pano_id] = rec
        if cache_path is not None:
            cache_path.write_text(_json.dumps({k: v for k, v in _ALIGN.items() if k != "_posefit"}, indent=0))
    rec = _ALIGN[p.pano_id]
    if not rec["ok"]:
        return lambda xy: xy
    W = np.asarray(rec["warp"], float)
    x0, y0, gpx = rec["grid"]

    def warp(xy):
        cpx, rpx = (xy[..., 0] - x0) / gpx - 0.5, (y0 - xy[..., 1]) / gpx - 0.5
        u = W[0, 0] * cpx + W[0, 1] * rpx + W[0, 2]
        v = W[1, 0] * cpx + W[1, 1] * rpx + W[1, 2]
        return np.stack([x0 + (u + 0.5) * gpx, y0 - (v + 0.5) * gpx], -1)

    return warp


_SHIFTS: dict = {}


_DSM: dict = {}


def surface_model(area, res=0.25):
    """Top of the lidar objects that stand on the ground (>= 0.4 m above the terrain, >= 2 points per cell:
    buildings, trees, poles, bollards, hedges, parked cars of the lidar date). Rays that pass under it are blocked."""
    if "top" not in _DSM:
        L = area.lidar
        ng = L["cls"] != 2
        xyz = L["xyz"][ng]
        lo, hi = area.lo - 30, area.hi + 30
        shape = (np.ceil((hi - lo) / res).astype(int) + 1)[::-1]
        ij = ((xyz[:, :2] - lo) / res).astype(int)
        k = (ij[:, 0] >= 0) & (ij[:, 1] >= 0) & (ij[:, 0] < shape[1]) & (ij[:, 1] < shape[0])
        ij, zz = ij[k], xyz[k, 2]
        g = area.terrain(lo + (ij + 0.5) * res)
        up = zz - g > 0.4
        ij, zz = ij[up], zz[up]
        top = np.full(shape, -1e9, np.float32)
        cnt = np.zeros(shape, np.int32)
        np.maximum.at(top, (ij[:, 1], ij[:, 0]), zz.astype(np.float32))
        np.add.at(cnt, (ij[:, 1], ij[:, 0]), 1)
        top[cnt < 2] = -1e9
        _DSM.update(top=top, lo=lo, res=res)
    return _DSM


def _visible(dsm, cam, P, steps=14, margin=0.25):
    """True where the straight line from the camera to ground point P passes above every lidar object."""
    top, lo, res = dsm["top"], dsm["lo"], dsm["res"]
    vis = np.ones(P.shape[:-1], bool)
    for f in np.linspace(0.04, 0.9, steps):
        q = cam + f * (P - cam)
        c = ((q[..., 0] - lo[0]) / res).astype(int)
        r = ((q[..., 1] - lo[1]) / res).astype(int)
        inside = (c >= 0) & (r >= 0) & (c < top.shape[1]) & (r < top.shape[0])
        t = np.full(vis.shape, -1e9, np.float32)
        t[inside] = top[r[inside], c[inside]]
        vis &= ~(t > q[..., 2] + margin)
    return vis


def street_tile(area, F, a0, a1, b0, b1, px=0.025, near=2.5, far=28.0, bmask=None, cache=None, tau=0.08):
    """Panoramas projected onto the lidar terrain, each shifted onto the orthophoto (pano_shift) and exposure matched.

    Each ground point comes from the NEAREST panorama that really sees it: lines of sight blocked by any lidar
    object (buildings, trees, poles, bollards, hedges) are dropped, so upright things are not smeared over the ground.
    Panoramas are not averaged (that ghosts zebras when two are a few cm apart): weight exp(-(r - r_min) / tau)
    makes the nearest one win (hard seams, drawn as thin dark lines: a marking that jumps at a seam shows the
    remaining pose error of the two panoramas, typically 0.2-1 m).
    Black: no panorama sees it."""
    xy = frame_grid(F, a0, a1, b0, b1, px)
    z = area.terrain(xy)
    P = np.dstack([xy, z])
    dsm = surface_model(area)
    cands = []
    rmin = np.full(z.shape, np.inf, np.float32)
    for p in area.panos.values():
        r = np.linalg.norm(xy - p.centre[:2], axis=-1).astype(np.float32)
        if r.min() > far:
            continue
        ok = (r > near) & (r < far)
        if not ok.any():
            continue
        vis = _visible(dsm, np.asarray(p.centre, float), P).astype(np.uint8)
        k = max(3, int(0.3 / px) | 1)  # visibility in clean areas, not speckle: open then close at ~0.3 m
        vis = cv2.morphologyEx(cv2.morphologyEx(vis, cv2.MORPH_OPEN, np.ones((k, k), np.uint8)), cv2.MORPH_CLOSE, np.ones((k, k), np.uint8))
        ok &= vis > 0
        if not ok.any():
            continue
        rr = np.where(ok, r, np.inf)
        rmin = np.minimum(rmin, rr)
        cands.append((p, rr))
    acc = np.zeros((*z.shape, 3), np.float32)
    wsum = np.zeros(z.shape, np.float32)
    for p, rr in cands:
        w = np.zeros(rr.shape, np.float32)
        fin = np.isfinite(rr)
        w[fin] = np.exp(-(rr[fin] - rmin[fin]) / tau)
        w *= np.clip((rr - near) / 1.0, 0, 1)
        if w.max() < 1e-3:
            continue
        warp = pano_align(area, p, cache.parent / "pano_align.json" if cache is not None else None)
        sxy = warp(xy)
        smp = _sample_pano(p, p.image(), np.dstack([sxy, area.terrain(sxy)])).astype(np.float32)
        luma = smp.mean(2)[w > 0.5]
        if luma.size > 100:  # exposure: bring each panorama's ground to a common brightness
            smp *= np.clip(118.0 / max(np.median(luma), 1.0), 0.6, 1.6)
        acc += smp * w[..., None]
        wsum += w
    out = np.where(wsum[..., None] > 1e-6, acc / np.maximum(wsum, 1e-6)[..., None], 0)
    # seams between panoramas as thin dark lines: a feature that jumps there is a pose error, not a real corner
    owner = np.full(z.shape, -1, np.int32)
    best = np.full(z.shape, np.inf, np.float32)
    for i, (_, rr) in enumerate(cands):
        better = rr < best
        owner[better], best[better] = i, rr[better]
    seam = np.zeros(z.shape, bool)
    seam[:, 1:] |= owner[:, 1:] != owner[:, :-1]
    seam[1:, :] |= owner[1:, :] != owner[:-1, :]
    seam &= wsum > 1e-6
    out[seam] = out[seam] * 0.4
    return np.clip(out, 0, 255).astype(np.uint8)


def lidar_tile(area, F, a0, a1, b0, b1, px=0.05):
    T = area.terrain
    xy = frame_grid(F, a0, a1, b0, b1, px)
    z = T(xy)
    gy, gx = np.gradient(z, px)
    shade = np.clip(0.75 + 3.0 * (gx * -0.6 + gy * 0.6), 0.3, 1.0)
    img = np.dstack([shade] * 3) * 200
    # kerb steps on the 0.25 m grid
    zz = cv2.medianBlur(T.z.astype(np.float32), 5)  # the per-cell medians are noisy at the cm level
    mx = cv2.dilate(zz, np.ones((3, 3)))
    mn = cv2.erode(zz, np.ones((3, 3)))
    step = (((mx - mn) > 0.08) & ((mx - mn) < 0.35) & T.known).astype(np.uint8)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(step, connectivity=8)
    step = np.isin(lab, np.nonzero(stats[:, cv2.CC_STAT_AREA] >= 12)[0][1:])  # kerbs are long lines, not specks
    c = (xy[..., 0] - T.lo[0]) / T.cell
    r = (xy[..., 1] - T.lo[1]) / T.cell
    ci, ri = np.clip(c.astype(int), 0, zz.shape[1] - 1), np.clip(r.astype(int), 0, zz.shape[0] - 1)
    img[step[ri, ci]] = (230, 40, 40)
    # NDVI of the ground points
    L = area.lidar
    g = L["cls"] == 2
    gxy = L["xyz"][g, :2]
    ndvi = L["ndvi"][g]
    res = 0.25
    fr = F.to_frame(np.c_[gxy, np.zeros(len(gxy))])
    ij = ((fr[:, :2] - [a0, b0]) / res).astype(int)
    W, H = int((a1 - a0) / res) + 1, int((b1 - b0) / res) + 1
    k = (ij[:, 0] >= 0) & (ij[:, 1] >= 0) & (ij[:, 0] < W) & (ij[:, 1] < H)
    veg = np.zeros((H, W))
    np.maximum.at(veg, (ij[k, 1], ij[k, 0]), ndvi[k])
    veg = cv2.resize(veg, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_NEAREST) > 0.05
    img[veg & ~step[ri, ci]] = img[veg & ~step[ri, ci]] * 0.5 + np.array([20, 120, 20])
    return np.clip(img, 0, 255).astype(np.uint8)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("--tile", type=float, default=25.0)
    ap.add_argument("--only")
    a = ap.parse_args(argv)
    mod, area, out = load(a.model)
    global EXTENT_FRAME
    F = mod.FRAME
    EXTENT_FRAME = mod.EXTENT
    A0, A1, B0, B1 = context_extent(mod)
    tiles = []
    for i, ta in enumerate(np.arange(A0, A1, a.tile)):
        for j, tb in enumerate(np.arange(B0, B1, a.tile)):
            tiles.append((f"T{j}{i}", ta, min(ta + a.tile, A1), tb, min(tb + a.tile, B1)))
    bm = building_mask(area)
    for name, a0, a1, b0, b1 in tiles:
        if a.only and name != a.only:
            continue
        grid_overlay(Image.fromarray(ortho_tile(area, F, a0, a1, b0, b1)), a0, b0, 0.05).save(out / f"{name}_ortho.jpg", quality=90)
        grid_overlay(Image.fromarray(street_tile(area, F, a0, a1, b0, b1, bmask=bm, cache=out / "pano_shifts.json")), a0, b0, 0.025).save(out / f"{name}_street.jpg", quality=90)
        grid_overlay(Image.fromarray(lidar_tile(area, F, a0, a1, b0, b1)), a0, b0, 0.05).save(out / f"{name}_lidar.jpg", quality=90)
        print(f"{name}: a {a0:.0f}..{a1:.0f}, b {b0:.0f}..{b1:.0f}")
    if not a.only:
        for kind, fn in (("ortho", ortho_tile), ("lidar", lidar_tile)):
            im = Image.fromarray(fn(area, F, A0, A1, B0, B1, px=0.1))
            im = grid_overlay(im, A0, B0, 0.1, every=5.0)
            d = ImageDraw.Draw(im)
            for name, a0, a1, b0, b1 in tiles:
                d.rectangle([(a0 - A0) / 0.1, (b0 - B0) / 0.1, (a1 - A0) / 0.1, (b1 - B0) / 0.1], outline=(255, 0, 255), width=2)
                d.text(((a0 - A0) / 0.1 + 6, (b0 - B0) / 0.1 + 14), name, fill=(255, 0, 255), stroke_width=2, stroke_fill=(0, 0, 0))
            im.save(out / f"overview_{kind}.jpg", quality=90)
    (out / "tiles.json").write_text(json.dumps(tiles))


if __name__ == "__main__":
    main()
