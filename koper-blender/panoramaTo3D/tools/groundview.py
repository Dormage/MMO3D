"""The ground of an area seen from the panoramas alone: one top-down image fused from every panorama that sees each spot.

    uv run python -m tools.groundview [model] [--px 0.025] [--far 22] [--context 5]

For reading WHERE paths, lawns, kerbs and markings are, with the panoramas' eye (they see under trees, which the
orthophoto cannot), in the model's frame (a along the main street, b across; 1 m grid on the tiles).
  1 project  each panorama onto the lidar terrain within --far metres, only where its line of sight misses every lidar
             object (no smeared poles, trees, walls; under tree crowns is fine), not inside building footprints, not
             where the camera car hides the ground (a rectangle along its heading). The steep view close to the camera
             is the sharpest part of a panorama; the nearest view wins in the fusion, far ones only fill. Cached per panorama (out/groundview/<area>/cache/), parallel (P3D_JOBS).
  2 balance  a colour gain per panorama (per channel) against the consensus of the others, twice: exposure and white
             balance differ between panoramas.
  3 fuse     per spot the up to 6 nearest views; among the views that agree with the one most others agree with
             (weighted medoid), the nearest wins (no averaging: views a few dm apart in pose would ghost the markings).
             Cars, people and shadows seen by only one panorama drop out; seams show the remaining pose errors.
Writes out/groundview/<area>/:
  groundview.jpg   full resolution (default 2.5 cm), black = no panorama sees the ground there
  overview.jpg     a quarter of that, 5 m grid, extent in yellow
  views.png        how many panoramas see each spot (0 black ... 8+ white)
  spread.png       how much the views disagree (dark = agree): bright = moving things, pose error, or a 3D object
  tiles/<A>_<B>.jpg 20 m tiles at full resolution with the 1 m grid (a, b labels every 5 m)
"""
from __future__ import annotations

import argparse
import importlib
import json
import os
from multiprocessing import get_context

import cv2

cv2.setNumThreads(1)  # forked workers + OpenCV thread pools can deadlock
import numpy as np
from matplotlib.path import Path as MplPath
from PIL import Image

from p3d.area import Area
from tools.common import ROOT, jobs
from tools.groundsheets import _sample_pano, frame_grid, grid_overlay, pano_align
import tools.groundsheets as GS

NEAR = 1.0  # m
CAR = (2.3, 4.6)  # m: half width and half length of the ground the camera car hides (body, roof edge, bonnet, boot),
                  # as a rectangle along the car's heading (panoramas.json): the steep view beside it is the sharpest ground
K = 6
TAU = 0.4  # m: the nearest agreeing view wins (averaging views a few dm apart in pose ghosts the markings)
TOL = 22.0  # mean |difference| per channel (0-255) under which two views agree


_OBJ: dict = {}


CANOPY_M = 1.2  # a column of vegetation points (classes 3-5) whose lowest stands this far above the terrain is a crown:
                # sight lines pass under it, and a panorama pixel the segmentation calls vegetation whose sight line
                # passes under one is a trunk (aerial lidar has no trunks under the crowns), not ground (canopy_under)
TRUNK_R = 0.5  # m: ground within this of a crown counts as under it (kept even where it shows vegetation)
TREETOP_WIN, TREETOP_R = 4.0, 1.5  # m: treetops are the highest crown point within TREETOP_WIN; trunks within TREETOP_R
VIS_STEP = 0.1  # m between samples along a sight line (a fixed count of samples skipped fences and posts far out)


def objects(area, res=0.25):
    """Lidar objects as columns from their lowest to their highest point (>= 0.4 m above the terrain), and building
    footprints as solid columns. A sight line is blocked only where it passes through a column, so the panoramas see
    the ground under tree crowns (the crown base is 2-4 m up, the cameras 2.5 m).
    Objects are every point class but ground, plus ground (class 2) points standing >= 0.4 m above the terrain: the
    terrain drops raised narrow features (p3d.area.raised_cells: wall tops, parapets, terrace edges), and their class 2
    points hid the ground behind them in no other way (Titov trg: a car park wall's coping painted as ground).
    A cell needs 2 points, or 1 next to another object cell, and gaps of one cell between object cells are closed:
    aerial lidar hits fences, railings and thin walls sparsely, and the ground behind every gap was painted with the
    fence (radial streaks)."""
    if "top" not in _OBJ:
        from scipy.ndimage import binary_closing, maximum_filter, minimum_filter

        L = area.lidar
        lo, hi = area.lo - 30, area.hi + 30
        shape = (np.ceil((hi - lo) / res).astype(int) + 1)[::-1]
        ij = ((L["xyz"][:, :2] - lo) / res).astype(int)
        k = (ij[:, 0] >= 0) & (ij[:, 1] >= 0) & (ij[:, 0] < shape[1]) & (ij[:, 1] < shape[0])
        ij, zz, cls = ij[k], L["xyz"][k, 2], L["cls"][k]
        ground = area.terrain(lo + (ij + 0.5) * res)
        up = zz - ground > 0.4  # class 2 too: only where it stands above the terrain (dropped raised features)
        ij, zz, cls = ij[up], zz[up].astype(np.float32), cls[up]
        # crowns: vegetation points (classes 3-5) only, a cell with >= 2 of them spanning >= 0.8 m (not a wire)
        vg = (cls >= 3) & (cls <= 5)
        vtop = np.full(shape, -1e9, np.float32)
        vbot = np.full(shape, 1e9, np.float32)
        vcnt = np.zeros(shape, np.int32)
        np.maximum.at(vtop, (ij[vg, 1], ij[vg, 0]), zz[vg])
        np.minimum.at(vbot, (ij[vg, 1], ij[vg, 0]), zz[vg])
        np.add.at(vcnt, (ij[vg, 1], ij[vg, 0]), 1)
        top = np.full(shape, -1e9, np.float32)
        bot = np.full(shape, 1e9, np.float32)
        cnt = np.zeros(shape, np.int32)
        np.maximum.at(top, (ij[:, 1], ij[:, 0]), zz)
        np.minimum.at(bot, (ij[:, 1], ij[:, 0]), zz)
        np.add.at(cnt, (ij[:, 1], ij[:, 0]), 1)
        any_ = cnt >= 1
        nb = cv2.filter2D(any_.astype(np.float32), -1, np.ones((3, 3), np.float32), borderType=cv2.BORDER_CONSTANT)
        keep = (cnt >= 2) | (any_ & (nb >= 2))  # a lone point is noise; one next to another object is a sparse object
        closed = binary_closing(keep, np.ones((3, 3), bool)) & ~keep  # one-cell gaps between object cells
        t_n = maximum_filter(np.where(keep, top, -1e9), size=3)
        b_n = minimum_filter(np.where(keep, bot, 1e9), size=3)
        top = np.where(keep, top, np.where(closed, t_n, -1e9)).astype(np.float32)
        bot = np.where(keep, bot, np.where(closed, b_n, 1e9)).astype(np.float32)
        tz = area.terrain(lo + (np.dstack(np.meshgrid(np.arange(shape[1]), np.arange(shape[0]))) + 0.5) * res).astype(np.float32)
        crown = (vcnt >= 2) & (vtop - vbot >= 0.8) & (vbot - tz >= CANOPY_M)
        # a trunk stands under a crown, and the photo shows it (labelled vegetation) along sight lines that pass under
        # the crown; projected, it lands on the ground beyond, as a radial streak. So vegetation seen through a sight
        # line that passed under a crown, at ground that is itself not under a crown (dilated TRUNK_R), is a trunk;
        # the lawn under the crowns stays (treating every crown-crossing sight line as a trunk took it too, and the
        # orthophoto then showed the crowns; only treetop discs missed big, flat-topped trees)
        canopy = crown
        bot_c = vbot
        rr = int(np.ceil(TRUNK_R / res))
        yy, xx = np.mgrid[-rr:rr + 1, -rr:rr + 1]
        disc = ((xx * xx + yy * yy) * res * res <= TRUNK_R * TRUNK_R).astype(np.uint8)
        under_crown = cv2.dilate(crown.astype(np.uint8), disc) > 0
        # ... except near a treetop (a crown's highest point over TREETOP_WIN, >= 3 m): sight lines within TREETOP_R of
        # one pass the trunk whatever they land on (trunks of street trees stand on footways under their crowns)
        ht = np.where(crown, vtop - tz, -1e9)
        w = int(round(TREETOP_WIN / res)) | 1
        peak = crown & (ht >= 3.0) & (ht >= maximum_filter(ht, size=w))
        rt = int(np.ceil(TREETOP_R / res))
        yy, xx = np.mgrid[-rt:rt + 1, -rt:rt + 1]
        tdisc = ((xx * xx + yy * yy) * res * res <= TREETOP_R * TREETOP_R).astype(np.uint8)
        trunk = cv2.dilate(peak.astype(np.uint8), tdisc) > 0
        solid = np.zeros(shape, np.uint8)
        for b in area.buildings:
            ring = ((np.asarray(b["ring"], float) - lo) / res).round().astype(np.int32)
            cv2.fillPoly(solid, [ring], 1)
        top[solid > 0], bot[solid > 0] = 1e9, -1e9
        canopy &= solid == 0
        _OBJ.update(top=top, bot=bot, lo=lo, res=res, canopy=canopy, under_crown=under_crown, trunk=trunk, cbot=np.where(canopy, bot_c, -1e9).astype(np.float32))
    return _OBJ


def _ray_samples(cam, P, step):
    d = np.linalg.norm(P[..., :2] - cam[:2], axis=-1)
    n = max(8, int(np.ceil(float(d.max()) / step)))
    return np.linspace(0.5 / n, 1 - 0.5 / n, n)


def visible(cam, P, steps=None, margin=0.2, step=VIS_STEP):
    """False where the sight line from cam to P passes through an object column (objects). Sampled every `step` m
    of the longest sight line (`steps` overrides the count)."""
    o = _OBJ
    top, bot, lo, res = o["top"], o["bot"], o["lo"], o["res"]
    vis = np.ones(P.shape[:-1], bool)
    fs = np.linspace(0.03, 0.97, steps) if steps else _ray_samples(cam, P, step)
    for f in fs:
        q = cam + f * (P - cam)
        c = ((q[..., 0] - lo[0]) / res).astype(int)
        r = ((q[..., 1] - lo[1]) / res).astype(int)
        inside = (c >= 0) & (r >= 0) & (c < top.shape[1]) & (r < top.shape[0])
        t = np.full(vis.shape, -1e9, np.float32)
        bt = np.full(vis.shape, 1e9, np.float32)
        t[inside], bt[inside] = top[r[inside], c[inside]], bot[r[inside], c[inside]]
        vis &= ~((q[..., 2] < t + margin) & (q[..., 2] > bt - margin))
    return vis


def sight(cam, P, margin=0.2, step=VIS_STEP, skip=0.3):
    """visible() and canopy_under() in one march: samples every `step` m out from the camera, each sight line only as
    far as its own ground point. Returns (visible, under a canopy) as flat-shaped boolean arrays of P.shape[:-1]."""
    o = _OBJ
    top, bot, cb, lo, res = o["top"], o["bot"], o["cbot"], o["lo"], o["res"]
    shp = P.shape[:-1]
    Pf = P.reshape(-1, 3).astype(np.float64)
    v = Pf - cam
    d = np.linalg.norm(v[:, :2], axis=1)
    vis = np.ones(len(Pf), bool)
    under = np.zeros(len(Pf), bool)
    near_trunk = np.zeros(len(Pf), bool)
    tr = o["trunk"]
    idx = np.arange(len(Pf))
    s = 0.5  # not the first 0.5 m: the camera's own cell (its car, a crown hanging over it)
    H, W = top.shape
    while len(idx):
        keep = d[idx] > s
        idx = idx[keep]
        if not len(idx):
            break
        f = s / d[idx]
        q = cam + f[:, None] * v[idx]
        c = ((q[:, 0] - lo[0]) / res).astype(np.int64)
        r = ((q[:, 1] - lo[1]) / res).astype(np.int64)
        ins = (c >= 0) & (r >= 0) & (c < W) & (r < H)
        ci, ri = np.where(ins, c, 0), np.where(ins, r, 0)
        t = np.where(ins, top[ri, ci], -1e9)
        bt = np.where(ins, bot[ri, ci], 1e9)
        vis[idx] &= ~((q[:, 2] < t + margin) & (q[:, 2] > bt - margin))
        live = d[idx] - s > skip
        below = live & (q[:, 2] < np.where(ins, cb[ri, ci], -1e9))
        under[idx] |= below
        near_trunk[idx] |= below & np.where(ins, tr[ri, ci], False)
        s += step
    uc = o["under_crown"]
    c = ((Pf[:, 0] - lo[0]) / res).astype(np.int64)
    r = ((Pf[:, 1] - lo[1]) / res).astype(np.int64)
    ins = (c >= 0) & (r >= 0) & (c < W) & (r < H)
    at = np.zeros(len(Pf), bool)
    at[ins] = uc[r[ins], c[ins]]
    under = (under & ~at) | near_trunk
    return vis.reshape(shp), under.reshape(shp)


def canopy_under(cam, P, step=VIS_STEP, skip=0.3):
    """True where the sight line from cam to P passes under a canopy (objects: crowns standing >= CANOPY_M above the
    terrain) before its last `skip` m. A panorama pixel there that shows vegetation can be the tree's trunk."""
    o = _OBJ
    cb, lo, res = o["cbot"], o["lo"], o["res"]
    out = np.zeros(P.shape[:-1], bool)
    d = np.linalg.norm(P[..., :2] - cam[:2], axis=-1)
    for f in _ray_samples(cam, P, step):
        live = (1 - f) * d > skip
        q = cam + f * (P - cam)
        c = ((q[..., 0] - lo[0]) / res).astype(int)
        r = ((q[..., 1] - lo[1]) / res).astype(int)
        inside = live & (c >= 0) & (r >= 0) & (c < cb.shape[1]) & (r < cb.shape[0])
        b = np.full(out.shape, -1e9, np.float32)
        b[inside] = cb[r[inside], c[inside]]
        out |= q[..., 2] < b
    return out


class Grid:
    def __init__(self, F, a0, a1, b0, b1, px):
        self.F, self.a0, self.b0, self.px = F, a0, b0, px
        self.W, self.H = int(round((a1 - a0) / px)), int(round((b1 - b0) / px))

    def window(self, ab, r):
        """Index window (r0, r1, c0, c1) of the square of half-size r around frame point ab."""
        c0 = max(0, int((ab[0] - r - self.a0) / self.px))
        c1 = min(self.W, int((ab[0] + r - self.a0) / self.px) + 1)
        r0 = max(0, int((ab[1] - r - self.b0) / self.px))
        r1 = min(self.H, int((ab[1] + r - self.b0) / self.px) + 1)
        return r0, r1, c0, c1

    def xy(self, r0, r1, c0, c1):
        return frame_grid(self.F, self.a0 + c0 * self.px, self.a0 + c1 * self.px,
                          self.b0 + r0 * self.px, self.b0 + r1 * self.px, self.px)[: r1 - r0, : c1 - c0]


_S: dict = {}


def _project(pid):
    area, G, far, cache = _S["area"], _S["G"], _S["far"], _S["cache"]
    f = cache / f"{pid}.json"
    if f.exists():
        return json.loads(f.read_text())
    p = area.panos[pid]
    ab = G.F.to_frame(np.asarray(p.centre, float)[None])[0, :2]
    r0, r1, c0, c1 = G.window(ab, far)
    if r1 <= r0 or c1 <= c0:
        meta = {"pid": pid, "empty": True}
        f.write_text(json.dumps(meta))
        return meta
    xy = G.xy(r0, r1, c0, c1)
    z = area.terrain(xy)
    P = np.dstack([xy, z])
    r = np.linalg.norm(xy - p.centre[:2], axis=-1).astype(np.float32)
    ok = (r > NEAR) & (r < far) & ~_S["bmask"][r0:r1, c0:c1]
    hd = _S["heading"].get(pid)
    if hd is not None:  # the camera car: Google's heading is the car's direction of travel
        fwd = np.array([np.sin(np.radians(hd)), np.cos(np.radians(hd))])
        rel = xy - p.centre[:2]
        lon, lat = rel @ fwd, rel @ np.array([fwd[1], -fwd[0]])
        ok &= ~((np.abs(lat) < CAR[0]) & (np.abs(lon) < CAR[1]))
    vis = visible(np.asarray(p.centre, float), P).astype(np.uint8)
    k = max(3, int(0.3 / G.px) | 1)
    vis = cv2.morphologyEx(cv2.morphologyEx(vis, cv2.MORPH_OPEN, np.ones((k, k), np.uint8)), cv2.MORPH_CLOSE,
                           np.ones((k, k), np.uint8))
    ok &= vis > 0
    warp = pano_align(area, p)
    sxy = warp(xy)
    rgb = _sample_pano(p, p.image(), np.dstack([sxy, area.terrain(sxy)]))
    ok &= rgb.max(axis=-1) > 3  # Unfetched tiles in partial captures are black.
    rgb[~ok] = 0
    rr = np.where(ok, r, np.inf).astype(np.float16)
    np.save(cache / f"{pid}_rgb.npy", rgb)
    np.save(cache / f"{pid}_r.npy", rr)
    meta = {"pid": pid, "win": [r0, r1, c0, c1], "seen": int(ok.sum())}
    f.write_text(json.dumps(meta))
    return meta


def _load(cache, m):
    return (np.load(cache / f"{m['pid']}_rgb.npy", mmap_mode="r"), np.load(cache / f"{m['pid']}_r.npy", mmap_mode="r"))


def balance(cache, metas, G, rounds=2, step=8):
    """Per-panorama colour gains against the consensus, on a coarse grid (every `step` px)."""
    gains = {m["pid"]: np.ones(3, np.float32) for m in metas}
    Hc, Wc = (G.H + step - 1) // step, (G.W + step - 1) // step
    coarse = {}
    for m in metas:
        rgb, rr = _load(cache, m)
        r0, r1, c0, c1 = m["win"]
        sl = (slice((step - r0 % step) % step, None, step), slice((step - c0 % step) % step, None, step))
        c, v = rgb[sl].astype(np.float32), np.isfinite(rr[sl].astype(np.float32))
        rows = (r0 + sl[0].start) // step + np.arange(c.shape[0])
        cols = (c0 + sl[1].start) // step + np.arange(c.shape[1])
        coarse[m["pid"]] = (rows, cols, c, v)
    for _ in range(rounds):
        acc = np.zeros((Hc, Wc, 3), np.float32)
        cnt = np.zeros((Hc, Wc), np.float32)
        for pid, (rows, cols, c, v) in coarse.items():
            acc[np.ix_(rows, cols)] += c * gains[pid] * v[..., None]
            cnt[np.ix_(rows, cols)] += v
        for pid, (rows, cols, c, v) in coarse.items():
            a, n = acc[np.ix_(rows, cols)], cnt[np.ix_(rows, cols)]
            mine = c * gains[pid]
            others = (a - mine * v[..., None]) / np.maximum(n - v, 1)[..., None]
            use = v & (n - v >= 2) & (mine.mean(-1) > 20) & (others.mean(-1) > 20)
            use &= np.abs(mine - others).mean(-1) < 40  # not where this view sees a car or a shadow the others don't
            if use.sum() < 200:
                continue
            g = np.median(others[use] / np.maximum(mine[use], 1), axis=0)
            gains[pid] = np.clip(gains[pid] * g, 0.5, 2.0).astype(np.float32)
    return gains


def _fuse_tile(args):
    (r0, r1, c0, c1) = args
    cache, metas, gains = _S["cache"], _S["metas"], _S["gains"]
    h, w = r1 - r0, c1 - c0
    C, R = [], []
    for m in metas:
        mr0, mr1, mc0, mc1 = m["win"]
        lo_r, hi_r, lo_c, hi_c = max(r0, mr0), min(r1, mr1), max(c0, mc0), min(c1, mc1)
        if hi_r <= lo_r or hi_c <= lo_c:
            continue
        rgb, rr = _load(cache, m)
        sub_r = rr[lo_r - mr0:hi_r - mr0, lo_c - mc0:hi_c - mc0].astype(np.float32)
        if not np.isfinite(sub_r).any():
            continue
        c = np.zeros((h, w, 3), np.float32)
        r = np.full((h, w), np.inf, np.float32)
        c[lo_r - r0:hi_r - r0, lo_c - c0:hi_c - c0] = rgb[lo_r - mr0:hi_r - mr0, lo_c - mc0:hi_c - mc0] * gains[m["pid"]]
        r[lo_r - r0:hi_r - r0, lo_c - c0:hi_c - c0] = sub_r
        C.append(c)
        R.append(r)
    out = np.zeros((h, w, 3), np.uint8)
    views = np.zeros((h, w), np.uint8)
    spread = np.zeros((h, w), np.float32)
    if not C:
        return args, out, views, spread
    C, R = np.stack(C), np.stack(R)
    n = min(K, len(C))
    idx = np.argsort(R, axis=0)[:n]
    Rk = np.take_along_axis(R, idx, 0)
    Ck = np.take_along_axis(C, idx[..., None], 0)
    valid = np.isfinite(Rk)
    views = valid.sum(0).astype(np.uint8)
    wgt = np.where(valid, np.exp(-(np.where(valid, Rk, 0) - Rk[0]) / TAU), 0).astype(np.float32)
    D = np.abs(Ck[:, None] - Ck[None]).mean(-1)  # (n, n, h, w)
    cost = (D * wgt[None]).sum(1)
    cost = np.where(valid, cost, np.inf)
    med = np.argmin(cost, 0)
    Dm = np.take_along_axis(D, med[None, None], 0)[0]  # (n, h, w): distance of each view to the medoid
    agree = valid & (Dm < TOL)
    wa = wgt * agree
    s = wa.sum(0)
    fused = (Ck * wa[..., None]).sum(0) / np.maximum(s, 1e-6)[..., None]
    out = np.clip(np.where((s > 0)[..., None], fused, 0), 0, 255).astype(np.uint8)
    spread = np.where(views > 1, (Dm * wgt).sum(0) / np.maximum(wgt.sum(0), 1e-6), 0)
    return args, out, views, spread


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("--px", type=float, default=0.025)
    ap.add_argument("--far", type=float, default=12.0)  # beyond ~12 m the ground is seen too flat: stretched, smeared, pose errors x r^2
    ap.add_argument("--context", type=float, default=5.0)
    ap.add_argument("--tile", type=float, default=20.0)
    a = ap.parse_args(argv)
    mod = importlib.import_module(f"models.{a.model}")
    area = Area(ROOT / mod.AREA)
    render(area, mod.FRAME, mod.EXTENT, ROOT / "out" / "groundview" / area.dir.name,
           px=a.px, far=a.far, context=a.context, tile=a.tile)


def render(area, F, extent, out, *, px, far, context, tile):
    """Render a ground mosaic in an explicit frame. Run one area per process."""
    A0, A1, B0, B1 = extent
    G = Grid(F, A0 - context, A1 + context, B0 - context, B1 + context, px)
    cache = out / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    stamp = cache / "settings.json"
    settings = {"px": px, "far": far, "near": NEAR, "grid": [G.a0, G.b0, G.W, G.H], "vis": "columns-v3", "car": list(CAR)}
    if not stamp.exists() or json.loads(stamp.read_text()) != settings:
        for f in cache.glob("*"):
            f.unlink()
        stamp.write_text(json.dumps(settings))
    # building footprints on the grid
    bm = np.zeros((G.H, G.W), bool)
    rows = np.arange(G.H)
    for b in area.buildings:
        ring = F.to_frame(np.c_[np.asarray(b["ring"], float), np.zeros(len(b["ring"]))])[:, :2]
        lo, hi = ring.min(0), ring.max(0)
        rr0, rr1, cc0, cc1 = G.window((lo + hi) / 2, float(np.max(hi - lo)) / 2 + 1)
        if rr1 <= rr0 or cc1 <= cc0:
            continue
        aa, bb = np.meshgrid(G.a0 + (np.arange(cc0, cc1) + 0.5) * G.px, G.b0 + (rows[rr0:rr1] + 0.5) * G.px)
        inside = MplPath(ring).contains_points(np.c_[aa.ravel(), bb.ravel()]).reshape(aa.shape)
        bm[rr0:rr1, cc0:cc1] |= inside
    objects(area)  # build once before forking
    meta = json.loads((area.dir / "panoramas.json").read_text())
    heading = {m["pano_id"]: float(m["heading"]) for m in meta if "heading" in m}
    _S.update(area=area, G=G, far=far, cache=cache, bmask=bm, heading=heading)
    pids = sorted(area.panos)
    print(f"grid {G.W} x {G.H} px at {px * 100:.1f} cm, {len(pids)} panoramas, {jobs()} workers")
    if jobs() > 1:
        with get_context("fork").Pool(jobs()) as pool:
            metas = pool.map(_project, pids, chunksize=1)
    else:
        metas = [_project(p) for p in pids]
    metas = [m for m in metas if not m.get("empty") and m.get("seen", 0) > 0]
    print(len(metas), "panoramas see the ground of the extent")
    gains = balance(cache, metas, G)
    (out / "gains.json").write_text(json.dumps({k: [round(float(x), 3) for x in v] for k, v in gains.items()}, indent=0))
    _S.update(metas=metas, gains=gains)
    tpx = int(round(10.0 / px))  # fuse in 10 m blocks
    blocks = [(r, min(r + tpx, G.H), cc, min(cc + tpx, G.W)) for r in range(0, G.H, tpx) for cc in range(0, G.W, tpx)]
    img = np.zeros((G.H, G.W, 3), np.uint8)
    views = np.zeros((G.H, G.W), np.uint8)
    spread = np.zeros((G.H, G.W), np.float32)
    if jobs() > 1:
        with get_context("fork").Pool(jobs()) as pool:
            res = pool.map(_fuse_tile, blocks, chunksize=1)
    else:
        res = [_fuse_tile(b) for b in blocks]
    for (r0, r1, c0, c1), o, v, s in res:
        img[r0:r1, c0:c1], views[r0:r1, c0:c1], spread[r0:r1, c0:c1] = o, v, s
    Image.fromarray(img).save(out / "groundview.jpg", quality=90)
    Image.fromarray(np.clip(views.astype(np.float32) * 32, 0, 255).astype(np.uint8)).save(out / "views.png")
    Image.fromarray(np.clip(spread * 4, 0, 255).astype(np.uint8)).save(out / "spread.png")
    GS.EXTENT_FRAME = (A0, A1, B0, B1)
    small = Image.fromarray(img).resize((G.W // 4, G.H // 4), Image.LANCZOS)
    grid_overlay(small, G.a0, G.b0, px * 4, every=5.0).save(out / "overview.jpg", quality=90)
    tiles = out / "tiles"
    tiles.mkdir(exist_ok=True)
    tp = int(round(tile / px))
    for r in range(0, G.H, tp):
        for cc in range(0, G.W, tp):
            crop = img[r:r + tp, cc:cc + tp]
            if (crop.sum(-1) > 0).mean() < 0.05:
                continue
            ta, tb = G.a0 + cc * px, G.b0 + r * px
            grid_overlay(Image.fromarray(crop), ta, tb, px).save(tiles / f"{ta:+.0f}_{tb:+.0f}.jpg", quality=88)
    seen = (views > 0).mean()
    median = np.median(views[views > 0]) if seen else 0
    print(f"seen {seen:.0%} of the grid, median views {median:.0f}; {out}")


if __name__ == "__main__":
    main()
