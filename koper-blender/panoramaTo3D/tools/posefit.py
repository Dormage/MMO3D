"""Correct each panorama's pose so the lidar kerbs land on the kerbs in the photo.

    uv run python -m tools.posefit <model> [--only PANO_PREFIX ...] [--sheet]

The refined poses of the area job are good to ~0.3-1 m near the camera: kerbs drawn from the lidar run beside the
kerbs in the photo. For every panorama this fits a small turn (yaw, pitch, roll) and shift (x, y, z) of the
camera that brings the projected kerb edges (face bottom at road level and top edge, from the kerbs layer, 3-25 m
from the camera, lines of sight not blocked by lidar objects) onto edges in the photo: chamfer matching on the
distance transform of the photo's edges, coarse to fine (1024 -> 4096 px wide), robust (distances truncated).
Only the lidar is trusted for position (the orthophoto sits ~0.3 m off it), so painted markings are not used.

By default it starts from the poses already in the pose file and keeps a pose (and its warp) where it finds
no clearly better fit; --fresh starts from the job's refined poses as before.
The cameras of a job share a height error (here the refined poses sit ~0.4 m too high): a first pass fits every
panorama freely and takes the median height change as the common correction; the second pass fits each
panorama around it. Writes models/data/poses/<area folder>.json: {pano id: {centre, cam_from_world, fit}}, which
p3d.area.Area uses instead of the job's refined poses. A fit is kept only if it lowers the cost clearly, moves the
camera less than 1.5 m and does not end on a bound; the others get the common height correction only. --sheet writes out/<model>/posefit/<pano>.jpg (kerbs before red, after green).
"""
from __future__ import annotations

import argparse
import importlib
import json

import cv2
import numpy as np
from PIL import Image
from scipy.optimize import minimize
from scipy.spatial.transform import Rotation

from p3d.area import Area, pose_file
from tools.common import ROOT, jobs, layer_file
from tools.groundsheets import _visible, surface_model



def kerb_points(F, T, kerbs, step=0.1):
    """3D points along every kerb's edges (kerbs: a kerbs.json path): (n, 3) world points and a weight."""
    pts = []
    for k in json.loads(kerbs.read_text())["kerbs"]:
        h = float(k.get("height_m") or 0.0)
        L = np.asarray(k["line"], float)
        if len(L) < 2:
            continue
        seg = np.linalg.norm(np.diff(L, axis=0), axis=1)
        s = np.r_[0, np.cumsum(seg)]
        t = np.arange(0, s[-1], step)
        ab = np.c_[np.interp(t, s, L[:, 0]), np.interp(t, s, L[:, 1])]
        xy = F.to_world(np.c_[ab, np.zeros(len(ab))])[:, :2]
        low = np.min([T(xy + o) for o in 0.35 * np.array([[1, 0], [-1, 0], [0, 1], [0, -1], [0, 0]])], axis=0)
        pts.append(np.c_[xy, low])
        if h >= 0.06:  # the top edge of the face: a second edge in the photo
            pts.append(np.c_[xy, low + h])
    return np.vstack(pts)


def edge_dt(img, width):
    g = cv2.cvtColor(cv2.resize(img, (width, width // 2), interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY)
    g = cv2.GaussianBlur(g, (3, 3), 0)
    med = float(np.median(g))
    e = cv2.Canny(g, 0.5 * med, 1.2 * med)
    return cv2.distanceTransform((e == 0).astype(np.uint8), cv2.DIST_L2, 3)


def posed(p, x):
    """(centre, R) of panorama p moved by x = (yaw, pitch, roll deg, dx, dy, dz m)."""
    dR = Rotation.from_euler("zyx", x[:3], degrees=True).as_matrix()  # world-frame turn about the camera
    return p.centre + x[3:], p.R @ dR.T


def project(c, R, P, W, H):
    q = (P - c) @ R.T
    rng = np.linalg.norm(q, axis=-1)
    lon = np.arctan2(q[..., 0], q[..., 2])
    lat = np.arcsin(np.clip(-q[..., 1] / np.maximum(rng, 1e-9), -1, 1))
    return (lon / (2 * np.pi) + 0.5) * W, (0.5 - lat / np.pi) * H


def cost(x, p, P, dt, tau, dz0=0.0):
    c, R = posed(p, x)
    H, W = dt.shape
    u, v = project(c, R, P, W, H)
    d = cv2.remap(dt, (u - 0.5).astype(np.float32)[None], (v - 0.5).astype(np.float32)[None], cv2.INTER_LINEAR,
                  borderMode=cv2.BORDER_WRAP)[0]
    # priors: a shift along a straight street barely changes the kerbs' image, so keep it small unless the photo asks
    return (float(np.minimum(d, tau).mean()) + 0.3 * float(np.sum(np.square(x[3:5]))) + 0.05 * float((x[5] - dz0) ** 2)
            + 0.01 * float(np.sum(np.square(x[:3]))))


def fit(p, P, dz0=0.0, dz_range=0.3):
    """dz0: the camera height error common to all panoramas of the job (first pass: 0)."""
    img = p.image()
    x = np.array([0, 0, 0, 0, 0, dz0], float)
    out = {}
    for width, tau in ((1024, 10.0), (2048, 10.0), (4096, 8.0)):
        dt = edge_dt(img, width)
        c0 = cost(np.zeros(6), p, P, dt, tau)
        r = minimize(cost, x, args=(p, P, dt, tau, dz0), method="Powell",
                     options={"xtol": 1e-3, "ftol": 1e-4, "maxiter": 4000},
                     bounds=[(-2.5, 2.5)] * 3 + [(-1.5, 1.5)] * 2 + [(dz0 - dz_range, dz0 + dz_range)])
        x = r.x
        out[width] = (c0, float(r.fun))
    return x, out


def sheet(p, P, x, path):
    img = p.image()
    W, H = 4096, 2048
    small = cv2.resize(img, (W, H), interpolation=cv2.INTER_AREA)
    for xx, col in ((np.zeros(6), (255, 40, 40)), (x, (40, 255, 40))):
        c, R = posed(p, xx)
        u, v = project(c, R, P, W, H)
        for a, b in zip(u.astype(int), v.astype(int)):
            if 0 <= a < W and 0 <= b < H:
                small[max(b - 1, 0):b + 1, max(a - 1, 0):a + 1] = col
    Image.fromarray(small[H // 2 - 100: H * 3 // 4 + 200]).save(path, quality=85)


_CTX = None
_PREV: dict = {}


def _one(item):
    """Fit one panorama: (pid, {centre, cam_from_world, fit})."""
    pid, p, dz0, write, dz_range = item
    a, K, dsm, outdir = _CTX
    d = np.linalg.norm(K[:, :2] - p.centre[:2], axis=1)
    P = K[(d > 3) & (d < 25)]
    if len(P):
        P = P[_visible(dsm, np.asarray(p.centre, float), P)]
    rec = {"n_points": int(len(P)), "dz_common": round(dz0, 3)}
    x = np.array([0, 0, 0, 0, 0, dz0], float)
    ok = False
    if len(P) >= 150:
        xf, stages = fit(p, P, dz0, dz_range)
        c_before, c_after = stages[4096]
        at_bound = np.abs(xf[:3]).max() > 2.45 or abs(xf[5] - dz0) > dz_range - 0.01
        ok = c_after < 0.85 * c_before and np.linalg.norm(xf[3:5]) < 1.5 and not at_bound
        rec.update(cost_before=round(c_before, 2), cost_after=round(c_after, 2),
                   turn_deg=np.round(xf[:3], 2).tolist(), shift_m=np.round(xf[3:], 3).tolist())
        if ok:
            x = xf
    prev = _PREV.get(pid)
    if not ok and prev is not None and prev.get("fit", {}).get("kept") == "fit":
        # starting from a pose that was already fitted (tools.groundedit): keep it as it is
        return pid, {**prev, "fit": {**prev["fit"], "posefit_rerun": {**rec, "kept": "no better fit, unchanged"}}}
    # a panorama without a good fit still gets the common height correction
    rec["kept"] = "fit" if ok else "height only"
    c, R = posed(p, x)
    if write and a.sheet and len(P):
        sheet(p, P, x, outdir / f"{pid[:6]}.jpg")
    out = {"centre": c.tolist(), "cam_from_world": R.tolist(), "fit": rec}
    if p.warp is not None:
        out["warp"] = p.warp
    return pid, out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--sheet", action="store_true")
    ap.add_argument("--dz", type=float, help="common camera height correction (default: fitted in a first pass)")
    ap.add_argument("--fresh", action="store_true", help="start from the job's refined poses, not the pose file")
    a = ap.parse_args(argv)
    mod = importlib.import_module(f"models.{a.model}")
    # start from the poses in the pose file (fitted before, e.g. by tools.groundedit: lidar intensity + the
    # panoramas made to agree + smooth warp); --fresh starts again from the job's refined poses
    area = Area(ROOT / mod.AREA, corrected=not a.fresh)
    F, T = mod.FRAME, area.terrain
    K = kerb_points(F, T, layer_file(mod, "kerbs", prefer="base"))  # the lidar-stepped kerbs (base layer)
    dsm = surface_model(area)
    path = pose_file(area.dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    poses = json.loads(path.read_text()) if path.exists() else {}
    if not a.fresh:
        _PREV.update(poses)
    outdir = ROOT / "out" / a.model / "posefit"
    outdir.mkdir(parents=True, exist_ok=True)
    global _CTX
    _CTX = (a, K, dsm, outdir)

    def run(dz0, write, dz_range=0.3):
        items = [(pid, p, dz0, write, dz_range) for pid, p in sorted(area.panos.items())
                 if not a.only or any(pid.startswith(o) for o in a.only)]
        n = jobs()
        if n > 1:  # one panorama per worker (fork shares the lidar, kerb points and surface model)
            import multiprocessing as mp
            with mp.get_context("fork").Pool(n) as pool:
                done = pool.map(_one, items, chunksize=1)
        else:
            done = [_one(it) for it in items]
        for pid, rec in done:
            if write:
                print(pid[:6], rec["fit"])
        return dict(done)

    if a.dz is None:
        first = run(0.0, False, dz_range=0.9)
        dzs = [v["fit"]["shift_m"][2] for v in first.values() if v["fit"]["kept"] == "fit"]
        a.dz = float(np.median(dzs)) if dzs else 0.0
        print(f"common camera height correction {a.dz:+.3f} m (median of {len(dzs)} fits)")
    poses.update(run(a.dz, True))
    path.write_text(json.dumps(poses, indent=1))
    kept = sum(1 for v in poses.values() if v.get("fit", {}).get("kept") == "fit")
    print(f"{kept} of {len(poses)} panoramas corrected -> {path}")


if __name__ == "__main__":
    main()
