"""Feature-based pose alignment and canonical fusion of ground objects (prototype, one window of one area).

    uv run python -m tools.featalign <model> --window A0 A1 B0 B1 <stage> [...]

Instead of reading the layers off one composite ground view (every pixel from one chosen panorama, so a pose error or a
wrong view choice goes straight into the layer), every panorama is read on its own:

  --flats      each panorama projected alone onto the lidar terrain over the window (current poses), 2.5 cm, with its
               range per pixel: out/featalign/<area>/flats/<pid>.png (+ _r.npy)
  --detect     paint (yellow / white) and covers found on each flat, measured on that flat alone (p3d.featobs), and every
               measurement turned back into the panorama pixel it came from: observations are rays, not world points
               (observations.json). Facade corners are measured as panorama columns (vertical edges).
  --sheets     per candidate object the crops of every view side by side (association sheets) for the AI reading:
               identity, type and which views are the same physical thing (written by hand to reading.json)
  --bundle     joint pose refinement (p3d.featba): per panorama yaw, tilt, xyz; per tie point its ground position; robust
               loss; anchors: rig height, lidar-intensity paint, facade corners from the footprints (weak)
  --fuse       one canonical geometry per object from all views (weighted: near, steep, well-fitted, newest date for
               paint) with its observations, spread, confidence, date and photo patches (canonical_markings.json)
  --check      canonical layer reprojected into every photo: error per panorama in px and cm, photo overlay sheets
               before / after, a small ground view of the window before / after, the --misalign measure before / after

Reads the area's pose file, control.json, seg labels and car masks of tools.groundedit READ-ONLY (a snapshot of
control.json and the pose file is taken into out/featalign/<area>/before/ at the first run); writes only into
out/featalign/<area>/. Street View derived: everything stays local.
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")
import argparse
import json
import shutil
import time

import cv2

cv2.setNumThreads(1)
import numpy as np
from PIL import Image

from tools.common import ROOT

Image.MAX_IMAGE_PIXELS = None
FAR = 25.0  # m: what a panorama is read to (paint read beyond ~20 m at grazing angles is a smear)
PX = 0.025  # m per pixel of the flats
WORKERS = int(os.environ.get("P3D_JOBS", "3"))


# ------------------------------------------------------------------------------------------------ session
class Session:
    """The groundedit Editor of the model, pointed at this tool's own cache and at the snapshot of control.json, so
    nothing of tools.groundedit's working folder is written."""

    def __init__(self, model, window, pids=None):
        from tools import groundedit as GE

        self.GE = GE
        self.model = model
        self.window = tuple(float(x) for x in window)  # a0, a1, b0, b1
        E = GE.Editor(model, px=PX, far=FAR)
        self.area_name = E.area.dir.name
        self.out = ROOT / "out" / "featalign" / self.area_name
        self.out.mkdir(parents=True, exist_ok=True)
        before = self.out / "before"
        before.mkdir(exist_ok=True)
        if not (before / "control.json").exists():
            shutil.copy(E.control_path, before / "control.json")
        from p3d.area import pose_file
        if not (before / "poses.json").exists():
            shutil.copy(pose_file(E.area.dir), before / "poses.json")
        E.control_path = before / "control.json"  # read only (save_control is never called)
        cache = self.out / "cache" / f"px{int(round(PX * 1000))}_far{FAR:g}"
        cache.mkdir(parents=True, exist_ok=True)
        for f in ("terrain_straight.npy", "lidar_intensity_10cm.npy"):  # derived from the lidar only: copy, not recompute
            src = E.cache.parent / f
            if src.exists() and not (cache.parent / f).exists():
                shutil.copy(src, cache.parent / f)
        E.cache = cache
        self.E = E
        self.control = E.control()
        a0, a1, b0, b1 = self.window
        if pids is None:  # every used panorama whose camera is within FAR of the window and that sees ground in it
            pids = []
            for pid in sorted(E.windows):
                ab = E.F.to_frame(np.asarray(E.panos[pid].centre, float)[None])[0, :2]
                dx = max(a0 - ab[0], 0, ab[0] - a1)
                dy = max(b0 - ab[1], 0, ab[1] - b1)
                if np.hypot(dx, dy) < FAR - 5 and self.control.get("panos", {}).get(pid, {}).get("on", True) is not None:
                    pids.append(pid)
        self.pids = pids
        meta = E.meta
        self.date = {p: str(meta.get(p, {}).get("date", "")) for p in pids}

    def pose0(self, pid):
        """The panorama's current pose nudges (control snapshot; the pose file is the base)."""
        return self.E.pose_of(self.control, pid)

    def pano(self, pid, pose=None):
        return self.E.adjusted(pid, pose if pose is not None else self.pose0(pid))

    def grid_window(self):
        """Index window (r0, r1, c0, c1) of the analysis window on the editor grid."""
        G = self.E.G
        a0, a1, b0, b1 = self.window
        return (max(0, int((b0 - G.b0) / G.px)), min(G.H, int((b1 - G.b0) / G.px)),
                max(0, int((a0 - G.a0) / G.px)), min(G.W, int((a1 - G.a0) / G.px)))

    def flat_origin(self):
        G = self.E.G
        r0, _, c0, _ = self.grid_window()
        return G.a0 + c0 * G.px, G.b0 + r0 * G.px

    def terrain(self):
        return self.E.terrain(self.control.get("terrain", self.GE.DEFAULT_TERRAIN))

    def world(self, ab):
        """Frame (a, b) -> world xyz on the projection terrain (the one the flats are projected onto)."""
        ab = np.asarray(ab, float).reshape(-1, 2)
        X = self.E.F.to_world(np.c_[ab, np.zeros(len(ab))])
        X[:, 2] = self.terrain()(X[:, :2])
        return X

    def frame(self, X):
        return self.E.F.to_frame(np.asarray(X, float).reshape(-1, 3))

    def size(self, pid):
        if not hasattr(self, "_sizes"):
            self._sizes = {}
        if pid not in self._sizes:
            self._sizes[pid] = Image.open(self.E.panos[pid].path).size
        return self._sizes[pid]


# ------------------------------------------------------------------------------------------------ flats
_W: dict = {}


def _flat_one(pid):
    S = _W["S"]
    E = S.E
    t0 = time.time()
    rgba, r = E.project(pid, S.pose0(pid), terrain=S.control.get("terrain", S.GE.DEFAULT_TERRAIN), seg=True, car=True)
    R0, R1, C0, C1 = E.windows[pid]
    r0, r1, c0, c1 = S.grid_window()
    out = np.zeros((r1 - r0, c1 - c0, 4), np.uint8)
    rr = np.full((r1 - r0, c1 - c0), np.inf, np.float32)
    i0, i1, j0, j1 = max(r0, R0), min(r1, R1), max(c0, C0), min(c1, C1)
    if i1 > i0 and j1 > j0:
        out[i0 - r0:i1 - r0, j0 - c0:j1 - c0] = rgba[i0 - R0:i1 - R0, j0 - C0:j1 - C0]
        rr[i0 - r0:i1 - r0, j0 - c0:j1 - c0] = r[i0 - R0:i1 - R0, j0 - C0:j1 - C0]
    seen = int((out[..., 3] > 0).sum())
    d = S.out / "flats"
    Image.fromarray(out).save(d / f"{pid}.png")
    np.save(d / f"{pid}_r.npy", np.where(out[..., 3] > 0, rr, np.inf).astype(np.float16))
    return pid, seen * PX * PX, time.time() - t0


def make_flats(S, pids=None):
    from concurrent.futures import ProcessPoolExecutor, as_completed
    from multiprocessing import get_context

    from tools.groundview import objects

    (S.out / "flats").mkdir(exist_ok=True)
    objects(S.E.area)  # before the fork: the workers share it
    S.E.bmask()
    S.terrain()
    S.GE.ring_ground(S.E, None)
    _W["S"] = S
    pids = pids or S.pids
    rows = {}
    with ProcessPoolExecutor(max_workers=min(WORKERS, 3), mp_context=get_context("fork")) as ex:  # dies loudly
        futs = [ex.submit(_flat_one, p) for p in pids]
        for f in as_completed(futs):
            pid, m2, dt = f.result()
            rows[pid] = {"seen_m2": round(m2, 1), "seconds": round(dt, 1)}
            print(f"  flat {pid[:8]} {S.date[pid]}: {m2:7.1f} m2 seen in the window, {dt:.0f} s", flush=True)
    a0, b0 = S.flat_origin()
    (S.out / "flats" / "index.json").write_text(json.dumps({"window": S.window, "a0": a0, "b0": b0, "px": PX, "far": FAR,
                                                            "panos": rows, "dates": S.date}, indent=1))
    return rows


def load_flat(S, pid):
    d = S.out / "flats"
    rgba = np.asarray(Image.open(d / f"{pid}.png"))
    rng = np.load(d / f"{pid}_r.npy").astype(np.float32)
    return rgba, rng


def detect(S, min_m2=20.0):
    """Paint features on every flat (p3d.featobs), each turned into the panorama pixel it came from."""
    from p3d.featobs import covers_on_flat, features_on_flat, paint_masks, to_ray

    idx = json.loads((S.out / "flats" / "index.json").read_text())
    a0, b0 = idx["a0"], idx["b0"]
    obs = []
    timing = {}
    for pid in S.pids:
        if idx["panos"].get(pid, {}).get("seen_m2", 0) < min_m2:
            continue
        t0 = time.time()
        rgba, rng = load_flat(S, pid)
        feats = features_on_flat(rgba, rng, a0, b0, PX)
        ok = (rgba[..., 3] > 0) & np.isfinite(rng)
        y, w = paint_masks(np.ascontiguousarray(rgba[..., :3]), ok, PX)
        feats += covers_on_flat(rgba, rng, a0, b0, PX, paint=y | w)
        C = S.pano(pid).centre
        for k, f in enumerate(feats):
            f["pano"], f["date"], f["fid"] = pid, S.date[pid], f"{pid[:6]}_{k}"
            pts = np.asarray(f["pts"]) if f["kind"] == "line.pts" else np.asarray([f["ab0"]])
            uv, r3 = to_ray(S, pid, pts)
            X = S.world(pts)
            h = C[2] - X[:, 2]
            rh = np.linalg.norm(X[:, :2] - C[:2], axis=1)
            if f["kind"] == "line.pts":
                f["uv"] = uv.round(3).tolist()
            else:
                f["uv"] = uv[0].round(3).tolist()
            f["range_m"] = round(float(np.median(rh)), 2)
            f["grazing_deg"] = round(float(np.degrees(np.arctan2(np.median(h), np.median(rh)))), 2)
            obs.append(f)
        timing[pid] = round(time.time() - t0, 1)
        print(f"  {pid[:8]} {S.date[pid]}: {len(feats)} features ({timing[pid]} s)", flush=True)
    (S.out / "observations.json").write_text(json.dumps({"window": S.window, "flat": idx, "timing_s": timing,
                                                         "observations": obs}))
    draw_detections(S, obs, idx)
    return obs


KIND_COL = {"x.c": (255, 0, 0), "x.end": (255, 120, 0), "dash.c": (0, 255, 0), "dash.e0": (0, 160, 255),
            "dash.e1": (0, 160, 255), "line.end": (255, 0, 255), "blob.c": (0, 255, 255), "cover.c": (255, 255, 0)}


def draw_detections(S, obs, idx, scale=0.5):
    from PIL import ImageDraw

    d = S.out / "detect"
    d.mkdir(exist_ok=True)
    a0, b0 = idx["a0"], idx["b0"]
    by = {}
    for f in obs:
        by.setdefault(f["pano"], []).append(f)
    for pid, fs in by.items():
        rgba, _ = load_flat(S, pid)
        im = rgba[..., :3].copy()
        im[rgba[..., 3] == 0] = (50, 0, 50)
        img = Image.fromarray(im).resize((int(im.shape[1] * scale), int(im.shape[0] * scale)))
        dr = ImageDraw.Draw(img)
        P = lambda ab: ((ab[0] - a0) / PX * scale, (ab[1] - b0) / PX * scale)
        for f in fs:
            if f["kind"] == "line.pts":
                dr.line([P(q) for q in f["pts"]], fill=(255, 0, 255) if f["colour"] == "yellow" else (0, 200, 255), width=1)
                continue
            x, y = P(f["ab0"])
            col = KIND_COL.get(f["kind"], (255, 255, 255))
            r = 4 if f["kind"].endswith(".c") else 2
            dr.ellipse([x - r, y - r, x + r, y + r], outline=(128, 128, 128) if f["cut"] else col)
        img.save(d / f"{pid}.jpg", quality=88)


# ------------------------------------------------------------------------------------------------ association
TIE_KINDS = {"cover.c": 1.0, "x.c": 1.5, "x.end": 1.0, "blob.c": 1.2, "line.end": 1.0, "dash.c": 0.7, "dash.e": 0.35}
SIG_M = {"cover.c": 0.04, "x.c": 0.025, "x.end": 0.05, "blob.c": 0.04, "line.end": 0.06, "dash.c": 0.03, "dash.e": 0.05}


def kind_of(f):
    k = f["kind"]
    return "dash.e" if k in ("dash.e0", "dash.e1") else k


def date_set(d, kind=""):
    """Markings are matched within one capture (date set) only: paint gets repainted between years. Covers persist:
    matched across dates."""
    return "all" if kind.startswith("cover") else str(d)[:7]


def ground_positions(S, obs, poses=None):
    """Where every observation's ray meets the ground under `poses` ({pid: nudges}; default the current ones)."""
    from p3d.featobs import ray_ground

    by = {}
    for i, f in enumerate(obs):
        if f["kind"] != "line.pts":
            by.setdefault(f["pano"], []).append(i)
    ab = {}
    for pid, ii in by.items():
        pose = (poses or {}).get(pid, S.pose0(pid))
        g, _ = ray_ground(S, pid, [obs[i]["uv"] for i in ii], pose)
        for i, q in zip(ii, g):
            ab[i] = q
    return ab


def associate(S, obs, ab, gates, kinds=None, max_range=22.0):
    """Greedy clustering of same-kind, same-colour, same-date-set features of different panoramas whose ground
    positions (ab: under the poses of the round) lie within the kind's gate; nearest views first. An observation that
    could join two clusters is left out (ambiguous: dashes 1.45 m apart). Returns clusters [{key, members}]."""
    order = sorted([i for i in ab if not obs[i]["cut"] and kind_of(obs[i]) in gates
                    and (kinds is None or kind_of(obs[i]) in kinds) and obs[i]["range_m"] <= max_range],
                   key=lambda i: obs[i]["range_m"])
    clusters = []
    for i in order:
        f = obs[i]
        key = (kind_of(f), f["colour"], date_set(f["date"], f["kind"]))
        g = gates[key[0]]
        cand = []
        for c in clusters:
            if c["key"] != key or f["pano"] in c["panos"]:
                continue
            d = float(np.linalg.norm(ab[i] - c["centre"]))
            if d < g:
                cand.append((d, c))
        cand.sort(key=lambda t: t[0])
        if len(cand) >= 2 and cand[1][0] < 1.6 * cand[0][0] + 0.1:
            continue  # ambiguous
        if cand:
            c = cand[0][1]
            c["members"].append(i)
            c["panos"].add(f["pano"])
            c["centre"] = np.mean([ab[j] for j in c["members"]], 0)
        else:
            clusters.append({"key": key, "members": [i], "panos": {f["pano"]}, "centre": ab[i].copy()})
    return [c for c in clusters if len(c["panos"]) >= 2]


# ------------------------------------------------------------------------------------------------ patch ties
# A detected feature (any view) is a seed; its reference view is the nearest one that measured it. Every other view of
# the same date set (covers: any date) is searched for it by normalised cross-correlation of the reference view's flat
# patch over that view's flat (both flats made with the current poses, so a match is a pair of rays whatever the poses
# are). A match needs a clear peak (NCC_MIN) that is unique (no second peak within UNIQ of it farther than 0.25 m).
SEED_KINDS = ("x.c", "x.end", "dash.c", "dash.e", "blob.c", "line.end", "cover.c")
NCC_MIN, UNIQ = 0.6, 0.88
PATCH_HALF = {"cover.c": 0.55, "x.c": 0.6, "x.end": 0.5, "dash.c": 0.5, "dash.e": 0.45, "blob.c": 0.5, "line.end": 0.5}


class Flats:
    def __init__(self, S):
        self.S = S
        self.idx = json.loads((S.out / "flats" / "index.json").read_text())
        self.a0, self.b0 = self.idx["a0"], self.idx["b0"]
        self._g = {}

    def gray(self, pid):
        if pid not in self._g:
            rgba, rng = load_flat(self.S, pid)
            g = cv2.cvtColor(np.ascontiguousarray(rgba[..., :3]), cv2.COLOR_RGB2GRAY).astype(np.float32)
            g = cv2.GaussianBlur(g, (0, 0), 1.0)
            ok = (rgba[..., 3] > 0) & np.isfinite(rng) & (rng > 1.0) & (rng < FAR)
            self._g[pid] = (g, ok, rng)
        return self._g[pid]

    def rc(self, ab):
        return (ab[1] - self.b0) / PX - 0.5, (ab[0] - self.a0) / PX - 0.5

    def ab(self, r, c):
        return np.array([self.a0 + (c + 0.5) * PX, self.b0 + (r + 0.5) * PX])

    def patch(self, pid, ab, half):
        g, ok, _ = self.gray(pid)
        r, c = (int(round(x)) for x in self.rc(ab))
        h = int(round(half / PX))
        if r - h < 0 or c - h < 0 or r + h + 1 > g.shape[0] or c + h + 1 > g.shape[1]:
            return None, None
        return g[r - h:r + h + 1, c - h:c + h + 1], ok[r - h:r + h + 1, c - h:c + h + 1]


def ncc_match(Fl, ref, ab_ref, pid, ab_pred, half, search):
    """Where view `pid` shows what view `ref` shows at ab_ref (its own flat position), searched within `search` m of
    ab_pred. Returns (ab in pid's flat, ncc, second / best) or None."""
    T, okT = Fl.patch(ref, ab_ref, half)
    if T is None or okT.mean() < 0.95 or T[okT].std() < 6:
        return None
    Sg, okS = Fl.patch(pid, ab_pred, half + search)
    if Sg is None or okS.mean() < 0.85:
        return None
    T = np.where(okT, T, T[okT].mean()).astype(np.float32)
    Sg = np.where(okS, Sg, Sg[okS].mean() if okS.any() else 0).astype(np.float32)
    R = cv2.matchTemplate(Sg, T, cv2.TM_CCOEFF_NORMED)
    # where the search window lacks data the score is meaningless: mask positions whose patch is < 95 % seen
    cov = cv2.matchTemplate(okS.astype(np.float32), np.ones_like(T), cv2.TM_CCORR) / T.size
    R = np.where(cov > 0.95, R, -1)
    i, j = np.unravel_index(np.argmax(R), R.shape)
    best = float(R[i, j])
    if best < NCC_MIN or i in (0, R.shape[0] - 1) or j in (0, R.shape[1] - 1):
        return None
    k = int(round(0.25 / PX))
    R2 = R.copy()
    R2[max(0, i - k):i + k + 1, max(0, j - k):j + k + 1] = -1
    second = float(R2.max())
    if second > UNIQ * best:
        return None

    def sub(a, b, c):  # parabola vertex
        den = a - 2 * b + c
        return 0.0 if abs(den) < 1e-9 else 0.5 * (a - c) / den

    di = sub(R[i - 1, j], R[i, j], R[i + 1, j])
    dj = sub(R[i, j - 1], R[i, j], R[i, j + 1])
    s = int(round(search / PX))
    off = np.array([(j + dj - s) * PX, (i + di - s) * PX])
    r0, c0 = (int(round(x)) for x in Fl.rc(ab_pred))
    centre = Fl.ab(r0, c0)  # the search patch is centred on the pixel nearest ab_pred
    return centre + off + (ab_ref - Fl.ab(*(int(round(x)) for x in Fl.rc(ab_ref)))), best, second / max(best, 1e-6)


def make_ties(S, obs, poses=None, search=1.2, points=None):
    """Patch ties: seeds from the detections, matched in every other view. poses / points (from a bundle round):
    predict each seed's place in the other views from the refined geometry (search then a few dm)."""
    from p3d.featobs import ray_ground, to_ray

    Fl = Flats(S)
    pids = [p for p in S.pids if Fl.idx["panos"].get(p, {}).get("seen_m2", 0) >= 20]
    seeds = sorted([i for i, f in enumerate(obs) if not f["cut"] and kind_of(f) in SEED_KINDS and f["range_m"] <= 16],
                   key=lambda i: (obs[i]["kind"] != "cover.c" and obs[i]["kind"] != "x.c", obs[i]["range_m"]))
    ab0 = ground_positions(S, obs)  # under the current poses = the flat positions
    abR = ground_positions(S, obs, poses) if poses else ab0
    taken = []
    ties = []
    for i in seeds:
        f = obs[i]
        if any(np.linalg.norm(abR[i] - q) < 0.45 for q in taken):
            continue
        k = kind_of(f)
        half = PATCH_HALF[k]
        ds = date_set(f["date"], f["kind"])
        members = [{"pano": f["pano"], "ab0": list(map(float, f["ab0"])), "uv": f["uv"], "range_m": f["range_m"],
                    "grazing_deg": f["grazing_deg"], "ncc": 1.0, "ratio": 0.0, "ref": True, "date": f["date"]}]
        for pid in pids:
            if pid == f["pano"] or (ds != "all" and date_set(S.date[pid]) != ds):
                continue
            if poses:  # where the refined geometry puts the seed in this view's flat
                P = abR[i]
                X = S.world([P])
                uv = S.pano(pid, poses.get(pid, S.pose0(pid))).project(X, S.size(pid))[:2]
                pred, _ = ray_ground(S, pid, [[uv[0][0], uv[1][0]]], S.pose0(pid))
                pred = pred[0]
                srch = min(search, 0.35)
            else:
                pred, srch = np.asarray(f["ab0"]), search
            C = S.frame(S.pano(pid).centre)[0, :2]
            if np.linalg.norm(pred - C) > FAR - 3:
                continue
            m = ncc_match(Fl, f["pano"], np.asarray(f["ab0"]), pid, pred, half, srch)
            if m is None:
                continue
            q, ncc, ratio = m
            uv, _ = to_ray(S, pid, [q])
            Cz = S.pano(pid).centre
            X = S.world([q])[0]
            rr = float(np.linalg.norm(X[:2] - Cz[:2]))
            members.append({"pano": pid, "ab0": q.tolist(), "uv": uv[0].round(3).tolist(), "range_m": round(rr, 2),
                            "grazing_deg": round(float(np.degrees(np.arctan2(Cz[2] - X[2], rr))), 2),
                            "ncc": round(ncc, 3), "ratio": round(ratio, 3), "ref": False, "date": S.date[pid]})
        if len(members) >= 2:
            taken.append(abR[i])
            ties.append({"id": len(ties), "kind": k, "colour": f["colour"], "date_set": ds, "seed": f["fid"],
                         "members": members})
    return ties


def tie_sheets(S, ties, name, per=10, half=0.6, cell=110):
    rows = [(f"#{t['id']} {t['kind']}\n{t['colour']} {t['date_set']}", [(m["pano"], m["ab0"], m["range_m"], m["ncc"]) for m in t["members"]])
            for t in ties]
    return _sheet(S, rows, name, per, half, cell)


def _sheet(S, rows, name, per=10, half=0.6, cell=110):
    from PIL import ImageDraw

    d = S.out / "sheets"
    d.mkdir(exist_ok=True)
    Fl = Flats(S)
    flats, files = {}, []
    maxm = max(len(m) for _, m in rows) if rows else 1
    for s in range(0, len(rows), per):
        chunk = rows[s:s + per]
        im = Image.new("RGB", (130 + cell * maxm, cell * len(chunk)), (20, 20, 20))
        dr = ImageDraw.Draw(im)
        for r, (label, mem) in enumerate(chunk):
            dr.text((4, r * cell + 4), label, fill=(255, 255, 0))
            for m, (pid, q, rng, score) in enumerate(mem):
                if pid not in flats:
                    flats[pid] = load_flat(S, pid)[0]
                F = flats[pid]
                rr, cc = (int(round(x)) for x in Fl.rc(q))
                h = int(half / PX)
                patch = np.full((2 * h, 2 * h, 3), 40, np.uint8)
                r0, c0 = rr - h, cc - h
                ys, xs = slice(max(0, r0), max(0, min(F.shape[0], rr + h))), slice(max(0, c0), max(0, min(F.shape[1], cc + h)))
                sub = F[ys, xs]
                if sub.size:
                    patch[ys.start - r0:ys.start - r0 + sub.shape[0], xs.start - c0:xs.start - c0 + sub.shape[1]] = \
                        np.where(sub[..., 3:] > 0, sub[..., :3], 40)
                p = Image.fromarray(patch).resize((cell - 4, cell - 4))
                pd = ImageDraw.Draw(p)
                mid = (cell - 4) / 2
                pd.line([(mid - 6, mid), (mid + 6, mid)], fill=(255, 0, 0))
                pd.line([(mid, mid - 6), (mid, mid + 6)], fill=(255, 0, 0))
                pd.text((2, 2), f"{pid[:4]} {rng:.0f}m {score:.2f}", fill=(0, 255, 255))
                im.paste(p, (130 + m * cell, r * cell + 2))
        f = d / f"{name}_{s // per}.jpg"
        im.save(f, quality=86)
        files.append(f)
    return files


# ------------------------------------------------------------------------------------------------ facades
def facades(S, margin=12.0, rmin=3.0, rmax=28.0, min_contrast=6.0, max_ratio=0.75):
    """Building corners (footprint vertices) measured as vertical edges in every panorama that sees them
    (p3d.featobs.measure_corner); a sheet per corner for the AI reading (blue: where the current pose and the
    footprint put it; red: the measured edge)."""
    from shapely.geometry import Polygon

    from p3d.featobs import corner_visible, facade_corners, measure_corner
    from tools.groundedit import _image

    E = S.E
    a0, a1, b0, b1 = S.window
    W0 = E.F.to_world(np.array([[a0 - margin, b0 - margin, 0], [a1 + margin, b1 + margin, 0]]))
    box = (min(W0[:, 0]), max(W0[:, 0]), min(W0[:, 1]), max(W0[:, 1]))
    corners = facade_corners(E.area.buildings, box)
    polys = [Polygon(np.asarray(b["ring"], float)[:, :2]).buffer(-0.05) for b in E.area.buildings]
    polys = [p for p in polys if p.is_valid and not p.is_empty]
    T = S.terrain()
    rows = []
    for pid in S.pids:
        p = S.pano(pid)
        img = None
        for c in corners:
            q = np.asarray(c["xy"]) + 0.5 * np.asarray(c["out"])
            r = float(np.linalg.norm(np.asarray(c["xy"]) - p.centre[:2]))
            if not rmin < r < rmax or not corner_visible(p.centre[:2], c, polys):
                continue
            if img is None:
                img = _image(str(p.path))
            z0 = float(T(q[None])[0])
            X0 = np.r_[c["xy"], z0]
            m = measure_corner(p, img, X0)
            if m is None:
                continue
            u, contrast, ratio, frac, peaks = m
            W, H = S.size(pid)
            up = p.project(np.r_[c["xy"], z0 + 2.8][None], (W, H))[0][0]
            rows.append({"pano": pid, "corner": c["id"], "xy": c["xy"], "z0": round(z0, 3), "u": round(u, 2),
                         "u_pred": round(float(up), 2), "contrast": round(contrast, 1), "ratio": round(ratio, 3),
                         "present": round(frac, 2), "range_m": round(r, 2), "date": S.date[pid],
                         "peaks": [{**q, "u": round(q["u"], 2), "strength": round(q["strength"], 1)} for q in peaks],
                         "good": bool(contrast >= min_contrast)})
    (S.out / "facades.json").write_text(json.dumps({"corners": corners, "obs": rows}, indent=1))
    facade_sheets(S, corners, rows)
    good = [r for r in rows if r["good"]]
    print(f"{len(corners)} corners, {len(rows)} measured, {len(good)} with a clear edge; "
          f"panoramas: {sorted({r['pano'][:6] for r in good})}")
    return rows


def facade_sheets(S, corners, rows, per=6, cw=300, ch=300):
    from PIL import ImageDraw

    from tools.groundedit import _image

    by = {}
    for r in rows:
        if r["good"]:
            by.setdefault(r["corner"], []).append(r)
    keys = sorted(by)
    imgs = {}
    d = S.out / "sheets"
    d.mkdir(exist_ok=True)
    files = []
    maxm = max((len(v) for v in by.values()), default=1)
    for s in range(0, len(keys), per):
        chunk = keys[s:s + per]
        sheet = Image.new("RGB", (120 + cw * maxm, ch * len(chunk)), (20, 20, 20))
        dr = ImageDraw.Draw(sheet)
        for i, k in enumerate(chunk):
            dr.text((4, i * ch + 4), f"{k[-12:]}", fill=(255, 255, 0))
            for j, r in enumerate(by[k]):
                pid = r["pano"]
                if pid not in imgs:
                    imgs[pid] = _image(str(S.E.panos[pid].path))
                img = imgs[pid]
                H, W = img.shape[:2]
                p = S.pano(pid)
                X = np.array([[r["xy"][0], r["xy"][1], r["z0"] + z] for z in (0.0, 6.0)])
                uu, vv, _ = p.project(X, (W, H))
                v0, v1 = int(min(vv)) - 40, int(max(vv)) + 40
                hw = int(7.0 / 360 * W)
                cols = (np.arange(int(r["u_pred"]) - hw, int(r["u_pred"]) + hw)) % W
                crop = img[max(0, v0):min(H, v1)][:, cols]
                pim = Image.fromarray(crop)
                sc = min((cw - 4) / pim.width, (ch - 20) / pim.height)
                pim = pim.resize((max(1, int(pim.width * sc)), max(1, int(pim.height * sc))))
                pd = ImageDraw.Draw(pim)
                x = (((r["u_pred"] - (int(r["u_pred"]) - hw)) + W / 2) % W - W / 2) * sc
                pd.line([(x, 0), (x, 0.3 * pim.height)], fill=(0, 120, 255), width=1)
                pcol = [(255, 0, 0), (0, 255, 0), (255, 0, 255), (255, 255, 0)]
                for q_i, q in enumerate(r.get("peaks", [])):
                    x = (((q["u"] - (int(r["u_pred"]) - hw)) + W / 2) % W - W / 2) * sc
                    pd.line([(x, (0.35 + 0.15 * q_i) * pim.height), (x, (0.5 + 0.15 * q_i) * pim.height)],
                            fill=pcol[q_i], width=2)
                    pd.text((x + 3, (0.35 + 0.15 * q_i) * pim.height), str(q_i + 1), fill=pcol[q_i])
                sheet.paste(pim, (120 + j * cw, i * ch + 16))
                dr.text((120 + j * cw, i * ch + 2), f"{pid[:4]} {r['date'][:4]} {r['range_m']:.0f}m", fill=(0, 255, 255))
        f = d / f"facades_{s // per}.jpg"
        sheet.save(f, quality=86)
        files.append(f)
    return files


# ------------------------------------------------------------------------------------------------ bundle
FACADE_H = float(np.linspace(0.6, 5.0, 48)[24])  # height above ground of the middle of the measured edge line


def px_per_m(S, pid, ab, pose=None):
    """Pixels (8192-wide) per metre of ground at ab in a panorama: how sharply it sees that spot."""
    p = S.pano(pid, pose)
    X = S.world([ab])
    W, H = S.size(pid)
    u0, v0, _ = p.project(X, (W, H))
    J = []
    for d in ((0.01, 0), (0, 0.01)):
        Xd = S.world([np.asarray(ab) + d])
        u, v, _ = p.project(Xd, (W, H))
        J.append([((u[0] - u0[0] + W / 2) % W - W / 2) / 0.01, (v[0] - v0[0]) / 0.01])
    J = np.asarray(J) * 8192.0 / W
    return float(np.sqrt((J ** 2).sum() / 2))


def terrain_known(S, ab):
    T = S.E.area.terrain
    xy = S.world([ab])[0, :2]
    c, r = ((xy - T.lo) / T.cell).astype(int)
    return bool(T.known[r, c]) if 0 <= r < T.known.shape[0] and 0 <= c < T.known.shape[1] else False


def bundle_inputs(S, ties, accept, reading_facades=None):
    """Points, observations and facade data for p3d.featba from the accepted ties and facade readings."""
    from p3d.featba import SIG_PX

    points, obsl = {}, []
    for t in ties:
        if t["id"] not in accept:
            continue
        k = f"t{t['id']}"
        ab = np.mean([m["ab0"] for m in t["members"]], 0)
        z = float(S.world([ab])[0, 2])
        points[k] = {"ab": ab.tolist(), "z": z, "z_sig": 0.03 if terrain_known(S, ab) else 0.15, "kind": t["kind"]}
        sig_m = SIG_M.get(t["kind"], 0.05)
        for m in t["members"]:
            ppm = px_per_m(S, m["pano"], m["ab0"])
            obsl.append({"pano": m["pano"], "point": k, "uv": m["uv"], "sig_px": float(np.hypot(SIG_PX, sig_m * ppm)),
                         "range_m": m["range_m"], "kind": t["kind"], "date": m["date"]})
    fac, fobs = {}, []
    if reading_facades:
        F = json.loads((S.out / "facades.json").read_text())
        cs = {c["id"]: c for c in F["corners"]}
        for r in F["obs"]:
            sel = reading_facades.get(r["corner"], {})
            pick = next((v for p, v in sel.items() if r["pano"].startswith(p)), None)
            if not pick or pick > len(r.get("peaks", [])):
                continue
            c = cs[r["corner"]]
            fac[r["corner"]] = {"ab": S.frame(np.r_[c["xy"], 0.0])[0, :2].tolist(), "z0": r["z0"],
                                "prior": S.frame(np.r_[c["xy"], 0.0])[0, :2].tolist()}
            fobs.append({"pano": r["pano"], "corner": r["corner"], "u": r["peaks"][pick - 1]["u"], "h": FACADE_H,
                         "range_m": r["range_m"]})
    return points, obsl, fac, fobs


def lidar_cross(S, near, h=2.0):
    """Centre of a painted cross in the lidar ground intensity (10 cm): the bright cells round `near`, two strokes by
    RANSAC, their crossing. The lidar's own coordinates: an absolute anchor (or a hold-out check)."""
    from p3d.featobs import _ransac_two_lines

    L = np.load(S.out / "cache" / "lidar_intensity_10cm.npy")
    G = S.E.G
    r0, c0 = int((near[1] - h - G.b0) / 0.1), int((near[0] - h - G.a0) / 0.1)
    Q = L[r0:r0 + int(2 * h / 0.1), c0:c0 + int(2 * h / 0.1)]
    v = Q[np.isfinite(Q)]
    if v.size < 0.8 * Q.size:
        return None
    thr = np.median(v) + 0.5 * (np.percentile(v, 99) - np.median(v))
    rr, cc = np.nonzero(np.nan_to_num(Q, nan=-9) > thr)
    P = np.c_[G.a0 + (c0 + cc + 0.5) * 0.1, G.b0 + (r0 + rr + 0.5) * 0.1]
    two = _ransac_two_lines(P, 0.12)
    if not two:
        return None
    (c1, d1, i1), (c2, d2, i2) = two
    s = np.linalg.solve(np.c_[d1, -d2], c2 - c1)
    return c1 + s[0] * d1


def lidar_points(S, obs, specs, poses=None, gate=1.6):
    """Lidar-intensity paint points (reading.json "lidar_paint": [{"near": [a, b], "kind": "x.c", "colour": "white"}])
    and every panorama's detection of the same paint within `gate` of it (under `poses`)."""
    from p3d.featobs import ray_ground

    out = []
    for k, sp in enumerate(specs):
        X = lidar_cross(S, np.asarray(sp["near"], float))
        if X is None:
            continue
        mem = []
        for f in obs:
            if f["kind"] != sp["kind"] or f["colour"] != sp["colour"]:
                continue
            g, _ = ray_ground(S, f["pano"], [f["uv"]], (poses or {}).get(f["pano"], S.pose0(f["pano"])))
            if np.linalg.norm(g[0] - X) < gate:
                mem.append({**f, "ab_pose": g[0].tolist()})
        out.append({"id": f"lidar{k}", "lidar_ab": X.tolist(), "kind": sp["kind"], "members": mem})
    return out


def holdout(S, poses, lp):
    """Photo detections of lidar paint against the lidar position: px and cm per panorama under `poses`."""
    from p3d.featobs import ray_ground

    rows = []
    for t in lp:
        X = np.asarray(t["lidar_ab"])
        for f in t["members"]:
            pid = f["pano"]
            pose = poses.get(pid, S.pose0(pid))
            W, H = S.size(pid)
            u, v, _ = S.pano(pid, pose).project(S.world([X]), (W, H))
            k = 8192.0 / W
            px = float(np.hypot(((u[0] - f["uv"][0] + W / 2) % W - W / 2) * k, (v[0] - f["uv"][1]) * k))
            g, _ = ray_ground(S, pid, [f["uv"]], pose)
            rows.append({"point": t["id"], "pano": pid, "range_m": f["range_m"], "px": round(px, 1),
                         "cm": round(float(np.linalg.norm(g[0] - X)) * 100, 1)})
    return rows


def lidar_fits(S, pids=None):
    """Each panorama's own lidar-intensity fit (tools.groundedit.fit_pose_lidar, read-only: nothing is saved into
    control.json): the per-camera absolute anchor of the bundle (lidarfit.json)."""
    GE = S.GE
    GE.lidar_intensity(S.E)
    out = {}
    for pid in pids or S.pids:
        t0 = time.time()
        pose, rep = GE.fit_pose_lidar(S.E, pid, S.control)
        d = {k: round(float(pose[k] - S.pose0(pid)[k]), 4) for k in GE.POSE_KEYS}
        out[pid] = {"pose": {k: float(v) if not isinstance(v, list) else v for k, v in pose.items()},
                    "report": json.loads(json.dumps(rep, default=float)), "delta": d, "seconds": round(time.time() - t0, 1)}
        print(f"  {pid[:8]} points {rep.get('points')} cost {rep.get('before_fine')} -> {rep.get('after')} kept {rep.get('kept')} {d}", flush=True)
    (S.out / "lidarfit.json").write_text(json.dumps(out, indent=1))
    return out


def per_pano(rows, key="px"):
    out = {}
    for r in rows:
        out.setdefault(r["pano"], []).append(r[key])
    return {p: {"n": len(v), "median": float(np.median(v)), "rms": float(np.sqrt(np.mean(np.square(v)))),
                "max": float(np.max(v))} for p, v in out.items()}


def run_bundle(S, rnd):
    from p3d.featba import Problem

    reading = json.loads((S.out / "reading.json").read_text())
    ties = []
    for r in range(1, rnd + 1):
        f = S.out / f"ties_r{r}.json"
        acc = set(reading.get(f"ties_r{r}", {}).get("accept", []))
        for t in json.loads(f.read_text()):
            if t["id"] in acc:
                ties.append({**t, "id": f"{r}_{t['id']}"})
    # the same physical point found again in a later round: keep the first (positions under the latest poses)
    prev = S.out / f"bundle_r{rnd - 1}.json"
    pz = json.loads(prev.read_text())["poses"] if prev.exists() else None
    from p3d.featobs import ray_ground
    kept, seen = [], []
    for t in ties:
        m = min(t["members"], key=lambda m: m["range_m"])
        g, _ = ray_ground(S, m["pano"], [m["uv"]], (pz or {}).get(m["pano"], S.pose0(m["pano"])))
        if any(np.linalg.norm(g[0] - q) < 0.3 for q in seen):
            continue
        seen.append(g[0])
        kept.append(t)
    ties = kept
    acc_ids = {t["id"] for t in ties}
    points, obsl, fac, fobs = bundle_inputs(S, ties, acc_ids, reading.get("facades"))
    pids = sorted({o["pano"] for o in obsl} | {o["pano"] for o in fobs})
    lidar = {}
    lf = S.out / "lidarfit.json"
    if lf.exists():  # each camera's own lidar-intensity fit (tools.groundedit.fit_pose_lidar, run read-only)
        for p, v in json.loads(lf.read_text()).items():
            if v["report"].get("kept") and v["report"].get("points", 0) >= 3000:
                lidar[p] = {"pose": v["pose"]}
    # lidar-intensity paint: used as anchors from reading.json "anchor_rounds" on, else only a hold-out check
    obs_all = load_obs(S)
    lp = lidar_points(S, obs_all, reading.get("lidar_paint", []))
    anchors = []
    if rnd >= reading.get("anchor_from_round", 99):
        from p3d.featba import SIG_PX
        for t in lp:
            if not t["members"]:
                continue
            k = t["id"]
            X = np.asarray(t["lidar_ab"])
            points[k] = {"ab": X.tolist(), "z": float(S.world([X])[0, 2]), "z_sig": 0.03, "kind": t["kind"]}
            for f in t["members"]:
                ppm = px_per_m(S, f["pano"], f["ab0"])
                obsl.append({"pano": f["pano"], "point": k, "uv": f["uv"], "sig_px": float(np.hypot(SIG_PX, SIG_M.get(t["kind"], 0.05) * ppm)),
                             "range_m": f["range_m"], "kind": t["kind"], "date": f["date"]})
            anchors.append({"point": k, "ab": X.tolist(), "sig": 0.08})
        pids = sorted({o["pano"] for o in obsl} | {o["pano"] for o in fobs})
    t0 = time.time()
    P = Problem(S, pids, points, obsl, fac, fobs, anchors=anchors, lidar=lidar)
    P.x0()
    # "before": the poses as they are, every tie point where those poses put it on average (fitted with poses held)
    Pb = Problem(S, pids, points, obsl, fac, fobs, fixed=pids)
    rb = Pb.solve()
    before = Pb.obs_errors(rb.x)
    fbefore = Pb.fobs_errors(rb.x)
    r = P.solve()
    after = P.obs_errors(r.x)
    fafter = P.fobs_errors(r.x)
    poses = {p: P.pose(r.x, p) for p in pids}
    pts = {k: [round(float(v), 4) for v in P.point(r.x, k)] for k in P.pkeys}
    corners = {k: [round(float(v), 4) for v in P.corner(r.x, k)] for k in P.fkeys}
    parts = P.residuals(r.x, parts=True)
    res = {"round": rnd, "seconds": round(time.time() - t0, 1), "status": r.message, "nfev": r.nfev,
           "panos": pids, "points": pts, "corners": corners, "poses": poses,
           "pose_delta": {p: {k: round(poses[p][k] - S.pose0(p)[k], 4) for k in ("yaw", "tilt_fwd", "tilt_side", "dz", "da", "db")} for p in pids},
           "obs_before": before, "obs_after": after, "facade_before": fbefore, "facade_after": fafter,
           "per_pano_before_px": per_pano(before), "per_pano_after_px": per_pano(after),
           "per_pano_before_m": per_pano(before, "m"), "per_pano_after_m": per_pano(after, "m"),
           "rig_after_sigma": [round(float(v), 2) for v in parts["rig"]],
           "ties": [t["id"] for t in ties], "n_obs": len(obsl), "n_facade_obs": len(fobs),
           "lidar_paint": [{"id": t["id"], "lidar_ab": t["lidar_ab"], "views": [f["pano"] for f in t["members"]]} for t in lp],
           "lidar_paint_used_as_anchor": bool(anchors),
           "lidar_paint_check_before": holdout(S, {}, lp), "lidar_paint_check_after": holdout(S, poses, lp)}
    (S.out / f"bundle_r{rnd}.json").write_text(json.dumps(res, indent=1))
    print(f"bundle round {rnd}: {len(points)} tie points, {len(obsl)} ray observations, {len(fobs)} facade edges, "
          f"{len(pids)} panoramas; {r.message} ({r.nfev} evaluations, {res['seconds']} s)")
    for p in pids:
        b, a = res["per_pano_before_px"].get(p), res["per_pano_after_px"].get(p)
        bm, am = res["per_pano_before_m"].get(p), res["per_pano_after_m"].get(p)
        d = res["pose_delta"][p]
        if b:
            print(f"  {p[:8]} {S.date[p]} n {b['n']:3d}: rms {b['rms']:6.1f} -> {a['rms']:5.1f} px; median ground "
                  f"{bm['median'] * 100:5.1f} -> {am['median'] * 100:4.1f} cm; moved yaw {d['yaw']:+.2f} tilt "
                  f"{d['tilt_fwd']:+.2f}/{d['tilt_side']:+.2f} deg, dz {d['dz'] * 100:+.0f} da {d['da'] * 100:+.0f} db {d['db'] * 100:+.0f} cm")
    for a_, b_ in zip(res["lidar_paint_check_before"], res["lidar_paint_check_after"]):
        print(f"  lidar paint {a_['point']} in {a_['pano'][:6]} ({'anchor' if anchors else 'hold-out'}): {a_['px']} px {a_['cm']} cm -> {b_['px']} px {b_['cm']} cm")
    for a_, b_ in zip(fbefore, fafter):
        print(f"  facade {a_['corner'][-14:]} {a_['pano'][:6]}: {a_['px']:.1f} -> {b_['px']:.1f} px")
    return res


# ------------------------------------------------------------------------------------------------ fusion
# Objects of the prototype street fused from every view: which layer items they replace and how each view's
# detections are picked (colour, kind, near the current item). Positions of the views' detections are recomputed
# from their rays under the refined poses.
OBJECTS = {
    "nel_yellow_x": {"items": ["nel_yellow_x_0", "nel_yellow_x_1"], "kind": "cross", "colour": "yellow", "near": 2.5},
    "nel_yellow_island": {"items": ["nel_yellow_island"], "kind": "curve", "colour": "yellow", "near": 0.9},
}


def _polyline_dist(P, line):
    """Distance of points P to a polyline, and the arc length of the nearest point."""
    from shapely.geometry import LineString, Point

    L = LineString(line)
    d = np.array([L.distance(Point(p)) for p in P])
    s = np.array([L.project(Point(p)) for p in P])
    return d, s


def view_weight(S, pid, ab, pose, cam_rms_px, sig_px=1.5, sig_m=0.03):
    """Ground sigma (m) of one view's measurement at ab: its pixel noise (the camera's fit residual, at least sig_px)
    over how many px per metre it sees there, and the flat's own cell noise: near, steep views from well-fitted
    cameras count most."""
    ppm = px_per_m(S, pid, ab, pose)
    s = np.hypot(max(sig_px, cam_rms_px) / max(ppm, 1e-3), sig_m)
    return 1.0 / s ** 2, float(s)


def object_obs(S, obs, name, spec, layer, poses):
    """Every view's measurements of one object, as ground points under `poses`, with their weights."""
    from p3d.featobs import ray_ground

    items = [m for m in layer["markings"] if m.get("id") in spec["items"]]
    ref = [np.asarray(m.get("line") or m.get("outline"), float) for m in items]
    out = []
    for f in obs:
        if f["colour"] != spec["colour"] or f["range_m"] > 20:
            continue
        if spec["kind"] == "cross" and f["kind"] not in ("x.c", "x.end"):
            continue
        if spec["kind"] == "curve" and f["kind"] != "line.pts":
            continue
        pts0 = np.asarray(f["pts"] if f["kind"] == "line.pts" else [f["ab0"]])
        d = min(_polyline_dist(pts0, r)[0].min() for r in ref)
        if d > spec["near"]:
            continue
        uv = f["uv"] if f["kind"] == "line.pts" else [f["uv"]]
        pose = poses.get(f["pano"], S.pose0(f["pano"]))
        g, _ = ray_ground(S, f["pano"], uv, pose)
        out.append({"fid": f["fid"], "pano": f["pano"], "date": f["date"], "kind": f["kind"], "ab0": pts0, "ab": g,
                    "uv": np.asarray(uv), "range_m": f["range_m"], "grazing_deg": f["grazing_deg"], "rgb": f.get("rgb"),
                    "arm": f.get("arm"), "dir": f.get("dir")})
    return items, out


def fuse_cross(S, views, rms, poses):
    """A painted cross from every view's centre and arm ends: weighted robust centre, two arms by weighted total least
    squares through the centre and their ends, arm length from the farthest well-seen ends."""
    cs = [v for v in views if v["kind"] == "x.c"]
    W = [view_weight(S, v["pano"], v["ab"][0], poses.get(v["pano"], S.pose0(v["pano"])), rms.get(v["pano"], 1.5)) for v in cs]
    C = np.array([v["ab"][0] for v in cs])
    w = np.array([x[0] for x in W])
    c = (C * w[:, None]).sum(0) / w.sum()
    for _ in range(5):  # Huber-like reweighting on the distance to the estimate
        d = np.linalg.norm(C - c, axis=1)
        ww = w * np.minimum(1.0, 0.1 / np.maximum(d, 1e-6))
        c = (C * ww[:, None]).sum(0) / ww.sum()
    ends = [v for v in views if v["kind"] == "x.end"]
    E = np.array([v["ab"][0] for v in ends])
    we = np.array([view_weight(S, v["pano"], v["ab"][0], poses.get(v["pano"], S.pose0(v["pano"])), rms.get(v["pano"], 1.5))[0] for v in ends])
    # each view's detector already split its ends into two strokes (arms 0, 1 and 2, 3); a view's stroke joins the
    # reference view's stroke it is most parallel to (the reference: the view with the largest weight)
    by = {}
    for i, v in enumerate(ends):
        by.setdefault(v["pano"], {}).setdefault(v["arm"] // 2, []).append(i)

    def sdir(ii):
        q = E[ii]
        d = q[-1] - q[0] if len(q) > 1 else q[0] - c
        return d / max(np.linalg.norm(d), 1e-9)

    ref = max(by, key=lambda p: sum(we[i] for k in by[p] for i in by[p][k]))
    refd = {k: sdir(ii) for k, ii in by[ref].items()}
    lab = np.full(len(ends), -1)
    for p, strokes in by.items():
        for k, ii in strokes.items():
            dvec = sdir(ii)
            kk = max(refd, key=lambda r: abs(float(dvec @ refd[r])))
            lab[ii] = kk
    arms = []
    for k in sorted(refd):
        sel = lab == k
        if sel.sum() == 0:
            continue
        P = np.r_[E[sel], c[None]]
        wk = np.r_[we[sel], w.sum()]
        m = (P * wk[:, None]).sum(0) / wk.sum()
        M = ((P - m).T * wk) @ (P - m)
        dvec = np.linalg.eigh(M)[1][:, -1]
        t = (E[sel] - c) @ dvec
        lo, hi = float(np.min(t)), float(np.max(t))
        arms.append({"line": [(c + lo * dvec).tolist(), (c + hi * dvec).tolist()], "dir": dvec.tolist(),
                     "ends_spread_m": float(np.sqrt(np.average(((E[sel] - c) @ np.array([-dvec[1], dvec[0]])) ** 2, weights=we[sel])))})
    spread = float(np.sqrt(np.average(np.sum((C - c) ** 2, 1), weights=w)))
    return {"centre": c.tolist(), "arms": arms, "spread_m": spread, "sigma_m": float(1 / np.sqrt(w.sum()))}


def fuse_curve(S, views, ref, rms, poses, step=0.25, smooth=1.0):
    """A painted line along a kerb from every view's centreline samples: each sample's offset from the reference
    (the current layer line) per arc-length bin, weighted median over the views, smoothed along the line."""
    from shapely.geometry import LineString

    L = LineString(ref)
    S_, D_, W_, V_ = [], [], [], []
    for v in views:
        pose = poses.get(v["pano"], S.pose0(v["pano"]))
        for q in v["ab"][::2]:
            w, _ = view_weight(S, v["pano"], q, pose, rms.get(v["pano"], 1.5))
            s = L.project(__import__("shapely.geometry", fromlist=["Point"]).Point(q))
            p0 = np.asarray(L.interpolate(s).coords[0])
            p1 = np.asarray(L.interpolate(min(L.length, s + 0.05)).coords[0])
            t = p1 - p0
            if np.linalg.norm(t) < 1e-9:
                p1 = p0
                p0 = np.asarray(L.interpolate(max(0, s - 0.05)).coords[0])
                t = p1 - p0
            t /= max(np.linalg.norm(t), 1e-9)
            n = np.array([-t[1], t[0]])
            S_.append(s)
            D_.append(float((q - np.asarray(L.interpolate(s).coords[0])) @ n))
            W_.append(w)
            V_.append(v["pano"])
    S_, D_, W_ = np.array(S_), np.array(D_), np.array(W_)
    bins = np.arange(0, L.length + step, step)
    off, spr, nv, sig = [], [], [], []
    for b in bins:
        m = np.abs(S_ - b) < step
        if m.sum() < 2:
            off.append(np.nan); spr.append(np.nan); nv.append(0); sig.append(np.nan)
            continue
        o = np.argsort(D_[m])
        cw = np.cumsum(W_[m][o])
        med = D_[m][o][np.searchsorted(cw, cw[-1] / 2)]
        off.append(med)
        spr.append(float(np.sqrt(np.average((D_[m] - med) ** 2, weights=W_[m]))))
        nv.append(len(set(np.asarray(V_)[m])))
        sig.append(float(1 / np.sqrt(W_[m].sum())))
    off = np.array(off)
    ok = np.isfinite(off)
    if ok.sum() < 3:
        return None
    off = np.interp(bins, bins[ok], off[ok])
    from scipy.ndimage import gaussian_filter1d
    off = gaussian_filter1d(off, smooth / step, mode="nearest")
    pts = []
    for b, o in zip(bins, off):
        p0 = np.asarray(L.interpolate(b).coords[0])
        p1 = np.asarray(L.interpolate(min(L.length, b + 0.05)).coords[0]) if b + 0.05 <= L.length else p0
        if b + 0.05 > L.length:
            p0 = np.asarray(L.interpolate(b - 0.05).coords[0])
            p1 = np.asarray(L.interpolate(b).coords[0])
        t = (p1 - p0) / max(np.linalg.norm(p1 - p0), 1e-9)
        pts.append((np.asarray(L.interpolate(b).coords[0]) + o * np.array([-t[1], t[0]])).tolist())
    covered = np.array(nv) >= 1
    return {"line": pts, "offset_from_layer_m": off.tolist(), "spread_m": [None if not np.isfinite(x) else round(x, 3) for x in spr],
            "views_per_bin": nv, "sigma_m": [None if not np.isfinite(x) else round(x, 3) for x in sig],
            "seen_share": float(covered.mean())}


def look_patch(S, pid, pose, centre_ab, half=1.6, px=0.01):
    """A small top-down patch of one panorama round an object (pose: the refined one), for the object's look."""
    a, b = centre_ab
    xs = a - half + (np.arange(int(2 * half / px)) + 0.5) * px
    ys = b - half + (np.arange(int(2 * half / px)) + 0.5) * px
    A, B = np.meshgrid(xs, ys)
    X = S.world(np.c_[A.ravel(), B.ravel()])
    p = S.pano(pid, pose)
    from tools.groundedit import _image
    img = _image(str(p.path))
    H, W = img.shape[:2]
    u, v, _ = p.project(X, (W, H))
    rgb = cv2.remap(img, (u - 0.5).astype(np.float32).reshape(A.shape), (v - 0.5).astype(np.float32).reshape(A.shape),
                    cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    return rgb


def run_fuse(S, rnd):
    """Canonical geometry for the prototype street's objects + metadata (observations, spread, confidence, date,
    look patches): canonical_markings.json (the layer's own format, items extended with "canonical")."""
    from p3d.featobs import paint_masks

    B = json.loads((S.out / f"bundle_r{rnd}.json").read_text())
    poses = B["poses"]
    rms = {p: v["rms"] for p, v in B["per_pano_after_px"].items()}
    layer = json.loads((S.out / "before" / "markings.json").read_text())
    obs = load_obs(S)
    (S.out / "patches").mkdir(exist_ok=True)
    fused = {}
    new_items = []
    for name, spec in OBJECTS.items():
        items, views = object_obs(S, obs, name, spec, layer, poses)
        if not views:
            continue
        newest = max(v["date"] for v in views)
        views = [v for v in views if v["date"] == newest]  # markings: the newest date set that sees them
        if spec["kind"] == "cross":
            g = fuse_cross(S, views, rms, poses)
            centre = g["centre"]
        else:
            g = fuse_curve(S, views, items[0]["line"], rms, poses)
            if g is None:
                continue
            centre = g["line"][len(g["line"]) // 2]
        # observations: per view, its range, grazing angle, weight, residual to the canonical geometry
        olist = []
        geo_lines = [a["line"] for a in g["arms"]] if spec["kind"] == "cross" else [g["line"]]
        for v in views:
            pose = poses.get(v["pano"], S.pose0(v["pano"]))
            d = np.min([_polyline_dist(v["ab"], ln)[0] for ln in geo_lines], axis=0) if spec["kind"] == "curve" or v["kind"] == "x.end" \
                else np.linalg.norm(v["ab"] - np.asarray(g["centre"]), axis=1)
            w, sg = view_weight(S, v["pano"], v["ab"][len(v["ab"]) // 2], pose, rms.get(v["pano"], 1.5))
            olist.append({"pano": v["pano"], "date": v["date"], "feature": v["fid"], "kind": v["kind"],
                          "range_m": v["range_m"], "grazing_deg": v["grazing_deg"], "sigma_m": round(sg, 3),
                          "camera_rms_px": round(rms.get(v["pano"], float("nan")), 2) if v["pano"] in rms else None,
                          "residual_m": round(float(np.median(d)), 3)})
        # the look: patches from the two best views (smallest sigma), paint colour and wear measured on them
        best = sorted({o["pano"]: o["sigma_m"] for o in olist}.items(), key=lambda t: t[1])[:2]
        patches, cols, wear = [], [], []
        half = 1.6 if spec["kind"] == "cross" else 1.2
        pc = centre if spec["kind"] == "cross" else g["line"][int(len(g["line"]) * 0.4)]
        for pid, sg in best:
            rgb = look_patch(S, pid, poses.get(pid, S.pose0(pid)), pc, half=half)
            f = S.out / "patches" / f"{name}_{pid[:8]}.png"
            Image.fromarray(rgb).save(f)
            okm = rgb.sum(-1) > 0
            ym, wm = paint_masks(rgb, okm, 0.01)
            pm = ym if spec["colour"] == "yellow" else wm
            # wear: share of the painted shape (canonical geometry buffered to the stroke width) that shows no paint
            from shapely.geometry import LineString
            from shapely.ops import unary_union
            shape = unary_union([LineString(ln).buffer(0.06) for ln in geo_lines])
            yy, xx = np.mgrid[0:rgb.shape[0], 0:rgb.shape[1]]
            A = pc[0] - half + (xx + 0.5) * 0.01
            Bq = pc[1] - half + (yy + 0.5) * 0.01
            from shapely import contains_xy
            inside = contains_xy(shape, A, Bq) & okm
            if inside.sum() > 50:
                wear.append(float(1 - pm[inside].mean()))
                if pm[inside].any():
                    cols.append(np.median(rgb[inside & pm], 0))
            patches.append({"file": str(f.relative_to(ROOT)), "pano": pid, "date": S.date[pid], "px_m": 0.01,
                            "centre_ab": [round(x, 3) for x in pc], "half_m": half, "sigma_m": sg,
                            "private": "Street View derived: local only, never into a GLB or a commit"})
        spread = g["spread_m"] if spec["kind"] == "cross" else float(np.nanmedian([x for x in g["spread_m"] if x is not None]))
        n_views = len({o["pano"] for o in olist})
        conf = float(np.clip(0.5 + 0.15 * (n_views - 1) - 2.0 * max(0.0, spread - 0.05), 0.2, 0.95))
        meta = {"method": "featalign/1 (tools.featalign: per-panorama detections, rays, bundle, weighted robust fusion)",
                "poses": str((S.out / "poses_refined.json").relative_to(ROOT)),
                "source_date": newest, "n_views": n_views, "spread_m": round(spread, 3), "confidence": round(conf, 2),
                "observations": olist, "look": {"patches": patches,
                                                "paint_rgb": [int(x) for x in np.median(cols, 0)] if cols else None,
                                                "wear": round(float(np.mean(wear)), 2) if wear else None}}
        if spec["kind"] == "cross":
            meta["keypoints"] = {"centre": [round(x, 3) for x in g["centre"]], "centre_sigma_m": round(g["sigma_m"], 3)}
            for k, (it, arm) in enumerate(zip(items, g["arms"])):
                new_items.append({**it, "line": [[round(x, 3) for x in p] for p in arm["line"]],
                                  "evidence": f"featalign: fused from {n_views} panoramas ({', '.join(sorted({o['pano'][:6] for o in olist}))}), "
                                              f"centre spread {spread * 100:.0f} cm; was: {it.get('evidence', '')[:80]}",
                                  "confidence": round(conf, 2), "canonical": {**meta, "arm": k, "arm_ends_spread_m": round(arm["ends_spread_m"], 3)}})
        else:
            meta["along"] = {"step_m": 0.25, "spread_m": g["spread_m"], "sigma_m": g["sigma_m"], "views": g["views_per_bin"],
                             "seen_share": round(g["seen_share"], 2)}
            it = items[0]
            new_items.append({**it, "line": [[round(x, 3) for x in p] for p in g["line"]],
                              "evidence": f"featalign: fused from {n_views} panoramas, median spread {spread * 100:.0f} cm; was: {it.get('evidence', '')[:80]}",
                              "confidence": round(conf, 2), "canonical": meta})
        fused[name] = {"items": [i["id"] for i in items], "views": n_views, "spread_m": spread}
        print(f"  {name}: {n_views} views ({newest}), spread {spread * 100:.1f} cm, confidence {conf:.2f}")
    # the canonical layer: the layer as it was with the fused items replaced (the layer's own format)
    out = json.loads(json.dumps(layer))
    rep = {i["id"]: i for i in new_items}
    out["markings"] = [rep.get(m.get("id"), m) for m in out["markings"]]
    out.setdefault("history", []).append({"featalign": f"prototype: {sorted(rep)} fused from per-panorama detections "
                                                         f"(out/featalign/{S.area_name}/report.md)"})
    (S.out / "canonical_markings.json").write_text(json.dumps(out, indent=1))
    # refined poses in the pose file's own format (centre, cam_from_world, warp), for the panoramas refined
    ntie = {}
    for o in B["obs_after"]:
        ntie[o["pano"]] = ntie.get(o["pano"], 0) + 1
    pz = {}
    for p, pose in poses.items():
        q = S.pano(p, pose)
        pz[p] = {"centre": np.asarray(q.centre).round(4).tolist(), "cam_from_world": np.asarray(q.R).round(8).tolist(),
                 "warp": q.warp, "nudges_from_current": {k: round(pose[k] - S.pose0(p)[k], 4) for k in ("yaw", "tilt_fwd", "tilt_side", "dz", "da", "db")},
                 "fit": {"kept": "fit", "source": f"tools.featalign bundle round {rnd} (feature ties, rig height, lidar-fit pose prior, facade corners)"},
                 "tie_observations": ntie.get(p, 0),
                 "validated": ntie.get(p, 0) >= 4}  # fewer: moved only by its own lidar fit / a facade edge (not checked)
    (S.out / "poses_refined.json").write_text(json.dumps(pz, indent=1))
    return fused


# ------------------------------------------------------------------------------------------------ checks
def geom_lines(items):
    return [np.asarray(m.get("line") or m.get("outline"), float) for m in items]


def reproj(S, pid, pose, views_ab_uv, lines, dense=0.02):
    """One view's measurements of an object against a geometry: ground distance (m, the view's rays under `pose` to
    the lines) and pixel distance (8192-wide px: each observed pixel to the nearest projected point of the lines)."""
    ab, uv = views_ab_uv
    d = np.min([_polyline_dist(ab, ln)[0] for ln in lines], axis=0)
    P = []
    for ln in lines:
        for q0, q1 in zip(ln[:-1], ln[1:]):
            n = max(1, int(np.linalg.norm(q1 - q0) / dense))
            P += [q0 + (q1 - q0) * (i / n) for i in range(n + 1)]
    P = np.asarray(P)
    W, H = S.size(pid)
    u, v, _ = S.pano(pid, pose).project(S.world(P), (W, H))
    k = 8192.0 / W
    du = (((u[None, :] - uv[:, :1]) + W / 2) % W - W / 2) * k
    dv = (v[None, :] - uv[:, 1:2]) * k
    px = np.sqrt(du ** 2 + dv ** 2).min(1)
    return d, px


def look_image(S, pid, pose, target_ab, layers, W=900, H=600, fov=75.0):
    """A pinhole view from a panorama towards a ground point with polylines drawn ([(lines, colour, width)])."""
    from PIL import ImageDraw

    from tools.groundedit import _image
    from tools.groundsheets import _sample_pano

    p = S.pano(pid, pose)
    T = S.world([target_ab])[0]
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
    im = Image.fromarray(_sample_pano(p, img, p.centre + D * 10.0))
    dr = ImageDraw.Draw(im)
    for lines, col, wd in layers:
        for ln in lines:
            ln = np.asarray(ln, float)
            seg = [ln[0]]
            for q0, q1 in zip(ln[:-1], ln[1:]):
                n = max(1, int(np.linalg.norm(q1 - q0) / 0.1))
                seg += [q0 + (q1 - q0) * (i / n) for i in range(1, n + 1)]
            w = S.world(np.asarray(seg))
            v = w - p.centre
            zf = v @ fwd
            ok = zf > 0.5
            u_ = W / 2 + (v @ right) / np.maximum(zf, 1e-6) / t * (W / 2)
            vv = H / 2 + (v @ down) / np.maximum(zf, 1e-6) / t * (W / 2)
            pts = [(float(a), float(b)) for a, b, k in zip(u_, vv, ok) if k]
            if len(pts) > 1:
                dr.line(pts, fill=col, width=wd)
    return im


def composite(S, poses, pids, box):
    """The window's ground from these panoramas alone (nearest camera wins, as the ground view's base rule), under
    `poses`, at the flats' 2.5 cm: before / after comparisons of doubling."""
    E = S.E
    a0, a1, b0, b1 = box
    G = E.G
    r0, r1 = int((b0 - G.b0) / G.px), int((b1 - G.b0) / G.px)
    c0, c1 = int((a0 - G.a0) / G.px), int((a1 - G.a0) / G.px)
    rgb = np.zeros((r1 - r0, c1 - c0, 3), np.uint8)
    best = np.full((r1 - r0, c1 - c0), np.inf, np.float32)
    for pid in pids:
        R0, R1, C0, C1 = E.windows[pid]
        i0, i1, j0, j1 = max(r0, R0), min(r1, R1), max(c0, C0), min(c1, C1)
        if i1 <= i0 or j1 <= j0:
            continue
        rgba, r = E.project(pid, poses.get(pid, S.pose0(pid)), terrain=S.control.get("terrain", S.GE.DEFAULT_TERRAIN))
        sub = rgba[i0 - R0:i1 - R0, j0 - C0:j1 - C0]
        rr = np.where(sub[..., 3] > 0, r[i0 - R0:i1 - R0, j0 - C0:j1 - C0], np.inf)
        tgt = (slice(i0 - r0, i1 - r0), slice(j0 - c0, j1 - c0))
        win = rr < best[tgt]
        best[tgt] = np.where(win, rr, best[tgt])
        rgb[tgt] = np.where(win[..., None], sub[..., :3], rgb[tgt])
    return rgb


def pair_agreement(S, poses, pids, box, tile=1.5):
    """Phase correlation of overlapping projections (tools.groundedit.misalignment's measure: tiles both see well
    within 14 m, response >= 0.15; here 1.5 m tiles on the window) under `poses`. Returns shifts (m) and responses."""
    E = S.E
    G = E.G
    a0, a1, b0, b1 = box
    proj = {}
    for pid in pids:
        rgba, r = E.project(pid, poses.get(pid, S.pose0(pid)), terrain=S.control.get("terrain", S.GE.DEFAULT_TERRAIN))
        proj[pid] = (cv2.cvtColor(np.ascontiguousarray(rgba[..., :3]), cv2.COLOR_RGB2GRAY).astype(np.float32),
                     (rgba[..., 3] > 0) & (r < 14.0), E.windows[pid])
    k = int(round(tile / G.px))
    win = cv2.createHanningWindow((k, k), cv2.CV_32F)
    out = []
    for i, pi in enumerate(pids):
        for pj in pids[i + 1:]:
            gi, oi, (A0, A1, B0_, B1_) = proj[pi]
            gj, oj, (C0, C1, D0, D1) = proj[pj]
            R0, R1 = max(A0, C0, int((b0 - G.b0) / G.px)), min(A1, C1, int((b1 - G.b0) / G.px))
            Q0, Q1 = max(B0_, D0, int((a0 - G.a0) / G.px)), min(B1_, D1, int((a1 - G.a0) / G.px))
            for r in range(R0, R1 - k + 1, k):
                for c in range(Q0, Q1 - k + 1, k):
                    si = (slice(r - A0, r - A0 + k), slice(c - B0_, c - B0_ + k))
                    sj = (slice(r - C0, r - C0 + k), slice(c - D0, c - D0 + k))
                    if oi[si].mean() < 0.97 or oj[sj].mean() < 0.97:
                        continue
                    Ai, Bj = gi[si], gj[sj]
                    if Ai.std() < 6 or Bj.std() < 6:
                        continue
                    (dx, dy), resp = cv2.phaseCorrelate(Ai - Ai.mean(), Bj - Bj.mean(), win)
                    if resp < 0.15:
                        continue
                    out.append({"pair": [pi, pj], "shift_m": float(np.hypot(dx, dy) * G.px), "resp": float(resp),
                                "at": [G.a0 + (c + k / 2) * G.px, G.b0 + (r + k / 2) * G.px]})
    return out


def run_check(S, rnd):
    from PIL import ImageDraw

    B = json.loads((S.out / f"bundle_r{rnd}.json").read_text())
    poses = B["poses"]
    before_layer = json.loads((S.out / "before" / "markings.json").read_text())
    canon = json.loads((S.out / "canonical_markings.json").read_text())
    obs = load_obs(S)
    d = S.out / "check"
    d.mkdir(exist_ok=True)
    report = {"objects": {}, "overlays": [], "composites": [], "pair_agreement": {}}
    for name, spec in OBJECTS.items():
        items_b = [m for m in before_layer["markings"] if m.get("id") in spec["items"]]
        items_a = [m for m in canon["markings"] if m.get("id") in spec["items"]]
        _, views_b = object_obs(S, obs, name, spec, before_layer, {})
        _, views_a = object_obs(S, obs, name, spec, before_layer, poses)
        rows = []
        for vb, va in zip(views_b, views_a):
            pid = vb["pano"]
            db, pb = reproj(S, pid, S.pose0(pid), (vb["ab"], vb["uv"]), geom_lines(items_b))
            da, pa = reproj(S, pid, poses.get(pid, S.pose0(pid)), (va["ab"], va["uv"]), geom_lines(items_a))
            rows.append({"pano": pid, "date": vb["date"], "feature": vb["fid"], "kind": vb["kind"], "range_m": vb["range_m"],
                         "before_cm": float(np.median(db) * 100), "before_px": float(np.median(pb)),
                         "after_cm": float(np.median(da) * 100), "after_px": float(np.median(pa)), "n": int(len(db))})
        report["objects"][name] = rows
        # overlays: every panorama that measured the object, plus the window's others that look at it
        tgt = np.mean(np.vstack(geom_lines(items_a)), 0)
        for pid in sorted({r["pano"] for r in rows}):
            ims = []
            for lab, pose, lines, col in (("before: current pose + current layer", S.pose0(pid), geom_lines(items_b), (255, 40, 40)),
                                          ("after: refined pose + canonical layer", poses.get(pid, S.pose0(pid)), geom_lines(items_a), (40, 255, 80))):
                im = look_image(S, pid, pose, tgt, [(lines, col, 2)])
                ImageDraw.Draw(im).text((8, 8), f"{pid[:8]} {S.date[pid]}  {lab}", fill=(255, 255, 0))
                ims.append(im)
            sheet = Image.new("RGB", (ims[0].width * 2 + 8, ims[0].height), (0, 0, 0))
            sheet.paste(ims[0], (0, 0))
            sheet.paste(ims[1], (ims[0].width + 8, 0))
            f = d / f"overlay_{name}_{pid[:8]}.jpg"
            sheet.save(f, quality=88)
            report["overlays"].append(str(f.relative_to(ROOT)))
    # the window's ground from its panoramas alone, before / after, with the layer drawn
    pids = [p for p in S.pids if json.loads((S.out / "flats" / "index.json").read_text())["panos"].get(p, {}).get("seen_m2", 0) >= 20]
    box = (37.0, 53.0, -95.0, -68.0)
    for lab, pz, lay in (("before", {}, before_layer), ("after", poses, canon)):
        rgb = composite(S, pz, pids, box)
        im = Image.fromarray(rgb)
        dr = ImageDraw.Draw(im)
        for m in lay["markings"]:
            ln = m.get("line") or m.get("outline")
            if not ln or m.get("id") not in sum((o["items"] for o in OBJECTS.values()), []):
                continue
            pts = [((q[0] - box[0]) / PX, (q[1] - box[2]) / PX) for q in ln]
            dr.line(pts, fill=(255, 0, 0) if lab == "before" else (0, 255, 0), width=1)
        f = d / f"composite_{lab}.jpg"
        im.save(f, quality=90)
        report["composites"].append(str(f.relative_to(ROOT)))
        # unannotated too, to judge doubling by eye
        Image.fromarray(rgb).save(d / f"composite_{lab}_plain.jpg", quality=90)
    # pair agreement (groundedit --misalign's measure) on the window, before / after
    for lab, pz in (("before", {}), ("after", poses)):
        sh = pair_agreement(S, pz, pids, (26, 64, -105, -52))
        s = np.array([x["shift_m"] for x in sh])
        rel = np.array([x["resp"] >= 0.3 for x in sh])
        bp = {}
        for x in sh:
            bp.setdefault("-".join(q[:4] for q in x["pair"]), []).append(x["shift_m"])
        report["pair_agreement"][lab] = {
            "tiles": len(s), "median_cm": float(np.median(s) * 100) if len(s) else None,
            "p90_cm": float(np.percentile(s, 90) * 100) if len(s) else None,
            "reliable_tiles": int(rel.sum()), "reliable_median_cm": float(np.median(s[rel]) * 100) if rel.any() else None,
            "reliable_p90_cm": float(np.percentile(s[rel], 90) * 100) if rel.any() else None,
            "per_pair_median_cm": {k: [len(v), round(float(np.median(v)) * 100, 1)] for k, v in bp.items()}}
    (d / "check.json").write_text(json.dumps(report, indent=1))
    for name, rows in report["objects"].items():
        print(name)
        for r in rows:
            print(f"  {r['pano'][:8]} {r['kind']:8s} r {r['range_m']:5.1f}: {r['before_cm']:5.1f} cm {r['before_px']:5.1f} px -> "
                  f"{r['after_cm']:5.1f} cm {r['after_px']:5.1f} px")
    for lab, v in report["pair_agreement"].items():
        print(lab, {k: v[k] for k in v if k != "per_pair_median_cm"}, v["per_pair_median_cm"])
    return report


# ------------------------------------------------------------------------------------------------ proof
def prove(S):
    """The canonical layer still builds: p3d.paint.markings_from_layer (what the generator draws paint from) on it, and
    tools.layercheck on the model with its markings swapped for the canonical ones (a stand-in module in memory; the
    model's files are not touched; the other layers are read as they are)."""
    import contextlib
    import importlib
    import io
    import sys
    import types

    from p3d.paint import markings_from_layer

    canon = json.loads((S.out / "canonical_markings.json").read_text())
    mods = markings_from_layer(canon)
    ids = sum((o["items"] for o in OBJECTS.values()), [])
    built = {m["id"]: (round(m["geom"].area, 3), m["material"]) for m in mods if m["id"] in ids}
    base = importlib.import_module(f"models.{S.model}")
    stand = types.ModuleType("models._featalign_proof")
    stand.__dict__.update({k: v for k, v in base.__dict__.items() if not k.startswith("__")})

    def layers(vegetation=False, _b=base):
        L = _b.layers(vegetation)
        L["markings"] = canon
        return L

    stand.layers = layers
    sys.modules["models._featalign_proof"] = stand
    from tools import layercheck

    buf = io.StringIO()
    code = 0
    with contextlib.redirect_stdout(buf):
        try:
            layercheck.main(["_featalign_proof"])
        except SystemExit as e:
            code = int(e.code or 0)
    txt = buf.getvalue()
    mine = [ln for ln in txt.splitlines() if any(i in ln for i in ids)]
    res = {"markings_from_layer": built, "layercheck_exit": code, "layercheck_lines_on_fused_items": mine,
           "layercheck_tail": txt.splitlines()[-6:]}
    (S.out / "prove.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))
    return res


def sheets(S, obs, clusters, ab, name, per=10, half=0.8, cell=120):
    """Association sheets for the AI reading: one row per cluster, the patch of every member view's flat centred on
    where that view puts the feature (half m round it), the feature marked. Written to out/.../sheets/<name>_<k>.jpg."""
    from PIL import ImageDraw

    d = S.out / "sheets"
    d.mkdir(exist_ok=True)
    idx = json.loads((S.out / "flats" / "index.json").read_text())
    a0, b0 = idx["a0"], idx["b0"]
    flats = {}
    files = []
    maxm = max(len(c["members"]) for c in clusters) if clusters else 1
    for s in range(0, len(clusters), per):
        chunk = clusters[s:s + per]
        im = Image.new("RGB", (160 + cell * maxm, cell * len(chunk)), (20, 20, 20))
        dr = ImageDraw.Draw(im)
        for r, c in enumerate(chunk):
            k = s + r
            dr.text((4, r * cell + 4), f"#{k} {c['key'][0]}\n{c['key'][1]} {c['key'][2]}\n({c['centre'][0]:.1f},{c['centre'][1]:.1f})",
                    fill=(255, 255, 0))
            for m, i in enumerate(c["members"]):
                f = obs[i]
                if f["pano"] not in flats:
                    flats[f["pano"]] = load_flat(S, f["pano"])[0]
                F = flats[f["pano"]]
                q = f["ab0"]
                cc, rr = int((q[0] - a0) / PX), int((q[1] - b0) / PX)
                h = int(half / PX)
                patch = np.full((2 * h, 2 * h, 3), 40, np.uint8)
                r0, c0 = rr - h, cc - h
                ys, xs = slice(max(0, r0), min(F.shape[0], rr + h)), slice(max(0, c0), min(F.shape[1], cc + h))
                sub = F[ys, xs]
                patch[ys.start - r0:ys.start - r0 + sub.shape[0], xs.start - c0:xs.start - c0 + sub.shape[1]] = \
                    np.where(sub[..., 3:] > 0, sub[..., :3], 40)
                p = Image.fromarray(patch).resize((cell - 4, cell - 4))
                pd = ImageDraw.Draw(p)
                mid = (cell - 4) / 2
                pd.ellipse([mid - 4, mid - 4, mid + 4, mid + 4], outline=(255, 0, 0))
                pd.text((2, 2), f"{f['pano'][:5]} {f['range_m']:.0f}m", fill=(0, 255, 255))
                im.paste(p, (160 + m * cell, r * cell + 2))
        f = d / f"{name}_{s // per}.jpg"
        im.save(f, quality=88)
        files.append(f)
    return files


def cluster_json(obs, clusters):
    return [{"id": k, "kind": c["key"][0], "colour": c["key"][1], "date_set": c["key"][2],
             "centre": [round(float(x), 3) for x in c["centre"]], "members": [obs[i]["fid"] for i in c["members"]]}
            for k, c in enumerate(clusters)]


def load_obs(S):
    d = json.loads((S.out / "observations.json").read_text())
    return d["observations"]


def run_ties(S, rnd):
    obs = load_obs(S)
    poses = None
    if rnd > 1:
        poses = json.loads((S.out / f"bundle_r{rnd - 1}.json").read_text())["poses"]
    t0 = time.time()
    ties = make_ties(S, obs, poses)
    (S.out / f"ties_r{rnd}.json").write_text(json.dumps(ties, indent=1))
    files = tie_sheets(S, ties, f"ties_r{rnd}")
    import collections
    n = collections.Counter(len(t["members"]) for t in ties)
    pp = collections.Counter(m["pano"][:6] for t in ties for m in t["members"])
    print(f"round {rnd}: {len(ties)} ties ({dict(sorted(n.items()))} views each), {time.time() - t0:.0f} s; per panorama {dict(pp)}")
    print("sheets:", files[0].parent, len(files))


def run_associate(S, rnd):
    obs = load_obs(S)
    poses = None
    if rnd > 1:
        poses = json.loads((S.out / f"bundle_r{rnd - 1}.json").read_text())["poses"]
    ab = ground_positions(S, obs, poses)
    if rnd == 1:
        kinds = ("x.c", "x.end", "blob.c", "line.end", "cover.c")
        gates = TIE_KINDS
    else:
        kinds = None
        gates = {k: min(g, 0.35) for k, g in TIE_KINDS.items()}
    cl = associate(S, obs, ab, gates, kinds)
    cl.sort(key=lambda c: (c["key"], c["centre"][1]))
    files = sheets(S, obs, cl, ab, f"assoc_r{rnd}")
    (S.out / f"assoc_r{rnd}.json").write_text(json.dumps(cluster_json(obs, cl), indent=1))
    print(f"round {rnd}: {len(cl)} clusters with >= 2 panoramas; sheets: {[str(f) for f in files]}")
    for k, c in enumerate(cl):
        print(f"  #{k} {c['key']} ({c['centre'][0]:.2f}, {c['centre'][1]:.2f}) {sorted(p[:5] for p in c['panos'])}")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("--window", type=float, nargs=4, required=True, metavar=("A0", "A1", "B0", "B1"))
    ap.add_argument("--pids", nargs="*", help="panorama id prefixes (default: all near the window)")
    ap.add_argument("--flats", action="store_true")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--detect", action="store_true")
    ap.add_argument("--facades", action="store_true")
    ap.add_argument("--lidarfit", action="store_true", help="each panorama's own lidar-intensity fit (read-only), the bundle's anchor")
    ap.add_argument("--prove", action="store_true", help="the canonical layer still builds (paint + layercheck)")
    ap.add_argument("--check", type=int, help="checks against the photos for bundle round n (after --fuse n)")
    ap.add_argument("--fuse", type=int, help="canonical objects from the poses of bundle round n")
    ap.add_argument("--bundle", type=int, nargs="?", const=1, help="bundle adjustment on the ties accepted in reading.json up to round n")
    ap.add_argument("--ties", type=int, nargs="?", const=1, help="patch ties (round n; n > 1 predicts from bundle_r{n-1})")
    ap.add_argument("--associate", type=int, nargs="?", const=1, help="association round (1: crosses, blobs, line ends; 2: all, after --bundle)")
    a = ap.parse_args(argv)
    S = Session(a.model, a.window)
    if a.pids:
        S.pids = [p for p in S.pids if any(p.startswith(q) for q in a.pids)]
    if a.list:
        for p in S.pids:
            ab = S.frame(S.pano(p).centre)[0]
            print(p, S.date[p], np.round(ab, 2))
    if a.flats:
        make_flats(S)
    if a.detect:
        detect(S)
    if a.facades:
        facades(S)
    if a.bundle:
        run_bundle(S, a.bundle)
    if a.fuse:
        run_fuse(S, a.fuse)
    if a.check:
        run_check(S, a.check)
    if a.lidarfit:
        lidar_fits(S)
    if a.prove:
        prove(S)
    if a.ties:
        run_ties(S, a.ties)
    if a.associate:
        run_associate(S, a.associate)


if __name__ == "__main__":
    main()
