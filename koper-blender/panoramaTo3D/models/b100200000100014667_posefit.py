"""Pose fit for building 100200000100014667 (Titov trg, old town), against the buildings in the lidar.

    uv run python -m models.b100200000100014667_posefit [--only PREFIX ...] [--sheet]

The job's COLMAP poses are weak here (23 of 49 registered, photo points 0.7 m median from the lidar) and the area's
poses (models/data/poses/a400700_46050_200x200.json, fitted on the ground's lidar intensity) put several of the
2013-14 pedestrian panoramas metres from where they were: the facade sheets doubled the cornice by 3 m. This fits
every job panorama to the edges of the buildings around the square instead (all within ~80 m: roof eaves and steps
between roofs from the area lidar, 0.25 m surface model), by chamfer matching on the photo's edges like
tools.posefit does with kerbs: a turn (yaw, pitch, roll) and shift (x, y, z) per panorama, from several starts
(the area pose, the job's COLMAP pose, shifts of up to 4 m around them), coarse to fine.

Writes models/data/building_poses/b100200000100014667.json ({pano id: {centre, cam_from_world, warp, fit}} in the
job's frame), which the model loads as POSES; --sheet writes out/b100200000100014667/posefit/<pano>.jpg (edges at
the start pose red, fitted green).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from scipy.ndimage import grey_closing
from scipy.optimize import minimize
from scipy.spatial.transform import Rotation

from p3d.area import Area
from p3d.data import Job, apply_warp
from tools.common import ROOT, jobs
from tools.groundsheets import _visible, surface_model

JOB = ROOT / "100200000100014667"
AREA = ROOT / "areas" / "a400700_46050_200x200"
OUT = ROOT / "models" / "data" / "building_poses" / "b100200000100014667.json"
SHEETS = ROOT / "out" / "b100200000100014667" / "posefit"
BOX = (-110.0, 80.0, -90.0, 110.0)  # area frame x0 x1 y0 y1 for the edges (the square and its streets)


def building_edges(area, res=0.25):
    """3D points along the roof edges of every building (class 6): cells with a drop of > 2 m to a neighbour."""
    L = area.lidar
    xyz = L["xyz"][L["cls"] == 6]
    x0, x1, y0, y1 = BOX
    k = (xyz[:, 0] > x0) & (xyz[:, 0] < x1) & (xyz[:, 1] > y0) & (xyz[:, 1] < y1)
    xyz = xyz[k]
    nx, ny = int((x1 - x0) / res), int((y1 - y0) / res)
    ij = ((xyz[:, :2] - [x0, y0]) / res).astype(int)
    ok = (ij[:, 0] >= 0) & (ij[:, 0] < nx) & (ij[:, 1] >= 0) & (ij[:, 1] < ny)
    ij, z = ij[ok], xyz[ok, 2]
    top = np.full((ny, nx), -1e9, np.float32)
    np.maximum.at(top, (ij[:, 1], ij[:, 0]), z.astype(np.float32))
    yy, xx = np.mgrid[0:ny, 0:nx]
    cx, cy = x0 + (xx + 0.5) * res, y0 + (yy + 0.5) * res
    g = area.terrain(np.stack([cx, cy], -1))
    Z = np.where(top > -1e8, top, g).astype(np.float32)
    Z = grey_closing(Z, size=3)  # fill single missing cells inside roofs
    pts = []
    for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        nb = np.roll(Z, (-dy, -dx), axis=(0, 1))
        e = (Z - nb > 2.0) & (Z - g > 2.5)
        e[[0, -1], :] = False
        e[:, [0, -1]] = False
        r, c = np.nonzero(e)
        pts.append(np.c_[cx[r, c] + dx * res * 0.5, cy[r, c] + dy * res * 0.5, Z[r, c]])
    P = np.unique(np.round(np.vstack(pts), 3), axis=0)
    return P


def edge_dt(img, width):
    g = cv2.cvtColor(cv2.resize(img, (width, width // 2), interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY)
    g = cv2.GaussianBlur(g, (3, 3), 0)
    med = float(np.median(g))
    e = cv2.Canny(g, 0.5 * med, 1.2 * med)
    dt = cv2.distanceTransform((e == 0).astype(np.uint8), cv2.DIST_L2, 3)
    black = cv2.resize((img.max(axis=2) < 3).astype(np.uint8), (width, width // 2), interpolation=cv2.INTER_NEAREST)
    dt[black > 0] = 1e3  # tiles that were not downloaded (partial panoramas)
    return dt


def posed(c0, R0, x):
    dR = Rotation.from_euler("zyx", x[:3], degrees=True).as_matrix()
    return c0 + x[3:], R0 @ dR.T


def project(c, R, P, W, H, warp):
    q = (P - c) @ R.T
    rng = np.linalg.norm(q, axis=-1)
    lon = np.arctan2(q[..., 0], q[..., 2])
    lat = np.arcsin(np.clip(-q[..., 1] / np.maximum(rng, 1e-9), -1, 1))
    u, v = (lon / (2 * np.pi) + 0.5) * W, (0.5 - lat / np.pi) * H
    if warp is not None:
        u, v = apply_warp(u, v, W, H, warp)
    return u, v


def cost(x, c0, R0, warp, P, dt, tau, zg):
    c, R = posed(c0, R0, x)
    H, W = dt.shape
    u, v = project(c, R, P, W, H, warp)
    d = cv2.remap(dt, (u - 0.5).astype(np.float32)[None], (v - 0.5).astype(np.float32)[None], cv2.INTER_LINEAR,
                  borderMode=cv2.BORDER_WRAP)[0]
    h = c[2] - zg  # camera height above the terrain: 2.0-3.0 m for both the trekker and the car
    return (float(np.minimum(d, tau).mean()) + 0.02 * float(np.sum(np.square(x[3:5]))) + 4.0 * max(0.0, abs(h - 2.5) - 0.5) ** 2
            + 0.005 * float(np.sum(np.square(x[:3]))))


def fit_one(c0, R0, warp, P, img, zg_fn, starts):
    """Best (x, cost) from the starts, coarse to fine. x = (yaw, pitch, roll deg, dx, dy, dz m)."""
    lim = 10 if _CTX.get("wide") else 7
    bounds = [(-8, 8)] * 3 + [(-lim, lim)] * 2 + [(-2.0, 2.0)]
    dt = edge_dt(img, 1664)
    cands = []
    for s in starts:
        zg = float(zg_fn(c0[:2] + s[3:5]))
        r = minimize(cost, s, args=(c0, R0, warp, P, dt, 12.0, zg), method="Powell", bounds=bounds,
                     options={"xtol": 1e-2, "ftol": 1e-3, "maxiter": 2000})
        cands.append((float(r.fun), r.x))
    cands.sort(key=lambda t: t[0])
    best = []
    for width, tau in ((3328, 10.0), (6656, 8.0)):
        dt = edge_dt(img, width)
        res = []
        for f, x in cands[:3]:
            zg = float(zg_fn(c0[:2] + x[3:5]))
            r = minimize(cost, x, args=(c0, R0, warp, P, dt, tau, zg), method="Powell", bounds=bounds,
                         options={"xtol": 1e-3, "ftol": 1e-4, "maxiter": 4000})
            res.append((float(r.fun), r.x))
        res.sort(key=lambda t: t[0])
        cands = res
        best.append(res[0])
    zg0 = float(zg_fn(c0[:2]))
    c_start = cost(np.zeros(6), c0, R0, warp, P, dt, 8.0, zg0)
    return cands[0][1], c_start, cands[0][0]


_CTX: dict = {}


def visible_edges(c, P, dsm):
    d = np.linalg.norm(P[:, :2] - c[:2], axis=1)
    Q = P[(d > 4) & (d < 80)]
    # the edge is the top of a wall: look at a point 0.3 m above it so the roof itself does not block it
    return Q[_visible(dsm, c, Q + [0, 0, 0.3], steps=24, margin=0.2)]


def _run(item):
    pid, c0, R0, warp, starts_c = item
    area, P, dsm, sheet = _CTX["area"], _CTX["P"], _CTX["dsm"], _CTX["sheet"]
    img = np.asarray(Image.open(JOB / "panoramas" / f"{pid}_medium.jpg").convert("RGB"))
    Q = visible_edges(c0, P, dsm)
    rec = {"n_points": int(len(Q))}
    if len(Q) < 300:
        rec["kept"] = "too few edges"
        return pid, c0, R0, warp, rec
    starts = []
    for sc in starts_c:  # other start poses (e.g. the job's COLMAP pose) as offsets from c0
        grid = (-8, -6, -4, -2, 0, 2, 4, 6, 8) if _CTX.get("wide") else (-4, -2, 0, 2, 4)
        for dx in grid:
            for dy in grid:
                starts.append(np.array([sc[0], 0, 0, sc[1] + dx, sc[2] + dy, sc[3]], float))
    x, c_start, c_end = fit_one(c0, R0, warp, Q, img, area.terrain, starts)
    c, R = posed(c0, R0, x)
    Q2 = visible_edges(c, P, dsm)
    rec.update(cost_start=round(c_start, 2), cost_fit=round(c_end, 2), turn_deg=np.round(x[:3], 2).tolist(),
               shift_m=np.round(x[3:], 2).tolist(), height_above_ground=round(float(c[2] - area.terrain(c[None, :2])[0]), 2),
               n_points_after=int(len(Q2)), kept="fit")
    if sheet:
        W, H = 3328, 1664
        small = cv2.resize(img, (W, H), interpolation=cv2.INTER_AREA)
        for cc, RR, col in ((c0, R0, (255, 40, 40)), (c, R, (40, 255, 40))):
            u, v = project(cc, RR, Q, W, H, warp)
            for a, b in zip(u.astype(int) % W, v.astype(int)):
                if 0 <= b < H:
                    small[max(b - 1, 0):b + 1, max(a - 1, 0):a + 1] = col
        Image.fromarray(small[H // 6: H * 2 // 3]).save(SHEETS / f"{pid}.jpg", quality=85)
    return pid, c, R, warp, rec


CENTRE_AREA = np.array([-17.5, 36.7])  # this building's centre in the area frame
LOCAL_R = 35.0                          # local check: roof edges within this distance of the building


def score(c, R, warp, Q, dt, tau=8.0):
    """Pure chamfer score: mean distance (px at dt's width, capped at tau) from projected edge points to photo edges."""
    H, W = dt.shape
    u, v = project(c, R, Q, W, H, warp)
    d = cv2.remap(dt, (u - 0.5).astype(np.float32)[None], (v - 0.5).astype(np.float32)[None], cv2.INTER_LINEAR,
                  borderMode=cv2.BORDER_WRAP)[0]
    return float(np.minimum(d, tau).mean())


def _local(item):
    """Score every candidate pose of one panorama on this building's own surroundings, then refine the best one there."""
    pid, cands, warp = item
    P, dsm, area = _CTX["P"], _CTX["dsm"], _CTX["area"]
    img = np.asarray(Image.open(JOB / "panoramas" / f"{pid}_medium.jpg").convert("RGB"))
    dt = edge_dt(img, 6656)
    rec, best = {}, None
    for name, (c, R, w) in cands.items():
        Q = visible_edges(c, P, dsm)
        if len(Q) < 150:
            rec[name] = {"n": int(len(Q))}
            continue
        s = score(c, R, w, Q, dt)
        rec[name] = {"n": int(len(Q)), "score": round(s, 2)}
        if best is None or s < best[0]:
            best = (s, name, c, R, w)
    if best is None:
        return pid, None, rec
    s0, name, c0, R0, w = best
    Q = visible_edges(c0, P, dsm)
    zg = float(area.terrain(c0[None, :2])[0])
    bounds = [(-3, 3)] * 3 + [(-1.5, 1.5)] * 2 + [(-0.8, 0.8)]
    x = np.zeros(6)
    for width, tau in ((3328, 10.0), (6656, 8.0)):
        dtw = edge_dt(img, width)
        r = minimize(cost, x, args=(c0, R0, w, Q, dtw, tau, zg), method="Powell", bounds=bounds,
                     options={"xtol": 1e-3, "ftol": 1e-4, "maxiter": 4000})
        x = r.x
    c, R = posed(c0, R0, x)
    s1 = score(c, R, w, visible_edges(c, P, dsm), dt)
    rec["refined"] = {"from": name, "score": round(s1, 2), "turn_deg": np.round(x[:3], 2).tolist(),
                      "shift_m": np.round(x[3:], 2).tolist(), "height_above_ground": round(float(c[2] - zg), 2)}
    if _CTX["sheet"]:
        W, H = 3328, 1664
        small = cv2.resize(img, (W, H), interpolation=cv2.INTER_AREA)
        Qv = visible_edges(c, P, dsm)
        for cc, RR, col in ((c0, R0, (255, 40, 40)), (c, R, (40, 255, 40))):
            u, v = project(cc, RR, Qv, W, H, w)
            for a_, b_ in zip(u.astype(int) % W, v.astype(int)):
                if 0 <= b_ < H:
                    small[max(b_ - 1, 0):b_ + 1, max(a_ - 1, 0):a_ + 1] = col
        Image.fromarray(small[H // 6: H * 2 // 3]).save(SHEETS / f"local_{pid}.jpg", quality=85)
    return pid, (c, R, w), rec


def local_main(a, area, job, d, apose, reg):
    """--local: check (and refine) each panorama's pose on the roof edges near this building only."""
    P = building_edges(area)
    P = P[np.linalg.norm(P[:, :2] - CENTRE_AREA, axis=1) < LOCAL_R]
    dsm = surface_model(area)
    print(f"{len(P)} local edge points")
    SHEETS.mkdir(parents=True, exist_ok=True)
    _CTX.update(area=area, P=P, dsm=dsm, sheet=a.sheet)
    fitted = json.loads(OUT.read_text())
    items = []
    for q in job.job["panoramas"]:
        pid = q["pano_id"]
        if a.only and not any(pid.startswith(o) for o in a.only):
            continue
        if not (JOB / "panoramas" / f"{pid}_medium.jpg").exists():
            continue
        cands = {}
        if pid in reg:
            cands["colmap"] = (np.array(reg[pid]["centre"], float) + d, np.array(reg[pid]["cam_from_world"], float), None)
        if "centre" in apose.get(pid, {}) and apose[pid].get("fit", {}).get("kept") == "fit":
            cands["area"] = (np.array(apose[pid]["centre"], float), np.array(apose[pid]["cam_from_world"], float),
                             apose[pid].get("warp"))
        f = fitted.get(pid, {})
        if "centre" in f and f["fit"].get("kept") == "fit":
            cands["global"] = (np.array(f["centre"], float) + d, np.array(f["cam_from_world"], float), f.get("warp"))
        if cands:
            items.append((pid, cands, None))
    n = jobs()
    if n > 1:
        import multiprocessing as mp
        with mp.get_context("fork").Pool(n) as pool:
            done = pool.map(_local, items, chunksize=1)
    else:
        done = [_local(it) for it in items]
    for pid, pose, rec in done:
        print(pid[:8], json.dumps(rec))
        if pid not in fitted:
            fitted[pid] = {"fit": {"kept": "no global fit"}}
        fitted[pid]["local"] = rec
        if pose is not None:
            c, R, w = pose
            fitted[pid]["local_pose"] = {"centre": (np.asarray(c) - d).tolist(), "cam_from_world": np.asarray(R).tolist(),
                                         "warp": w}
    OUT.write_text(json.dumps(fitted, indent=1))
    print(f"-> {OUT}")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--sheet", action="store_true")
    ap.add_argument("--wide", action="store_true", help="starts up to 8 m from the area pose (badly placed panoramas)")
    ap.add_argument("--local", action="store_true", help="score and refine poses on the edges near this building")
    a = ap.parse_args(argv)
    if a.local:
        area = Area(AREA)
        job = Job(JOB)
        apose = json.loads((ROOT / "models" / "data" / "poses" / f"{AREA.name}.json").read_text())
        return local_main(a, area, job, job.origin - area.origin, apose, job.alignment["refined_poses"])
    area = Area(AREA)
    job = Job(JOB)
    d = job.origin - area.origin  # job frame = area frame - d
    P = building_edges(area)
    dsm = surface_model(area)
    print(f"{len(P)} building edge points")
    SHEETS.mkdir(parents=True, exist_ok=True)
    _CTX.update(area=area, P=P, dsm=dsm, sheet=a.sheet, wide=a.wide)
    apose = json.loads((ROOT / "models" / "data" / "poses" / f"{AREA.name}.json").read_text())
    reg = job.alignment["refined_poses"]
    items = []
    for q in job.job["panoramas"]:
        pid = q["pano_id"]
        if a.only and not any(pid.startswith(o) for o in a.only):
            continue
        if not (JOB / "panoramas" / f"{pid}_medium.jpg").exists() or "centre" not in apose.get(pid, {}):
            continue  # not downloaded, or no area pose to start from
        ap_ = apose[pid]
        c0, R0 = np.array(ap_["centre"], float), np.array(ap_["cam_from_world"], float)
        starts = [(0.0, 0.0, 0.0, 0.0)]
        if pid in reg:  # the job's COLMAP pose as a second start: its yaw relative to R0 and its shift
            cj = np.array(reg[pid]["centre"], float) + d
            Rj = np.array(reg[pid]["cam_from_world"], float)
            yaw = Rotation.from_matrix((R0.T @ Rj).T).as_euler("zyx", degrees=True)[0]
            if np.linalg.norm(cj[:2] - c0[:2]) < 7:
                starts.append((float(np.clip(yaw, -7, 7)), *(np.clip(cj - c0, -6, 6))))
        items.append((pid, c0, R0, ap_.get("warp"), starts))
    n = jobs()
    if n > 1:
        import multiprocessing as mp
        with mp.get_context("fork").Pool(n) as pool:
            done = pool.map(_run, items, chunksize=1)
    else:
        done = [_run(it) for it in items]
    out = json.loads(OUT.read_text()) if OUT.exists() else {}
    for pid, c, R, warp, rec in done:
        print(pid[:8], rec)
        out[pid] = {"centre": (np.asarray(c) - d).tolist(), "cam_from_world": np.asarray(R).tolist(), "warp": warp,
                    "fit": rec}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=1))
    print(f"-> {OUT}")


if __name__ == "__main__":
    main()
