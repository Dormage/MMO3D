"""Hands-on editor for the panorama ground view: you decide which panorama paints which ground, and fix their poses.

    uv run python -m tools.groundedit <model> [--serve 8768] [--px 0.04] [--far 22]    the editor (local page)
    uv run python -m tools.groundedit <model> --render [--px 0.025]                    full resolution from your edits
    uv run python -m tools.groundedit <model> --fitposes [ids] [--accept-beyond [M]]   poses to the lidar intensity

Poses start from the job's alignment.json, else from Google's (p3d.area.Area.google_poses: heading less the EPSG:3794
grid convergence, tilt and roll), then the pose file. --fitposes keeps a fit only if it lowers the cost, moves the
camera < 1.2 m and every nudge stays within 4 optimiser units (made for refined poses); --accept-beyond [M] (default
2.5 m) also keeps fits that lower the cost by >= 0.01 and move < M m, beyond the 4-unit test (Google seeds are often
further off): they are marked in control.json (pose_fit.beyond_limits) and posefit_lidar.json; follow with a --bundle
round and list them in the notes. Every fit (--fitposes, --bundle, --warp) holds the camera's effective height above
the lidar ground at its rig height (RIG_H; a start that is off is set back onto it first); --misalign and --heights
list the heights and fail G1 on any camera more than RIG_TOL off. Layers drawn over the ground view (toggles on the page) and into the photos: kerbs,
markings, surfaces (coloured by kind: stone, asphalt, grass, ...), stone lines (bands, sett lines, drain channels at their
width), structures (steps, walls, retaining walls, plinths, raised beds) and furniture, each from the model's own LAYERS
when it has the file, else its base layer (tools.common.layer_dirs); names show when zoomed in.

Every panorama is projected onto the lidar terrain on its own (same rules as tools.groundview: not inside
buildings, not where its sight line hits a lidar object (every class, ground points standing on raised features too,
sparse fences closed), not where it shows vegetation through a sight line under a crown (a trunk), not edge-on (GRAZE),
not under the camera car, NEAR..far metres) and sent to the page as one image. A panorama standing on a step (on_step:
its position is wrong) is left out. --render also counts raised ground near the camera's height as farther (graze) and
drops a view that agrees with no other where two others agree (photo-consistency, CONS_*). The page stacks them on the GPU: per spot the panorama with the smallest
    distance x (1 + bias)        (minus a lot where you painted "prefer", never where you painted "exclude")
wins, so what you see is exactly what --render writes, at full resolution. Per panorama you can switch it off, cap
its distance, bias it, change its brightness and nudge its pose (turn, tilt forward/sideways, height, shift),
checking the photo with the lidar kerbs and markings drawn into it. Edits are saved as you go to
out/groundview/<area>/control.json; --render writes out/groundview/<area>/edit/ (groundview.jpg, overview.jpg,
winner.png, tiles/). Street View imagery: the page is served on 127.0.0.1 only, never publish it.
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")  # forked worker pools after a threaded BLAS call in the parent can deadlock
import argparse
import hashlib
import importlib
import io
import json
import subprocess
import sys
import threading
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from multiprocessing import get_context
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import cv2

cv2.setNumThreads(1)
import numpy as np
from PIL import Image, ImageDraw

from p3d.area import Area
from p3d.data import WARP_N, Pano, apply_warp, warp_basis
from tools.common import ROOT, jobs
import tools.groundsheets as GS
from tools.groundsheets import _sample_pano, grid_overlay, ortho_tile, pano_align
from tools.groundview import CAR, Grid, objects, sight

# Google fills the ground under its own car from the other frames of the drive, usually well, so the ground right
# under the camera is used too; where that fill is a blur or the car shows, car_masks finds it (it differs from what
# the other panoramas show there) and masks it.
NEAR = 0.3
# ... except in Google's older captures: there the ground under the camera is a patch taken from another frame of the
# drive, displaced ~2 m back along the track (Titov trg, 2013-08: manhole covers doubled 2.0-2.2 m apart along the lane,
# the copy within ~2 m of the camera; single views and the next panoramas agree on the other one). Panoramas dated
# before NEAR_OLD_BEFORE use no ground within NEAR_OLD m (a panorama's own control "min_r" overrides both).
NEAR_OLD, NEAR_OLD_BEFORE = 3.5, "2017"

# layers drawn over the ground view and into the photos (map_layers): each from the model's own LAYERS when it has
# that file, else from its base layer; set by Editor from the model file
LAYERS = None
KERB_LAYERS = None
# --fitposes acceptance: max camera move (m), max optimiser units per nudge, min cost gain; beyond: --accept-beyond
FIT_LIMITS = {"move_m": 1.2, "units": 4.0, "gain": 0.005, "beyond_m": None, "beyond_gain": 0.01}
# G1 (build-ground skill) is judged on the reliable tiles of --misalign: phase-correlation response >= RELIABLE_RESP.
# On periodic paving (old-town slabs in ~0.4 m courses) panoramas of different days show the joints dark in one and
# light in another, and low-response tiles lock onto the wrong joint (Titov trg: response >= 0.3 tiles median 6-9 cm,
# all tiles p90 57-67 cm with shifts flipping direction 3 m apart in one pair). At least RELIABLE_MIN tiles and
# RELIABLE_SHARE of all must be reliable, and the ground view is checked by eye for doubled joints / edges.
RELIABLE_RESP, RELIABLE_MIN, RELIABLE_SHARE = 0.3, 40, 0.3
# Rig height: a camera too high projects the ground too far out (0.7 m too high at 2.5 m: 28 %, 2.8 m at 10 m), and the
# nearest-camera rule then paints that stretched ground right round the camera (Titov trg, Dec 2026: Google seeds off
# by metres, --fitposes / --bundle traded the xy error for height and left cameras 1.5-4.2 m above the ground). Pair
# agreement hardly sees a common scale error, so the height is held by a prior: the effective camera height
# (eff_height: what the pose AND the warp do to the ground's scale) above the median lidar ground in a 2-6 m ring round
# the camera (RIG_RING; the single terrain cell under the camera sits on a step or a fill) stays at the rig height.
# RIG_H: Google's car, measured on nw-street (67 refined panoramas of 2024-09: median 2.48, p10-p90 2.41-2.53, all
# within 0.15 m). Another rig (a trekker backpack, a tripod) only where the data say so: control "rig_h" per date set
# ({"2014-04": 2.3}) or per panorama (panos.<id>.rig_h). The fits hold it with RIG_SIGMA; G1 fails on any panorama
# whose effective height is more than RIG_TOL off its rig height (--misalign / --heights).
RIG_H, RIG_SIGMA, RIG_TOL, RIG_RING = 2.48, 0.04, 0.15, (2.0, 6.0)
# The ground the camera car stands on: Google's car cannot stand on a step. The class 2 points within FOOT_R of the camera
# are the car's own ground; where the ring mixes levels (p10-p90 over RING_MIXED) and the foot is flat (p10-p90 within
# FOOT_FLAT, >= FOOT_N points) the foot is the height reference instead of the ring (a ring that takes in a car park
# above a wall, or a sunken lane, put the camera 0.5 m off; Titov trg 1aS6XM, w2Qn68). nw-street's rings (0.18-0.33)
# keep the ring, on which RIG_H was measured. A panorama whose foot ground is more than FOOT_SHARE more than FOOT_TOL off its rig
# height stands on a step: its position is wrong (Titov trg LbITwvoa: on the line of a 1 m wall, the wall's face painted
# over the car park above it). --misalign / --heights fail G1 on it and the ground view leaves it out (control
# panos.<id>.step_ok keeps it). nw-street: none.
FOOT_R, FOOT_FLAT, FOOT_N, FOOT_TOL, FOOT_SHARE, RING_MIXED = 1.5, 0.15, 20, 0.3, 0.2, 0.4
RIG_FIT_W = 0.003  # --fitposes: cost per (height error / RIG_SIGMA)^2 (the cost is 1 - R^2; fits gain 0.005-0.05)
RIG_BUNDLE_K = 0.25  # --bundle / --warp: (height error / RIG_SIGMA)^2 x this, against tile shifts in m^2 (1 sigma ~ 10 tiles 16 cm off)
POSE_KEYS = ("yaw", "tilt_fwd", "tilt_side", "dz", "da", "db")  # degrees, degrees, degrees, metres, metres, metres
PREFER = 100.0  # metres taken off the distance where "prefer" is painted
# Sharpness: per spot and panorama, how sharp the projection is: the fine detail (Laplacian energy of the log
# brightness) relative to the same at twice the scale, over ~25 cm, on a 4 cm grid. A ratio, so it does not care how
# much contrast the ground has or whether it is in sun or shadow (panoramas of different days differ in shadows), only
# how blurred it is: distance, motion, focus, compression. Stored in the projection's alpha (1..255, 0 = not seen)
# between SHARP_LO and SHARP_HI. auto_balance turns it into one number per panorama ("quality": how much sharper or
# blurrier it is than the others where they see the same ground, distance taken out), and the winner is the smallest
#   distance x (1 + bias) - sharp_k x quality
# (per panorama, not per spot: per spot it followed the shadows of panoramas taken on different days in blobs).
SHARP_LO, SHARP_HI = 0.3, 2.8
SHARP_K = 30.0  # metres of distance one unit of panorama quality is worth (control "sharp_k"); auto_balance sets it
                # from how fast sharpness falls with distance, so a blurrier panorama counts as if it were that much farther
# Grazing views. A ground point h m below the camera seen from r m: a pose error moves it by ~ r / h times the error
# (height) or r^2 / h (angle), so the distance a view counts with is r x max(1, RIG_H / h) (capped at GRAZE_MAX): ground
# raised towards the camera's height (a car park above a wall the camera stands under) counts as that much farther,
# and a camera that stands on it wins. Not used at all: h < GRAZE_H or h / r < GRAZE_TAN (edge-on; 2.9 deg, 50 m on
# flat ground).
GRAZE_H, GRAZE_TAN, GRAZE_MAX = 0.3, 0.05, 6.0
SEG_GROW = 4  # px of the 2048-wide label image (0.7 deg) the obstruction labels are grown by (was 2: car edges showed)
# Photo-consistency: the ground looks the same from every camera, anything standing on it (a trunk, a fence, a car body,
# a wall face) projects differently from each. Per 10 cm cell the up to NS best views are compared (blurred over
# CONS_SIGMA, log colour, after the balance); a view that agrees (mean |d log| < CONS_TOL) with no other while two others
# agree with each other counts CONS_M m farther. Off by default (control "consensus": metres switches it on): on
# nw-street it followed the shadows of different capture days and broke the road into patches (round 8); Titov trg
# uses 8 (0.5 % of the first choices change, trunk / fence / car-body remnants).
CONS_SIGMA, CONS_TOL, CONS_M = 0.25, 0.16, 0.0
SIGHT_MOVE = 0.5  # m: a nudge that moves the camera farther than this gets its own sight lines (Editor.base)


def sharpness(rgb, ok, px, scale=0.04, sigma=0.25):
    """Sharpness per pixel (see SHARP_LO), measured on a `scale` m grid whatever px is, so the preview and the full
    render agree."""
    H, W = ok.shape
    g = np.log(cv2.cvtColor(np.ascontiguousarray(rgb), cv2.COLOR_RGB2GRAY).astype(np.float32) + 8.0)
    okf = ok.astype(np.float32)
    f = px / scale
    if abs(f - 1) > 1e-3:
        size = (max(1, int(round(W * f))), max(1, int(round(H * f))))
        g = cv2.resize(g, size, interpolation=cv2.INTER_AREA)
        okf = cv2.resize(okf, size, interpolation=cv2.INTER_AREA)
    norm = np.maximum(cv2.GaussianBlur(okf, (0, 0), sigma / scale), 1e-3)

    def energy(x):
        lap = cv2.Laplacian(x, cv2.CV_32F, ksize=3)
        return cv2.GaussianBlur(lap * lap * okf, (0, 0), sigma / scale) / norm

    S = 0.5 * np.log((energy(g) + 1e-6) / (energy(cv2.GaussianBlur(g, (0, 0), 1.2)) + 1e-6))
    if S.shape != (H, W):
        S = cv2.resize(S, (W, H), interpolation=cv2.INTER_LINEAR)
    return S
# The ground height each pixel is projected at. Lidar ground heights per 25 cm cell scatter by ~2.5 cm (up to 12 cm):
# a height error dz moves a pixel seen from r metres away by dz * r / camera height (x3 at 8 m), so the raw grid makes
# straight lines wobble. An edge-preserving (bilateral) smoothing averages the scatter but keeps kerb steps.
# Edge-preserving smoothing keeps the kerb steps where the 25 cm grid puts them: as a staircase, so kerb edges seen from
# far still zigzag. "straight" also smooths ALONG the height contours (kerb lines), on a 8 cm grid: the staircase
# becomes a straight step at its mean position.
TERRAIN = {"raw": None, "smooth": (1.0, 0.04), "smoother": (2.0, 0.05), "smoothest": (3.0, 0.07), "straight": "straight"}
DEFAULT_TERRAIN = "straight"


def straight_terrain(T, up=3, along=1.2, step=0.08):
    """Lidar ground heights denoised (bilateral) and then averaged along the local contour direction (structure
    tensor), following the contour as it curves, +-`along` m with Gaussian weights. Across a kerb nothing is
    averaged, along it the 25 cm staircase is. Returns the grid at T.cell / up."""
    from scipy.ndimage import gaussian_filter, map_coordinates

    z = T.z.astype(np.float32)
    for _ in range(2):
        z = cv2.bilateralFilter(z, 13, 0.04, 4.0)
    H, W = z.shape
    rr, cc = np.mgrid[0:H * up, 0:W * up].astype(np.float32) / up
    zu = map_coordinates(z, [rr, cc], order=1, mode="nearest").astype(np.float32)
    cell = T.cell / up
    gs = gaussian_filter(zu, 0.5 / cell)
    gy, gx = np.gradient(gs)
    s = 1.0 / cell
    Jxx, Jxy, Jyy = gaussian_filter(gx * gx, s), gaussian_filter(gx * gy, s), gaussian_filter(gy * gy, s)
    phi = 0.5 * np.arctan2(2 * Jxy, Jxx - Jyy)  # gradient orientation
    tx, ty = -np.sin(phi).astype(np.float32), np.cos(phi).astype(np.float32)  # contour direction (col, row)
    R, Cc = np.mgrid[0:zu.shape[0], 0:zu.shape[1]].astype(np.float32)
    acc = zu.copy()
    wsum = np.ones_like(zu)
    n = int(round(along / step))
    sig = along / 2
    for sgn in (1.0, -1.0):
        r, c = R.copy(), Cc.copy()
        dx, dy = tx * sgn, ty * sgn
        for k in range(1, n + 1):
            r += dy * step / cell
            c += dx * step / cell
            w = np.float32(np.exp(-0.5 * (k * step / sig) ** 2))
            acc += w * map_coordinates(zu, [r, c], order=1, mode="nearest")
            wsum += w
            ntx = map_coordinates(tx, [r, c], order=0, mode="nearest")
            nty = map_coordinates(ty, [r, c], order=0, mode="nearest")
            flip = np.where(ntx * dx + nty * dy < 0, -1.0, 1.0).astype(np.float32)  # orientation has no sign
            dx, dy = ntx * flip, nty * flip
    return acc / wsum


def _rot(axis, deg):
    axis = np.asarray(axis, float) / np.linalg.norm(axis)
    x, y, z = axis
    t = np.radians(deg)
    c, s, C = np.cos(t), np.sin(t), 1 - np.cos(t)
    return np.array([[c + x * x * C, x * y * C - z * s, x * z * C + y * s],
                     [y * x * C + z * s, c + y * y * C, y * z * C - x * s],
                     [z * x * C - y * s, z * y * C + x * s, c + z * z * C]])


def terrain_visible(cam, P, T, step=0.15, lift=0.06, skip=0.5):
    """False where the ground itself is in the way: the sight line from the camera to the ground point P passes
    under the lidar terrain (the straightened grid: the raw one is noisy enough to hide far ground at grazing angles; raised `lift` m for the grass on it) somewhere before the last `skip` m,
    e.g. a raised verge or median strip in front of the lower road behind it (the lidar objects check only sees
    things standing >= 0.4 m above the ground)."""
    P = np.asarray(P, float)
    d = np.linalg.norm(P[..., :2] - cam[:2], axis=-1)
    vis = np.ones(P.shape[:-1], bool)
    n = int(np.ceil(d.max() / step))
    for i in range(1, n):
        f = np.clip(i * step / np.maximum(d, 1e-6), 0, 1)
        near_end = (1 - f) * d < skip
        q = cam + f[..., None] * (P - cam)
        live = vis & ~near_end & (f < 1)
        if not live.any():
            continue
        zt = T(q[live][:, :2])
        # the grass allowance fades out over the last 2 m: there the sight line comes down to the ground it looks at
        # anyway (at 20 m from a camera 2 m up it is only 6 cm above it 0.6 m before), which is not an obstruction
        togo = ((1 - f) * d)[live]
        blocked = q[live][:, 2] < zt + lift * np.minimum(1.0, togo / 2.0)
        idx = np.flatnonzero(live.ravel())
        vis.ravel()[idx[blocked]] = False
    return vis


def _layer_json(name):
    """A layer file: the model's own (LAYERS of the model file) first, else its base layer."""
    for d in (KERB_LAYERS, LAYERS):
        if d is not None and (d / name).exists():
            return json.loads((d / name).read_text())
    return None


def map_layers():
    """Everything the editor draws over the ground view, from the model's layers: kerbs, markings, surface regions
    (type, id), surface lines (stone bands, sett lines, drain channels: type, width), structures (steps, walls, retaining
    walls, plinths, raised beds) and furniture positions. Each part is optional (a layer may not exist yet)."""
    lay = {}
    try:
        K = _layer_json("kerbs.json")
        if K:
            lay["kerbs"] = [k["line"] for k in K.get("kerbs", []) if k.get("line")]
        M = _layer_json("markings.json")
        if M:
            lay["markings"] = [m.get("outline") or m.get("line") for m in M.get("markings", []) if m.get("outline") or m.get("line")]
        S = _layer_json("surfaces.json")
        if S:
            lay["surfaces"] = [{"type": r["type"], "id": r.get("id"), "outline": r["outline"]} for r in S.get("regions", []) if r.get("outline")]
            lay["lines"] = [{"type": l["type"], "id": l.get("id"), "line": l["line"], "w": l.get("width_m")} for l in S.get("lines", []) if l.get("line")]
        T = _layer_json("structures.json")
        if T:
            lay["structures"] = [{"kind": t.get("kind"), "id": t.get("id"), "outline": t.get("outline"), "line": t.get("line"),
                                  "h": t.get("height_m") or t.get("rise_m") or (t.get("risers", 0) * t.get("riser_m", 0) or None),
                                  "built_by": t.get("built_by"), "inferred": bool(t.get("inferred"))} for t in T.get("items", [])]
        F = _layer_json("furniture.json")
        if F:
            lay["furniture"] = [{"kind": f.get("kind"), "id": f.get("id"), "at": f["at"][:2]} for f in F.get("items", [])
                                if isinstance(f.get("at"), list) and len(f["at"]) >= 2]
    except (OSError, KeyError, TypeError, ValueError) as e:
        print("layers for the editor:", e)
    return lay


class Editor:
    def __init__(self, model, px=0.04, far=22.0, context=5.0, *, survey=None, out=None):
        self.model = model
        mod = importlib.import_module(f"models.{model}") if isinstance(model, str) else model
        global LAYERS, KERB_LAYERS
        from tools.common import layer_dirs
        own, base = layer_dirs(mod)
        if own == base and own.name == "layers":  # nw-street models A-C: the editor draws D's kerbs, as it always did
            own = ROOT / "models" / "data" / "layers_d"
        KERB_LAYERS, LAYERS = own, base
        self.area = survey or Area(ROOT / mod.AREA)
        self.F = mod.FRAME
        self.extent = mod.EXTENT
        A0, A1, B0, B1 = mod.EXTENT
        self.G = Grid(self.F, A0 - context, A1 + context, B0 - context, B1 + context, px)
        self.px, self.far = px, far
        self.out = out or ROOT / "out" / "groundview" / self.area.dir.name
        self.cache = self.out / "edit_cache" / f"px{int(round(px * 1000))}_far{far:g}"
        if context != 5.0:
            self.cache = self.cache / f"context{context:g}"
        self.cache.mkdir(parents=True, exist_ok=True)
        self.control_path = self.out / "control.json"
        meta = json.loads((ROOT / mod.AREA / "panoramas.json").read_text())
        self.meta = {m["pano_id"]: m for m in meta}
        checks = ROOT / mod.AREA / "camera_checks.json"
        staged = json.loads(checks.read_text()).get("cameras", {}) if checks.exists() else {}
        self.studio_rigs = {pid: view["rig_h"] for pid, view in staged.items()
                            if view.get("verified") and view.get("height_ok")
                            and isinstance(view.get("rig_h"), (float, int)) and 1.4 <= view["rig_h"] <= 3.2}
        self.panos = self.area.panos
        self.lock = threading.Lock()
        bal = self.out / "balance.json"
        self.bal = json.loads(bal.read_text())["panos"] if bal.exists() else {}
        if self.bal and not isinstance(next(iter(self.bal.values())), dict):
            self.bal = {}  # an older format
        self.sharp_k = json.loads(bal.read_text()).get("sharp_k_auto", SHARP_K) if bal.exists() else SHARP_K
        self.windows = {}
        for pid, p in self.panos.items():
            ab = self.F.to_frame(np.asarray(p.centre, float)[None])[0, :2]
            r0, r1, c0, c1 = self.G.window(ab, far + 0.5)
            if r1 > r0 and c1 > c0:
                self.windows[pid] = (r0, r1, c0, c1)
        self._bmask = None
        self._terrain = {}
        import time
        self.rev = str(int(time.time()))  # in the page's image addresses: a restarted server never serves stale images

    def terrain(self, mode=DEFAULT_TERRAIN):
        """Height function xy -> z for projecting: the lidar grid, raw or bilateral-smoothed (TERRAIN)."""
        T = self.area.terrain
        if TERRAIN.get(mode) is None:
            return T
        if mode == "straight" and mode not in self._terrain:
            from scipy.ndimage import map_coordinates
            f = self.cache.parent / "terrain_straight.npy"
            if f.exists():
                zu = np.load(f)
            else:
                zu = straight_terrain(T)
                tmp = f.with_suffix(".tmp.npy")
                np.save(tmp, zu)
                tmp.replace(f)
            up = zu.shape[0] / T.z.shape[0]

            def fs(xy, z=zu, lo=T.lo, cell=T.cell / round(up)):
                xy = np.asarray(xy, float)
                c, r = (xy[..., 0] - lo[0]) / cell, (xy[..., 1] - lo[1]) / cell
                return map_coordinates(z, [r.ravel(), c.ravel()], order=1, mode="nearest").reshape(xy.shape[:-1])

            self._terrain[mode] = fs
        if mode not in self._terrain:
            from scipy.ndimage import map_coordinates
            sp, sr = TERRAIN[mode]
            k = sp / T.cell
            z = cv2.bilateralFilter(T.z.astype(np.float32), int(2 * round(2 * k) + 1), sr, k)
            z = cv2.bilateralFilter(z, int(2 * round(2 * k) + 1), sr, k)  # twice: noise down, steps still sharp

            def f(xy, z=z, lo=T.lo, cell=T.cell):
                xy = np.asarray(xy, float)
                c, r = (xy[..., 0] - lo[0]) / cell, (xy[..., 1] - lo[1]) / cell
                return map_coordinates(z, [r.ravel(), c.ravel()], order=1, mode="nearest").reshape(xy.shape[:-1])

            self._terrain[mode] = f
        return self._terrain[mode]

    # ---------------------------------------------------------------- control
    def control(self):
        if self.control_path.exists():
            return json.loads(self.control_path.read_text())
        return {"panos": {}, "strokes": [], "default_max_r": self.far, "terrain": DEFAULT_TERRAIN}

    def save_control(self, c):
        with self.lock:
            tmp = self.control_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(c, indent=1))
            tmp.replace(self.control_path)

    @staticmethod
    def pose_of(c, pid):
        """The pose nudges of a panorama, and its smooth image warp ("warp", WARP_N coefficients) if it has one."""
        pc = c.get("panos", {}).get(pid, {})
        p = pc.get("pose", {})
        out = {k: float(p.get(k, 0.0)) for k in POSE_KEYS}
        if pc.get("warp"):
            out["warp"] = [float(x) for x in pc["warp"]]
        return out

    # ---------------------------------------------------------------- geometry
    def fwd(self, pid):
        """The car's direction of travel (world xy unit vector), from Google's heading."""
        hd = self.meta.get(pid, {}).get("heading")
        if hd is None:
            return None
        return np.array([np.sin(np.radians(hd)), np.cos(np.radians(hd))])

    def adjusted(self, pid, pose):
        """The panorama with the pose nudged: turn about the vertical, tilt about the car's sideways / forward axis
        (a camera that is tilted back sees the ground ahead too far away), height and shift (in the model frame)."""
        p = self.panos[pid]
        f = self.fwd(pid)
        if f is None:
            f = np.array([0.0, 1.0])
        fw = np.r_[f, 0.0]
        side = np.r_[f[1], -f[0], 0.0]  # to the car's right
        Rw = _rot([0, 0, 1], pose["yaw"]) @ _rot(side, pose["tilt_fwd"]) @ _rot(fw, pose["tilt_side"])
        d = self.F.to_world(np.array([[pose["da"], pose["db"], 0.0]]))[0, :2] - self.F.to_world(np.zeros((1, 3)))[0, :2]
        C = np.asarray(p.centre, float) + np.r_[d, pose["dz"]]
        warp = None
        if p.warp is not None or pose.get("warp"):
            warp = (np.asarray(p.warp if p.warp is not None else np.zeros(WARP_N), float)
                    + np.asarray(pose.get("warp") or np.zeros(WARP_N), float)).tolist()
        return Pano(pid, C, p.R @ Rw.T, p.path, warp)

    def bmask(self):
        if self._bmask is None:
            G = self.G
            m = np.zeros((G.H, G.W), np.uint8)
            for b in self.area.buildings:
                ring = self.F.to_frame(np.c_[np.asarray(b["ring"], float), np.zeros(len(b["ring"]))])[:, :2]
                pix = np.c_[(ring[:, 0] - G.a0) / G.px, (ring[:, 1] - G.b0) / G.px]
                cv2.fillPoly(m, [np.round(pix * 4).astype(np.int32)], 1, shift=2)
            self._bmask = m > 0
        return self._bmask

    def base(self, pid, with_under=False, centre=None):
        """What does not depend on the pose nudges: the window, its ground points, buildings and the sight lines
        (sight lines from the fitted pose; a few cm of nudging does not change which objects are in the way).
        with_under: also where the sight line passes under a canopy (tools.groundview.canopy_under). centre: the camera
        where a nudge of more than SIGHT_MOVE m puts it (a camera brought in from far off): sight lines from there."""
        r0, r1, c0, c1 = self.windows[pid]
        xy = self.G.xy(r0, r1, c0, c1)
        z = self.area.terrain(xy)
        tag = ""
        if centre is not None:
            d = np.asarray(centre, float) - np.asarray(self.panos[pid].centre, float)
            if np.linalg.norm(d[:2]) > SIGHT_MOVE:  # horizontal: height nudges (rig height) keep the cache
                tag = "_c" + hashlib.sha1(np.round(centre, 1).tobytes()).hexdigest()[:8]
            else:
                centre = None
        f = self.cache / f"{pid}_vis4{tag}.npy"
        fu = self.cache / f"{pid}_under7{tag}.npy"
        n = xy.shape[0] * xy.shape[1]
        if f.exists() and fu.exists():
            vis = np.unpackbits(np.load(f), count=n).reshape(xy.shape[:2]).astype(bool)
            under = np.unpackbits(np.load(fu), count=n).reshape(xy.shape[:2]).astype(bool)
        else:
            objects(self.area)
            p = self.panos[pid]
            cam = np.asarray(p.centre if centre is None else centre, float)
            # sight lines on a <= 10 cm grid, sampled every 10 cm (VIS_STEP): fine enough for 25 cm object cells
            ko = max(1, int(round(0.1 / self.G.px)))
            so = np.dstack([xy[::ko, ::ko], z[::ko, ::ko]])
            up = lambda m: cv2.resize(m.astype(np.uint8), (xy.shape[1], xy.shape[0]), interpolation=cv2.INTER_NEAREST)
            vv, uu = sight(cam, so)
            v = up(vv)
            under = up(uu) > 0
            Ts = self.terrain("straight")
            kk = max(1, int(round(0.1 / self.G.px)))  # the ground's own occlusion on a ~10 cm grid is plenty
            sub = xy[::kk, ::kk]
            tv = terrain_visible(cam, np.dstack([sub, Ts(sub)]), Ts).astype(np.uint8)
            v &= cv2.resize(tv, (xy.shape[1], xy.shape[0]), interpolation=cv2.INTER_NEAREST)
            k = max(3, int(0.3 / self.G.px) | 1)
            v = cv2.morphologyEx(cv2.morphologyEx(v, cv2.MORPH_OPEN, np.ones((k, k), np.uint8)), cv2.MORPH_CLOSE,
                                 np.ones((k, k), np.uint8))
            vis = v > 0
            np.save(f, np.packbits(vis))
            np.save(fu, np.packbits(under))
        if with_under:
            return xy, z, vis & ~self.bmask()[r0:r1, c0:c1], under
        return xy, z, vis & ~self.bmask()[r0:r1, c0:c1]

    def near_of(self, pid):
        """Ground closer than this to the camera is not used (NEAR, NEAR_OLD for older captures, or control min_r)."""
        mr = self.control().get("panos", {}).get(pid, {}).get("min_r") if self.control_path.exists() else None
        if mr is not None:
            return float(mr)
        return NEAR_OLD if str(self.meta.get(pid, {}).get("date", "9999")) < NEAR_OLD_BEFORE else NEAR

    def project(self, pid, pose, image=None, terrain=DEFAULT_TERRAIN, seg=True, car=True, labels=False):
        """RGBA of one panorama on its window (alpha 255 where it sees the ground) and its distance per pixel."""
        p = self.adjusted(pid, pose)
        xy, z, ok, under = self.base(pid, with_under=True, centre=p.centre)
        r = np.linalg.norm(xy - p.centre[:2], axis=-1).astype(np.float32)
        ok = ok & (r > self.near_of(pid)) & (r < self.far)
        # grazing: ground seen nearly edge-on (raised ground near the camera's own height, far ground) is a smear of
        # whatever stands at its edge; its position error grows as r / (camera height above it) (GRAZE)
        hrel = p.centre[2] - z
        ok &= (hrel > GRAZE_H) & (hrel > GRAZE_TAN * r)
        cm = self.car_mask(pid) if car else None
        if not car:
            pass
        elif cm is not None:  # the camera car and its shadow as this panorama really shows them (car_masks)
            m, ma0, mb0, mpx = cm
            r0, r1, c0, c1 = self.windows[pid]
            ii = ((self.G.b0 + (np.arange(r0, r1) + 0.5) * self.G.px - mb0) / mpx).astype(int)
            jj = ((self.G.a0 + (np.arange(c0, c1) + 0.5) * self.G.px - ma0) / mpx).astype(int)
            iv = (ii >= 0) & (ii < m.shape[0])
            jv = (jj >= 0) & (jj < m.shape[1])
            hit = np.zeros(ok.shape, bool)
            hit[np.ix_(iv, jv)] = m[np.ix_(ii[iv], jj[jv])]
            ok &= ~hit
        else:
            f = self.fwd(pid)
            if f is not None:
                rel = xy - p.centre[:2]
                lon, lat = rel @ f, rel @ np.array([f[1], -f[0]])
                ok &= ~((np.abs(lat) < CAR[0]) & (np.abs(lon) < CAR[1]))
        warp = pano_align(self.area, self.panos[pid])
        sxy = warp(xy)
        img = image if image is not None else _image(str(p.path))
        P = np.dstack([sxy, self.terrain(terrain)(sxy)])
        Hh, Ww = img.shape[:2]
        u, v, _ = p.project(P, (Ww, Hh))  # with the panorama's warp
        rgb = cv2.remap(img, (u - 0.5).astype(np.float32), (v - 0.5).astype(np.float32), cv2.INTER_LINEAR,
                        borderMode=cv2.BORDER_WRAP)
        # A boundary of a missing Street View tile must never count as a paving edge.
        sidecar = p.path.resolve().with_suffix(".json")
        if self.area.meta.get("studio_ground") and sidecar.is_file():
            info = json.loads(sidecar.read_text())
            if "tiles_present" in info and "tile_px" in info:
                tw, th = info["tile_px"]
                mask = np.zeros(((Hh + th - 1) // th, (Ww + tw - 1) // tw), bool)
                for x, y in info["tiles_present"]:
                    if 0 <= y < len(mask) and 0 <= x < mask.shape[1]:
                        mask[y, x] = True
                ok &= mask[(np.clip(v.astype(int), 0, Hh - 1) // th), (u.astype(int) % Ww) // tw]
        seg = self.obstructions(pid) if seg else None
        if seg is not None:  # the pixel shows a car, person, post, billboard ... (tools.panoseg), not the ground
            seg, veg = seg
            su, sv = u * seg.shape[1] / Ww, v * seg.shape[0] / Hh
            si, sj = np.clip(sv.astype(int), 0, seg.shape[0] - 1), su.astype(int) % seg.shape[1]
            ok &= ~seg[si, sj]
            ok &= ~(veg[si, sj] & under)  # vegetation seen under a crown: a trunk (aerial lidar has none)
        S = sharpness(rgb, ok, self.G.px)
        alpha = np.where(ok, 1 + np.round(254 * np.clip((S - SHARP_LO) / (SHARP_HI - SHARP_LO), 0, 1)), 0)
        if labels:  # what the segmentation (tools.panoseg) says each ground pixel is: road, sidewalk, terrain, ...
            f = self.out / "seg" / f"{pid}.png"
            lab = np.full(ok.shape, 255, np.uint8)
            if f.exists():
                L = np.asarray(Image.open(f))
                lab = L[np.clip((v * L.shape[0] / Hh).astype(int), 0, L.shape[0] - 1), (u * L.shape[1] / Ww).astype(int) % L.shape[1]]
            return np.dstack([rgb, alpha.astype(np.uint8)]), r, lab
        return np.dstack([rgb, alpha.astype(np.uint8)]), r

    def car_mask(self, pid):
        """(mask, a0, b0, px) of the ground this panorama's own camera car (and its shadow) covers, or None."""
        if not hasattr(self, "_carmasks"):
            self._carmasks = {}
        if pid not in self._carmasks:
            f = self.out / "carmask" / f"{pid}.npz"
            if f.exists():
                d = np.load(f)
                self._carmasks[pid] = (d["mask"], float(d["a0"]), float(d["b0"]), float(d["px"]))
            else:
                self._carmasks[pid] = None
        return self._carmasks[pid]

    def obstructions(self, pid):
        """(obstruction, vegetation) masks of the panorama's label image (tools.panoseg), or None if it has not been
        segmented: where it shows something standing on the ground that the lidar does not have (grown SEG_GROW px:
        the labels' edges are coarse, and a car's body a few px beyond them was painted as a dark streak), and where it
        shows vegetation (a trunk where the sight line passes under a crown, else a lawn or bed)."""
        f = self.out / "seg" / f"{pid}.png"
        if not f.exists():
            return None
        from tools.panoseg import LABELS, obstruction_mask
        lab = np.asarray(Image.open(f))
        veg = cv2.dilate((lab == LABELS.index("vegetation")).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
        return obstruction_mask(lab, grow_px=SEG_GROW), veg

    def pose_key(self, pose):
        key = {k: round(pose[k], 4) for k in POSE_KEYS}
        if pose.get("warp") and any(abs(x) > 1e-6 for x in pose["warp"]):
            key["warp"] = [round(x, 4) for x in pose["warp"]]
        s = json.dumps(key, sort_keys=True)
        return hashlib.sha1(s.encode()).hexdigest()[:10]

    def proj_path(self, pid, pose, terrain=DEFAULT_TERRAIN, seg=True):
        seg = seg and (self.out / "seg" / f"{pid}.png").exists()
        return self.cache / f"{pid}_{self.pose_key(pose)}_{terrain}{'_seg' if seg else ''}_n{self.near_of(pid):g}_s6.webp", seg

    def proj_webp(self, pid, pose, terrain=DEFAULT_TERRAIN, seg=True):
        f, seg = self.proj_path(pid, pose, terrain, seg)
        if not f.exists():
            rgba, _ = self.project(pid, pose, terrain=terrain, seg=seg)
            buf = io.BytesIO()
            Image.fromarray(rgba).save(buf, "WEBP", quality=92, method=3)
            tmp = f.with_suffix(".tmp")
            tmp.write_bytes(buf.getvalue())
            tmp.replace(f)
        return f.read_bytes()

    def bounds(self, pid):
        r0, r1, c0, c1 = self.windows[pid]
        G = self.G
        return [G.a0 + c0 * G.px, G.b0 + r0 * G.px, (c1 - c0) * G.px, (r1 - r0) * G.px]

    # ---------------------------------------------------------------- page data
    def state(self):
        panos = []
        c_now = self.control()
        for pid in sorted(self.windows):
            p = self.panos[pid]
            ab = self.F.to_frame(np.asarray(p.centre, float)[None])[0]
            f = self.fwd(pid)
            hab = None
            if f is not None:
                q = self.F.to_frame(np.r_[p.centre[:2] + f, 0.0][None])[0, :2] - self.F.to_frame(np.r_[p.centre[:2], 0.0][None])[0, :2]
                hab = [round(float(q[0]), 4), round(float(q[1]), 4)]
            m = self.meta.get(pid, {})
            _, he, _ = height_of(self, c_now, pid)  # effective height above the ring ground (RIG_H)
            if not np.isfinite(he):
                he = float(ab[2] - self.area.terrain(p.centre[None, :2])[0])
            panos.append({"pid": pid, "ab": [round(float(ab[0]), 3), round(float(ab[1]), 3)], "h": round(he, 2),
                          "heading_ab": hab, "date": m.get("date"), "bounds": self.bounds(pid),
                          "bal": self.bal.get(pid, ZERO_BAL), "step": (lambda s: round(s, 2) if np.isfinite(s) else None)(on_step(self, c_now, pid)),
                          "wkey": hashlib.sha1(json.dumps(self.pose_of(self.control(), pid).get("warp", [])).encode()).hexdigest()[:8]})
        G = self.G
        lay = map_layers()
        return {"grid": {"a0": G.a0, "b0": G.b0, "px": G.px, "W": G.W, "H": G.H}, "extent": list(self.extent),
                "far": self.far, "near": NEAR, "panos": panos, "control": self.control(), "layers": lay,
                "pose_keys": POSE_KEYS, "terrains": list(TERRAIN), "sharp": [SHARP_LO, SHARP_HI, self.sharp_k], "rev": self.rev, "back_k": BACK_K}

    def ortho_jpg(self):
        sh = [0.0, 0.0]
        sf = self.out / "edit" / "ortho_shift.json"
        if sf.exists():
            sh = json.loads(sf.read_text())["shift_ab_m"]  # onto the panoramas (ortho_fill)
        f = self.cache / f"ortho_{sh[0]:+.3f}_{sh[1]:+.3f}.jpg"
        if not f.exists():
            G = self.G
            px = max(G.px, 0.05)
            im = ortho_tile(self.area, self.F, G.a0 + sh[0], G.a0 + G.W * G.px + sh[0], G.b0 + sh[1],
                            G.b0 + G.H * G.px + sh[1], px=px)
            Image.fromarray(im).save(f, quality=88)
        return f.read_bytes()

    def look(self, pid, pose, a, b, W=960, H=640, fov=80.0, terrain=DEFAULT_TERRAIN):
        """The panorama looking at ground point (a, b), as a normal photo, with the lidar kerbs (yellow) and the
        markings layer (cyan) drawn where the nudged pose puts them: if they sit on the kerbs and paint, the pose is right."""
        p = self.adjusted(pid, pose)
        T = self.F.to_world(np.array([[a, b, 0.0]]))[0]
        T[2] = self.terrain(terrain)(T[None, :2])[0]
        fwd = T - p.centre
        fwd /= np.linalg.norm(fwd)
        right = np.cross(fwd, [0, 0, 1.0])
        right /= np.linalg.norm(right)
        down = np.cross(fwd, right)
        t = np.tan(np.radians(fov) / 2)
        xs = (np.arange(W) + 0.5 - W / 2) / (W / 2) * t
        ys = (np.arange(H) + 0.5 - H / 2) / (W / 2) * t
        X, Y = np.meshgrid(xs, ys)
        D = fwd + X[..., None] * right + Y[..., None] * down
        img = _image(str(p.path))
        rgb = _sample_pano(p, img, p.centre + D * 10.0)
        im = Image.fromarray(rgb)
        dr = ImageDraw.Draw(im)

        def proj(ab_pts):
            ab_pts = np.asarray(ab_pts, float)
            if len(ab_pts) < 2:
                return []
            # densify so long lines bend correctly through the lens
            seg = [ab_pts[0]]
            for q0, q1 in zip(ab_pts[:-1], ab_pts[1:]):
                n = max(1, int(np.linalg.norm(q1 - q0) / 0.25))
                seg += [q0 + (q1 - q0) * (i / n) for i in range(1, n + 1)]
            ab_pts = np.array(seg)
            w = self.F.to_world(np.c_[ab_pts, np.zeros(len(ab_pts))])
            w[:, 2] = self.terrain(terrain)(w[:, :2])
            v = w - p.centre
            zf = v @ fwd
            ok = (zf > 0.5) & (np.linalg.norm(v, axis=1) < 40)
            u = W / 2 + (v @ right) / np.maximum(zf, 1e-6) / t * (W / 2)
            vv = H / 2 + (v @ down) / np.maximum(zf, 1e-6) / t * (W / 2)
            runs, cur = [], []
            for k in range(len(u)):
                if ok[k] and -W < u[k] < 2 * W and -H < vv[k] < 2 * H:
                    cur.append((float(u[k]), float(vv[k])))
                elif cur:
                    runs.append(cur)
                    cur = []
            if cur:
                runs.append(cur)
            return [r for r in runs if len(r) > 1]

        lay = self.state_layers()
        for line in lay.get("markings", []):
            for run in proj(line):
                dr.line(run, fill=(0, 255, 255), width=1)
        for line in lay.get("kerbs", []):
            for run in proj(line):
                dr.line(run, fill=(255, 230, 0), width=2)
        dr.line([(W / 2 - 12, H / 2), (W / 2 + 12, H / 2)], fill=(255, 0, 80), width=2)
        dr.line([(W / 2, H / 2 - 12), (W / 2, H / 2 + 12)], fill=(255, 0, 80), width=2)
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=88)
        return buf.getvalue()

    @lru_cache(maxsize=1)
    def state_layers(self):
        lay = map_layers()
        return {k: lay[k] for k in ("kerbs", "markings") if k in lay}


# -------------------------------------------------------------------- brightness balance
# Per panorama a colour gain that depends on the direction and distance the ground is seen at, in log space:
#   log gain = c0 + c1 cos t + s1 sin t + c2 cos 2t + s2 sin 2t + k (r - 8) / 8      (t = direction in the frame, r = distance)
# per channel. The constant is exposure / white balance; the direction terms catch the sun (grass and asphalt look
# brighter looking away from the sun than into it) and the camera's own falloff; the distance term haze and grazing.
NB = 6
WB_REG = 0.3  # white balance offsets: held small; the long chain of overlaps otherwise tints single panoramas pink or orange
ZERO_BAL = {"base": [[0.0] * NB for _ in range(3)], "grass": [[0.0] * NB for _ in range(3)]}


def grass_weight(rgb):
    """0 (not grass) .. 1 (grass) from the colour (excess green), for (..., 3) arrays in 0-255."""
    rgb = np.asarray(rgb, np.float32)
    exg = (2 * rgb[..., 1] - rgb[..., 0] - rgb[..., 2]) / (rgb.sum(-1) + 1)
    return np.clip((exg - 0.05) * 8, 0, 1)


def bal_features(d):
    t = np.arctan2(d[..., 1], d[..., 0])
    r = np.linalg.norm(d, axis=-1)
    return np.stack([np.ones_like(t), np.cos(t), np.sin(t), np.cos(2 * t), np.sin(2 * t), (r - 8) / 8], -1)


def bal_gain(bal, d, rgb):
    """Gain per pixel (..., 3) for offsets d (..., 2) from the camera in the frame and the pixel colours rgb."""
    f = bal_features(d)
    lg = f @ np.asarray(bal["base"], float).T + grass_weight(rgb)[..., None] * (f @ np.asarray(bal["grass"], float).T)
    return np.exp(lg).astype(np.float32)


def auto_balance(E, c, cell=0.4, nearest=4, rounds=5):
    """Fit the gains of all used panoramas at once so that, wherever two of them see the same ground, they agree.
    The ground is cut into cell x cell m blocks; each panorama gives the mean log colour of every block it sees
    (fully), and every pair among the `nearest` views of a block (the ones that can win it) gives one equation.
    Robust (outliers: a car or shadow one of them sees, a block on a seam edge), with the direction and distance
    terms held small, and the mean exposure kept."""
    from scipy import sparse

    t, seg = c.get("terrain", DEFAULT_TERRAIN), c.get("obstruct", True)
    pids = [pid for pid in sorted(E.windows) if used(E, c, pid)]
    G = E.G
    k = max(1, int(round(cell / G.px)))
    Wc = G.W // k + 2
    rows = []  # (cell id, pano index, r, L(3), f(NB))
    sharp_rows, rel_rows = [], []
    for i, pid in enumerate(pids):
        rgba = np.asarray(Image.open(io.BytesIO(E.proj_webp(pid, E.pose_of(c, pid), t, seg))))
        r0, r1, c0, c1 = E.windows[pid]
        rs, cs = -r0 % k, -c0 % k
        a = rgba[rs:, cs:]
        h, w = (a.shape[0] // k) * k, (a.shape[1] // k) * k
        a = a[:h, :w].astype(np.float32)
        val = (a[..., 3] > 0).reshape(h // k, k, w // k, k).mean((1, 3))
        L = np.log(a[..., :3] + 4.0).reshape(h // k, k, w // k, k, 3).mean((1, 3))
        br = a[..., :3].mean(-1).reshape(h // k, k, w // k, k).mean((1, 3))
        sh = (SHARP_LO + (a[..., 3] - 1) / 254 * (SHARP_HI - SHARP_LO)).reshape(h // k, k, w // k, k).mean((1, 3))
        ok = (val > 0.95) & (br > 12) & (br < 245)
        bi, bj = np.nonzero(ok)
        sharp_rows.append(sh[bi, bj])
        gr, gc = (r0 + rs) // k + bi, (c0 + cs) // k + bj
        ab = np.c_[G.a0 + (gc + 0.5) * k * G.px, G.b0 + (gr + 0.5) * k * G.px]
        cam = E.F.to_frame(E.adjusted(pid, E.pose_of(c, pid)).centre[None])[0, :2]
        d = ab - cam
        f_ = E.fwd(pid)
        hd = 0.0
        if f_ is not None:
            q_ = E.F.to_frame(np.r_[E.panos[pid].centre[:2] + f_, 0.0][None])[0, :2] - E.F.to_frame(np.r_[E.panos[pid].centre[:2], 0.0][None])[0, :2]
            hd = float(np.arctan2(q_[1], q_[0]))
        rel_rows.append(np.arctan2(d[:, 1], d[:, 0]) - hd)
        rows.append((gr * Wc + gc, np.full(len(bi), i), np.linalg.norm(d, axis=1), L[bi, bj], bal_features(d)))
    cid = np.concatenate([x[0] for x in rows])
    pix = np.concatenate([x[1] for x in rows])
    rr = np.concatenate([x[2] for x in rows])
    LL = np.concatenate([x[3] for x in rows])
    FF = np.concatenate([x[4] for x in rows])
    SS = np.concatenate(sharp_rows)
    TH = np.concatenate(rel_rows)
    order = np.lexsort((rr, cid))
    cid, pix, rr, LL, FF, SS, TH = cid[order], pix[order], rr[order], LL[order], FF[order], SS[order], TH[order]
    starts = np.r_[0, np.nonzero(np.diff(cid))[0] + 1]
    ends = np.r_[starts[1:], len(cid)]
    I, J = [], []
    for s0, e0 in zip(starts, ends):
        e0 = min(e0, s0 + nearest)
        for x in range(s0, e0):
            for y in range(x + 1, e0):
                I.append(x)
                J.append(y)
    I, J = np.array(I), np.array(J)
    n, m = len(pids), len(I)
    print(f"balance: {n} panoramas, {len(cid)} blocks seen, {m} pairs", flush=True)
    # A p = L_j - L_i  with p the stacked coefficients; one design for the three channels
    cols_i = pix[I][:, None] * NB + np.arange(NB)
    cols_j = pix[J][:, None] * NB + np.arange(NB)
    A = sparse.csr_matrix((np.c_[FF[I], -FF[J]].ravel(), (np.repeat(np.arange(m), 2 * NB), np.c_[cols_i, cols_j].ravel())),
                          shape=(m, n * NB))
    b = LL[J] - LL[I]  # (m, 3)
    base_w = np.exp(-(rr[I] + rr[J]) / 20.0)  # the near views matter (they win); far views are blurry
    print(f"  before: median |difference| {np.median(np.abs(b).mean(1)) * 100:.1f}% ", flush=True)

    def solve(A, rhs, w, free_reg, const_reg=1e-4):
        Aw = A.multiply(w[:, None]).tocsr()
        N = (A.T @ Aw).toarray()
        dmean = np.mean(np.diag(N))
        k = N.shape[0] // n
        reg = np.full(N.shape[0], const_reg * dmean)
        if k > 1:
            reg[np.arange(N.shape[0]) % k != 0] = free_reg * dmean  # direction and distance: small unless the data insist
        N[np.diag_indices_from(N)] += reg
        g = np.zeros(N.shape[0])
        g[::k] = 1.0  # keep the mean exposure: sum of constants = 0
        N += 10 * dmean * np.outer(g, g) / n
        return np.linalg.solve(N, np.asarray(Aw.T @ rhs))

    # grass or not, per block and pair (excess green, as in tools.groundsheets): grass changes colour with the
    # direction it is seen at (yellow looking with the sun, blue-green against it), asphalt and paving hardly do
    col = np.exp(LL) - 4.0
    wg = grass_weight(col)
    wp = np.minimum(wg[I], wg[J])
    # 1) brightness (mean log over the channels) on everything but grass: exposure + direction + distance, robust
    bl = b.mean(1)
    w = base_w * (1 - wp)
    for it in range(rounds):
        Pl = solve(A, bl, w, 0.03)
        res = np.abs(bl - A @ Pl)
        w = base_w * (1 - wp) * np.minimum(1.0, 0.06 / np.maximum(res, 1e-9))  # Huber: beyond 6% a car, shadow or edge
        print(f"  brightness round {it + 1}: median |difference| {np.median(res[wp < 0.3]) * 100:.1f}% (not grass)", flush=True)
    # 2) colour: one constant per channel and panorama (white balance); the direction terms stay colourless here
    A0 = A[:, ::NB]
    P = np.zeros((n * NB, 3))
    for ch in range(3):
        P[:, ch] = Pl
        P[::NB, ch] += solve(A0, b[:, ch] - bl, w, 0.0, WB_REG)  # white balance: only where the data clearly need it
        # (a long chain of small colour offsets otherwise drifts whole districts warm or cold)
    res = np.abs(b - A @ P).mean(1)
    print(f"  with colour: median |difference| {np.median(res[wp < 0.3]) * 100:.1f}% (not grass), "
          f"{np.median(res[wp > 0.7]) * 100:.1f}% (grass)", flush=True)
    # 3) grass: on top, a full per-channel model (direction terms with colour), applied to grassy pixels only
    Dg = np.zeros((n * NB, 3))
    rg = b - A @ P
    wgr = base_w * wp
    for it in range(3):
        for ch in range(3):
            Dg[:, ch] = solve(A, rg[:, ch], wgr, 0.03)
        res2 = np.abs(rg - A @ Dg).mean(1)
        wgr = base_w * wp * np.minimum(1.0, 0.06 / np.maximum(res2, 1e-9))
    print(f"  grass with its own terms: median |difference| {np.median(res2[wp > 0.7]) * 100:.1f}%", flush=True)
    coef = P.reshape(n, NB, 3).transpose(0, 2, 1)
    gcoef = Dg.reshape(n, NB, 3).transpose(0, 2, 1)
    out = {pid: {"base": np.round(coef[i], 4).tolist(), "grass": np.round(gcoef[i], 4).tolist()} for i, pid in enumerate(pids)}
    # 4) sharpness of each panorama as a whole (a blurred, shaken or badly compressed picture): where two views see
    #    the same block, sharpness_i - sharpness_j = q_i - q_j + f(r_i) - f(r_j), with f the common loss of sharpness
    #    with distance (piecewise linear, 1 m knots); the ground itself cancels. Robust; mean q = 0.
    knots = np.arange(0.0, E.far + 1.01, 1.0)

    def hat(r):
        Hm = np.zeros((len(r), len(knots)))
        j = np.clip(np.searchsorted(knots, r) - 1, 0, len(knots) - 2)
        t_ = (r - knots[j]) / (knots[j + 1] - knots[j])
        Hm[np.arange(len(r)), j] = 1 - t_
        Hm[np.arange(len(r)), j + 1] = t_
        return Hm

    def dirf(t_):  # direction relative to the car: motion blur is worst to the sides, stitching behind
        return np.c_[np.cos(t_), np.sin(t_), np.cos(2 * t_), np.sin(2 * t_)]

    nq = n + len(knots) + 4
    Aq = sparse.lil_matrix((m, nq))
    Aq[np.arange(m), pix[I]] = 1.0
    Aq[np.arange(m), pix[J]] = -1.0
    Aq = sparse.csr_matrix(Aq) + sparse.csr_matrix(np.c_[np.zeros((m, n)), hat(rr[I]) - hat(rr[J]), dirf(TH[I]) - dirf(TH[J])])
    bq = SS[I] - SS[J]
    wq = np.ones(m)
    for _ in range(5):
        Aw = Aq.multiply(wq[:, None]).tocsr()
        N = (Aq.T @ Aw).toarray()
        dm = np.mean(np.diag(N))
        N[np.diag_indices_from(N)] += 1e-3 * dm
        g = np.r_[np.ones(n), np.zeros(len(knots) + 4)]
        N += dm * np.outer(g, g) / n
        xq = np.linalg.solve(N, np.asarray(Aw.T @ bq))
        res = np.abs(bq - Aq @ xq)
        wq = np.minimum(1.0, 0.1 / np.maximum(res, 1e-9))
    q = xq[:n]
    print(f"  sharpness per panorama: spread {np.std(q):.3f}, lowest {', '.join(f'{pids[i][:8]} {q[i]:+.2f}' for i in np.argsort(q)[:4])}; "
          f"loss with distance 2 -> 18 m: {float(((hat(np.array([18.0])) - hat(np.array([2.0]))) @ xq[n:n + len(knots)])[0]):+.2f}", flush=True)
    dq = xq[n + len(knots):]
    loss = float(-((hat(np.array([18.0])) - hat(np.array([2.0]))) @ xq[n:n + len(knots)])[0])
    sharp_k_auto = round(16.0 / loss, 2) if loss > 0.05 else SHARP_K  # metres of distance that blur as much as one unit
    probe = np.radians([0, 45, 90, 135, 180])
    print("  sharpness by direction from the car (ahead, 45, side, 135, behind): " +
          ", ".join(f"{v:+.2f}" for v in dirf(probe) @ dq), flush=True)
    for i, pid in enumerate(pids):
        out[pid]["quality"] = round(float(q[i]), 4)
    out_dir_quality = np.round(dq, 4).tolist()
    (E.out / "balance.json").write_text(json.dumps({
        "model": "log gain = base . f + grass_weight(pixel) * grass . f, f = [1, cos t, sin t, cos 2t, sin 2t, (r-8)/8], "
                 "per channel RGB, applied as (I + 4) * gain - 4", "terrain": t, "obstruct": seg, "panos": out,
        "sharp_k_auto": sharp_k_auto,
        "quality_by_direction": {"terms": "cos, sin, cos 2, sin 2 of the direction from the camera relative to the car's heading",
                                 "coef": out_dir_quality}}, indent=0))
    E.bal, E.sharp_k = out, sharp_k_auto
    return out


@lru_cache(maxsize=4)
def _image(path):
    return np.asarray(Image.open(path).convert("RGB"))


# -------------------------------------------------------------------- precompute (fork pool)
_E: dict = {}

# Worker memory: one panorama's projection at the render's 2.5 cm (a 81 m window of 3240 px a side, its masks, the
# sharpness and blur buffers and the panorama image) peaks at ~7 GB (mediabox, Dec 2026: 32 workers OOM-killed one
# and multiprocessing.Pool waited for it forever). It scales with the window's pixel count.
WORKER_GB_AT_25MM = 4.0  # typical; the largest windows reach ~7


def mem_jobs(px, reserve_gb=3.0):
    """Workers that fit in the memory available now: jobs() (P3D_JOBS) capped by (available - reserve) / the peak of
    one worker at grid size px."""
    per = WORKER_GB_AT_25MM * (0.025 / px) ** 2
    avail = None
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemAvailable:"):
                    avail = int(line.split()[1]) / 1e6
    except OSError:
        try:
            avail = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1e9 * 0.6
        except (ValueError, OSError):
            avail = None
    n = jobs()
    if avail is not None:
        n = max(1, min(n, int((avail - reserve_gb) / max(per, 0.1))))
    return n


def fork_imap(fn, items, px):
    """fn over items in forked workers (mem_jobs(px) of them), results as they finish. A worker that dies (killed for
    memory) raises BrokenProcessPool here instead of hanging the run as multiprocessing.Pool did."""
    from concurrent.futures import ProcessPoolExecutor, as_completed

    items = list(items)
    n = mem_jobs(px)
    if n != jobs():
        print(f"  {n} workers (P3D_JOBS {jobs()}, capped by the memory available)", flush=True)
    if n <= 1:
        for it in items:
            yield fn(it)
        return
    with ProcessPoolExecutor(max_workers=n, mp_context=get_context("fork")) as ex:
        futs = [ex.submit(fn, it) for it in items]
        for f in as_completed(futs):
            yield f.result()


def _warm(pid):
    E = _E["ed"]
    pose = E.pose_of(_E["control"], pid)
    try:
        E.proj_webp(pid, pose, _E["control"].get("terrain", DEFAULT_TERRAIN), _E["control"].get("obstruct", True))
    except Exception as e:  # noqa: BLE001 - report and keep the others going
        return pid, None, repr(e)
    return pid, GS._ALIGN.get(pid), None


# -------------------------------------------------------------------- pose fit against the lidar intensity
# The lidar's return strength on the ground is a picture of the ground in exactly the lidar's coordinates: road paint
# and grass reflect strongly, asphalt weakly, concrete in between. Fitting each panorama's pose so that its projected
# colours predict that picture best (a per-panorama linear map RGB -> intensity, so the different "colours" do not
# matter) puts every panorama on the lidar, and so on each other, without trusting the orthophoto or a drawn layer.
_LINT: dict = {}


def lidar_intensity(E, px=0.1):
    """Ground-point intensity on the frame grid (px m), normalised; NaN where there are too few points."""
    if "img" not in _LINT:
        import glob

        import laspy
        from scipy.ndimage import gaussian_filter

        f = E.cache.parent / f"lidar_intensity_{int(px * 100)}cm.npy"
        G = E.G
        W, H = int(G.W * G.px / px), int(G.H * G.px / px)
        if f.exists():
            img = np.load(f)
        else:
            xyz, inten = [], []
            for lf in sorted(glob.glob(str(E.area.dir / "lidar" / "*.laz"))):
                L = laspy.read(lf)
                g = np.asarray(L.classification) == 2
                xyz.append(np.c_[L.x, L.y, L.z][g])
                inten.append(np.asarray(L.intensity)[g].astype(np.float32))
            ab = E.F.to_frame(np.concatenate(xyz) - E.area.origin)
            inten = np.concatenate(inten)
            c = ((ab[:, 0] - G.a0) / px).astype(int)
            r = ((ab[:, 1] - G.b0) / px).astype(int)
            k = (c >= 0) & (r >= 0) & (c < W) & (r < H)
            s = np.zeros((H, W), np.float32)
            n = np.zeros((H, W), np.float32)
            np.add.at(s, (r[k], c[k]), inten[k])
            np.add.at(n, (r[k], c[k]), 1)
            sb, nb = gaussian_filter(s, 1.0), gaussian_filter(n, 1.0)
            img = np.where(nb > 0.12, sb / np.maximum(nb, 1e-6), np.nan).astype(np.float32)
            v = img[np.isfinite(img)]
            img = (img - np.median(v)) / (np.percentile(v, 95) - np.percentile(v, 5))
            np.save(f, img)
        _LINT.update(img=img, px=px)
    return _LINT["img"], _LINT["px"]


def fit_pose_lidar(E, pid, c, rmin=2.5, rmax=16.0, step=0.08):
    """Fit the six pose nudges of one panorama to the lidar intensity. Returns (pose, report)."""
    from scipy.ndimage import gaussian_filter, map_coordinates
    from scipy.optimize import minimize

    img, lpx = lidar_intensity(E)
    t = c.get("terrain", DEFAULT_TERRAIN)
    Tz = E.terrain(t)
    xy, z, ok = E.base(pid)
    k = max(1, int(round(step / E.G.px)))
    xy, ok = xy[::k, ::k], ok[::k, ::k]
    r0, r1, c0, c1 = E.windows[pid]
    rows = r0 + np.arange(0, r1 - r0, k)
    cols = c0 + np.arange(0, c1 - c0, k)
    A, B = np.meshgrid(E.G.a0 + (cols + 0.5) * E.G.px, E.G.b0 + (rows + 0.5) * E.G.px)
    pose0 = E.pose_of(c, pid)
    # rig height (RIG_H): a start that is off is first set back onto it (dz), then the fit is held there
    g_rig, h_rig = ring_ground(E, pid), rig_target(E, c, pid)
    rig_reset = 0.0
    if np.isfinite(g_rig):
        for _ in range(3):
            dh = h_rig - eff_height(E.adjusted(pid, pose0), g_rig)
            if abs(dh) < 0.005:
                break
            pose0 = {**pose0, "dz": round(pose0["dz"] + dh, 4)}
            rig_reset += dh
    p0 = E.adjusted(pid, pose0)
    rr = np.linalg.norm(xy - p0.centre[:2], axis=-1)
    m = ok & (rr > rmin) & (rr < rmax)
    f = E.fwd(pid)
    if f is not None:
        rel = xy - p0.centre[:2]
        m &= ~((np.abs(rel @ np.array([f[1], -f[0]])) < CAR[0] + 0.3) & (np.abs(rel @ f) < CAR[1] + 0.3))
    seg = E.obstructions(pid) if c.get("obstruct", True) else None
    seg = seg[0] if seg is not None else None
    full = _image(str(p0.path))
    small = cv2.resize(full, (2048, 1024), interpolation=cv2.INTER_AREA).astype(np.float32)
    warp = pano_align(E.area, E.panos[pid])
    sxy = warp(xy[m])
    P = np.c_[sxy, Tz(sxy)]
    if seg is not None:
        u, v, _ = p0.project(P, (seg.shape[1], seg.shape[0]))
        keep = ~seg[np.clip(v.astype(int), 0, seg.shape[0] - 1), u.astype(int) % seg.shape[1]]
        P, Am, Bm = P[keep], A[m][keep], B[m][keep]
    else:
        Am, Bm = A[m], B[m]
    report = {"points": int(len(P)), "rig_reset_m": round(rig_reset, 3)}
    if len(P) < 3000:
        return pose0, {**report, "kept": abs(rig_reset) > 0.02, "why": "too few ground points" + (", height reset onto the rig" if abs(rig_reset) > 0.02 else "")}

    def lidar_at(sig):
        L = gaussian_filter(np.nan_to_num(img, nan=0.0), sig / lpx)
        V = gaussian_filter(np.isfinite(img).astype(np.float32), sig / lpx)
        Ls = L / np.maximum(V, 1e-6)
        q = [(Bm - E.G.b0) / lpx - 0.5, (Am - E.G.a0) / lpx - 0.5]
        val = map_coordinates(Ls, q, order=1, mode="nearest")
        good = map_coordinates(V, q, order=1, mode="nearest") > 0.6
        return val, good

    keys = POSE_KEYS
    scale = np.array([0.5, 0.5, 0.5, 0.15, 0.3, 0.3])  # deg, deg, deg, m, m, m: one unit of the optimiser

    def cost(x, pano_img, lv, good):
        pose = {kk: pose0[kk] + xi * s for kk, xi, s in zip(keys, x, scale)}
        p = E.adjusted(pid, pose)
        u, v, _ = p.project(P, (pano_img.shape[1], pano_img.shape[0]))
        n = len(u)
        pad = -n % 4096  # remap wants images under 32767 px a side
        uu = np.r_[u - 0.5, np.zeros(pad)].astype(np.float32).reshape(-1, 4096)
        vv = np.r_[v - 0.5, np.zeros(pad)].astype(np.float32).reshape(-1, 4096)
        rgb = cv2.remap(pano_img, uu, vv, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP).reshape(-1, 3)[:n]
        X = np.c_[rgb / 255.0, np.ones(len(rgb))][good]
        y = lv[good]
        w = np.linalg.lstsq(X, y, rcond=None)[0]
        res = y - X @ w
        rig = RIG_FIT_W * ((eff_height(p, g_rig) - h_rig) / RIG_SIGMA) ** 2 if np.isfinite(g_rig) else 0.0
        return float(np.mean(res ** 2) / np.var(y)) + 0.002 * float(np.sum(x ** 2)) + rig  # 1 - R^2, a little pull to the start, rig height

    x = np.zeros(6)
    for sig, blur in ((0.35, 6.0), (0.18, 3.0), (0.1, 1.5)):
        lv, good = lidar_at(sig)
        pim = cv2.GaussianBlur(small, (0, 0), blur * 0.5)
        if "before" not in report:
            report["before"] = round(cost(np.zeros(6), pim, lv, good), 4)
        x = minimize(cost, x, args=(pim, lv, good), method="Powell",
                     options={"xtol": 0.02, "ftol": 1e-5, "maxfev": 600}).x
    after = cost(x, pim, lv, good)
    before0 = cost(np.zeros(6), pim, lv, good)
    pose = {kk: round(pose0[kk] + xi * s, 4) for kk, xi, s in zip(keys, x, scale)}
    moved = float(np.hypot(pose["da"] - pose0["da"], pose["db"] - pose0["db"]))
    L_ = FIT_LIMITS
    kept = after < before0 - L_["gain"] and moved < L_["move_m"] and np.all(np.abs(x) < L_["units"])
    beyond = (not kept and L_["beyond_m"] is not None and after <= before0 - L_["beyond_gain"] and moved <= L_["beyond_m"])
    report.update(after=round(after, 4), before_fine=round(before0, 4), moved_m=round(moved, 3), kept=bool(kept or beyond),
                  beyond_limits=bool(beyond), delta={kk: round(pose[kk] - pose0[kk], 4) for kk in keys})
    kept = kept or beyond
    if not kept and abs(rig_reset) > 0.02:  # the fit is not kept, the height reset is
        report.update(kept=True, why="height reset onto the rig only")
    report["h_eff"] = round(eff_height(E.adjusted(pid, pose if kept else pose0), g_rig), 3) if np.isfinite(g_rig) else None
    return (pose if kept else pose0), report


def ring_ground(E, pid):
    """Lidar ground height under a panorama (seed position): the median class-2 point within FOOT_R of the camera where
    that ground is flat (the car's own ground), else the median 2-6 m (RIG_RING) round it; NaN with fewer than 30
    points (outside the lidar). Cached on the editor; computed for all panoramas at once (and the foot ground's points,
    for on_step)."""
    if getattr(E, "_ring_ground", None) is None:
        from scipy.spatial import cKDTree
        L = E.area.lidar
        g = L["xyz"][L["cls"] == 2]
        tree = cKDTree(g[:, :2])
        out, foot = {}, {}
        for p_, pano in E.panos.items():
            c = np.asarray(pano.centre, float)
            pts = g[tree.query_ball_point(c[:2], RIG_RING[1])]
            d = np.linalg.norm(pts[:, :2] - c[:2], axis=1)
            z = pts[d >= RIG_RING[0], 2]
            zf = pts[d <= FOOT_R, 2]
            foot[p_] = zf
            mixed = len(z) >= 30 and np.percentile(z, 90) - np.percentile(z, 10) > RING_MIXED
            if mixed and len(zf) >= FOOT_N and np.percentile(zf, 90) - np.percentile(zf, 10) <= FOOT_FLAT:
                out[p_] = float(np.median(zf))
            else:
                out[p_] = float(np.median(z)) if len(z) >= 30 else float("nan")
        E._ring_ground, E._foot_ground = out, foot
    return E._ring_ground.get(pid, float("nan"))


def on_step(E, c, pid):
    """Share of the ground within FOOT_R of the camera (as posed now) that is more than FOOT_TOL off its rig height,
    or NaN with fewer than FOOT_N points. Above FOOT_SHARE the camera stands on a step: its position is wrong."""
    from scipy.spatial import cKDTree
    if getattr(E, "_gtree", None) is None:
        L = E.area.lidar
        E._g2 = L["xyz"][L["cls"] == 2]
        E._gtree = cKDTree(E._g2[:, :2])
    C = E.adjusted(pid, E.pose_of(c, pid)).centre
    z = E._g2[E._gtree.query_ball_point(C[:2], FOOT_R), 2]
    if len(z) < FOOT_N:
        return float("nan")
    return float(np.mean(np.abs(C[2] - z - rig_target(E, c, pid)) > FOOT_TOL))


def used(E, c, pid):
    """A panorama the ground view uses: switched on, and not standing on a step (on_step; control step_ok keeps it)."""
    pc = c.get("panos", {}).get(pid, {})
    if not pc.get("on", True):
        return False
    if pc.get("step_ok"):
        return True
    if not hasattr(E, "_step_cache"):
        E._step_cache = {}
    key = (pid, E.pose_key(E.pose_of(c, pid)))
    if key not in E._step_cache:
        E._step_cache[key] = on_step(E, c, pid)
    s = E._step_cache[key]
    return not (np.isfinite(s) and s > FOOT_SHARE)


def eff_height(pano, g, radii=(4.0, 6.0, 9.0, 12.0), n=24):
    """The camera height the panorama's mapping implies: ground points on the level g at r m round the camera are
    projected with the full pose and warp, and each pixel's ray, read without the warp, meets the level of the camera
    minus h at r: h = r tan(depression). Equals centre z - g for a level, unwarped panorama; a tilt cancels round the
    ring; a warp that stretches the ground like a higher camera counts as height."""
    th = np.linspace(0, 2 * np.pi, n, endpoint=False)
    C = np.asarray(pano.centre, float)
    r = np.repeat(np.asarray(radii, float), n)
    X = np.c_[C[0] + r * np.cos(np.tile(th, len(radii))), C[1] + r * np.sin(np.tile(th, len(radii))), np.full(len(r), g)]
    W, H = 8192, 4096
    u, v, _ = pano.project(X, (W, H))
    lon, lat = (u / W - 0.5) * 2 * np.pi, (0.5 - v / H) * np.pi
    d = np.c_[np.cos(lat) * np.sin(lon), -np.sin(lat), np.cos(lat) * np.cos(lon)] @ np.asarray(pano.R, float)
    return float(np.median(r * -d[:, 2] / np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-9)))


def rig_target(E, c, pid):
    """Prefer a manual per-camera override, followed by checked sequence, date and car defaults."""
    pc = c.get("panos", {}).get(pid, {})
    if pc.get("rig_h") is not None:
        return float(pc["rig_h"])
    if pid in getattr(E, "studio_rigs", {}):
        return float(E.studio_rigs[pid])
    by_date = c.get("rig_h") or {}
    d = str(E.meta.get(pid, {}).get("date", ""))
    return float(by_date.get(d, RIG_H)) if isinstance(by_date, dict) else RIG_H


def height_of(E, c, pid, pose=None):
    """(camera centre above the ring ground, effective height, rig height) of a panorama under control c."""
    g = ring_ground(E, pid)
    p = E.adjusted(pid, pose if pose is not None else E.pose_of(c, pid))
    if not np.isfinite(g):
        return float("nan"), float("nan"), rig_target(E, c, pid)
    return float(p.centre[2] - g), eff_height(p, g), rig_target(E, c, pid)


def height_jac(E, pid, pose, g, warp=False, unit=None):
    """d eff_height / d (pose nudge, or warp coefficient) per optimiser unit (`unit` per column)."""
    h0 = eff_height(E.adjusted(pid, pose), g)
    if not warp:
        steps = [0.05, 0.05, 0.05, 0.02, 0.02, 0.02]
        J = []
        for key, h in zip(POSE_KEYS, steps):
            q = dict(pose)
            q[key] += h
            J.append((eff_height(E.adjusted(pid, q), g) - h0) / h)
        return np.asarray(J) * (np.asarray(unit) if unit is not None else 1.0), h0
    base = np.asarray(pose.get("warp") or np.zeros(WARP_N), float)
    J = []
    for k in range(WARP_N):
        q = dict(pose)
        w = base.copy()
        w[k] += 0.05
        q["warp"] = w.tolist()
        J.append((eff_height(E.adjusted(pid, q), g) - h0) / 0.05)
    return np.asarray(J) * (unit if unit is not None else 1.0), h0


def height_report(E, c, pids=None):
    """Per used panorama: camera and effective height above the ring ground, rig height, deviation; G1 check."""
    ring_ground(E, None)
    pids = pids or [p for p in sorted(E.windows) if c.get("panos", {}).get(p, {}).get("on", True)]
    rows = []
    for pid in pids:
        hc, he, t = height_of(E, c, pid)
        rows.append({"pid": pid, "date": E.meta.get(pid, {}).get("date"), "h_cam": hc, "h_eff": he, "rig": t,
                     "dev": he - t if np.isfinite(he) else float("nan"), "step": on_step(E, c, pid),
                     "step_ok": bool(c.get("panos", {}).get(pid, {}).get("step_ok"))})
    return rows


def print_heights(rows, all_rows=False):
    """Print the height check (G1); returns True when every measured panorama is within RIG_TOL of its rig height."""
    dev = np.array([r["dev"] for r in rows])
    ok = np.isfinite(dev)
    bad = [r for r in rows if np.isfinite(r["dev"]) and abs(r["dev"]) > RIG_TOL]
    if ok.any():
        print(f"camera heights (effective, above the median lidar ground {RIG_RING[0]:g}-{RIG_RING[1]:g} m round the camera): "
              f"{ok.sum()} panoramas, deviation from the rig height median {np.median(dev[ok]) * 100:+.1f} cm, "
              f"|dev| p90 {np.percentile(np.abs(dev[ok]), 90) * 100:.1f}, max {np.abs(dev[ok]).max() * 100:.1f} cm; "
              f"{(~ok).sum()} without lidar ground round them")
    by = {}
    for r in rows:
        if np.isfinite(r["h_eff"]):
            by.setdefault(r["date"], []).append(r["h_eff"])
    for d, hs in sorted(by.items(), key=lambda kv: str(kv[0])):
        print(f"  {d}: {len(hs)} panoramas, effective height median {np.median(hs):.2f} m, p10-p90 "
              f"{np.percentile(hs, 10):.2f}-{np.percentile(hs, 90):.2f}")
    for r in sorted(rows, key=lambda r: -abs(r["dev"]) if np.isfinite(r["dev"]) else 0):
        if all_rows or r in bad:
            print(f"  {'OFF ' if r in bad else '    '}{r['pid'][:8]} {r['date']}  camera {r['h_cam']:.2f}  effective "
                  f"{r['h_eff']:.2f}  rig {r['rig']:.2f}  ({r['dev'] * 100:+.0f} cm)")
    print(f"G1 camera heights: {'PASS' if not bad else 'FAIL'} ({len(bad)} panoramas more than {RIG_TOL * 100:.0f} cm "
          f"off their rig height; RIG_H {RIG_H} m, per date set / panorama: control rig_h)")
    steps = [r for r in rows if np.isfinite(r.get("step", np.nan)) and r["step"] > FOOT_SHARE]
    for r in steps:
        print(f"  STEP {r['pid'][:8]} {r['date']}  {r['step']:.0%} of the ground within {FOOT_R:g} m is more than "
              f"{FOOT_TOL * 100:.0f} cm off the rig height{' (step_ok: kept)' if r['step_ok'] else ' (left out of the ground view)'}")
    hard = [r for r in steps if not r["step_ok"]]
    print(f"cameras on a step: {len(steps)} ({len(hard)} left out of the ground view and of --misalign; their position "
          f"is wrong: refit them, or clear one with control step_ok after looking)")
    return not bad


def _fit_one(pid):
    E, c = _E["ed"], _E["control"]
    try:
        return (pid, *fit_pose_lidar(E, pid, c))
    except Exception as e:  # noqa: BLE001
        return pid, None, {"kept": False, "why": repr(e)}


def fit_all(E, pids=None):
    """Fit every used panorama (or pids) to the lidar intensity and store the poses in control.json."""
    c = E.control()
    objects(E.area)
    E.bmask()
    lidar_intensity(E)
    ring_ground(E, None)  # in the parent, before the workers fork
    align = E.out / "align.json"
    if align.exists():
        GS._ALIGN.update(json.loads(align.read_text()))
    pids = pids or [pid for pid in sorted(E.windows) if c.get("panos", {}).get(pid, {}).get("on", True)]
    _E.update(ed=E, control=c)
    out = {}
    for pid, pose, rep in fork_imap(_fit_one, pids, E.G.px):
        out[pid] = rep
        print(f"  {pid[:8]} {'kept' if rep.get('kept') else 'not kept':8s} {rep.get('before_fine', rep.get('before'))} -> "
              f"{rep.get('after')}  moved {rep.get('moved_m')} m  height reset {rep.get('rig_reset_m')} m -> "
              f"{rep.get('h_eff')} m  {rep.get('why', '')}", flush=True)
        if pose is not None and rep.get("kept"):
            c.setdefault("panos", {}).setdefault(pid, {})["pose"] = pose
            c["panos"][pid]["pose_fit"] = {"source": "lidar intensity" + (" (accepted beyond the limits: --accept-beyond)"
                                                                           if rep.get("beyond_limits") else ""),
                                           "before": rep.get("before_fine"), "after": rep.get("after"),
                                           "beyond_limits": bool(rep.get("beyond_limits")),
                                           "rig_reset_m": rep.get("rig_reset_m"), "h_eff": rep.get("h_eff")}
    E.save_control(c)
    (E.out / "posefit_lidar.json").write_text(json.dumps(out, indent=1))
    return out


def _proj_gray(pid):
    E, c = _E["ed"], _E["control"]
    rgba, r = E.project(pid, E.pose_of(c, pid), terrain=c.get("terrain", DEFAULT_TERRAIN), seg=c.get("obstruct", True))
    g = cv2.cvtColor(rgba[..., :3], cv2.COLOR_RGB2GRAY).astype(np.float32)
    ok = (rgba[..., 3] > 0) & (r < 14.0)
    lid = None
    if _E.get("with_lidar"):
        from scipy.ndimage import map_coordinates
        img, lpx = lidar_intensity(E)
        r0, r1, c0, c1 = E.windows[pid]
        rr = (E.G.b0 + (np.arange(r0, r1) + 0.5) * E.G.px - E.G.b0) / lpx - 0.5
        cc = (E.G.a0 + (np.arange(c0, c1) + 0.5) * E.G.px - E.G.a0) / lpx - 0.5
        R, Cc = np.meshgrid(rr, cc, indexing="ij")
        L = map_coordinates(img, [R, Cc], order=1, mode="nearest", cval=np.nan).astype(np.float32)
        good = ok & np.isfinite(L)
        if good.sum() > 5000:
            X = np.c_[rgba[..., :3][good] / 255.0, np.ones(good.sum())]
            w = np.linalg.lstsq(X, L[good], rcond=None)[0]
            pred = (np.dstack([rgba[..., :3] / 255.0, np.ones(ok.shape)]) @ w).astype(np.float32)
            lid = (np.nan_to_num(L), pred, good)
    return pid, g, ok, lid


def pair_samples(E, pi, pj, proj, win, offset):
    """Common phase-correlation measurements for interactive and cached survey checks."""
    k = win.shape[0]
    a0, a1, b0, b1 = E.windows[pi]
    c_0, c_1, d0, d1 = E.windows[pj]
    R0, R1, C0, C1 = max(a0, c_0), min(a1, c_1), max(b0, d0), min(b1, d1)
    if R1 - R0 < k or C1 - C0 < k:
        return
    gi, oi = proj[pi]
    gj, oj = proj[pj]
    o = int(round(offset / E.G.px))
    for r in range(R0 + o, R1 - k + 1, k):
        for cc in range(C0 + o, C1 - k + 1, k):
            si = (slice(r - a0, r - a0 + k), slice(cc - b0, cc - b0 + k))
            sj = (slice(r - c_0, r - c_0 + k), slice(cc - d0, cc - d0 + k))
            if oi[si].mean() < 0.97 or oj[sj].mean() < 0.97:
                continue
            A, B = gi[si], gj[sj]
            if A.std() < 6 or B.std() < 6:
                continue
            (dx, dy), resp = cv2.phaseCorrelate(A - A.mean(), B - B.mean(), win)
            if resp < 0.15:
                continue
            centre = (E.G.a0 + (cc + k / 2) * E.G.px, E.G.b0 + (r + k / 2) * E.G.px)
            yield (dx * E.G.px, dy * E.G.px), float(resp), centre


def misalignment(E, c, tile=3.0, near=25.0, return_centres=False, offset=0.0, with_lidar=False, responses=None):
    """How far apart overlapping panoramas put the same ground: phase correlation of their projections in tile x tile
    m squares that both see well (within 14 m) and that have texture. Returns the shifts in m (n, 2) and pair ids;
    `responses` (a list) gets each tile's phase-correlation response (G1: RELIABLE_RESP)."""
    _E.update(ed=E, control=c, with_lidar=with_lidar)
    pids = [pid for pid in sorted(E.windows) if used(E, c, pid)]
    objects(E.area)
    E.bmask()
    if with_lidar:
        lidar_intensity(E)
    lids = {}
    proj = {}
    for pid, g, ok, lid in fork_imap(_proj_gray, pids, E.G.px):
        proj[pid] = (g, ok)
        if lid is not None:
            lids[pid] = lid
    cam = {pid: E.F.to_frame(E.adjusted(pid, E.pose_of(c, pid)).centre[None])[0, :2] for pid in pids}
    k = int(round(tile / E.G.px))
    win = cv2.createHanningWindow((k, k), cv2.CV_32F)
    shifts, pairs, centres = [], [], []
    for i, pi in enumerate(pids):
        for pj in pids[i + 1:]:
            if np.linalg.norm(cam[pi] - cam[pj]) > near:
                continue
            for shift, resp, centre in pair_samples(E, pi, pj, proj, win, offset):
                shifts.append(shift)
                pairs.append((pi, pj))
                if responses is not None:
                    responses.append(resp)
                centres.append(centre)
    # each panorama against the lidar intensity (its colours mapped to intensity): the absolute anchor
    for pid, (L, pred, good) in lids.items():
        a0, a1, b0, b1 = E.windows[pid]
        for r in range(0, a1 - a0 - k + 1, k):
            for cc in range(0, b1 - b0 - k + 1, k):
                sl = (slice(r, r + k), slice(cc, cc + k))
                if good[sl].mean() < 0.97 or L[sl].std() < 0.12:
                    continue
                (dx, dy), resp = cv2.phaseCorrelate(L[sl] - L[sl].mean(), pred[sl] - pred[sl].mean(), win)
                if resp < 0.1 or np.hypot(dx, dy) * E.G.px > 1.0:
                    continue
                shifts.append((dx * E.G.px, dy * E.G.px))
                pairs.append((None, pid))
                if responses is not None:
                    responses.append(float(resp))
                centres.append((E.G.a0 + (b0 + cc + k / 2) * E.G.px, E.G.b0 + (a0 + r + k / 2) * E.G.px))
    if return_centres:
        return np.array(shifts), pairs, np.array(centres)
    return np.array(shifts), pairs


def _moves(E, pid, pose, ab, terrain):
    """How the ground content of a panorama moves (frame m) at points ab (n, 2) per unit change of each pose nudge:
    (n, 2, 6). The pixel that shows ground point X is cast again from the nudged pose onto the level of X."""
    T = E.terrain(terrain)
    X = E.F.to_world(np.c_[ab, np.zeros(len(ab))])
    X[:, 2] = T(X[:, :2])
    p = E.adjusted(pid, pose)
    dcam = (X - p.centre) @ p.R.T
    J = np.zeros((len(ab), 2, 6))
    steps = [0.05, 0.05, 0.05, 0.02, 0.02, 0.02]
    for k, (key, h) in enumerate(zip(POSE_KEYS, steps)):
        q = dict(pose)
        q[key] += h
        pq = E.adjusted(pid, q)
        ray = dcam @ pq.R  # world direction of the same pixel
        t = (X[:, 2] - pq.centre[2]) / np.where(np.abs(ray[:, 2]) > 1e-6, ray[:, 2], -1e-6)
        X2 = pq.centre + t[:, None] * ray
        J[:, :, k] = (E.F.to_frame(X2)[:, :2] - ab) / h
    return J


def ground_moves(E, c_from, c_to, pids, r=8.0, n=24):
    """How far each panorama's ground content moved (frame m) between two controls, on a circle of radius r: (p, n, 2)."""
    T = E.terrain(c_to.get("terrain", DEFAULT_TERRAIN))
    out = []
    th = np.linspace(0, 2 * np.pi, n, endpoint=False)
    for pid in pids:
        p0, p1 = E.adjusted(pid, E.pose_of(c_from, pid)), E.adjusted(pid, E.pose_of(c_to, pid))
        X = p0.centre[:2] + r * np.c_[np.cos(th), np.sin(th)]
        X = np.c_[X, T(X)]
        ray = ((X - p0.centre) @ p0.R.T) @ p1.R
        X2 = p1.centre + ((X[:, 2] - p1.centre[2]) / ray[:, 2])[:, None] * ray
        out.append((E.F.to_frame(X2) - E.F.to_frame(X))[:, :2])
    return np.array(out)


def regauge(E, c_start, c):
    """Take out the common shift a bundle gives all panoramas together (agreeing with each other does not pin where
    they all are; the lidar fit at the start does)."""
    pids = [p for p in E.windows if "pose" in c.get("panos", {}).get(p, {})]
    m = ground_moves(E, c_start, c, pids).reshape(-1, 2).mean(0)
    for p in pids:
        pose = c["panos"][p]["pose"]
        pose["da"] = round(pose.get("da", 0.0) - float(m[0]), 4)
        pose["db"] = round(pose.get("db", 0.0) - float(m[1]), 4)
    print(f"common shift taken out: {m[0] * 100:+.1f}, {m[1] * 100:+.1f} cm (a, b)", flush=True)
    E.save_control(c)


def rig_pids(E, c):
    """Used panoramas (on, with a window) that have lidar ground round them: all of them carry the rig-height prior."""
    ring_ground(E, None)
    return [p for p in E.windows if c.get("panos", {}).get(p, {}).get("on", True) and np.isfinite(ring_ground(E, p))]


def rig_rows(E, c, pids, idx, m, unit, warp=False):
    """The rig-height prior as least-squares rows for the bundle solves: per panorama with lidar ground round it, the
    linearised effective height (pose nudges, or warp coefficients) pulled onto its rig height, weighted
    sqrt(RIG_BUNDLE_K) / RIG_SIGMA. Returns (dense rows (k, m * len(pids)), right-hand side (k,))."""
    ring_ground(E, None)
    rows, rhs = [], []
    for pid in pids:
        g = ring_ground(E, pid)
        if not np.isfinite(g):
            continue
        J, h0 = height_jac(E, pid, E.pose_of(c, pid), g, warp=warp, unit=unit)
        r = np.zeros(m * len(pids))
        r[idx[pid] * m:(idx[pid] + 1) * m] = J
        s = np.sqrt(RIG_BUNDLE_K) / RIG_SIGMA
        rows.append(s * r)
        rhs.append(s * (rig_target(E, c, pid) - h0))
    if not rows:
        return np.zeros((0, m * len(pids))), np.zeros(0)
    return np.asarray(rows), np.asarray(rhs)


# Feature ties as extra bundle rows (--bundle --ties FILE): a tie is one ground point that several panoramas see (a
# joint corner, a cover, a paint end; tools.featarea --export-ties). Each observation is a ray from its camera (a photo
# pixel); under the current pose it meets the projection terrain at g, and the row asks g + (how the panorama's ground
# moves at g per pose nudge, _moves) x nudge = the point (a, b), the point being an unknown of the solve (its height is
# the terrain's: the ray is cut by it, as the tiles are). The same units as a tile row (m of ground shift); a tie
# observation with ground sigma TIE_SIG_REF counts `tie_w` tile-axis rows, a sharper or blurrier one more or less
# (x TIE_SIG_REF / sigma), robust (Huber, TIE_HUBER m: a wrong match gets little say). A point with a lidar paint
# position (featarea anchor) is held to it (its sigma). Points marked holdout are never used (featarea --tieres checks
# them). Observations of cameras the ground view leaves out (off, on a step: used) are dropped, like their tiles.
TIE_SIG_REF, TIE_HUBER = 0.04, 0.10


def ray_ground(E, pid, pose, uv, terrain=DEFAULT_TERRAIN):
    """Panorama pixels uv (n, 2; the image's own size) -> where their rays meet the projection terrain under `pose`
    (frame a, b), the warp inverted (p3d.featobs.ray_ground on the editor)."""
    p = E.adjusted(pid, pose)
    sizes = E.__dict__.setdefault("_sizes", {})
    if pid not in sizes:
        sizes[pid] = Image.open(E.panos[pid].path).size
    W, H = sizes[pid]
    uv = np.asarray(uv, float).reshape(-1, 2)
    u, v = uv[:, 0].copy(), uv[:, 1].copy()
    if p.warp is not None:
        for _ in range(4):
            uw, vw = apply_warp(u, v, W, H, p.warp)
            u, v = u - (uw - uv[:, 0]), v - (vw - uv[:, 1])
    lon, lat = (u / W - 0.5) * 2 * np.pi, (0.5 - v / H) * np.pi
    d = np.c_[np.cos(lat) * np.sin(lon), -np.sin(lat), np.cos(lat) * np.cos(lon)] @ np.asarray(p.R, float)
    from p3d.featobs import ray_terrain

    return E.F.to_frame(ray_terrain(np.asarray(p.centre, float), d, E.terrain(terrain)))[:, :2]


def load_ties(path):
    """A tie file (tools.featarea --export-ties): {"points": [{"id", "kind", "holdout", "anchor"?: [a, b], "anchor_sig"?,
    "members": [{"pano", "uv", "sig_m"}]}]}. Returns the points the fit may use (no hold-outs)."""
    D = json.loads(Path(path).read_text())
    return [t for t in D["points"] if not t.get("holdout")]


def tie_rows(E, c, ties, pids, idx, unit, w=1.0):
    """The tie observations as least-squares rows over [pose nudges of pids (6 each, in `unit`) | per point d(a, b)]:
    returns (sparse rows, rhs, per-row scale, per-row observation group, number of point columns, stats). Only points
    with >= 2 observations by used cameras in pids (or 1 and a lidar anchor)."""
    from scipy import sparse

    t_ = c.get("terrain", DEFAULT_TERRAIN)
    ok = {p for p in pids if used(E, c, p)}
    pts = []
    for t in ties:
        mem = [m for m in t["members"] if m["pano"] in ok]
        if len({m["pano"] for m in mem}) >= 2 or (mem and t.get("anchor") is not None):
            pts.append((t, mem))
    by_cam = {}
    for j, (t, mem) in enumerate(pts):
        for m in mem:
            by_cam.setdefault(m["pano"], []).append((j, m))
    g_of, J_of = {}, {}
    for pid, lst in by_cam.items():
        pose = E.pose_of(c, pid)
        g = ray_ground(E, pid, pose, [m["uv"] for _, m in lst], t_)
        J = _moves(E, pid, pose, g, t_)
        for (j, m), gi, Ji in zip(lst, g, J):
            g_of[(j, id(m))], J_of[(j, id(m))] = gi, Ji
    n6 = 6 * len(pids)
    rows, cols, vals, rhs, scale, grp = [], [], [], [], [], []
    spread = []
    r, ob = 0, 0
    for j, (t, mem) in enumerate(pts):
        G = np.array([g_of[(j, id(m))] for m in mem])
        T0 = np.asarray(t["anchor"], float) if t.get("anchor") is not None else G.mean(0)
        if len(G) >= 2:
            spread += list(np.linalg.norm(G - G.mean(0), axis=1))
        for m, gi in zip(mem, G):
            s = np.sqrt(w) * TIE_SIG_REF / max(float(m.get("sig_m", TIE_SIG_REF)), 0.01)
            Ji = J_of[(j, id(m))]
            for ax in range(2):  # g + J x - (T0 + dT) = 0
                for q in range(6):
                    rows.append(r)
                    cols.append(idx[m["pano"]] * 6 + q)
                    vals.append(s * Ji[ax, q] * unit[q])
                rows.append(r)
                cols.append(n6 + 2 * j + ax)
                vals.append(-s)
                rhs.append(s * (T0[ax] - gi[ax]))
                scale.append(s)
                grp.append(ob)
                r += 1
            ob += 1
        if t.get("anchor") is not None:  # the point held to its lidar position: dT = 0 (T0 is the anchor), not robust
            s = np.sqrt(w) * TIE_SIG_REF / max(float(t.get("anchor_sig", 0.08)), 0.01)
            for ax in range(2):
                rows.append(r)
                cols.append(n6 + 2 * j + ax)
                vals.append(s)
                rhs.append(0.0)
                scale.append(s)
                grp.append(-1)
                r += 1
    A = sparse.csr_matrix((vals, (rows, cols)), shape=(r, n6 + 2 * len(pts)))
    stats = {"points": len(pts), "obs": sum(len(m) for _, m in pts), "cams": len(by_cam),
             "spread_median_cm": float(np.median(spread) * 100) if spread else float("nan"),
             "spread_p90_cm": float(np.percentile(spread, 90) * 100) if spread else float("nan")}
    return A, np.asarray(rhs), np.asarray(scale), np.asarray(grp), 2 * len(pts), stats


def into_control(E, path):
    """Point the editor at another control file (a candidate): a copy of the current control.json if it is new."""
    import shutil

    path = Path(path).resolve()
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(E.control_path, path)
    E.control_path = path
    print(f"control: {path} (the bundle writes here; control.json untouched)", flush=True)


def bundle(E, rounds=3, prior=0.0025, huber=0.15, ties=None, tie_w=1.0):
    """Make overlapping panoramas agree with each other: measure where pairs put the same ground (misalignment), and
    solve for pose nudges of all panoramas at once that remove those shifts (linearised, robust), each held near
    its present pose (the lidar fit) by a prior. A few rounds, re-measuring after each. `ties` (load_ties): feature
    tie observations as extra rows (tie_rows), weighted tie_w against the tiles."""
    c = E.control()
    c_start = json.loads(json.dumps(c))
    keys = POSE_KEYS
    unit = np.array([0.3, 0.3, 0.3, 0.1, 0.1, 0.1])  # prior scale per nudge: deg, deg, deg, m, m, m
    start = {pid: E.pose_of(c, pid) for pid in E.windows}
    for it in range(rounds):
        sh, pairs, cen = misalignment(E, c, return_centres=True, with_lidar=True)
        isl = np.array([pr[0] is None for pr in pairs])
        d = np.linalg.norm(sh, axis=1)
        print(f"round {it + 1}: {(~isl).sum()} tiles between panoramas, shift median {np.median(d[~isl]) * 100:.1f} cm, "
              f"p90 {np.percentile(d[~isl], 90) * 100:.1f} cm; {isl.sum()} against the lidar, median {np.median(d[isl]) * 100:.1f} cm", flush=True)
        pids = sorted({p for pr in pairs for p in pr if p is not None} | set(rig_pids(E, c)))  # panoramas without tiles
        # still get their rig height (their only rows are the prior and the rig row)
        tied = set()
        if ties:  # cameras with tie observations take part even without tiles or lidar ground
            tied = {m["pano"] for tp in ties for m in tp["members"] if m["pano"] in E.windows and used(E, c, m["pano"])}
            pids = sorted(set(pids) | tied)
        tiled = {p for pr in pairs for p in pr if p is not None}
        idx = {p: i for i, p in enumerate(pids)}
        n = len(pids)
        t = c.get("terrain", DEFAULT_TERRAIN)
        Jt = {}
        for pid in pids:
            sel = [k for k, pr in enumerate(pairs) if pid in pr]
            Jt[pid] = dict(zip(sel, _moves(E, pid, E.pose_of(c, pid), cen[sel], t)))
        rows, cols, vals, rhs = [], [], [], []
        for k, (pi, pj) in enumerate(pairs):
            for ax in range(2):
                rid = 2 * k + ax
                for pid, sgn in ((pj, 1.0), (pi, -1.0)):
                    if pid is None:
                        continue
                    for q in range(6):
                        rows.append(rid)
                        cols.append(idx[pid] * 6 + q)
                        vals.append(sgn * Jt[pid][k][ax, q] * unit[q])
                rhs.append(-sh[k, ax])
        from scipy import sparse
        A = sparse.csr_matrix((vals, (rows, cols)), shape=(2 * len(pairs), 6 * n))
        b = np.array(rhs)
        w = np.ones(len(b))
        Ah, bh = rig_rows(E, c, pids, idx, 6, unit=unit)
        # prior: towards the start of this bundle (the lidar fit), in units of `unit`
        cur = np.array([[(E.pose_of(c, p)[kk] - start[p][kk]) / u for kk, u in zip(keys, unit)] for p in pids]).ravel()
        if ties:
            x = _solve_with_ties(E, c, ties, tie_w, pids, idx, unit, A, b, Ah, bh, prior, cur, huber)
        else:
            for _ in range(5):
                Aw = A.multiply(w[:, None]).tocsr()
                N = (A.T @ Aw).toarray() + prior * np.eye(6 * n) + Ah.T @ Ah
                x = np.linalg.solve(N, np.asarray(Aw.T @ b) - prior * cur + Ah.T @ bh)
                res = np.abs(b - A @ x).reshape(-1, 2).max(1).repeat(2)
                w = np.minimum(1.0, huber / np.maximum(res, 1e-9))  # a wrong match (shadow, parallax) gets little say
        for p in pids:
            pose = E.pose_of(c, p)
            for q, kk in enumerate(keys):
                pose[kk] = round(pose[kk] + x[idx[p] * 6 + q] * unit[q], 4)
            c.setdefault("panos", {}).setdefault(p, {})["pose"] = pose
            pf = c["panos"][p].get("pose_fit", {})
            c["panos"][p]["pose_fit"] = {**pf, "bundle": it + 1, "tiles": bool(pf.get("tiles")) or p in tiled,
                                         **({"ties": getattr(E, "ties_src", True)} if p in tied else {})}
        E.save_control(c)
    regauge(E, c_start, c)
    sh, pairs = misalignment(E, c)
    d = np.linalg.norm(sh, axis=1)
    print(f"after: {len(d)} tiles, shift median {np.median(d) * 100:.1f} cm, p90 {np.percentile(d, 90) * 100:.1f} cm", flush=True)
    if ties:
        st = tie_rows(E, c, ties, sorted(tied), {p: i for i, p in enumerate(sorted(tied))}, unit)[5]
        print(f"after: ties {st['points']} points, {st['obs']} observations: spread median {st['spread_median_cm']:.1f}, "
              f"p90 {st['spread_p90_cm']:.1f} cm", flush=True)


def _solve_with_ties(E, c, ties, tie_w, pids, idx, unit, A, b, Ah, bh, prior, cur, huber):
    """bundle's robust solve with the tie rows added (tie_rows): unknowns the pose nudges and the tie points' d(a, b)
    (free: no prior; a point is fixed by its >= 2 rays or its anchor). Tiles and ties each robust (Huber) on their own
    residual in m."""
    from scipy import sparse

    n6 = 6 * len(pids)
    B, bt, st, gt, npc, stats = tie_rows(E, c, ties, pids, idx, unit, tie_w)
    print(f"   ties: {stats['points']} points, {stats['obs']} observations of {stats['cams']} cameras (weight {tie_w:g}); "
          f"spread median {stats['spread_median_cm']:.1f}, p90 {stats['spread_p90_cm']:.1f} cm", flush=True)
    A2 = sparse.vstack([sparse.hstack([A, sparse.csr_matrix((A.shape[0], npc))]), B]).tocsr()
    b2 = np.r_[b, bt]
    Ah2 = np.hstack([Ah, np.zeros((Ah.shape[0], npc))])
    reg = np.r_[np.full(n6, prior), np.full(npc, 1e-6)]
    cur2 = np.r_[cur, np.zeros(npc)]
    nt = len(b)
    w = np.ones(len(b2))
    robust = gt >= 0
    for _ in range(5):
        Aw = A2.multiply(w[:, None]).tocsr()
        N = (A2.T @ Aw).toarray() + np.diag(reg) + Ah2.T @ Ah2
        x = np.linalg.solve(N, np.asarray(Aw.T @ b2) - reg * cur2 + Ah2.T @ bh)
        r = np.abs(b2 - A2 @ x)
        res = r[:nt].reshape(-1, 2).max(1).repeat(2)
        w[:nt] = np.minimum(1.0, huber / np.maximum(res, 1e-9))
        rt = r[nt:] / st  # tie residuals in m
        g = np.where(robust, gt, 0)
        worst = np.zeros(g.max() + 1 if len(g) else 1)
        np.maximum.at(worst, g[robust], rt[robust])
        w[nt:] = np.where(robust, np.minimum(1.0, TIE_HUBER / np.maximum(worst[g], 1e-9)), 1.0)
    rt = (np.abs(bt - B @ x) / st)[robust].reshape(-1, 2).max(1)
    print(f"   ties fitted: residual median {np.median(rt) * 100:.1f}, p90 {np.percentile(rt, 90) * 100:.1f} cm; "
          f"{(w[nt:][robust] < 0.5).sum() // 2} observations down-weighted", flush=True)
    return x[:n6]


def bundle_warp(E, rounds=3, prior=0.0025, unit=0.05, huber=0.15):
    """Fit the smooth warp of every panorama so that overlapping panoramas agree, on top of their poses: like bundle,
    with the image-position corrections (warp_basis) as unknowns, each held near zero by a prior (`unit` degrees)."""
    from scipy import sparse

    c = E.control()
    c_start = json.loads(json.dumps(c))
    sizes = {}
    for it in range(rounds):
        sh, pairs, cen = misalignment(E, c, return_centres=True, with_lidar=True)
        isl = np.array([pr[0] is None for pr in pairs])
        d = np.linalg.norm(sh, axis=1)
        print(f"round {it + 1}: {(~isl).sum()} tiles between panoramas, shift median {np.median(d[~isl]) * 100:.1f} cm, "
              f"p90 {np.percentile(d[~isl], 90) * 100:.1f} cm; {isl.sum()} against the lidar, median {np.median(d[isl]) * 100:.1f} cm", flush=True)
        pids = sorted({p for pr in pairs for p in pr if p is not None} | set(rig_pids(E, c)))  # panoramas without tiles
        # still get their rig height (their only rows are the prior and the rig row)
        idx = {p: i for i, p in enumerate(pids)}
        n = len(pids)
        T = E.terrain(c.get("terrain", DEFAULT_TERRAIN))

        def world(ab):
            X = E.F.to_world(np.c_[ab, np.zeros(len(ab))])
            X[:, 2] = T(X[:, :2])
            return X

        J = {}
        for pid in pids:
            sel = [k for k, pr in enumerate(pairs) if pid in pr]
            if pid not in sizes:
                sizes[pid] = Image.open(E.panos[pid].path).size
            W, H = sizes[pid]
            pose = E.pose_of(c, pid)
            p = E.adjusted(pid, pose)
            ab = cen[sel]

            def uv(ab_):
                u, v, _ = p.project(world(ab_), (W, H))
                return np.c_[u, v]

            h = 0.05
            u0 = uv(ab)

            def diff(q1, q0):
                dd = q1 - q0
                dd[:, 0] = (dd[:, 0] + W / 2) % W - W / 2  # across the panorama's left/right seam
                return dd

            Ma = diff(uv(ab + [h, 0]), uv(ab - [h, 0])) / (2 * h)
            Mb = diff(uv(ab + [0, h]), uv(ab - [0, h])) / (2 * h)
            M = np.stack([Ma, Mb], -1)  # (n, 2 [u,v], 2 [a,b])
            Minv = np.linalg.inv(M + np.eye(2) * 1e-9)
            lon = (u0[:, 0] / W - 0.5) * 2 * np.pi
            lat = (0.5 - u0[:, 1] / H) * np.pi
            B = warp_basis(lon, lat)  # (n, 14)
            dpix = np.zeros((len(ab), 2, WARP_N))
            dpix[:, 0, :14] = B * unit / 360.0 * W
            dpix[:, 1, 14:] = -B * unit / 180.0 * H
            # sampling pixel u + du for ground X: the content of pixel u0 now shows at X - M^-1 du
            J[pid] = dict(zip(sel, -np.einsum("nij,njk->nik", Minv, dpix)))
        rows, cols, vals, rhs = [], [], [], []
        for k, (pi, pj) in enumerate(pairs):
            for ax in range(2):
                rid = 2 * k + ax
                for pid, sgn in ((pj, 1.0), (pi, -1.0)):
                    if pid is None:
                        continue
                    rows += [rid] * WARP_N
                    cols += list(idx[pid] * WARP_N + np.arange(WARP_N))
                    vals += list(sgn * J[pid][k][ax])
                rhs.append(-sh[k, ax])
        A = sparse.csr_matrix((vals, (rows, cols)), shape=(2 * len(pairs), WARP_N * n))
        b = np.array(rhs)
        cur = np.array([np.asarray(E.pose_of(c, p).get("warp", [0.0] * WARP_N)) / unit for p in pids]).ravel()
        w = np.ones(len(b))
        Ah, bh = rig_rows(E, c, pids, idx, WARP_N, unit=unit, warp=True)
        for _ in range(5):
            Aw = A.multiply(w[:, None]).tocsr()
            N = (A.T @ Aw).toarray() + prior * np.eye(WARP_N * n) + Ah.T @ Ah
            x = np.linalg.solve(N, np.asarray(Aw.T @ b) - prior * cur + Ah.T @ bh)
            res = np.abs(b - A @ x).reshape(-1, 2).max(1).repeat(2)
            w = np.minimum(1.0, huber / np.maximum(res, 1e-9))
        print(f"   |b| median {np.median(np.abs(b)) * 100:.1f} cm, fitted residual median {np.median(np.abs(b - A @ x)) * 100:.1f} cm, "
              f"|x| median {np.median(np.abs(x)):.3f} units, |A| median {np.median(np.abs(A.data)):.3f} m/unit", flush=True)
        for p in pids:
            old = np.asarray(E.pose_of(c, p).get("warp", [0.0] * WARP_N))
            c.setdefault("panos", {}).setdefault(p, {})["warp"] = np.round(old + x[idx[p] * WARP_N:(idx[p] + 1) * WARP_N] * unit, 4).tolist()
        E.save_control(c)
    regauge(E, c_start, c)
    sh, pairs = misalignment(E, c)
    d = np.linalg.norm(sh, axis=1)
    print(f"after: {len(d)} tiles, shift median {np.median(d) * 100:.1f} cm, p90 {np.percentile(d, 90) * 100:.1f} cm", flush=True)


def save_poses(E):
    """Write the fitted poses (control.json nudges + warp, and the orthophoto shift of panoramas that had one folded
    into the pose) into the area's pose file, which every tool and model uses (p3d.area.Area, p3d.data.Job), and
    reset the nudges in control.json to zero (they are now the base). The previous pose file is in git."""
    from scipy.optimize import least_squares

    from p3d.area import pose_file

    c = E.control()
    path = pose_file(E.area.dir)
    poses = json.loads(path.read_text()) if path.exists() else {}
    align = E.out / "align.json"
    if align.exists():
        GS._ALIGN.update(json.loads(align.read_text()))
    T = E.terrain(c.get("terrain", DEFAULT_TERRAIN))
    n = 0
    for pid in sorted(E.windows):
        pc = c.get("panos", {}).get(pid, {})
        if "pose_fit" not in pc and "pose" not in pc and "warp" not in pc:
            continue
        pose = E.pose_of(c, pid)
        warp = pano_align(E.area, E.panos[pid])
        th = np.linspace(0, 2 * np.pi, 36, endpoint=False)
        ring = np.concatenate([E.panos[pid].centre[:2] + rr * np.c_[np.cos(th), np.sin(th)] for rr in (4, 7, 10, 14)])
        moved = warp(ring)
        folded = None
        if np.abs(moved - ring).max() > 1e-6:  # an orthophoto shift (pano_align): fold it into the pose
            p0 = E.adjusted(pid, pose)
            target = p0.project(np.c_[moved, T(moved)], (8192, 4096))
            keys = ["yaw", "tilt_fwd", "tilt_side", "dz", "da", "db"]

            def res(x):
                q = {**pose, **{k: pose[k] + xi for k, xi in zip(keys, x)}}
                u, v, _ = E.adjusted(pid, q).project(np.c_[ring, T(ring)], (8192, 4096))
                du = (u - target[0] + 4096) % 8192 - 4096
                return np.r_[du, v - target[1]]

            x = least_squares(res, np.zeros(6), x_scale=[0.2, 0.2, 0.2, 0.05, 0.1, 0.1]).x
            pose = {**pose, **{k: pose[k] + xi for k, xi in zip(keys, x)}}
            folded = np.round(x, 4).tolist()
        p = E.adjusted(pid, pose)
        old = poses.get(pid, {})
        pf = pc.get("pose_fit", {})
        # a panorama nothing was fitted to (no lidar fit, no pair tiles in a bundle) that only had its height set onto the
        # rig (RIG_H) keeps its previous status: building jobs take only "fit" poses over their own refined ones
        rig_only = (old.get("fit", {}).get("kept") not in (None, "fit") and "source" not in pf
                    and not (pf.get("tiles") or pf.get("ties"))
                    and float(np.abs(pc.get("warp") or [0.0]).max()) < 0.01)
        src = pf.get("source", "")
        fit = ({**old["fit"], "rig_height_only": True} if rig_only else
               {"kept": "fit", "source": src if str(src).startswith("tools.featarea") else
                "tools.groundedit: lidar intensity, panoramas made to agree, smooth warp",
                "previous": old.get("fit"), **({"orthophoto_shift_folded": folded} if folded else {}),
                **({"featarea": {k: v for k, v in pf.items() if k != "source"}} if str(src).startswith("tools.featarea") else {})})
        if pf.get("ties") and not rig_only:
            fit = {**fit, "feature_ties": pf["ties"]}  # the bundle had feature-tie rows for it (--ties)
        poses[pid] = {"centre": p.centre.tolist(), "cam_from_world": p.R.tolist(), "warp": p.warp, "fit": fit}
        for k in ("pose", "warp", "pose_fit"):
            pc.pop(k, None)
        n += 1
    path.write_text(json.dumps(poses, indent=1))
    E.save_control(c)
    k = clear_pose_caches(E)
    print(f"{n} poses written to {path}; nudges reset; {k} cached projections / sight lines cleared", flush=True)


def clear_pose_caches(E):
    """Remove everything cached from the panoramas' base poses, at every grid size (edit_cache/px*_far*): projections
    (keyed by the nudges only, which a save resets to zero) and sight lines / under-canopy masks (keyed by panorama
    only, cast from the pose file's camera centre). Titov trg Dec 2026: a save cleared only its own grid's cache, and
    the 2.5 cm render then cut the moved cameras' ground with their old sight lines (stripes, lost ground)."""
    n = 0
    for d in E.out.glob("edit_cache/px*_far*"):
        for pat in ("*.webp", "*_vis*.npy", "*_under*.npy"):
            for f in d.glob(pat):
                f.unlink()
                n += 1
    return n


# -------------------------------------------------------------------- problem reports
def issues_path(E):
    return E.out / "issues.json"


def load_issues(E):
    f = issues_path(E)
    return json.loads(f.read_text()) if f.exists() else []


def save_issues(E, issues):
    f = issues_path(E)
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(issues, indent=1, ensure_ascii=False))
    tmp.replace(f)


def diagnose(E, issue, tile=300):
    """Everything needed to see why a reported spot looks wrong, in out/groundview/<area>/issues/<id>/:
    sheet.jpg (the result there, which panorama paints what, each panorama that sees the spot with its distance and
    sharpness, and the photos of the two nearest towards the spot) and info.json."""
    from PIL import ImageFont

    c = E.control()
    t, seg = c.get("terrain", DEFAULT_TERRAIN), c.get("obstruct", True)
    if issue.get("box"):
        a0, b0, a1, b1 = issue["box"]
    else:
        a, b = issue["ab"]
        a0, b0, a1, b1 = a - 3, b - 3, a + 3, b + 3
    ca, cb = (a0 + a1) / 2, (b0 + b1) / 2
    G = E.G
    R0, R1 = int((b0 - G.b0) / G.px), int((b1 - G.b0) / G.px)
    C0, C1 = int((a0 - G.a0) / G.px), int((a1 - G.a0) / G.px)
    h, w = R1 - R0, C1 - C0
    sk = float(c.get("sharp_k", E.sharp_k))
    cands = []
    for pid in sorted(E.windows):
        pc = c.get("panos", {}).get(pid, {})
        if not used(E, c, pid):
            continue
        cam = E.F.to_frame(E.adjusted(pid, E.pose_of(c, pid)).centre[None])[0, :2]
        r = float(np.hypot(ca - cam[0], cb - cam[1]))
        if r > E.far + 3:
            continue
        r0, r1, c0, c1 = E.windows[pid]
        if R1 <= r0 or R0 >= r1 or C1 <= c0 or C0 >= c1:
            continue
        rgba = np.asarray(Image.open(io.BytesIO(E.proj_webp(pid, E.pose_of(c, pid), t, seg))))
        crop = np.zeros((h, w, 4), np.uint8)
        rr0, rr1, cc0, cc1 = max(R0, r0), min(R1, r1), max(C0, c0), min(C1, c1)
        crop[rr0 - R0:rr1 - R0, cc0 - C0:cc1 - C0] = rgba[rr0 - r0:rr1 - r0, cc0 - c0:cc1 - c0]
        yy, xx = np.mgrid[0:h, 0:w]
        dist = np.hypot(a0 + (xx + 0.5) * G.px - cam[0], b0 + (yy + 0.5) * G.px - cam[1])
        q = float(E.bal.get(pid, {}).get("quality", 0.0))
        maxr = float(pc.get("max_r", c.get("default_max_r", E.far)))
        valid = (crop[..., 3] > 0) & (dist < maxr)
        if "zbox" not in locals():
            zbox = E.area.terrain(G.xy(R0, R1, C0, C1))
        hz = E.adjusted(pid, E.pose_of(c, pid)).centre[2] - zbox
        score = np.where(valid, dist * graze(hz) * (1 + float(pc.get("bias", 0.0))) - sk * q, np.inf)
        cands.append({"pid": pid, "r": round(r, 2), "quality": round(q, 3), "seen": round(float(valid.mean()), 3),
                      "crop": crop, "score": score})
    cands.sort(key=lambda x: x["r"])
    font = ImageFont.load_default()
    tiles = []

    def tile_of(img, label):
        im = Image.fromarray(img[..., :3] if img.shape[-1] == 4 else img).resize((tile, tile))
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, tile, 14], fill=(0, 0, 0))
        d.text((3, 2), label, fill=(255, 255, 0), font=font)
        return im

    if cands:
        S = np.stack([x["score"] for x in cands])
        win = np.where(np.isfinite(S.min(0)), S.argmin(0), -1)
        comp = np.zeros((h, w, 3), np.uint8)
        pal = (np.random.default_rng(1).integers(60, 255, (len(cands), 3))).astype(np.uint8)
        wmap = np.zeros((h, w, 3), np.uint8)
        for i, x in enumerate(cands):
            m = win == i
            comp[m] = x["crop"][..., :3][m]
            wmap[m] = pal[i]
            x["wins"] = round(float(m.mean()), 3)
        tiles.append(tile_of(comp, f"result #{issue['id']} {issue.get('kind', '')}"))
        tiles.append(tile_of(wmap, "which panorama (colours = tiles below)"))
        for i, x in enumerate(cands[:10]):
            img = x["crop"].copy()
            img[img[..., 3] == 0, :3] = (img[img[..., 3] == 0, :3] // 4 + np.array([60, 0, 60], np.uint8))
            im = tile_of(img, f"{x['pid'][:8]} r {x['r']} m q {x['quality']:+.2f} wins {x['wins']:.0%}")
            ImageDraw.Draw(im).rectangle([0, tile - 8, tile, tile], fill=tuple(int(v) for v in pal[i]))
            tiles.append(im)
        for x in cands[:2]:
            look = Image.open(io.BytesIO(E.look(x["pid"], E.pose_of(c, x["pid"]), ca, cb, W=600, H=300)))
            tiles.append(look)
    out = E.out / "issues" / str(issue["id"])
    out.mkdir(parents=True, exist_ok=True)
    if tiles:
        cols = 4
        rows_ = []
        small = [t_ for t_ in tiles if t_.size == (tile, tile)]
        big = [t_ for t_ in tiles if t_.size != (tile, tile)]
        Wd = cols * tile + (cols - 1) * 4
        y = 0
        n_rows = (len(small) + cols - 1) // cols
        sheet = Image.new("RGB", (max(Wd, 2 * 600 + 4), n_rows * (tile + 4) + (304 if big else 0)), (20, 20, 20))
        for i, t_ in enumerate(small):
            sheet.paste(t_, ((i % cols) * (tile + 4), (i // cols) * (tile + 4)))
        for i, t_ in enumerate(big):
            sheet.paste(t_, (i * 604, n_rows * (tile + 4)))
        sheet.save(out / "sheet.jpg", quality=88)
    info = {**{k: v for k, v in issue.items()}, "box": [a0, b0, a1, b1],
            "candidates": [{k: v for k, v in x.items() if k not in ("crop", "score")} for x in cands]}
    (out / "info.json").write_text(json.dumps(info, indent=1, ensure_ascii=False))
    return str(out / "sheet.jpg")


# -------------------------------------------------------------------- the camera car, as each panorama shows it
# Google hides its own car differently from panorama to panorama: sometimes it is gone (the steep ground beside and
# under it is the sharpest there is), sometimes a white blur with its shadow next to it. A fixed rectangle along the
# heading threw away good ground in the first case. Instead: the ground around each camera is compared with what the
# other panoramas (from farther away) show there; what differs and is connected to the camera is its car and shadow.
CAR_R = 9.0  # m around the camera that can be car or car shadow (the mast's shadow is long when the sun is low)


def _proj_nocar(pid):
    E, c = _E["ed"], _E["control"]
    rgba, r = E.project(pid, E.pose_of(c, pid), terrain=c.get("terrain", DEFAULT_TERRAIN), seg=c.get("obstruct", True),
                        car=False)
    return pid, rgba


def car_masks(E, px=None, thresh=0.25, core=1.6, grow=0.25, reach=8.0):
    """Fit the camera car mask of every panorama (out/groundview/<area>/carmask/<pid>.npz and a preview .png)."""
    import scipy.ndimage as ndi

    c = E.control()
    px = E.G.px
    objects(E.area)
    E.bmask()
    out = E.out / "carmask"
    out.mkdir(exist_ok=True)
    for f in out.glob("*.npz"):
        f.unlink()
    E._carmasks = {}
    pids = [pid for pid in sorted(E.windows) if used(E, c, pid)]
    _E.update(ed=E, control=c)
    proj = dict(fork_imap(_proj_nocar, pids, E.G.px))  # without any car mask (none fitted yet)
    cam = {pid: E.F.to_frame(E.adjusted(pid, E.pose_of(c, pid)).centre[None])[0, :2] for pid in pids}
    k = int(CAR_R / px)
    report = {}
    for pid in pids:
        ca, cb = cam[pid]
        R0, C0 = int((cb - E.G.b0) / px) - k, int((ca - E.G.a0) / px) - k
        n = 2 * k

        def crop(q):
            r0, r1, c0, c1 = E.windows[q]
            out_ = np.zeros((n, n, 4), np.uint8)
            rr0, rr1, cc0, cc1 = max(R0, r0), min(R0 + n, r1), max(C0, c0), min(C0 + n, c1)
            if rr1 > rr0 and cc1 > cc0:
                out_[rr0 - R0:rr1 - R0, cc0 - C0:cc1 - C0] = proj[q][rr0 - r0:rr1 - r0, cc0 - c0:cc1 - c0]
            return out_

        yy, xx = np.mgrid[0:n, 0:n]
        A = E.G.a0 + (C0 + xx + 0.5) * px
        B = E.G.b0 + (R0 + yy + 0.5) * px
        rp = np.hypot(A - ca, B - cb)
        me = crop(pid)
        mv = (me[..., 3] > 0) & (rp < CAR_R)
        Lp = cv2.GaussianBlur(np.log(me[..., :3].astype(np.float32) + 8), (0, 0), 2)
        others = []
        for q in pids:
            d = np.hypot(*(cam[q] - cam[pid]))
            if q == pid or d < 1.5 or d > 20:
                continue
            o = crop(q)
            ov = (o[..., 3] > 0) & (np.hypot(A - cam[q][0], B - cam[q][1]) > 2.8)  # not their own car's ground
            if (ov & mv).sum() < 500:
                continue
            Lq = cv2.GaussianBlur(np.log(o[..., :3].astype(np.float32) + 8), (0, 0), 2)
            ring = ov & mv & (rp > 3.0)
            if ring.sum() > 200:
                Lq = Lq + np.median((Lp - Lq)[ring], axis=0)  # their exposure to ours
            Lq[~ov] = np.nan
            others.append(Lq)
        if len(others) < 2:
            report[pid] = "too few other views: rectangle"
            continue
        St = np.stack(others)
        med = np.nanmedian(St, axis=0)
        cnt = np.isfinite(St[..., 0]).sum(0)
        # differs from at least two of the other views (the second-smallest difference): one other view that smears a
        # wall or a car over this ground (seen from where it cannot see it) does not make this view's clean ground "car"
        dq = np.sort(np.where(np.isfinite(St[..., 0]), np.abs(Lp[None] - St).mean(-1), np.inf), axis=0)
        diff = dq[1] if len(others) >= 2 else dq[0]
        del St, dq
        bad = mv & (cnt >= 2) & (diff > thresh) & (rp < reach)
        bad = ndi.binary_opening(bad, iterations=3)  # no thin lines (a marking a few cm off between views)
        bad = ndi.binary_closing(bad, iterations=3)
        lab, nl = ndi.label(bad)
        touch = np.unique(lab[(rp < core) & (lab > 0)])
        m = np.isin(lab, touch[touch > 0])
        # the car's own shadow: beside the car (not touching it when the sun is high), darker than every other view
        dark = np.nanmean(Lp - med, axis=-1) < -0.3
        for i in range(1, nl + 1):
            comp = lab == i
            if comp.sum() * px * px > 0.4 and np.median(dark[comp]) and rp[comp].min() < 6.0:
                m |= comp
        m = ndi.binary_dilation(m, iterations=int(grow / px))
        np.savez_compressed(out / f"{pid}.npz", mask=m, a0=E.G.a0 + C0 * px, b0=E.G.b0 + R0 * px, px=px)
        prev = me[..., :3].copy()
        prev[m] = (prev[m] * 0.4 + np.array([255, 0, 160]) * 0.6).astype(np.uint8)
        Image.fromarray(prev).save(out / f"{pid}.png")
        report[pid] = f"{m.sum() * px * px:.1f} m2 masked"
    (out / "report.json").write_text(json.dumps(report, indent=1))
    for f in list(E.cache.glob("*.webp")):
        f.unlink()
    print("\n".join(f"  {k[:8]} {v}" for k, v in sorted(report.items())), flush=True)


def warm(E):
    objects(E.area)
    E.bmask()
    align = E.out / "align.json"
    if align.exists():
        GS._ALIGN.update(json.loads(align.read_text()))
    c = E.control()
    t = c.get("terrain", DEFAULT_TERRAIN)
    todo = [pid for pid in sorted(E.windows) if not E.proj_path(pid, E.pose_of(c, pid), t, c.get("obstruct", True))[0].exists()]
    if not todo:
        return
    print(f"projecting {len(todo)} panoramas at {E.px * 100:.0f} cm ({jobs()} workers) ...", flush=True)
    _E.update(ed=E, control=c)
    for pid, rec, err in fork_imap(_warm, todo, E.G.px):
        if err:
            print("  failed", pid, err, flush=True)
        elif rec is not None:
            GS._ALIGN[pid] = rec
    align.write_text(json.dumps({k: v for k, v in GS._ALIGN.items() if k != "_posefit"}, indent=0))
    print("done", flush=True)


# -------------------------------------------------------------------- full resolution render
def stroke_masks(E, pid, strokes, shape):
    """Exclude / prefer masks of one panorama on its window, painting its strokes in order (erase clears both)."""
    r0, r1, c0, c1 = E.windows[pid]
    ex = np.zeros(shape, np.uint8)
    pr = np.zeros(shape, np.uint8)
    for s in strokes:
        if s.get("pid") != pid:
            continue
        pts = np.asarray(s["pts"], float)
        pix = np.c_[(pts[:, 0] - E.G.a0) / E.G.px - c0, (pts[:, 1] - E.G.b0) / E.G.px - r0]
        th = max(1, int(round(2 * s["r"] / E.G.px)))
        layers = {"exclude": [(ex, 1), (pr, 0)], "prefer": [(pr, 1), (ex, 0)], "erase": [(ex, 0), (pr, 0)]}[s["mode"]]
        for m, val in layers:
            q = np.round(pix * 4).astype(np.int32)
            if len(q) == 1:
                cv2.circle(m, tuple(q[0]), th * 2, val, -1, shift=2)
            else:
                cv2.polylines(m, [q], False, val, th, lineType=cv2.LINE_8, shift=2)
    return ex > 0, pr > 0


# The rear of a Google panorama is stitched worse than the front (more seams, smears where the cameras overlap),
# so ground seen behind the car counts as up to BACK_K m farther: (1 - cos(angle from the heading)) / 2 x BACK_K.
BACK_K = 4.0


def back_penalty(E, pid, d_ab, k):
    f = E.fwd(pid)
    if f is None or k == 0:
        return 0.0
    p = E.panos[pid]
    h = E.F.to_frame(np.r_[p.centre[:2] + f, 0.0][None])[0, :2] - E.F.to_frame(np.r_[p.centre[:2], 0.0][None])[0, :2]
    h /= np.linalg.norm(h)
    cosv = (d_ab @ h) / np.maximum(np.linalg.norm(d_ab, axis=-1), 1e-6)
    return (k * (1 - cosv) / 2).astype(np.float32)


def graze(h):
    """Distance factor of a view of ground h m below the camera (GRAZE_MAX)."""
    return np.clip(RIG_H / np.maximum(h, 1e-3), 1.0, GRAZE_MAX).astype(np.float32)


def _render_one(pid):
    E, c = _E["ed"], _E["control"]
    pc = c.get("panos", {}).get(pid, {})
    xyimg = None
    pose = E.pose_of(c, pid)
    rgba, r, lab = E.project(pid, pose, image=xyimg, terrain=c.get("terrain", DEFAULT_TERRAIN),
                              seg=c.get("obstruct", True), labels=True)
    ok = rgba[..., 3] > 0
    max_r = float(pc.get("max_r", c.get("default_max_r", E.far)))
    ok &= r < max_r
    ex, pr = stroke_masks(E, pid, c.get("strokes", []), ok.shape)
    ok &= ~ex
    q = float(E.bal.get(pid, {}).get("quality", 0.0))  # how sharp this panorama is compared with the others
    _, z, _ = E.base(pid)
    P = E.adjusted(pid, pose)
    d = r * graze(P.centre[2] - z) * (1 + float(pc.get("bias", 0.0))) - pr * PREFER - float(c.get("sharp_k", E.sharp_k)) * q
    r0, r1, c0, c1 = E.windows[pid]
    ab = np.dstack(np.meshgrid(E.G.a0 + (np.arange(c0, c1) + 0.5) * E.G.px, E.G.b0 + (np.arange(r0, r1) + 0.5) * E.G.px))
    cam = E.F.to_frame(P.centre[None])[0, :2]
    d = d + back_penalty(E, pid, ab - cam, float(c.get("back_k", BACK_K)))
    gain = bal_gain(E.bal.get(pid, ZERO_BAL), ab - cam, rgba[..., :3]) * float(pc.get("bright", 1.0))
    rgb = np.clip((rgba[..., :3].astype(np.float32) + 4.0) * gain - 4.0, 0, 255).astype(np.uint8)  # as fitted: log(I + 4)
    # for the photo-consistency test (CONS_*): this view's log colour blurred over CONS_SIGMA on a 10 cm grid
    s = max(1, int(round(0.1 / E.G.px)))
    okf = ok.astype(np.float32)
    lg = np.log(rgb.astype(np.float32) + 4.0) * okf[..., None]
    sig = CONS_SIGMA / E.G.px
    num = cv2.GaussianBlur(lg, (0, 0), sig)
    den = cv2.GaussianBlur(okf, (0, 0), sig)
    sl = (slice((-r0) % s, None, s), slice((-c0) % s, None, s))  # on the global 10 cm grid (choose_and_blend's)
    cons = (num / np.maximum(den, 1e-3)[..., None])[sl].astype(np.float16)
    cons[(den[sl] < 0.5) | ~ok[sl]] = np.nan
    near = ok & (r <= 10) if E.area.meta.get("studio_ground") else None
    return pid, rgb, np.where(ok, d, np.inf).astype(np.float32), lab, near, ((r0 + (-r0) % s) // s, (c0 + (-c0) % s) // s, cons)


# -------------------------------------------------------------------- orthophoto where no panorama sees the ground
def ortho_fill(E, img, seen, out):
    """Fill what no panorama sees with the orthophoto (16 cm, 2025): shifted onto the panorama mosaic (it sits a few dm
    off the lidar) by phase correlation of the two, and brought to the mosaic's colours by a smooth gain map (fitted where
    both exist, carried on into the gaps). Building footprints get the roof, darkened, so they read as "not ground".
    Writes ortho_shift.json; returns the filled image and the fill mask."""
    from scipy.ndimage import gaussian_filter

    G = E.G
    s = max(1, int(round(0.1 / G.px)))
    small = lambda x: cv2.resize(x, (G.W // s, G.H // s), interpolation=cv2.INTER_AREA)
    o0 = ortho_tile(E.area, E.F, G.a0, G.a0 + G.W * G.px, G.b0, G.b0 + G.H * G.px, px=G.px)
    gm = cv2.cvtColor(small(img), cv2.COLOR_RGB2GRAY).astype(np.float32)
    go = cv2.cvtColor(small(o0), cv2.COLOR_RGB2GRAY).astype(np.float32)
    sm = small(seen.astype(np.uint8)) > 0
    edge = lambda g: np.hypot(cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1))
    em, eo = edge(gm) * sm, edge(go) * sm
    (dx, dy), resp = cv2.phaseCorrelate(em, eo, cv2.createHanningWindow(em.shape[::-1], cv2.CV_32F))
    shift = [float(dx * s * G.px), float(dy * s * G.px)]
    if np.hypot(*shift) > 1.0 or resp < 0.02:
        shift = [0.0, 0.0]
    (out / "ortho_shift.json").write_text(json.dumps({"shift_ab_m": [round(v, 3) for v in shift], "response": round(float(resp), 3)}))
    ortho = ortho_tile(E.area, E.F, G.a0 + shift[0], G.a0 + G.W * G.px + shift[0], G.b0 + shift[1],
                       G.b0 + G.H * G.px + shift[1], px=G.px)[:G.H, :G.W]
    # colour: log gain map from where both exist, smooth, carried into the gaps
    so = small(ortho).astype(np.float32)
    sg = small(img).astype(np.float32)
    lg = np.log(sg + 4) - np.log(so + 4)
    w = sm.astype(np.float32)
    sig = 3.0 / (s * G.px)
    num, den = gaussian_filter(lg * w[..., None], (sig, sig, 0)), gaussian_filter(w, sig)[..., None]
    glob = np.median(lg[sm], axis=0)  # away from the panoramas: one colour correction for the whole photo
    gmap = (num + 0.1 * glob) / (den + 0.1)
    gmap = cv2.resize(gmap.astype(np.float32), (G.W, G.H), interpolation=cv2.INTER_LINEAR)
    fill = np.clip((ortho.astype(np.float32) + 4) * np.exp(gmap) - 4, 0, 255)
    bm = E.bmask()
    fill[bm] *= 0.55
    hole = ~seen
    res = img.copy()
    res[hole] = fill[hole].astype(np.uint8)
    return res, hole


def consensus_penalty(Ic, cons, tol=CONS_TOL):
    """(NS, Hc, Wc) True where the view in that slot agrees with none of the others while two others agree with each
    other (photo-consistency, CONS_*). Ic: panorama index per slot on the coarse grid; cons: index -> (row0, col0,
    blurred log colour on the coarse grid, NaN where not seen)."""
    NS, Hc, Wc = Ic.shape
    C = np.full((NS, Hc, Wc, 3), np.nan, np.float32)
    for k, (R0, C0, arr) in cons.items():
        R1, C1 = min(Hc, R0 + arr.shape[0]), min(Wc, C0 + arr.shape[1])
        if R1 <= R0 or C1 <= C0:
            continue
        sub = Ic[:, R0:R1, C0:C1] == k
        a = arr[:R1 - R0, :C1 - C0].astype(np.float32)
        for j in range(NS):
            if sub[j].any():
                C[j, R0:R1, C0:C1][sub[j]] = a[sub[j]]
    valid = np.isfinite(C[..., 0])
    sup = np.zeros((NS, Hc, Wc), np.int8)
    pairs = np.zeros((Hc, Wc), np.int8)
    for j in range(NS):
        for k in range(j + 1, NS):
            ag = valid[j] & valid[k] & (np.abs(C[j] - C[k]).mean(-1) < tol)
            sup[j] += ag
            sup[k] += ag
            pairs += ag
    return valid & (sup == 0) & (pairs > 0)


def choose_and_blend(D, I, RGB, px, coarse=0.1, switch=3.0, window=0.7, rounds=4, feather=0.1, cons=None, cons_m=CONS_M):
    """From the best views per pixel (D: score, smallest wins; I: panorama; RGB), the final image:
    0 photo-consistency (cons, CONS_*): a view that agrees with none of the others where two others agree counts
      cons_m m farther (a trunk, fence, car body or wall face it painted onto the ground);
    1 smooth the choice: on a coarse grid, a view counts `switch` m worse where its neighbours over `window` m chose
      other views, so narrow slivers (behind a post, between two thin occlusions) do not switch to a third view and
      back; the choice forms whole patches with few seams (a few rounds, like ICM);
    2 blend the seams: each view's patch is feathered over `feather` m into its neighbours, so small offsets in colour
      and position across a seam do not show as a hard step.
    Returns the image and the chosen panorama per pixel (-1: none)."""
    NS, H, W = I.shape
    s = max(1, int(round(coarse / px)))
    Dc, Ic = D[:, ::s, ::s], I[:, ::s, ::s]
    if cons is not None:
        pen = consensus_penalty(Ic, cons)
        print(f"photo-consistency: {pen[0].mean():.1%} of the first choices disagree with two agreeing others", flush=True)
        Dc = np.where(pen, Dc + cons_m, Dc)
        # the per-pixel fallback below takes the best of the pixel's own views: re-sort it with the penalty too
        pen_f = cv2.resize(pen.transpose(1, 2, 0).astype(np.uint8), (W, H), interpolation=cv2.INTER_NEAREST)
        pen_f = pen_f.reshape(H, W, NS).transpose(2, 0, 1) > 0
        D = np.where(pen_f, D + cons_m, D)
        del pen_f
    L = Ic[0].copy()
    k = max(3, int(round(window / coarse)) | 1)
    for _ in range(rounds):
        labels = np.unique(L[L >= 0])
        S = {}
        for lab in labels:
            S[lab] = cv2.blur((L == lab).astype(np.float32), (k, k))
        cost = np.full(Dc.shape, np.inf, np.float32)
        for j in range(NS):
            agree = np.zeros(L.shape, np.float32)
            for lab in labels:
                m = Ic[j] == lab
                agree[m] = S[lab][m]
            cost[j] = np.where(np.isfinite(Dc[j]), Dc[j] + switch * (1 - agree), np.inf)
        best = np.argmin(cost, 0)
        Ln = np.take_along_axis(Ic, best[None], 0)[0]
        Ln[~np.isfinite(cost.min(0))] = -1
        if np.array_equal(Ln, L):
            break
        L = Ln
    Lf = cv2.resize(L.astype(np.float32), (W, H), interpolation=cv2.INTER_NEAREST).astype(np.int16)
    # where the coarse choice is not among this pixel's views (an edge), the pixel's own best
    has = (Lf >= 0) & (I == Lf[None]).any(0)
    I0 = I[0] if cons is None else np.take_along_axis(I, np.argmin(D, 0)[None], 0)[0]
    Lf = np.where(has, Lf, I0)
    del I0
    sig = feather / px
    Wt = np.zeros((NS, H, W), np.float32)
    for lab in np.unique(Lf[Lf >= 0]):
        B = cv2.GaussianBlur((Lf == lab).astype(np.float32), (0, 0), sig)
        for j in range(NS):
            m = I[j] == lab
            Wt[j][m] = B[m]
    Wt[~np.isfinite(D)] = 0
    sw = Wt.sum(0)
    img = (Wt[..., None] * RGB.astype(np.float32)).sum(0) / np.maximum(sw, 1e-6)[..., None]
    img = np.where((sw > 1e-6)[..., None], img, RGB[0]).astype(np.uint8)
    return img, Lf


def render(E):
    c = E.control()
    objects(E.area)
    E.bmask()
    align = E.out / "align.json"
    if align.exists():
        GS._ALIGN.update(json.loads(align.read_text()))
    pids = [pid for pid in sorted(E.windows) if used(E, c, pid)]
    off = [pid for pid in sorted(E.windows) if c.get("panos", {}).get(pid, {}).get("on", True) and not used(E, c, pid)]
    if off:
        print(f"left out, standing on a step (on_step): {', '.join(p[:8] for p in off)}", flush=True)
    G = E.G
    NS = 4  # the best views of every pixel are kept, for the photo-consistency test, smoothing the choice and the seams
    D = np.full((NS, G.H, G.W), np.inf, np.float32)
    I = np.full((NS, G.H, G.W), -1, np.int16)
    RGB = np.zeros((NS, G.H, G.W, 3), np.uint8)
    LAB = np.full((NS, G.H, G.W), 255, np.uint8)
    CONS = {}
    print(f"render {G.W} x {G.H} px at {G.px * 100:.1f} cm from {len(pids)} panoramas ({jobs()} workers)", flush=True)
    _E.update(ed=E, control=c)
    close = np.zeros((G.H, G.W), bool)
    for i, (pid, rgb, d, lab, near, cons) in enumerate(fork_imap(_render_one, pids, E.G.px)):
        r0, r1, c0, c1 = E.windows[pid]
        k = pids.index(pid)
        CONS[k] = cons
        dd, ii, cc, ll = D[:, r0:r1, c0:c1], I[:, r0:r1, c0:c1], RGB[:, r0:r1, c0:c1], LAB[:, r0:r1, c0:c1]
        if near is not None:
            # At every visible point, keep the 10–14 m views only if no closer view exists.
            # Remove them before seam smoothing so a distant view cannot bleed back in.
            seen = close[r0:r1, c0:c1]
            first = near & ~seen
            dd[:, first], ii[:, first], ll[:, first] = np.inf, -1, 255
            d[seen & ~near] = np.inf
            seen |= near
        for j in range(NS):  # insert into the sorted top NS
            b = d < dd[j]
            if not b.any():
                continue
            for m in range(NS - 1, j, -1):
                dd[m][b], ii[m][b], cc[m][b], ll[m][b] = dd[m - 1][b], ii[m - 1][b], cc[m - 1][b], ll[m - 1][b]
            dd[j][b], ii[j][b], cc[j][b], ll[j][b] = d[b], k, rgb[b], lab[b]
            d = np.where(b, np.inf, d)
        print(f"  {i + 1}/{len(pids)} {pid}", flush=True)
    cm = float(c.get("consensus", CONS_M))
    img, win = choose_and_blend(D, I, RGB, G.px, cons=CONS if cm > 0 else None, cons_m=cm)
    del CONS
    # what the ground is (segmentation of the panoramas, from the chosen view; for tools.kerbfind)
    # vote of the (up to) three best views, the chosen one counting double: one view's mislabel does not decide
    slot = np.argmax(I == win[None], axis=0)
    chosen = np.take_along_axis(LAB, slot[None], 0)[0]
    cand = np.unique(LAB[LAB != 255])
    best_n = np.zeros(chosen.shape, np.float32)
    labels = chosen.copy()
    for c_ in cand:
        n_ = ((LAB == c_) & np.isfinite(D)).sum(0).astype(np.float32) + (chosen == c_)
        upd = n_ > best_n
        labels[upd] = c_
        best_n[upd] = n_[upd]
    labels[win < 0] = 255
    del D, I, RGB, LAB, best_n
    out = E.out / "edit"
    (out / "tiles").mkdir(parents=True, exist_ok=True)
    Image.fromarray(img).save(out / "groundview_panoramas.jpg", quality=92)  # panoramas only, black = not seen
    rng = np.random.default_rng(3)
    pal = rng.integers(60, 255, (len(pids) + 1, 3)).astype(np.uint8)
    pal[-1] = 0
    Image.fromarray(pal[win]).save(out / "winner.png")
    Image.fromarray(labels).save(out / "labels.png")  # Cityscapes ids (tools.panoseg.LABELS), 255 = none
    img, hole = ortho_fill(E, img, win >= 0, out)
    Image.fromarray(img).save(out / "groundview.jpg", quality=92)
    (out / "winner.json").write_text(json.dumps({"index": pids, "colours": pal[:-1].tolist(),
                                                 "black": "no panorama: orthophoto in groundview.jpg"}))
    A0, A1, B0, B1 = E.extent
    GS.EXTENT_FRAME = (A0, A1, B0, B1)
    small = Image.fromarray(img).resize((G.W // 4, G.H // 4), Image.LANCZOS)
    grid_overlay(small, G.a0, G.b0, G.px * 4, every=5.0).save(out / "overview.jpg", quality=90)
    tp = int(round(20.0 / G.px))
    for r in range(0, G.H, tp):
        for cc in range(0, G.W, tp):
            crop = img[r:r + tp, cc:cc + tp]
            if (crop.sum(-1) > 0).mean() < 0.05:
                continue
            ta, tb = G.a0 + cc * G.px, G.b0 + r * G.px
            grid_overlay(Image.fromarray(crop), ta, tb, G.px).save(out / "tiles" / f"{ta:+.0f}_{tb:+.0f}.jpg", quality=88)
    print(f"seen by panoramas {(win >= 0).mean():.0%}, the rest from the orthophoto; {out}", flush=True)


# -------------------------------------------------------------------- server
PAGE = ROOT / "tools" / "groundedit.html"


class Handler(BaseHTTPRequestHandler):
    E: Editor = None
    job = {"proc": None, "log": []}

    def log_message(self, *a):
        pass

    def _send(self, body, ctype="application/json", code=200, headers=None):
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode()
        elif isinstance(body, str):
            body = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store" if ctype.startswith(("application/json", "text/html")) else "max-age=86400")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _pose(self, q):
        return {k: float(q.get(k, ["0"])[0]) for k in POSE_KEYS}

    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        E = self.E
        try:
            if u.path in ("/", "/index.html"):
                return self._send(PAGE.read_text(), "text/html; charset=utf-8")
            if u.path == "/api/state":
                return self._send(E.state())
            if u.path == "/api/proj":
                pose = self._pose(q)
                wq = E.pose_of(E.control(), q["pid"][0]).get("warp")
                if wq:
                    pose["warp"] = wq
                pid_ = q["pid"][0]
                c_ = E.control()
                if c_.get("panos", {}).get(pid_, {}).get("on", True) and not used(E, c_, pid_):
                    r0, r1, c0, c1 = E.windows[pid_]  # standing on a step (on_step): left out, as in --render
                    buf = io.BytesIO()
                    Image.fromarray(np.zeros((r1 - r0, c1 - c0, 4), np.uint8)).save(buf, "WEBP", lossless=True)
                    return self._send(buf.getvalue(), "image/webp")
                return self._send(E.proj_webp(pid_, pose, q.get("terrain", [DEFAULT_TERRAIN])[0],
                                              q.get("seg", ["1"])[0] == "1"), "image/webp")
            if u.path == "/api/final.jpg":  # the last full render (seams blended, gaps from the orthophoto), at 5 cm
                src = E.out / "edit" / "groundview.jpg"
                f = E.cache.parent / f"final_{int(src.stat().st_mtime)}.jpg"
                if not f.exists():
                    im = Image.open(src)
                    im.resize((im.width // 2, im.height // 2), Image.LANCZOS).save(f, quality=90)
                return self._send(f.read_bytes(), "image/jpeg", headers={"Cache-Control": "no-store"})
            if u.path == "/api/ortho.jpg":
                return self._send(E.ortho_jpg(), "image/jpeg")
            if u.path == "/api/look":
                return self._send(E.look(q["pid"][0], self._pose(q), float(q["a"][0]), float(q["b"][0]),
                                         terrain=q.get("terrain", [DEFAULT_TERRAIN])[0]), "image/jpeg",
                                  headers={"Cache-Control": "no-store"})
            if u.path == "/api/issues":
                return self._send(load_issues(E))
            if u.path.startswith("/issue/"):
                f = (E.out / "issues" / u.path[len("/issue/"):]).resolve()
                if E.out in f.parents and f.is_file():
                    return self._send(f.read_bytes(), "image/jpeg", headers={"Cache-Control": "no-store"})
            if u.path == "/api/render":
                p = self.job["proc"]
                return self._send({"running": p is not None and p.poll() is None, "log": self.job["log"][-12:]})
            if u.path.startswith("/edit/"):
                f = (E.out / "edit" / u.path[len("/edit/"):]).resolve()
                if E.out in f.parents and f.is_file():
                    return self._send(f.read_bytes(), "image/jpeg" if f.suffix == ".jpg" else "image/png")
            return self._send({"error": "not found"}, code=404)
        except Exception as e:  # noqa: BLE001
            return self._send({"error": repr(e)}, code=500)

    def do_POST(self):
        u = urlparse(self.path)
        n = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(n) or b"{}")
        if u.path == "/api/issue":
            with self.E.lock:
                issues = load_issues(self.E)
                iid = max([i["id"] for i in issues] + [0]) + 1
                from datetime import datetime
                issue = {"id": iid, "created": datetime.now().isoformat(timespec="seconds"), "status": "open",
                         **{k: body[k] for k in ("ab", "box", "kind", "text", "winner", "candidates", "view") if k in body}}
                issues.append(issue)
                save_issues(self.E, issues)

            def run(issue=issue):
                try:
                    diagnose(self.E, issue)
                except Exception as e:  # noqa: BLE001
                    print("diagnose failed", issue["id"], repr(e), flush=True)

            threading.Thread(target=run, daemon=True).start()
            return self._send(issue)
        if u.path == "/api/issue/update":
            with self.E.lock:
                issues = load_issues(self.E)
                for i in issues:
                    if i["id"] == body.get("id"):
                        for k in ("status", "text"):
                            if k in body:
                                i[k] = body[k]
                save_issues(self.E, issues)
            return self._send({"ok": True})
        if u.path == "/api/balance":
            return self._send({"bal": auto_balance(self.E, self.E.control())})
        if u.path == "/api/control":
            if "patch" not in body:
                return self._send({"error": "send a patch"}, code=400)
            with self.E.lock:  # merge only what the page changed into the current file
                c = self.E.control()
                for k, v in body["patch"].get("top", {}).items():
                    if v is None:
                        c.pop(k, None)
                    else:
                        c[k] = v
                for pid, kv in body["patch"].get("panos", {}).items():
                    d = c.setdefault("panos", {}).setdefault(pid, {})
                    for k, v in kv.items():
                        if v is None:
                            d.pop(k, None)
                        else:
                            d[k] = v
            self.E.save_control(c)
            return self._send({"ok": True})
        if u.path == "/api/render":
            p = self.job["proc"]
            if p is not None and p.poll() is None:
                return self._send({"running": True})
            cmd = [sys.executable, "-m", "tools.groundedit", self.E.model, "--render", "--px", str(body.get("px", 0.025)),
                   "--far", str(self.E.far)]
            proc = subprocess.Popen(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            self.job.update(proc=proc, log=[" ".join(cmd[2:])])

            def pump():
                for line in proc.stdout:
                    self.job["log"].append(line.rstrip())

            threading.Thread(target=pump, daemon=True).start()
            return self._send({"running": True})
        return self._send({"error": "not found"}, code=404)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("model", help="ground model (models/<model>.py): its area, frame, extent and layers")
    ap.add_argument("--serve", type=int, default=8768)
    ap.add_argument("--px", type=float)
    ap.add_argument("--far", type=float, default=40.0)  # how far a panorama can paint; the nearest still wins
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--balance", action="store_true", help="fit the brightness balance from the cached previews")
    ap.add_argument("--bundle", type=int, nargs="?", const=3, help="make overlapping panoramas agree (rounds)")
    ap.add_argument("--warp", type=int, nargs="?", const=3, help="fit a smooth image warp per panorama (rounds)")
    ap.add_argument("--diagnose", type=int, nargs="*", help="(re)make the diagnosis sheets of these reports (all open if none)")
    ap.add_argument("--carmasks", action="store_true", help="find each panorama's camera car and shadow (replaces the rectangle)")
    ap.add_argument("--orthofill", action="store_true", help="fill the last render's gaps with the orthophoto (no re-render)")
    ap.add_argument("--savepose", action="store_true", help="write the fitted poses into the area pose file (all tools use it)")
    ap.add_argument("--misalign", action="store_true", help="measure how far overlapping panoramas disagree (+ camera heights)")
    ap.add_argument("--heights", action="store_true", help="camera heights above the lidar ground per panorama (G1, RIG_H)")
    ap.add_argument("--fitposes", nargs="*", help="fit the panorama poses to the lidar intensity (all, or these id prefixes)")
    ap.add_argument("--control", help="--misalign / --heights: read this control file instead of control.json (read-only; "
                                     "e.g. a candidate from tools.featarea --report)")
    ap.add_argument("--ties", metavar="FILE", help="--bundle: feature ties as extra rows (tools.featarea --export-ties; "
                                                  "hold-out points are never used)")
    ap.add_argument("--tie-w", type=float, default=1.0, help="--ties: weight of a tie observation (sigma TIE_SIG_REF) "
                                                             "against one tile axis")
    ap.add_argument("--into", metavar="PATH", help="--bundle / --warp: work on (and write) this control file instead of "
                                                   "control.json, starting from a copy of control.json if it does not "
                                                   "exist (a candidate for --misalign --control)")
    ap.add_argument("--accept-beyond", type=float, nargs="?", const=2.5, metavar="M",
                    help="--fitposes: also keep fits beyond the 4-unit test that gain >= 0.01 and move <= M m (Google seeds)")
    ap.add_argument("--context", type=float, default=5.0, help="surrounding survey metres for overlap and height checks")
    a = ap.parse_args(argv)
    if a.render:
        render(Editor(a.model, px=a.px or 0.025, far=a.far))
        return
    px = a.px or (0.04 if a.far <= 25 else 0.05)
    # Pair agreement rejects every pixel beyond 14 m. Preserve the requested pixel size.
    far = min(a.far, 14.0) if a.misalign else a.far
    E = Editor(a.model, px=px, far=far, context=a.context)
    if a.control:
        if not (a.misalign or a.heights):
            raise SystemExit("--control is read-only: only with --misalign / --heights")
        E.control_path = Path(a.control).resolve()
        E.save_control = None  # never written
        print(f"control: {E.control_path} (read-only)", flush=True)
    if a.diagnose is not None:
        objects(E.area)
        for i in load_issues(E):
            if (a.diagnose and i["id"] in a.diagnose) or (not a.diagnose and i.get("status") == "open"):
                print(diagnose(E, i), flush=True)
        return
    if a.carmasks:
        car_masks(E)
        return
    if a.orthofill:
        out = E.out / "edit"
        src = out / "groundview_panoramas.jpg"
        if not src.exists():
            (out / "groundview.jpg").rename(src)
        img = np.asarray(Image.open(src).convert("RGB"))
        seen = np.asarray(Image.open(out / "winner.png").convert("RGB")).sum(-1) > 0
        res, hole = ortho_fill(E, img, seen, out)
        Image.fromarray(res).save(out / "groundview.jpg", quality=92)
        A0, A1, B0, B1 = E.extent
        GS.EXTENT_FRAME = (A0, A1, B0, B1)
        grid_overlay(Image.fromarray(res).resize((E.G.W // 4, E.G.H // 4), Image.LANCZOS), E.G.a0, E.G.b0, E.G.px * 4,
                     every=5.0).save(out / "overview.jpg", quality=90)
        print(f"filled {hole.mean():.0%} from the orthophoto; shift {(out / 'ortho_shift.json').read_text()}")
        return
    if a.into:
        if not (a.bundle or a.warp):
            raise SystemExit("--into: only with --bundle / --warp")
        into_control(E, a.into)
    if a.ties and not a.bundle:
        raise SystemExit("--ties: only with --bundle")
    if a.savepose:
        save_poses(E)
        return
    if a.bundle:
        if a.ties:
            E.ties_src = str(Path(a.ties).name)
        bundle(E, a.bundle, ties=load_ties(a.ties) if a.ties else None, tie_w=a.tie_w)
        return
    if a.warp:
        bundle_warp(E, a.warp)
        return
    if a.misalign:
        resp = []
        sh, pairs = misalignment(E, E.control(), offset=1.5, responses=resp)  # tiles half a tile off the ones the fits use
        if not len(sh):
            print("G1 on reliable tiles: FAIL (no overlapping textured ground)")
            print_heights(height_report(E, E.control()))
            return
        d = np.linalg.norm(sh, axis=1)
        print(f"{len(d)} tiles in {len(set(pairs))} pairs: shift median {np.median(d) * 100:.1f} cm, "
              f"p75 {np.percentile(d, 75) * 100:.1f}, p90 {np.percentile(d, 90) * 100:.1f} cm")
        rel = np.asarray(resp) >= RELIABLE_RESP
        dr = d[rel]
        ok_n = rel.sum() >= max(RELIABLE_MIN, RELIABLE_SHARE * len(d))
        if len(dr):
            med, p90 = np.median(dr) * 100, np.percentile(dr, 90) * 100
            print(f"reliable (response >= {RELIABLE_RESP}): {rel.sum()} tiles in {len({pairs[i] for i in np.flatnonzero(rel)})} "
                  f"pairs: shift median {med:.1f} cm, p75 {np.percentile(dr, 75) * 100:.1f}, p90 {p90:.1f} cm")
            ok = ok_n and med <= 12 and p90 <= 35
            print(f"G1 on reliable tiles: {'PASS' if ok else 'FAIL'} (median <= 12, p90 <= 35 cm, >= {RELIABLE_MIN} tiles and "
                  f">= {RELIABLE_SHARE:.0%} of all; plus the visual check of the ground view, build-ground skill)")
        else:
            print("G1 on reliable tiles: FAIL (no reliable samples)")
        print_heights(height_report(E, E.control()))
        return
    if a.heights:
        print_heights(height_report(E, E.control()), all_rows=True)
        return
    if a.fitposes is not None:
        FIT_LIMITS["beyond_m"] = a.accept_beyond
        fit_all(E, [p for p in E.windows if any(p.startswith(q) for q in a.fitposes)] or None)
        return
    warm(E)
    if a.balance:
        auto_balance(E, E.control())
        return
    Handler.E = E
    print(f"ground editor on http://127.0.0.1:{a.serve}/  (edits -> {E.control_path})", flush=True)
    ThreadingHTTPServer(("127.0.0.1", a.serve), Handler).serve_forever()


if __name__ == "__main__":
    main()
