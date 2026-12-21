"""Feature-based pose alignment over a whole area (tools.featalign scaled from its one-window prototype).

    uv run python -m tools.featarea <model> <stage> [...]

One bundle adjustment for every usable panorama of the area, all date sets together, on tie points matched between the
panoramas' own ground projections, anchored to the lidar. Stages (all write into out/featalign/<area>/area/):

  --list        the panoramas: date, camera (a, b), used / off / on a step, rig height, lidar ground
  --flats       each panorama projected alone onto the lidar terrain round its camera (current poses, 2.5 cm, FAR m):
                flats/<pid>.png + _r.npy (range per pixel), index.json (origin of each flat)
  --detect      per flat: paint (p3d.featobs: dashes, crosses, line ends, blobs), covers, and texture points (corners of
                slab and band joints, kerb stones, cracks: isotropic, so they cannot slide along a line); every one a ray
                (observations.json)
  --lidarpaint  paint dashes in the lidar intensity (10 cm): their centres are absolute positions (lidar_paint.json),
                split 80 / 20 into anchors and hold-outs (fixed by a hash of the position)
  --lidarfit    each panorama's own lidar-intensity fit (tools.groundedit.fit_pose_lidar, read-only): a weak prior
  --restart     cameras switched off / on a step / far off: wide search of yaw and shift against the well-posed
                neighbours' ground (and the lidar intensity); the start poses go into starts.json
  --ties N      patch ties (normalised cross-correlation of each seed's flat patch in every other view that reaches it),
                with the automatic rejections (blur: views beyond BLUR_R; sliding: an elongated correlation peak or a
                linear template; colour: Lab / paint class mismatch; ambiguity: a second peak); doubtful ties listed for
                the AI reading (sheets/doubt_*.jpg -> reading.json)
  --bundle N    the bundle (p3d.featba.AreaProblem, vectorised): per camera yaw, 2 tilts, xyz; per tie point a, b, z;
                anchors: rig height, lidar paint (anchors only, hold-outs never), lidar terrain height, the lidar fit as a
                weak prior; robust loss and geometric outlier rejection rounds
  --report N    the feature-based G1: per-camera residuals, hold-outs, cameras that fail / are unvalidated; writes a
                candidate control (control_candidate.json) for tools.groundedit's --misalign / --heights
  --save N      only when the report says it is better: the candidate nudges into control.json (backed up) and
                tools.groundedit --savepose

Street View derived: everything stays local (and on the private compute host).
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")
import argparse
import hashlib
import json
import shutil
import time
from collections import OrderedDict
from pathlib import Path

import cv2

cv2.setNumThreads(1)
import numpy as np
from PIL import Image

from tools.common import ROOT
from tools.featalign import KIND_COL, PATCH_HALF, Session, kind_of, px_per_m

Image.MAX_IMAGE_PIXELS = None
FAR = 25.0  # m: the flat round each camera
PX = 0.025
SEED_R = 11.0  # m: a seed is measured in a view this near (sharp)
BLUR_R = 13.0  # m: lidar paint / hold-outs only within this (the prototype's far views were too blurred)
TIE_R = 18.0  # m: a tie view's outer limit; inside it blur is measured (BLUR_SHARE), not assumed from the range
BLUR_SHARE = 0.55  # a view whose patch is less sharp than this share of the seed's is blurred
MIN_SEEN_M2 = 15.0  # a panorama with less ground than this in its flat takes no part
HOLDOUT_SHARE = 0.2


def pool_map(fn, items, workers):
    """fn over items in `workers` forked processes; results as they finish. A dead worker (killed for memory) raises
    BrokenProcessPool here: the run fails loudly instead of waiting for ever."""
    from concurrent.futures import ProcessPoolExecutor, as_completed
    from multiprocessing import get_context

    items = list(items)
    if workers <= 1:
        for it in items:
            yield fn(it)
        return
    with ProcessPoolExecutor(max_workers=workers, mp_context=get_context("fork")) as ex:
        futs = [ex.submit(fn, it) for it in items]
        for f in as_completed(futs):
            yield f.result()


def workers(per_gb=2.0, cap=5, reserve_gb=4.0):
    """P3D_JOBS capped at `cap` and by the memory available now (/proc/meminfo) over `per_gb` per worker."""
    n = min(cap, max(1, int(os.environ.get("P3D_JOBS", "4"))))
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemAvailable:"):
                    avail = int(line.split()[1]) / 1e6
                    n = max(1, min(n, int((avail - reserve_gb) / per_gb)))
    except OSError:
        pass
    return n


# ------------------------------------------------------------------------------------------------ session
class AreaSession(Session):
    """featalign.Session over the whole area: no window; each panorama has its own flat round its camera."""

    def __init__(self, model, pids=None):  # noqa: D401 - replaces Session.__init__
        from tools import groundedit as GE

        self.GE = GE
        self.model = model
        E = GE.Editor(model, px=PX, far=FAR)
        self.area_name = E.area.dir.name
        self.root = ROOT / "out" / "featalign" / self.area_name
        self.out = self.root / "area"
        self.out.mkdir(parents=True, exist_ok=True)
        before = self.out / "before"
        before.mkdir(exist_ok=True)
        if not (before / "control.json").exists():
            shutil.copy(E.control_path, before / "control.json")
        from p3d.area import pose_file
        if not (before / "poses.json").exists():
            shutil.copy(pose_file(E.area.dir), before / "poses.json")
        self.real_control = E.control_path
        E.control_path = before / "control.json"  # read only
        cache = self.root / "cache" / f"px{int(round(PX * 1000))}_far{FAR:g}"
        cache.mkdir(parents=True, exist_ok=True)
        for f in ("terrain_straight.npy", "lidar_intensity_10cm.npy"):
            src = E.cache.parent / f
            if src.exists() and not (cache.parent / f).exists():
                shutil.copy(src, cache.parent / f)
        E.cache = cache
        self.E = E
        self.control = E.control()
        self.window = tuple(E.extent)
        self.starts = {}
        sf = self.out / "starts.json"
        if sf.exists():  # wide-search start poses of cameras that were off (--restart)
            self.starts = {p: v["pose"] for p, v in json.loads(sf.read_text()).items() if v.get("use")}
        self.pids = sorted(pids or E.windows)
        self.date = {p: str(E.meta.get(p, {}).get("date", "")) for p in self.pids}

    def pose0(self, pid):
        if pid in self.starts:
            return dict(self.starts[pid])
        return self.E.pose_of(self.control, pid)

    def pose_current(self, pid):
        """The pose as the ground view has it now (control snapshot), whatever start the bundle uses."""
        return self.E.pose_of(self.control, pid)

    def status(self, pid):
        """'used', 'off' (switched off in control), 'step' (standing on a step: left out of the ground view)."""
        pc = self.control.get("panos", {}).get(pid, {})
        if not pc.get("on", True):
            return "off"
        return "used" if self.GE.used(self.E, self.control, pid) else "step"


# ------------------------------------------------------------------------------------------------ flats
_W: dict = {}


def _flat_one(pid):
    S = _W["S"]
    E = S.E
    t0 = time.time()
    pose = S.pose0(pid)
    rgba, r = E.project(pid, pose, terrain=S.control.get("terrain", S.GE.DEFAULT_TERRAIN), seg=True, car=True)
    d = S.out / "flats"
    ok = rgba[..., 3] > 0
    Image.fromarray(rgba).save(d / f"{pid}.png")
    np.save(d / f"{pid}_r.npy", np.where(ok, r, np.inf).astype(np.float16))
    r0, r1, c0, c1 = E.windows[pid]
    return pid, {"a0": E.G.a0 + c0 * E.G.px, "b0": E.G.b0 + r0 * E.G.px, "shape": [r1 - r0, c1 - c0],
                 "seen_m2": round(float(ok.sum()) * PX * PX, 1), "seen_13m_m2": round(float((ok & (r < BLUR_R)).sum()) * PX * PX, 1),
                 "pose": {k: v for k, v in pose.items() if k != "warp"}, "seconds": round(time.time() - t0, 1)}


def make_flats(S, pids=None):
    from tools.groundview import objects

    (S.out / "flats").mkdir(exist_ok=True)
    objects(S.E.area)  # before the fork: the workers share it
    S.E.bmask()
    S.terrain()
    S.GE.ring_ground(S.E, None)
    for p in S.pids:
        S.status(p)
    _W["S"] = S
    f = S.out / "flats" / "index.json"
    idx = json.loads(f.read_text()) if f.exists() else {"px": PX, "far": FAR, "panos": {}}
    pids = pids or S.pids
    n = workers(per_gb=2.5)
    print(f"flats: {len(pids)} panoramas, {n} workers", flush=True)
    for pid, row in pool_map(_flat_one, pids, n):
        row.update(date=S.date[pid], status=S.status(pid))
        idx["panos"][pid] = row
        print(f"  flat {pid[:8]} {S.date[pid]} {row['status']:4s}: {row['seen_m2']:7.1f} m2 ({row['seen_13m_m2']:.0f} within "
              f"{BLUR_R:g} m), {row['seconds']:.0f} s", flush=True)
        f.write_text(json.dumps(idx, indent=1))
    return idx


class AreaFlats:
    """Gray flats (blurred), their masks and ranges, each on its own origin; an LRU of a few dozen."""

    def __init__(self, S, keep=48):
        self.S = S
        self.idx = json.loads((S.out / "flats" / "index.json").read_text())
        self.keep = keep
        self._g = OrderedDict()

    def has(self, pid):
        return self.idx["panos"].get(pid, {}).get("seen_m2", 0) >= MIN_SEEN_M2

    def origin(self, pid):
        v = self.idx["panos"][pid]
        return v["a0"], v["b0"]

    def load(self, pid):
        if pid in self._g:
            self._g.move_to_end(pid)
            return self._g[pid]
        d = self.S.out / "flats"
        rgba = np.asarray(Image.open(d / f"{pid}.png"))
        rng = np.load(d / f"{pid}_r.npy").astype(np.float32)
        rgb = np.ascontiguousarray(rgba[..., :3])
        g = cv2.GaussianBlur(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32), (0, 0), 1.0)
        ok = (rgba[..., 3] > 0) & np.isfinite(rng) & (rng > 1.0)
        lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)
        sharp = rgba[..., 3].astype(np.float32)  # tools.groundedit sharpness (1..255; 0 = not seen)
        self._g[pid] = (g, ok, rng, lab, rgb, sharp)
        while len(self._g) > self.keep:
            self._g.popitem(last=False)
        return self._g[pid]

    def rc(self, pid, ab):
        a0, b0 = self.origin(pid)
        return (ab[1] - b0) / PX - 0.5, (ab[0] - a0) / PX - 0.5

    def ab(self, pid, r, c):
        a0, b0 = self.origin(pid)
        return np.array([a0 + (c + 0.5) * PX, b0 + (r + 0.5) * PX])

    def patch(self, pid, ab, half, which=0):
        arr = self.load(pid)
        g, ok = arr[which], arr[1]
        r, c = (int(round(x)) for x in self.rc(pid, ab))
        h = int(round(half / PX))
        if r - h < 0 or c - h < 0 or r + h + 1 > g.shape[0] or c + h + 1 > g.shape[1]:
            return None, None
        return g[r - h:r + h + 1, c - h:c + h + 1], ok[r - h:r + h + 1, c - h:c + h + 1]


# ------------------------------------------------------------------------------------------------ detection
def texture_points(rgba, rng, a0, b0, px, rmax=SEED_R, min_dist=1.0, n_max=150, iso_min=0.25):
    """Isotropic texture points of one flat: corners of slab / band joints, kerb stones, covers' rims, cracks. Shi-Tomasi
    corners on the blurred gray, kept only where the structure tensor over ~0.5 m is isotropic (smaller / larger
    eigenvalue >= iso_min): a point on a straight joint or edge would slide along it (aperture)."""
    rgb = np.ascontiguousarray(rgba[..., :3])
    ok = (rgba[..., 3] > 0) & np.isfinite(rng) & (rng > 1.5) & (rng < rmax)
    k = int(0.7 / px) | 1
    okc = cv2.erode(ok.astype(np.uint8), np.ones((k, k), np.uint8))
    if okc.sum() < 2000:
        return []
    g = cv2.GaussianBlur(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32), (0, 0), 1.5)
    pts = cv2.goodFeaturesToTrack(g, maxCorners=n_max * 3, qualityLevel=0.008, minDistance=min_dist / px, mask=okc,
                                  blockSize=9)
    if pts is None:
        return []
    gx = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3)
    w = int(0.5 / px) | 1
    Jxx = cv2.boxFilter(gx * gx, -1, (w, w))
    Jyy = cv2.boxFilter(gy * gy, -1, (w, w))
    Jxy = cv2.boxFilter(gx * gy, -1, (w, w))
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)
    out = []
    for (x, y) in pts[:, 0]:
        c, r = int(round(x)), int(round(y))
        a, b, d = Jxx[r, c], Jyy[r, c], Jxy[r, c]
        tr, det = a + b, a * b - d * d
        disc = np.sqrt(max(tr * tr / 4 - det, 0))
        l1, l2 = tr / 2 + disc, tr / 2 - disc
        iso = float(l2 / max(l1, 1e-6))
        if iso < iso_min:
            continue
        rr = slice(max(0, r - 8), r + 9)
        cc = slice(max(0, c - 8), c + 9)
        out.append({"kind": "tex.c", "colour": "tex", "ab0": [a0 + (x + 0.5) * px, b0 + (y + 0.5) * px], "cut": False,
                    "iso": round(iso, 3), "range_m": round(float(rng[r, c]), 2),
                    "lab": [int(v) for v in np.median(lab[rr, cc].reshape(-1, 3), 0)]})
        if len(out) >= n_max:
            break
    return out


def photo_paint_ends(rgba, rng, ok, yellow, white, a0, b0, rmax=BLUR_R):
    """Free ends of paint strokes on one flat (p3d.featobs.paint_ends on the colour's paint mask, half-maximum of the
    blurred mask): kind "pend", with the stroke's direction; `cut` where the view's own edge is within 0.3 m of the end
    (the stroke may go on where this view stops)."""
    from p3d.featobs import paint_ends

    k = int(0.3 / PX) * 2 + 1
    edge = cv2.dilate((~(ok & (rng < FAR))).astype(np.uint8), np.ones((k, k), np.uint8)) > 0
    out = []
    for colour, m in (("yellow", yellow), ("white", white)):
        if m.sum() < 50:
            continue
        D = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 1.0)
        for e in paint_ends(D, m, a0, b0, PX, min_run=0.6, max_w=0.7, valid=ok & (rng < FAR)):
            c, r = int((e["ab"][0] - a0) / PX), int((e["ab"][1] - b0) / PX)
            if not (0 <= r < rng.shape[0] and 0 <= c < rng.shape[1]) or not np.isfinite(rng[r, c]) or rng[r, c] > rmax:
                continue
            out.append({"kind": "pend", "colour": colour, "ab0": e["ab"], "dir": e["dir"], "width_m": e["width_m"],
                        "cut": bool(edge[r, c]), "range_m": round(float(rng[r, c]), 2)})
    return out


def _detect_one(pid):
    from p3d.featobs import covers_on_flat, features_on_flat, paint_masks, to_ray

    S, Fl = _W["S"], _W["Fl"]
    t0 = time.time()
    a0, b0 = Fl.origin(pid)
    d = S.out / "flats"
    rgba = np.asarray(Image.open(d / f"{pid}.png"))
    rng = np.load(d / f"{pid}_r.npy").astype(np.float32)
    near = (rng < FAR)
    rgba = np.where(near[..., None], rgba, 0).astype(np.uint8)
    feats = features_on_flat(rgba, rng, a0, b0, PX)
    ok = (rgba[..., 3] > 0) & np.isfinite(rng)
    y, w = paint_masks(np.ascontiguousarray(rgba[..., :3]), ok, PX)
    feats += covers_on_flat(rgba, rng, a0, b0, PX, paint=y | w)
    feats += texture_points(rgba, rng, a0, b0, PX)
    feats += photo_paint_ends(rgba, rng, ok, y, w, a0, b0)
    C = S.pano(pid).centre
    out = []
    for k, f in enumerate(feats):
        if f["kind"] != "line.pts" and f.get("range_m", 0) > BLUR_R + 6:
            continue
        f["pano"], f["date"], f["fid"] = pid, S.date[pid], f"{pid[:8]}_{k}"
        pts = np.asarray(f["pts"]) if f["kind"] == "line.pts" else np.asarray([f["ab0"]])
        uv, _ = to_ray(S, pid, pts)
        X = S.world(pts)
        h = C[2] - X[:, 2]
        rh = np.linalg.norm(X[:, :2] - C[:2], axis=1)
        f["uv"] = uv.round(3).tolist() if f["kind"] == "line.pts" else uv[0].round(3).tolist()
        f["range_m"] = round(float(np.median(rh)), 2)
        f["grazing_deg"] = round(float(np.degrees(np.arctan2(np.median(h), np.median(rh)))), 2)
        out.append(f)
    return pid, out, round(time.time() - t0, 1)


def detect(S):
    Fl = AreaFlats(S)
    _W.update(S=S, Fl=Fl)
    pids = [p for p in S.pids if Fl.has(p)]
    obs, timing = [], {}
    for pid, fs, dt in pool_map(_detect_one, pids, workers(per_gb=1.5)):
        obs += fs
        timing[pid] = dt
        import collections
        n = collections.Counter(f["kind"] for f in fs)
        print(f"  {pid[:8]} {S.date[pid]}: {len(fs)} features {dict(n)} ({dt} s)", flush=True)
    (S.out / "observations.json").write_text(json.dumps({"timing_s": timing, "observations": obs}, default=float))
    return obs


def load_obs(S):
    return json.loads((S.out / "observations.json").read_text())["observations"]


# ------------------------------------------------------------------------------------------------ lidar paint
def lidar_dashes(S, thr=0.45, min_m2=0.08, max_m2=2.5):
    """Paint dashes and blobs in the lidar ground intensity (10 cm, normalised): bright components against a 2.5 m
    median, short (0.4-3.5 m) and narrow (<= 0.45 m) -> their centres, lengths and axes (frame m). The lidar's own
    coordinates: absolute anchors or hold-outs. Long lines (the centre line, bay sides) have no point to fix: left out."""
    from scipy.ndimage import median_filter

    from p3d.featobs import _pca

    L = np.load(S.root / "cache" / "lidar_intensity_10cm.npy")
    G = S.E.G
    lpx = 0.1
    fin = np.isfinite(L)
    Lf = np.where(fin, L, np.nanmedian(L))
    bg = median_filter(Lf, size=25)
    m = fin & (Lf - bg > thr)
    m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    n, lab, stats, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
    A0, A1, B0, B1 = S.E.extent
    out = []
    for i in range(1, n):
        A = stats[i, cv2.CC_STAT_AREA] * lpx * lpx
        if not min_m2 <= A <= max_m2:
            continue
        rr, cc = np.nonzero(lab == i)
        # the component's neighbourhood must be measured (no holes round it: an edge of the lidar cut it)
        r0, r1, c0, c1 = max(0, rr.min() - 3), rr.max() + 4, max(0, cc.min() - 3), cc.max() + 4
        if fin[r0:r1, c0:c1].mean() < 0.95:
            continue
        P = np.c_[G.a0 + (cc + 0.5) * lpx, G.b0 + (rr + 0.5) * lpx]
        w = (Lf[rr, cc] - bg[rr, cc]).clip(0.05, None)
        c, ax, t, nn = _pca(P)
        length = float(np.percentile(t, 98) - np.percentile(t, 2)) + lpx
        width = float(np.percentile(nn, 95) - np.percentile(nn, 5)) + lpx
        if not (0.4 <= length <= 3.5 and width <= 0.45 and length / width >= 1.6):
            continue
        ctr = (P * w[:, None]).sum(0) / w.sum()
        if not (A0 - 3 <= ctr[0] <= A1 + 3 and B0 - 3 <= ctr[1] <= B1 + 3):
            continue
        key = f"L{ctr[0]:+.1f}_{ctr[1]:+.1f}"
        hold = int(hashlib.md5(key.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF < HOLDOUT_SHARE
        out.append({"id": key, "ab": ctr.round(3).tolist(), "length_m": round(length, 2), "width_m": round(width, 2),
                    "axis": ax.round(4).tolist(), "contrast": round(float(np.median(Lf[rr, cc] - bg[rr, cc])), 2),
                    "role": "holdout" if hold else "anchor"})
    return out


def associate_lidar(S, obs, dashes, gate=1.2):
    """Photo dash centres (not cut) of each lidar dash: same length (+-35 %) and axis (< 20 deg), nearest within `gate`
    under the current poses, unambiguous (no second lidar dash within 1.5 x the distance). 2014 paint joins only when
    it agrees as well as that (it was not always repainted where it was)."""
    from scipy.spatial import cKDTree

    D = np.array([d["ab"] for d in dashes])
    T = cKDTree(D)
    members = {d["id"]: [] for d in dashes}
    for f in obs:
        if f["kind"] != "dash.c" or f["cut"] or f["range_m"] > BLUR_R:
            continue
        q = np.asarray(f["ab0"])
        dd, ii = T.query(q, k=2, distance_upper_bound=gate * 1.5)
        if not np.isfinite(dd[0]) or dd[0] > gate:
            continue
        if np.isfinite(dd[1]) and dd[1] < 1.5 * dd[0] + 0.15:
            continue
        L = dashes[ii[0]]
        if abs(f["length_m"] - L["length_m"]) > 0.35 * L["length_m"]:
            continue
        if abs(float(np.dot(f["axis"], L["axis"]))) < np.cos(np.radians(20)):
            continue
        members[L["id"]].append({"fid": f["fid"], "pano": f["pano"], "date": f["date"], "uv": f["uv"],
                                 "range_m": f["range_m"], "ab0": f["ab0"], "dist0_m": round(float(dd[0]), 3)})
    return members


def _role(key):
    return "holdout" if int(hashlib.md5(key.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF < HOLDOUT_SHARE else "anchor"


def lidar_ends(S, thr=0.12):
    """Free ends of paint strokes in the lidar intensity (bay lines, dashes, zebra bars, stop lines): p3d.featobs.paint_ends
    on the paint mask (> thr above a 2.5 m median), refined on the intensity itself; only where the lidar measured all
    round the end."""
    from scipy.ndimage import median_filter

    from p3d.featobs import paint_ends

    L = np.load(S.root / "cache" / "lidar_intensity_10cm.npy")
    G = S.E.G
    fin = np.isfinite(L)
    wf = cv2.GaussianBlur(fin.astype(np.float32), (0, 0), 5) + 1e-3  # holes (parked cars) filled from round them
    Lf = np.where(fin, L, cv2.GaussianBlur(np.nan_to_num(L).astype(np.float32), (0, 0), 5) / wf)
    D = Lf - median_filter(Lf, size=15)
    m = fin & (D > thr)
    m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 2), np.uint8)) > 0
    A0, A1, B0, B1 = S.E.extent
    out = []
    for e in paint_ends(np.where(fin, D, 0).astype(np.float32), m, G.a0, G.b0, 0.1, min_run=0.8, max_w=0.7,
                        min_contrast=0.08, valid=fin):
        ab = np.asarray(e["ab"])
        if not (A0 - 3 <= ab[0] <= A1 + 3 and B0 - 3 <= ab[1] <= B1 + 3):
            continue
        r, c = int((ab[1] - G.b0) / 0.1), int((ab[0] - G.a0) / 0.1)
        if fin[max(0, r - 6):r + 7, max(0, c - 6):c + 7].mean() < 0.95:
            continue
        key = f"E{ab[0]:+.2f}_{ab[1]:+.2f}"
        out.append({"id": key, "kind": "end", "ab": ab.round(3).tolist(), "dir": np.round(e["dir"], 4).tolist(),
                    "width_m": e["width_m"], "contrast": e["contrast"], "role": _role(key)})
    return out


def associate_ends(S, obs, ends, gate=0.8, gate_old=0.5, max_deg=15.0):
    """Photo stroke ends ("pend", not cut, within BLUR_R) of each lidar end: nearest within the gate (0.5 m for photos
    older than the 2024 set: paint ties across dates only where they clearly agree) under the current poses, the same
    direction (< max_deg), unambiguous (no second lidar end within 1.5 x the distance + 0.15 m); one per panorama."""
    from scipy.spatial import cKDTree

    D = np.array([d["ab"] for d in ends])
    T = cKDTree(D)
    best = {}
    for f in obs:
        if f["kind"] != "pend" or f["cut"] or f["range_m"] > BLUR_R:
            continue
        g = gate if f["date"] >= "2022" else gate_old
        dd, ii = T.query(np.asarray(f["ab0"]), k=2, distance_upper_bound=g * 2)
        if not np.isfinite(dd[0]) or dd[0] > g:
            continue
        if np.isfinite(dd[1]) and dd[1] < 1.5 * dd[0] + 0.15:
            continue
        L = ends[ii[0]]
        if float(np.dot(f["dir"], L["dir"])) < np.cos(np.radians(max_deg)):
            continue
        k = (L["id"], f["pano"])
        if k not in best or dd[0] < best[k]["dist0_m"]:
            best[k] = {"fid": f["fid"], "pano": f["pano"], "date": f["date"], "uv": f["uv"], "range_m": f["range_m"],
                       "ab0": f["ab0"], "dist0_m": round(float(dd[0]), 3), "colour": f["colour"]}
    members = {d["id"]: [] for d in ends}
    for (lid, _), v in best.items():
        members[lid].append(v)
    return members


LID_NCC, LID_NCC_OLD, LID_HALF, LID_SEARCH = 0.6, 0.7, 1.5, 1.0  # search < half the 2.5 m bay period
LID_PAINT_MIN = 0.06  # share of a lidar template that is paint (> 0.15 above its surround)


def _lidar_match_one(pid):
    """Every lidar paint item (dash centre, stroke end) this panorama sees within BLUR_R, found in its flat by
    correlating the lidar's paint patch (10 cm, high-passed) with the flat's brightness (10 cm, high-passed): paint is
    bright in both. A unique, isotropic peak gives the pixel that shows the lidar point: an observation of an absolute
    position that does not go through any photo detector."""
    from p3d.featobs import to_ray

    S, Fl, items, Dl, finl = _W["S"], _W["Fl"], _W["items"], _W["Dl"], _W["finl"]
    G = S.E.G
    C = S.frame(S.pano(pid).centre)[0, :2]
    arr = Fl.load(pid)
    g, ok = arr[0], arr[1] & (arr[2] < BLUR_R + 1)
    a0, b0 = Fl.origin(pid)
    old = S.date[pid] < "2022"
    out = []
    h = int(LID_HALF / 0.1)
    s = int(LID_SEARCH / 0.1)
    for it in items:
        ab = np.asarray(it["ab"])
        if np.linalg.norm(ab - C) > BLUR_R:
            continue
        r, c = int(round((ab[1] - G.b0) / 0.1 - 0.5)), int(round((ab[0] - G.a0) / 0.1 - 0.5))
        T = Dl[r - h:r + h + 1, c - h:c + h + 1]
        if T.shape != (2 * h + 1, 2 * h + 1) or finl[r - h:r + h + 1, c - h:c + h + 1].mean() < 0.9 or T.std() < 0.03:
            continue
        if (T > 0.15).mean() < LID_PAINT_MIN:
            continue
        # the flat round the same frame point at 10 cm (4 x 4 flat pixels per cell), high-passed like the lidar
        ctr_ab = G.a0 + (c + 0.5) * 0.1, G.b0 + (r + 0.5) * 0.1
        k = 4 * (h + s + 8)
        rr0 = int(round((ctr_ab[1] - b0) / PX - 0.5)) - k
        cc0 = int(round((ctr_ab[0] - a0) / PX - 0.5)) - k
        if rr0 < 0 or cc0 < 0 or rr0 + 2 * k + 4 > g.shape[0] or cc0 + 2 * k + 4 > g.shape[1]:
            continue
        gp = g[rr0:rr0 + 2 * k + 4, cc0:cc0 + 2 * k + 4]
        op = ok[rr0:rr0 + 2 * k + 4, cc0:cc0 + 2 * k + 4].astype(np.float32)
        g10 = cv2.resize(gp * op, (gp.shape[1] // 4, gp.shape[0] // 4), interpolation=cv2.INTER_AREA)
        o10 = cv2.resize(op, (gp.shape[1] // 4, gp.shape[0] // 4), interpolation=cv2.INTER_AREA)
        g10 = np.where(o10 > 0.5, g10 / np.maximum(o10, 1e-3), 0)
        ok10 = o10 > 0.9
        if ok10.mean() < 0.2:  # each position's own coverage is tested below (cov)
            continue
        bgv = cv2.GaussianBlur(g10 * ok10, (0, 0), 7) / (cv2.GaussianBlur(ok10.astype(np.float32), (0, 0), 7) + 1e-3)
        P10 = np.where(ok10, g10 - bgv, 0).astype(np.float32)
        P10 = cv2.GaussianBlur(P10, (0, 0), 1.0)  # to the lidar's own blur (10 cm cells, ~0.25 points each, smoothed)
        Tt = np.ascontiguousarray(cv2.GaussianBlur(T.astype(np.float32), (0, 0), 0.7))
        R = cv2.matchTemplate(P10, Tt, cv2.TM_CCOEFF_NORMED)
        cov = cv2.matchTemplate(ok10.astype(np.float32), np.ones_like(Tt), cv2.TM_CCORR) / Tt.size
        R = np.where(cov > 0.9, R, -1)
        # restrict to the search radius round the predicted place (the window centre)
        mid = (R.shape[0] // 2, R.shape[1] // 2)
        yy, xx = np.mgrid[:R.shape[0], :R.shape[1]]
        R = np.where((np.abs(yy - mid[0]) <= s) & (np.abs(xx - mid[1]) <= s), R, -1)
        i, j = np.unravel_index(np.argmax(R), R.shape)
        best = float(R[i, j])
        if best < (LID_NCC_OLD if old else LID_NCC) or i in (0, R.shape[0] - 1) or j in (0, R.shape[1] - 1):
            continue
        R2 = R.copy()
        R2[max(0, i - 6):i + 7, max(0, j - 6):j + 7] = -1  # the lidar's blur makes the peak ~0.5 m broad
        if R2.max() > 0.85 * best:
            continue
        hxx = R[i, j + 1] - 2 * R[i, j] + R[i, j - 1]
        hyy = R[i + 1, j] - 2 * R[i, j] + R[i - 1, j]
        hxy = (R[i + 1, j + 1] - R[i + 1, j - 1] - R[i - 1, j + 1] + R[i - 1, j - 1]) / 4
        ev = np.linalg.eigvalsh(-np.array([[hxx, hxy], [hxy, hyy]]))
        if ev[0] <= 0 or ev[0] / max(ev[1], 1e-6) < SLIDE_MIN:
            continue
        sub = lambda a_, b_, c_: 0.0 if abs(a_ - 2 * b_ + c_) < 1e-9 else 0.5 * (a_ - c_) / (a_ - 2 * b_ + c_)
        di, dj = sub(R[i - 1, j], R[i, j], R[i + 1, j]), sub(R[i, j - 1], R[i, j], R[i, j + 1])
        # template centre at (i + h, j + h) in P10 cells; P10 cell (y, x) centre in frame m:
        y_c, x_c = i + di + h, j + dj + h
        q = np.array([a0 + (cc0 + 4 * x_c + 2) * PX, b0 + (rr0 + 4 * y_c + 2) * PX])
        # the item sits at ab inside its template cell: carry the sub-cell offset over
        q = q + (ab - np.asarray(ctr_ab))
        uv, _ = to_ray(S, pid, [q])
        out.append({"item": it["id"], "pano": pid, "date": S.date[pid], "uv": uv[0].round(3).tolist(), "ab0": q.round(4).tolist(),
                    "range_m": round(float(np.linalg.norm(q - C)), 2), "ncc": round(best, 3),
                    "dist0_m": round(float(np.linalg.norm(q - ab)), 3)})
    return pid, out


def lidar_highpass(S):
    L = np.load(S.root / "cache" / "lidar_intensity_10cm.npy")
    fin = np.isfinite(L)
    wf = cv2.GaussianBlur(fin.astype(np.float32), (0, 0), 7) + 1e-3
    Lf = np.where(fin, L, cv2.GaussianBlur(np.nan_to_num(L).astype(np.float32), (0, 0), 7) / wf).astype(np.float32)
    D = Lf - cv2.GaussianBlur(Lf, (0, 0), 7)
    return np.where(fin, D, 0).astype(np.float32), fin


def lidar_corners(S, Dl, finl, min_dist=1.5, iso_min=0.3):
    """Paint structure in the lidar intensity that fixes a point in both directions (bay corners, T junctions, arrow
    tips, zebra bar corners, stroke ends): Shi-Tomasi corners of the high-passed intensity on paint (> 0.12 above its
    surround), isotropic over the 2 m matching template. The point is the template centre: its position is exactly the
    lidar's; the photo match finds the pixel that shows it."""
    G = S.E.G
    paint = cv2.dilate((Dl > 0.12).astype(np.uint8), np.ones((5, 5), np.uint8))
    k = int(LID_HALF / 0.1) * 2 + 1
    okc = cv2.erode(finl.astype(np.uint8), np.ones((k, k), np.uint8)) & paint
    pts = cv2.goodFeaturesToTrack(cv2.GaussianBlur(Dl, (0, 0), 1.5), maxCorners=4000, qualityLevel=0.02,
                                  minDistance=min_dist / 0.1, mask=okc, blockSize=7)
    A0, A1, B0, B1 = S.E.extent
    out = []
    h = int(LID_HALF / 0.1)
    for x, y in (pts[:, 0] if pts is not None else []):
        c, r = int(round(x)), int(round(y))
        T = Dl[r - h:r + h + 1, c - h:c + h + 1]
        if T.shape != (2 * h + 1, 2 * h + 1) or _iso(T) < iso_min or (T > 0.15).mean() < LID_PAINT_MIN:
            continue
        ab = np.array([G.a0 + (c + 0.5) * 0.1, G.b0 + (r + 0.5) * 0.1])
        if not (A0 - 3 <= ab[0] <= A1 + 3 and B0 - 3 <= ab[1] <= B1 + 3):
            continue
        key = f"C{ab[0]:+.2f}_{ab[1]:+.2f}"
        out.append({"id": key, "kind": "corner", "ab": ab.round(3).tolist(), "iso": round(_iso(T), 3), "role": _role(key)})
    return out


def lidar_probes(S, Dl, finl, step=1.5, iso_min=0.2):
    """Probe points on a step m grid wherever the lidar's 3 m template round them holds paint (LID_PAINT_MIN) that is
    not one straight stroke (isotropy >= iso_min) and was measured all round: each probe's position is exactly the
    lidar's; the photo match finds the pixel that shows it (bay corners, T marks, arrows, zebra ends, dashes)."""
    G = S.E.G
    A0, A1, B0, B1 = S.E.extent
    h = int(LID_HALF / 0.1)
    out = []
    for a in np.arange(A0 - 2, A1 + 2, step):
        for b in np.arange(B0 - 2, B1 + 2, step):
            r, c = int((b - G.b0) / 0.1), int((a - G.a0) / 0.1)
            T = Dl[r - h:r + h + 1, c - h:c + h + 1]
            if T.shape != (2 * h + 1, 2 * h + 1) or finl[r - h:r + h + 1, c - h:c + h + 1].mean() < 0.9:
                continue
            if (T > 0.15).mean() < LID_PAINT_MIN or _iso(cv2.GaussianBlur(T, (0, 0), 1.0)) < iso_min:
                continue
            ab = np.array([G.a0 + (c + 0.5) * 0.1, G.b0 + (r + 0.5) * 0.1])
            key = f"P{ab[0]:+.2f}_{ab[1]:+.2f}"
            out.append({"id": key, "kind": "probe", "ab": ab.round(3).tolist(), "role": _role(key)})
    return out


def run_lidarpaint(S):
    Dl0, fin0 = lidar_highpass(S)
    items = lidar_probes(S, Dl0, fin0)
    print(f"lidar paint items: {len(items)} ({sum(d['kind'] == 'corner' for d in items)} corners)", flush=True)
    Fl = AreaFlats(S, keep=4)
    Dl, finl = lidar_highpass(S)
    _W.update(S=S, Fl=Fl, items=items, Dl=Dl, finl=finl)
    pids = [p for p in S.pids if Fl.has(p)]
    mem = {d["id"]: [] for d in items}
    for pid, rows in pool_map(_lidar_match_one, pids, workers(per_gb=1.5)):
        for r in rows:
            mem[r["item"]].append(r)
    for d in items:
        d["members"] = mem[d["id"]]
    import collections
    print(f"lidar paint items seen in a photo: {dict(collections.Counter(d['kind'] for d in items if d['members']))}")
    dashes = items
    seen = [d for d in dashes if d["members"]]
    (S.out / "lidar_paint.json").write_text(json.dumps(dashes, indent=1))
    import collections
    print(f"lidar paint: {len(dashes)} dashes in the lidar intensity, {len(seen)} seen by a panorama "
          f"({sum(d['role'] == 'anchor' for d in seen)} anchors, {sum(d['role'] == 'holdout' for d in seen)} hold-outs); "
          f"views per date set {dict(collections.Counter(m['date'][:7] for d in seen for m in d['members']))}")
    return dashes


# ------------------------------------------------------------------------------------------------ lidar fits
def _lidarfit_one(pid):
    S = _W["S"]
    GE = S.GE
    t0 = time.time()
    try:
        pose, rep = GE.fit_pose_lidar(S.E, pid, S.control)
    except Exception as e:  # noqa: BLE001 - one panorama without ground must not stop the others; reported
        return pid, None, {"kept": False, "why": repr(e)}, round(time.time() - t0, 1)
    return pid, pose, rep, round(time.time() - t0, 1)


def lidar_fits(S, pids=None):
    from tools.groundview import objects

    GE = S.GE
    GE.lidar_intensity(S.E)
    objects(S.E.area)
    S.E.bmask()
    GE.ring_ground(S.E, None)
    _W["S"] = S
    Fl = AreaFlats(S)
    pids = pids or [p for p in S.pids if Fl.has(p)]
    f = S.out / "lidarfit.json"
    out = json.loads(f.read_text()) if f.exists() else {}
    for pid, pose, rep, dt in pool_map(_lidarfit_one, pids, workers(per_gb=2.0)):
        rep = json.loads(json.dumps(rep, default=float))
        out[pid] = {"pose": {k: v for k, v in (pose or {}).items() if k != "warp"}, "report": rep, "seconds": dt,
                    "delta": {k: round(float(pose[k] - S.pose_current(pid)[k]), 4) for k in GE.POSE_KEYS} if pose else None}
        print(f"  {pid[:8]} points {rep.get('points')} cost {rep.get('before_fine')} -> {rep.get('after')} kept "
              f"{rep.get('kept')} moved {rep.get('moved_m')} ({dt} s)", flush=True)
        f.write_text(json.dumps(out, indent=1))
    return out


# ------------------------------------------------------------------------------------------------ ties
# Seeds: features measured within SEED_R of their camera. Each is searched in every other view whose camera is within
# reach and that sees the spot within BLUR_R, by normalised cross-correlation of the seed view's flat patch over that
# view's flat (both made with the current poses: a match is a pair of rays whatever the poses are). Rejections are
# automatic (the prototype's hand rejections, made rules) and counted per reason:
#   blur      the view is farther than BLUR_R from the spot
#   linear    the seed's template has one gradient direction only (a point on a straight joint, edge or long dash)
#   slide     the correlation peak is elongated (smaller / larger curvature < SLIDE_MIN): the match slides along a line
#   ambiguous a second peak > UNIQ x the best farther than 0.25 m (periodic slabs, dashes in a row)
#   weak      best NCC < NCC_MIN
#   colour    the spot's colour (Lab a*b* relative to its 1.2 m surround) differs by > COL_MAX, or a paint seed lands on
#             no paint of its colour
# A member is sure with NCC >= NCC_SURE and second / best <= RATIO_SURE (cross-date: NCC >= NCC_SURE_X); a tie whose
# sure members are >= 2 views is accepted as such (its doubtful members dropped). The doubtful rest goes to the AI
# reading only where it would tie in a camera that has too few sure ties (FEW_TIES).
SEED_KINDS = ("x.c", "x.end", "dash.e", "dash.c", "blob.c", "line.end", "cover.c", "tex.c")
PAINT = ("x.c", "x.end", "dash.e", "dash.c", "blob.c", "line.end")
NCC_MIN, UNIQ, SLIDE_MIN, COL_MAX, LIN_MIN = 0.5, 0.9, 0.3, 14.0, 0.12
NCC_SURE, NCC_SURE_X, RATIO_SURE = 0.7, 0.8, 0.8
FEW_TIES = 12
HALF = {**PATCH_HALF, "tex.c": 0.6}
SEARCH = 1.0  # m round the predicted place (the current poses disagree by 0.2-0.5 m, up to ~1.3 m)


def _iso(T):
    gx = cv2.Sobel(T, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(T, cv2.CV_32F, 0, 1, ksize=3)
    a, b, d = float((gx * gx).sum()), float((gy * gy).sum()), float((gx * gy).sum())
    tr, det = a + b, a * b - d * d
    disc = np.sqrt(max(tr * tr / 4 - det, 0))
    return (tr / 2 - disc) / max(tr / 2 + disc, 1e-6)


def _ab_rel(Fl, pid, ab, r_in=0.15, r_out=0.6):
    """Lab a*, b* of the spot (r_in) minus its surround (r_out): white balance and exposure cancel."""
    arr = Fl.load(pid)
    lab, ok = arr[3], arr[1]
    r, c = (int(round(x)) for x in Fl.rc(pid, ab))
    ki, ko = int(r_in / PX), int(r_out / PX)
    if r - ko < 0 or c - ko < 0 or r + ko + 1 > lab.shape[0] or c + ko + 1 > lab.shape[1]:
        return None
    inner = lab[r - ki:r + ki + 1, c - ki:c + ki + 1][ok[r - ki:r + ki + 1, c - ki:c + ki + 1]]
    outer = lab[r - ko:r + ko + 1, c - ko:c + ko + 1][ok[r - ko:r + ko + 1, c - ko:c + ko + 1]]
    if len(inner) < 10 or len(outer) < 50:
        return None
    return np.median(inner[:, 1:].astype(np.float32), 0) - np.median(outer[:, 1:].astype(np.float32), 0)


def _paint_at(Fl, pid, ab, colour, r=0.08):
    from p3d.featobs import paint_masks

    arr = Fl.load(pid)
    rgb, ok = arr[4], arr[1]
    rr, cc = (int(round(x)) for x in Fl.rc(pid, ab))
    h = int(1.0 / PX)
    if rr - h < 0 or cc - h < 0 or rr + h + 1 > rgb.shape[0] or cc + h + 1 > rgb.shape[1]:
        return False
    y, w = paint_masks(np.ascontiguousarray(rgb[rr - h:rr + h + 1, cc - h:cc + h + 1]), ok[rr - h:rr + h + 1, cc - h:cc + h + 1], PX)
    m = y if colour == "yellow" else w
    k = int(r / PX)
    return bool(m[h - k:h + k + 1, h - k:h + k + 1].mean() > 0.15)


def ncc_area(Fl, ref, ab_ref, pid, ab_pred, half, search):
    """Where view `pid` shows what `ref` shows at ab_ref, searched within `search` of ab_pred. Returns
    (ab, ncc, second / best, peak curvature ratio) or a rejection reason (str)."""
    T, okT = Fl.patch(ref, ab_ref, half)
    if T is None or okT.mean() < 0.95 or T[okT].std() < 5:
        return "template"
    Sg, okS = Fl.patch(pid, ab_pred, half + search)
    if Sg is None or okS.mean() < 0.3:  # each position's own coverage is tested below (cov)
        return "unseen"
    T = np.where(okT, T, T[okT].mean()).astype(np.float32)
    Sg = np.where(okS, Sg, Sg[okS].mean() if okS.any() else 0).astype(np.float32)
    R = cv2.matchTemplate(Sg, T, cv2.TM_CCOEFF_NORMED)
    cov = cv2.matchTemplate(okS.astype(np.float32), np.ones_like(T), cv2.TM_CCORR) / T.size
    R = np.where(cov > 0.95, R, -1)
    i, j = np.unravel_index(np.argmax(R), R.shape)
    best = float(R[i, j])
    if best < NCC_MIN:
        return "weak"
    if i < 2 or j < 2 or i > R.shape[0] - 3 or j > R.shape[1] - 3:
        return "edge"
    k = int(round(0.25 / PX))
    R2 = R.copy()
    R2[max(0, i - k):i + k + 1, max(0, j - k):j + k + 1] = -1
    second = float(R2.max())
    if second > UNIQ * best:
        return "ambiguous"
    # the peak's curvature (Hessian over +-2 px): a peak much flatter one way slides along a line
    h = 2
    hxx = (R[i, j + h] - 2 * R[i, j] + R[i, j - h])
    hyy = (R[i + h, j] - 2 * R[i, j] + R[i - h, j])
    hxy = (R[i + h, j + h] - R[i + h, j - h] - R[i - h, j + h] + R[i - h, j - h]) / 4
    ev = np.linalg.eigvalsh(-np.array([[hxx, hxy], [hxy, hyy]]))
    curv = float(max(ev[0], 0) / max(ev[1], 1e-6))
    if curv < SLIDE_MIN:
        return "slide"

    def sub(a, b, c):
        den = a - 2 * b + c
        return 0.0 if abs(den) < 1e-9 else 0.5 * (a - c) / den

    di = sub(R[i - 1, j], R[i, j], R[i + 1, j])
    dj = sub(R[i, j - 1], R[i, j], R[i, j + 1])
    s = int(round(search / PX))
    off = np.array([(j + dj - s) * PX, (i + di - s) * PX])
    r0, c0 = (int(round(x)) for x in Fl.rc(pid, ab_pred))
    rr0, cc0 = (int(round(x)) for x in Fl.rc(ref, ab_ref))
    return Fl.ab(pid, r0, c0) + off + (np.asarray(ab_ref) - Fl.ab(ref, rr0, cc0)), best, second / max(best, 1e-6), curv


def _ties_of(pid):
    """All ties seeded in one panorama (its sharp features), with the rejection counts."""
    from p3d.featobs import to_ray

    from tools.featalign import date_set

    S, Fl, obs, cams = _W["S"], _W["Fl"], _W["obs"], _W["cams"]
    seeds = [f for f in obs.get(pid, []) if kind_of(f) in SEED_KINDS and not f["cut"] and f["range_m"] <= SEED_R]
    seeds.sort(key=lambda f: (SEED_KINDS.index(kind_of(f)), f["range_m"]))
    rej = {}
    ties = []
    C0 = cams[pid]
    near = [q for q in cams if q != pid and Fl.has(q) and np.linalg.norm(cams[q] - C0) < SEED_R + TIE_R]

    def sharp_at(p_, ab_, half_):
        sh, okp = Fl.patch(p_, ab_, half_, which=5)
        return float(sh[okp].mean()) if sh is not None and okp.any() else 0.0
    for f in seeds:
        k = kind_of(f)
        half = HALF.get(k, 0.5)
        ab0 = np.asarray(f["ab0"])
        T, okT = Fl.patch(pid, ab0, half)
        if T is None or okT.mean() < 0.95:
            rej["template"] = rej.get("template", 0) + 1
            continue
        if _iso(T) < LIN_MIN:
            rej["linear"] = rej.get("linear", 0) + 1
            continue
        if k == "tex.c" and f.get("lab") and f["lab"][1] < 120:  # green: grass / leaves move in the wind (AI reading r1)
            rej["vegetation"] = rej.get("vegetation", 0) + 1
            continue
        cref = _ab_rel(Fl, pid, ab0)
        s_ref = sharp_at(pid, ab0, half)
        members = [{"pano": pid, "ab0": ab0.tolist(), "uv": f["uv"], "range_m": f["range_m"], "ncc": 1.0, "ratio": 0.0,
                    "curv": 1.0, "ref": True, "date": f["date"], "sure": True}]
        for q in near:
            dq = S.date[q]
            cross = date_set(dq) != date_set(f["date"])
            if cross and k in PAINT and k not in ("blob.c",):
                pass  # paint across dates only where it clearly agrees: sure needs NCC_SURE_X and the paint check
            rq = float(np.linalg.norm(ab0 - cams[q]))
            if rq > TIE_R:
                rej["range"] = rej.get("range", 0) + 1
                continue
            if sharp_at(q, ab0, half) < BLUR_SHARE * s_ref:
                okq = Fl.patch(q, ab0, half, which=1)[1]
                why = "blur" if okq is not None and okq.mean() > 0.5 else "unseen"
                rej[why] = rej.get(why, 0) + 1
                continue
            m = ncc_area(Fl, pid, ab0, q, ab0, half, SEARCH)
            if isinstance(m, str):
                rej[m] = rej.get(m, 0) + 1
                continue
            abq, ncc, ratio, curv = m
            # colour: the spot against its surround in both views
            cq = _ab_rel(Fl, q, abq)
            if cref is not None and cq is not None and float(np.linalg.norm(cref - cq)) > COL_MAX:
                rej["colour"] = rej.get("colour", 0) + 1
                continue
            if k in PAINT and not _paint_at(Fl, q, abq, f["colour"]):
                rej["colour"] = rej.get("colour", 0) + 1
                continue
            uvq, _ = to_ray(S, q, [abq])
            sure = ncc >= (NCC_SURE_X if cross else NCC_SURE) and ratio <= RATIO_SURE
            members.append({"pano": q, "ab0": abq.round(4).tolist(), "uv": uvq[0].round(3).tolist(), "range_m": round(rq, 2),
                            "ncc": round(ncc, 3), "ratio": round(ratio, 3), "curv": round(curv, 3), "ref": False,
                            "date": dq, "cross_date": cross, "sure": bool(sure)})
        if len(members) >= 2:
            ties.append({"seed": f["fid"], "kind": k, "colour": f["colour"], "date": f["date"], "ab0": ab0.round(4).tolist(),
                         "members": members})
    return pid, ties, rej


def make_ties(S, rnd=1):
    obs_all = load_obs(S)
    Fl = AreaFlats(S, keep=40)
    obs = {}
    for f in obs_all:
        if f["kind"] != "line.pts":
            obs.setdefault(f["pano"], []).append(f)
    cams = {p: S.frame(S.pano(p).centre)[0, :2] for p in S.pids if Fl.has(p)}
    _W.update(S=S, Fl=Fl, obs=obs, cams=cams)
    t0 = time.time()
    ties, rej = [], {}
    for pid, tt, rj in pool_map(_ties_of, sorted(cams), workers(per_gb=1.5)):
        ties += tt
        for k, v in rj.items():
            rej[k] = rej.get(k, 0) + v
        print(f"  {pid[:8]} {S.date[pid]}: {len(tt)} ties", flush=True)
    # one tie per physical point: ties within 0.45 m of each other (under the current poses) and of the same family
    # (paint / cover / texture) are one; the one with the most sure views is kept
    fam = lambda k: "paint" if k in PAINT else k
    ties.sort(key=lambda t: (-sum(m["sure"] for m in t["members"]), -len(t["members"]), t["members"][0]["range_m"]))
    grid, kept, dup = {}, [], 0
    for t in ties:
        q = np.asarray(t["ab0"])
        key = (fam(t["kind"]), int(np.floor(q[0] / 0.45)), int(np.floor(q[1] / 0.45)))
        clash = False
        for da in (-1, 0, 1):
            for db in (-1, 0, 1):
                for u in grid.get((key[0], key[1] + da, key[2] + db), []):
                    if np.linalg.norm(u - q) < 0.45:
                        clash = True
        if clash:
            dup += 1
            continue
        grid.setdefault(key, []).append(q)
        t["id"] = len(kept)
        kept.append(t)
    rej["duplicate"] = dup
    # sure / doubtful split
    n_sure = {}
    for t in kept:
        sure = [m for m in t["members"] if m["sure"]]
        t["status"] = "sure" if len(sure) >= 2 else "doubt"
        if t["status"] == "sure":
            for m in sure:
                n_sure[m["pano"]] = n_sure.get(m["pano"], 0) + 1
    for t in kept:
        if t["status"] == "doubt":
            weak = [m["pano"] for m in t["members"] if n_sure.get(m["pano"], 0) < FEW_TIES]
            t["status"] = "doubt_read" if weak else "doubt_skip"
    import collections
    st = collections.Counter(t["status"] for t in kept)
    res = {"round": rnd, "seconds": round(time.time() - t0, 1), "rejections": rej, "status": dict(st),
           "by_kind": dict(collections.Counter(t["kind"] for t in kept if t["status"] == "sure")),
           "cross_date_sure": sum(1 for t in kept if t["status"] == "sure" and len({m["date"][:7] for m in t["members"] if m["sure"]}) > 1),
           "sure_per_pano": n_sure}
    (S.out / f"ties_r{rnd}.json").write_text(json.dumps({"summary": res, "ties": kept}))
    print(json.dumps({k: v for k, v in res.items() if k != "sure_per_pano"}, indent=1))
    few = sorted((p for p in cams if n_sure.get(p, 0) < FEW_TIES), key=lambda p: n_sure.get(p, 0))
    print(f"cameras with < {FEW_TIES} sure ties: {len(few)}: " + ", ".join(f"{p[:6]}({n_sure.get(p, 0)})" for p in few))
    return kept


def doubt_sheets(S, rnd=1, per=12, half=0.7, cell=120):
    """Sheets of the doubtful ties that matter (status doubt_read) for the AI reading: one row per tie, every member's
    flat patch centred where it matched (red cross), its NCC, range, date."""
    from PIL import ImageDraw

    D = json.loads((S.out / f"ties_r{rnd}.json").read_text())
    rows = [t for t in D["ties"] if t["status"] == "doubt_read"]
    Fl = AreaFlats(S, keep=60)
    d = S.out / "sheets"
    d.mkdir(exist_ok=True)
    for f in d.glob(f"doubt_r{rnd}_*.jpg"):
        f.unlink()
    files = []
    maxm = max((len(t["members"]) for t in rows), default=1)
    maxm = min(maxm, 8)
    for s in range(0, len(rows), per):
        chunk = rows[s:s + per]
        im = Image.new("RGB", (150 + cell * maxm, cell * len(chunk)), (20, 20, 20))
        dr = ImageDraw.Draw(im)
        for r, t in enumerate(chunk):
            dr.text((4, r * cell + 4), f"#{t['id']} {t['kind']}\n{t['colour']}\n{t['date']}\n({t['ab0'][0]:.1f},{t['ab0'][1]:.1f})",
                    fill=(255, 255, 0))
            for m_i, m in enumerate(t["members"][:maxm]):
                g = Fl.load(m["pano"])[4]
                rr, cc = (int(round(x)) for x in Fl.rc(m["pano"], m["ab0"]))
                h = int(half / PX)
                patch = np.full((2 * h, 2 * h, 3), 40, np.uint8)
                r0, c0 = rr - h, cc - h
                ys = slice(max(0, r0), max(0, min(g.shape[0], rr + h)))
                xs = slice(max(0, c0), max(0, min(g.shape[1], cc + h)))
                sub = g[ys, xs]
                if sub.size:
                    patch[ys.start - r0:ys.start - r0 + sub.shape[0], xs.start - c0:xs.start - c0 + sub.shape[1]] = sub
                p = Image.fromarray(patch).resize((cell - 4, cell - 4))
                pd = ImageDraw.Draw(p)
                mid = (cell - 4) / 2
                pd.line([(mid - 7, mid), (mid + 7, mid)], fill=(255, 0, 0))
                pd.line([(mid, mid - 7), (mid, mid + 7)], fill=(255, 0, 0))
                tag = "R" if m["ref"] else ("s" if m["sure"] else "?")
                pd.text((2, 2), f"{tag}{m_i} {m['pano'][:4]} {m['date'][2:7]}", fill=(0, 255, 255))
                pd.text((2, cell - 16), f"{m['range_m']:.0f}m {m['ncc']:.2f}", fill=(0, 255, 255))
                im.paste(p, (150 + m_i * cell, r * cell + 2))
        f = d / f"doubt_r{rnd}_{s // per:03d}.jpg"
        im.save(f, quality=85)
        files.append(f)
    print(f"{len(rows)} doubtful ties to read, {len(files)} sheets in {d}")
    return files


# ------------------------------------------------------------------------------------------------ bundle
SIG_M = {"cover.c": 0.04, "x.c": 0.025, "x.end": 0.05, "blob.c": 0.04, "line.end": 0.06, "dash.c": 0.03, "dash.e": 0.05,
         "tex.c": 0.03}
ANCHOR_SIG = 0.08  # m: a lidar dash centre (10 cm intensity grid, ~25 points / m2)
ANCHOR_SIG_END = 0.10  # m: a lidar stroke end (worn paint ends, the intensity's blur along the stroke)
OUTLIER_SIG, OUTLIER_PX = 4.0, 6.0  # an observation this many sigma and px off after a solve is dropped (geometric)
GATE_PX, GATE_M, GATE_HOLD = 4.0, 0.08, 0.15  # feature-based G1 per camera (prototype proposal)
MIN_OBS = 8  # fewer observations: the camera is not validated (too few ties to judge)


def ppm_many(S, pid, ab, pose):
    """px (8192-wide) per metre of ground at many points ab in one panorama (vectorised featalign.px_per_m)."""
    ab = np.asarray(ab, float).reshape(-1, 2)
    p = S.pano(pid, pose)
    W, H = S.size(pid)
    k = 8192.0 / W
    u0, v0, _ = p.project(S.world(ab), (W, H))
    J = []
    for d in ((0.01, 0.0), (0.0, 0.01)):
        u, v, _ = p.project(S.world(ab + np.asarray(d)), (W, H))
        J.append(np.c_[((u - u0 + W / 2) % W - W / 2) / 0.01, (v - v0) / 0.01] * k)
    J = np.stack(J, 1)
    return np.sqrt((J ** 2).sum((1, 2)) / 2)


def accepted_ties(S, rnd):
    D = json.loads((S.out / f"ties_r{rnd}.json").read_text())
    rf = S.out / "reading.json"
    reading = json.loads(rf.read_text()).get(f"ties_r{rnd}", {}) if rf.exists() else {}
    acc = {int(k): v for k, v in reading.get("accept", {}).items()} if isinstance(reading.get("accept"), dict) else \
        {int(k): "all" for k in reading.get("accept", [])}
    out = []
    for t in D["ties"]:
        if t["status"] == "sure":
            mem = [m for m in t["members"] if m["sure"]]
        elif t["id"] in acc:
            sel = acc[t["id"]]
            mem = t["members"] if sel == "all" else [m for i, m in enumerate(t["members"]) if i in sel]
        else:
            continue
        if len({m["pano"] for m in mem}) >= 2:
            out.append({**t, "members": mem, "read": t["status"] != "sure"})
    return out


def bundle_inputs(S, ties, dashes, cams_ok):
    """Points and observations for AreaProblem: tie points, and the lidar anchor dashes (role anchor) with their views."""
    from p3d.featba import SIG_PX

    from tools.featalign import terrain_known

    points, obsl, anchors = {}, [], []
    per = {}
    for t in ties:
        mem = [m for m in t["members"] if m["pano"] in cams_ok and m["range_m"] <= TIE_R]
        if len({m["pano"] for m in mem}) < 2:
            continue
        k = f"t{t['id']}"
        ab = np.mean([m["ab0"] for m in mem], 0)
        points[k] = {"ab": ab.tolist(), "z": float(S.world([ab])[0, 2]), "z_sig": 0.03 if terrain_known(S, ab) else 0.15,
                     "kind": t["kind"]}
        for m in mem:
            per.setdefault(m["pano"], []).append((len(obsl), m["ab0"]))
            obsl.append({"pano": m["pano"], "point": k, "uv": m["uv"], "sig_m": SIG_M.get(t["kind"], 0.04),
                         "range_m": m["range_m"], "kind": t["kind"], "date": m["date"], "read": t.get("read", False)})
    for d in dashes:
        mem = [m for m in d["members"] if m["pano"] in cams_ok and m["range_m"] <= BLUR_R]
        if d["role"] != "anchor" or not mem:
            continue
        k = d["id"]
        X = np.asarray(d["ab"])
        points[k] = {"ab": X.tolist(), "z": float(S.world([X])[0, 2]), "z_sig": 0.03, "kind": "lidar.dash"}
        for m in mem:
            per.setdefault(m["pano"], []).append((len(obsl), m["ab0"]))
            obsl.append({"pano": m["pano"], "point": k, "uv": m["uv"], "sig_m": SIG_M["dash.c"], "range_m": m["range_m"],
                         "kind": "lidar.dash", "date": m["date"], "read": False})
        anchors.append({"point": k, "ab": X.tolist(), "sig": ANCHOR_SIG if d.get("kind") != "end" else ANCHOR_SIG_END})
    for pid, rows in per.items():  # pixel sigma: the feature's ground sigma at that view's scale, at least SIG_PX
        ppm = ppm_many(S, pid, [r[1] for r in rows], S.pose0(pid))
        for (i, _), q in zip(rows, ppm):
            obsl[i]["sig_px"] = float(np.hypot(SIG_PX, obsl[i]["sig_m"] * q))
    return points, obsl, anchors


def holdouts(S, dashes, poses, cams=None):
    """Photo detections of the hold-out lidar dashes against the lidar position (cm), per view, under `poses`
    ({pid: nudges}; others: the current pose)."""
    from p3d.featobs import ray_ground

    rows = []
    for d in dashes:
        if d["role"] != "holdout":
            continue
        X = np.asarray(d["ab"])
        for m in d["members"]:
            if m["range_m"] > BLUR_R or (cams is not None and m["pano"] not in cams):
                continue
            pose = poses.get(m["pano"], S.pose_current(m["pano"]))
            g, _ = ray_ground(S, m["pano"], [m["uv"]], pose)
            rows.append({"dash": d["id"], "pano": m["pano"], "date": m["date"], "range_m": m["range_m"],
                         "cm": round(float(np.linalg.norm(g[0] - X)) * 100, 1)})
    return rows


def _stats(v):
    v = np.asarray(v, float)
    if not len(v):
        return None
    return {"n": int(len(v)), "median": round(float(np.median(v)), 4), "rms": round(float(np.sqrt(np.mean(v ** 2))), 4),
            "p90": round(float(np.percentile(v, 90)), 4), "max": round(float(v.max()), 4)}


def run_bundle(S, rnd, max_nfev=60, rounds=3, tag="", lidar_prior=True, prior_scale=1.0):
    from p3d.featba import AREA_LIDAR_SIG, AreaProblem

    t0 = time.time()
    ties = accepted_ties(S, rnd)
    dashes = json.loads((S.out / "lidar_paint.json").read_text())
    Fl = AreaFlats(S)
    cams_ok = {p for p in S.pids if Fl.has(p)}
    points, obsl, anchors = bundle_inputs(S, ties, dashes, cams_ok)
    lidar = {}
    lf = S.out / "lidarfit.json"
    if lf.exists() and lidar_prior:
        for p, v in json.loads(lf.read_text()).items():
            rep = v.get("report", {})
            if p not in S.starts and rep.get("kept") and rep.get("points", 0) >= 3000 and v.get("pose"):
                lidar[p] = {"pose": v["pose"], "sig": AREA_LIDAR_SIG}
    pids = sorted({o["pano"] for o in obsl})
    print(f"bundle round {rnd}: {len(points)} points ({len(anchors)} lidar anchors), {len(obsl)} observations, "
          f"{len(pids)} cameras, {len(lidar)} lidar-fit priors", flush=True)
    # before: the current poses (control), every point where they put it on average
    cur = {p: S.pose_current(p) for p in pids}
    Pb = AreaProblem(S, pids, points, obsl, anchors=anchors, fixed=pids, pose0=cur)
    rb = Pb.solve(max_nfev=30)
    px_b, m_b = Pb.obs_errors(rb.x)
    print(f"  before: solved points in {time.time() - t0:.0f} s; obs px median {np.median(px_b):.1f}", flush=True)
    # after: robust solve, then geometric outlier rounds (each round warm-started)
    keep = np.ones(len(obsl), bool)
    x_prev, P = None, None
    hist = []
    for it in range(rounds):
        ob = [o for o, k in zip(obsl, keep) if k]
        cnt = {}
        for o in ob:
            cnt[o["point"]] = cnt.get(o["point"], 0) + 1
        pts = {k: v for k, v in points.items() if cnt.get(k, 0) >= (1 if v["kind"] == "lidar.dash" else 2)}
        ob = [o for o in ob if o["point"] in pts]
        an = [a for a in anchors if a["point"] in pts]
        pp = sorted({o["pano"] for o in ob})
        if P is not None:  # warm start: last poses and points
            for k in pts:
                if k in P.ti:
                    q = P.pts(x_prev)[P.ti[k]]
                    pts[k] = {**pts[k], "ab": q[:2].tolist(), "z": float(q[2])}
        P2 = AreaProblem(S, pp, pts, ob, anchors=an, lidar=lidar, prior_scale=prior_scale)
        x0 = P2.x0()
        if P is not None:
            for p in pp:
                if p in P.pi and p in P2.pi:
                    x0[6 * P2.pi[p]: 6 * P2.pi[p] + 6] = x_prev[6 * P.pi[p]: 6 * P.pi[p] + 6]
        t1 = time.time()
        r = P2.solve(x0=x0, max_nfev=max_nfev)
        P, x_prev = P2, r.x
        px, mm = P.obs_errors(r.x)
        nr = px / P.o_sig
        bad = (nr > OUTLIER_SIG) & (px > OUTLIER_PX)
        hist.append({"round": it, "obs": len(ob), "points": len(pts), "cams": len(pp), "nfev": int(r.nfev),
                     "status": r.message, "seconds": round(time.time() - t1, 1), "px_median": round(float(np.median(px)), 2),
                     "outliers": int(bad.sum())})
        print(f"  solve {it}: {hist[-1]}", flush=True)
        if not bad.any() or it == rounds - 1:
            break
        ids = {(o["pano"], o["point"]) for o, b in zip(ob, bad) if b}
        keep &= np.array([(o["pano"], o["point"]) not in ids for o in obsl])
    poses = {p: P.pose(x_prev, p) for p in P.all}
    px_a, m_a = P.obs_errors(x_prev)
    # per camera
    cams = {}
    ob_b = {}
    for o, a, b in zip(obsl, px_b, m_b):
        ob_b.setdefault(o["pano"], []).append((a, b))
    ob_a = {}
    for o, a, b in zip(P.obs, px_a, m_a):
        ob_a.setdefault(o["pano"], []).append((a, b, o))
    for p in pids:
        A = ob_a.get(p, [])
        Bv = ob_b.get(p, [])
        d = {k: round(poses.get(p, cur[p])[k] - cur[p][k], 4) for k in KEYS_}
        hc, he, rig = S.GE.height_of(S.E, S.control, p, poses.get(p, cur[p]))
        cams[p] = {"date": S.date[p], "status": S.status(p), "restart": p in S.starts,
                   "n_obs": len(A), "n_ties": len({o["point"] for _, _, o in A}),
                   "n_cross_date": sum(1 for _, _, o in A if o["date"][:7] != S.date[p][:7]) if A else 0,
                   "n_lidar": sum(1 for _, _, o in A if o["kind"] == "lidar.dash"),
                   "before_px": _stats([a for a, _ in Bv]), "before_m": _stats([b for _, b in Bv]),
                   "after_px": _stats([a for a, _, _ in A]), "after_m": _stats([b for _, b, _ in A]),
                   "delta": d, "moved_m": round(float(np.hypot(d["da"], d["db"])), 3),
                   "h_eff_after": None if not np.isfinite(he) else round(he, 3), "rig": rig,
                   "lidar_prior": p in lidar}
    hb = holdouts(S, dashes, {})
    ha = holdouts(S, dashes, poses)
    res = {"round": rnd, "seconds": round(time.time() - t0, 1), "solves": hist, "n_points": len(P.pkeys),
           "n_obs": len(P.obs), "n_anchors": len(P.anchors), "n_ties_read": sum(1 for t in ties if t.get("read")),
           "poses": poses, "cams": cams, "holdout_before": hb, "holdout_after": ha,
           "points": {k: [round(float(v), 4) for v in P.pts(x_prev)[P.ti[k]]] for k in P.pkeys},
           "obs_after": [{"pano": o["pano"], "point": o["point"], "kind": o["kind"], "px": round(float(a), 2),
                          "m": round(float(b), 4), "range_m": o["range_m"]} for o, a, b in zip(P.obs, px_a, m_a)]}
    res["lidar_prior"] = bool(lidar_prior)
    res["prior_scale"] = prior_scale
    (S.out / f"bundle_r{rnd}{tag}.json").write_text(json.dumps(res, indent=1))
    hbv, hav = [h["cm"] for h in hb], [h["cm"] for h in ha]
    print(f"hold-outs: {len(hbv)} views of {len({h['dash'] for h in hb})} lidar dashes: median {np.median(hbv) if hbv else float('nan'):.1f} cm "
          f"p90 {np.percentile(hbv, 90) if hbv else float('nan'):.1f} -> median {np.median(hav) if hav else float('nan'):.1f} p90 "
          f"{np.percentile(hav, 90) if hav else float('nan'):.1f} cm")
    for p in sorted(cams, key=lambda p: -(cams[p]["after_px"] or {}).get("rms", 0)):
        c = cams[p]
        b, a = c["before_px"] or {}, c["after_px"] or {}
        bm, am = c["before_m"] or {}, c["after_m"] or {}
        print(f"  {p[:8]} {c['date']} {c['status']:4s} n {c['n_obs']:4d} ({c['n_cross_date']} x-date, {c['n_lidar']} lidar): "
              f"rms {b.get('rms', 0):6.1f} -> {a.get('rms', 0):5.1f} px, median {bm.get('median', 0) * 100:5.1f} -> "
              f"{am.get('median', 0) * 100:5.1f} cm; moved {c['moved_m'] * 100:4.0f} cm yaw {c['delta']['yaw']:+.2f}")
    return res


KEYS_ = ("yaw", "tilt_fwd", "tilt_side", "dz", "da", "db")


# ------------------------------------------------------------------------------------------------ ties for the tile bundle
# The area bundle alone drifts where ties are sparse (Titov trg: 50 of 108 cameras tied, clusters 0.5-1.8 m off). The
# ties go instead into tools.groundedit's tile bundle as extra rows (--bundle --ties FILE), where the pair tiles keep the
# network together. --export-ties N writes the accepted ties of round N (automatic rejections, the AI reading, views
# within TIE_R, cameras with a flat) and the lidar paint anchors as one file; TIE_HOLDOUT of the tie points (by a hash
# of the seed: stable) are marked holdout: the fit never uses them, --tieres checks them.
TIE_HOLDOUT = 0.2


def _held(key, share=TIE_HOLDOUT):
    return int(hashlib.md5(key.encode()).hexdigest()[:8], 16) % 1000 < share * 1000


def export_ties(S, rnd):
    ties = accepted_ties(S, rnd)
    dashes = json.loads((S.out / "lidar_paint.json").read_text()) if (S.out / "lidar_paint.json").exists() else []
    Fl = AreaFlats(S)
    cams_ok = {p for p in S.pids if Fl.has(p)}
    pts = []
    for t in ties:
        mem = [m for m in t["members"] if m["pano"] in cams_ok and m["range_m"] <= TIE_R]
        if len({m["pano"] for m in mem}) < 2:
            continue
        pts.append({"id": f"t{t['id']}", "seed": t["seed"], "kind": t["kind"], "read": bool(t.get("read")),
                    "holdout": _held(t["seed"]),
                    "members": [{"pano": m["pano"], "uv": m["uv"], "sig_m": SIG_M.get(t["kind"], 0.04),
                                 "range_m": m["range_m"], "date": m["date"]} for m in mem]})
    for d in dashes:
        mem = [m for m in d["members"] if m["pano"] in cams_ok and m["range_m"] <= BLUR_R]
        if not mem or d["role"] not in ("anchor", "holdout"):
            continue
        pts.append({"id": d["id"], "kind": "lidar.dash", "holdout": d["role"] == "holdout", "anchor": d["ab"],
                    "anchor_sig": ANCHOR_SIG if d.get("kind") != "end" else ANCHOR_SIG_END,
                    "members": [{"pano": m["pano"], "uv": m["uv"], "sig_m": SIG_M["dash.c"], "range_m": m["range_m"],
                                 "date": m["date"]} for m in mem]})
    out = {"area": S.area_name, "source": f"tools.featarea ties_r{rnd} (+ reading.json) and lidar_paint.json",
           "poses": "the pose file + control.json when the flats were made (area/before/)", "holdout_share": TIE_HOLDOUT,
           "points": pts}
    f = S.out / f"ties_export_r{rnd}.json"
    f.write_text(json.dumps(out, indent=1))
    n_h = sum(p["holdout"] for p in pts)
    print(f"{len(pts)} points ({n_h} held out, {sum(p['kind'] == 'lidar.dash' for p in pts)} lidar paint), "
          f"{sum(len(p['members']) for p in pts)} observations of {len({m['pano'] for p in pts for m in p['members']})} "
          f"cameras -> {f}")
    return out


def tie_residuals(S, ties_file, control_path, tag):
    """featarea's per-camera tie residuals under the poses of control_path: the cameras held, each tie point solved
    from its rays (AreaProblem, terrain height prior), separately for the fit points and the held-out points; lidar
    paint hold-outs against the lidar. Writes area/tieres_<tag>.json."""
    from p3d.featba import SIG_PX, AreaProblem

    D = json.loads(Path(ties_file).read_text())
    poses, c = _poses_from(S, control_path)
    out = {"control": str(control_path), "ties": str(ties_file)}
    for part in ("fit", "holdout"):
        pts, obsl = {}, []
        for t in D["points"]:
            if bool(t.get("holdout")) != (part == "holdout") or t["kind"] == "lidar.dash":
                continue
            mem = t["members"]
            if len({m["pano"] for m in mem}) < 2:
                continue
            from p3d.featobs import ray_ground
            g = np.array([ray_ground(S, m["pano"], [m["uv"]], poses[m["pano"]])[0][0] for m in mem])
            ab = g.mean(0)
            pts[t["id"]] = {"ab": ab.tolist(), "z": float(S.world([ab])[0, 2]), "z_sig": 0.03, "kind": t["kind"]}
            for m in mem:
                obsl.append({"pano": m["pano"], "point": t["id"], "uv": m["uv"], "sig_m": m["sig_m"], "kind": t["kind"],
                             "ab0": ab})
        per = {}
        for i, o in enumerate(obsl):
            per.setdefault(o["pano"], []).append(i)
        for p, ii in per.items():
            q = ppm_many(S, p, [obsl[i]["ab0"] for i in ii], poses[p])
            for i, qq in zip(ii, q):
                obsl[i]["sig_px"] = float(np.hypot(SIG_PX, obsl[i]["sig_m"] * qq))
        cams = sorted(per)
        P = AreaProblem(S, cams, pts, obsl, fixed=cams, pose0={p: poses[p] for p in cams})
        r = P.solve(max_nfev=30)
        px, m = P.obs_errors(r.x)
        by = {}
        for o, a, b in zip(obsl, px, m):
            by.setdefault(o["pano"], []).append((a, b))
        out[part] = {"points": len(pts), "obs": len(obsl), "px": _stats(px), "m": _stats(m),
                     "per_camera": {p: {"n": len(v), "px": _stats([a for a, _ in v]), "m": _stats([b for _, b in v])}
                                    for p, v in by.items()}}
    lid = []
    for t in D["points"]:
        if t["kind"] != "lidar.dash" or not t.get("holdout"):
            continue
        from p3d.featobs import ray_ground
        for m in t["members"]:
            g, _ = ray_ground(S, m["pano"], [m["uv"]], poses[m["pano"]])
            lid.append({"point": t["id"], "pano": m["pano"], "cm": round(float(np.linalg.norm(g[0] - np.asarray(t["anchor"]))) * 100, 1)})
    out["lidar_holdout"] = {"rows": lid, "cm": _stats([x["cm"] for x in lid])}
    (S.out / f"tieres_{tag}.json").write_text(json.dumps(out, indent=1))
    for part in ("fit", "holdout"):
        o = out[part]
        print(f"{tag} {part}: {o['points']} points, {o['obs']} obs: px median {o['px']['median']:.2f} p90 {o['px']['p90']:.2f}; "
              f"ground median {o['m']['median'] * 100:.1f} p90 {o['m']['p90'] * 100:.1f} cm", flush=True)
    print(f"{tag} lidar paint hold-outs: {out['lidar_holdout']['cm']}", flush=True)
    return out


# ------------------------------------------------------------------------------------------------ wide starts
# A camera far off (dy5w1S ~6 m) or standing on a step sits in a local minimum of any local fit. Its ground is
# registered instead, as an image, against the well-posed neighbours' ground (nearest camera wins, 10 cm, locally
# contrast-normalised so that different capture days compare) and against the lidar intensity: a turn about the camera
# (yaw, 1 deg steps) and a shift (masked normalised cross-correlation over +-RESTART_M). The registration becomes a pose
# start by fitting yaw and shift so that the camera's ground pixels land where the registration puts them; the bundle
# then refines it from the ties the neighbours give it.
RESTART_M, RESTART_YAW = 8.0, 8


def _lcn(g, ok, sig):
    okf = ok.astype(np.float32)
    w = cv2.GaussianBlur(okf, (0, 0), sig) + 1e-3
    m = cv2.GaussianBlur(g * okf, (0, 0), sig) / w
    v = cv2.GaussianBlur((g - m) ** 2 * okf, (0, 0), sig) / w
    out = (g - m) / np.sqrt(v + 4.0)
    return np.where(ok, cv2.GaussianBlur(out, (0, 0), 0.7), 0).astype(np.float32)


def masked_ncc(A, mA, B, mB, min_overlap):
    """Masked normalised cross-correlation of template A (mask mA) over B (mask mB), all shifts (Padfield); 'valid'
    region: the score at (i, j) compares A with B[i:i+h, j:j+w]."""
    from scipy.signal import fftconvolve

    f = lambda X, Y: fftconvolve(X, Y[::-1, ::-1], mode="valid")
    A, B = A * mA, B * mB
    n = f(mB.astype(np.float32), mA.astype(np.float32))
    sA, sB = f(mB.astype(np.float32), A), f(B, mA.astype(np.float32))
    sAA, sBB = f(mB.astype(np.float32), A * A), f(B * B, mA.astype(np.float32))
    sAB = f(B, A)
    n_ = np.maximum(n, 1)
    num = sAB - sA * sB / n_
    den = np.sqrt(np.maximum(sAA - sA ** 2 / n_, 1e-6) * np.maximum(sBB - sB ** 2 / n_, 1e-6))
    return np.where(n >= min_overlap, num / den, -1)


def _gray10(S, Fl, pid, rmax):
    arr = Fl.load(pid)
    g, ok, rng = arr[0], arr[1] & (arr[2] < rmax), arr[2]
    sh = (g.shape[1] // 4, g.shape[0] // 4)
    g10 = cv2.resize(g, sh, interpolation=cv2.INTER_AREA)
    ok10 = cv2.resize(ok.astype(np.float32), sh, interpolation=cv2.INTER_AREA) > 0.9
    r10 = cv2.resize(np.where(ok, rng, 99).astype(np.float32), sh, interpolation=cv2.INTER_NEAREST)
    a0, b0 = Fl.origin(pid)
    return g10, ok10, r10, a0, b0


def _wide_match(Fl, T, okT, q, ab, srch, ncc_min=0.7, uniq=0.9):
    """The template T searched within srch m of ab in q's flat, clipped to the flat: the ab of a clear, unique peak."""
    g, ok = Fl.load(q)[0], Fl.load(q)[1]
    r, c = (int(round(x)) for x in Fl.rc(q, ab))
    h = T.shape[0] // 2
    k = int(srch / PX) + h
    r0, r1, c0, c1 = max(0, r - k), min(g.shape[0], r + k + 1), max(0, c - k), min(g.shape[1], c + k + 1)
    if r1 - r0 < 3 * h or c1 - c0 < 3 * h:
        return None
    Sg, okS = g[r0:r1, c0:c1], ok[r0:r1, c0:c1]
    if okS.mean() < 0.1:
        return None
    Tt = np.where(okT, T, T[okT].mean()).astype(np.float32)
    Sg = np.where(okS, Sg, Sg[okS].mean()).astype(np.float32)
    R = cv2.matchTemplate(Sg, Tt, cv2.TM_CCOEFF_NORMED)
    cov = cv2.matchTemplate(okS.astype(np.float32), np.ones_like(Tt), cv2.TM_CCORR) / Tt.size
    R = np.where(cov > 0.95, R, -1)
    i, j = np.unravel_index(np.argmax(R), R.shape)
    best = float(R[i, j])
    if best < ncc_min:
        return None
    kk = int(round(0.25 / PX))
    R[max(0, i - kk):i + kk + 1, max(0, j - kk):j + kk + 1] = -1
    if R.max() > uniq * best:
        return None
    return Fl.ab(q, r0 + i + h, c0 + j + h)


def _restart_votes(S, Fl, pid, good, cams, rmax=11.0, srch=RESTART_M, bin_m=0.25):
    """Seed voting: each sharp seed of the target (texture, paint, covers within rmax), turned about the camera by the
    trial yaw, is searched +-srch m in the nearest good neighbour flats that see it (NCC, unique); every match votes for
    the shift. Per yaw the votes are binned (bin_m) and smoothed; the best yaw / shift wins. score = votes in the peak,
    second = the best peak more than 1 m away (any yaw)."""
    obs = [f for f in load_obs(S) if f["pano"] == pid and f["kind"] in ("tex.c", "cover.c", "dash.c", "x.c", "pend", "blob.c")
           and not f["cut"] and f["range_m"] <= rmax]
    C = cams[pid]
    nb = [q for q in good if np.linalg.norm(cams[q] - C) < rmax + srch + BLUR_R]
    nbins = int(2 * srch / bin_m) + 1
    # one wide search per seed (no turn); each trial yaw then only moves the seed's predicted place
    hits = []
    for f in obs:
        ab0 = np.asarray(f["ab0"])
        T, okT = Fl.patch(pid, ab0, 0.6)
        if T is None or okT.mean() < 0.95 or T[okT].std() < 5 or _iso(T) < LIN_MIN:
            continue
        for q in sorted(nb, key=lambda q: np.linalg.norm(cams[q] - ab0))[:2]:
            m = _wide_match(Fl, T, okT, q, ab0, srch + 1.5)
            if m is None:
                continue
            hits.append((ab0, m))
            break
    peaks = []
    for yaw in range(-RESTART_YAW, RESTART_YAW + 1):
        H = np.zeros((nbins, nbins), np.float32)
        Rm = cv2.getRotationMatrix2D((0, 0), yaw, 1.0)[:, :2]
        for ab0, mq in hits:
            d = mq - (C + Rm @ (ab0 - C))
            i, j = int(round((d[1] + srch) / bin_m)), int(round((d[0] + srch) / bin_m))
            if 0 <= i < nbins and 0 <= j < nbins:
                H[i, j] += 1
        Hs = cv2.GaussianBlur(H, (0, 0), 1.0)
        i, j = np.unravel_index(np.argmax(Hs), Hs.shape)
        sc = float(H[max(0, i - 1):i + 2, max(0, j - 1):j + 2].sum())
        peaks.append((sc, yaw, j * bin_m - srch, i * bin_m - srch, H))
    peaks.sort(key=lambda t: -t[0])
    sc, yaw, dx, dy, _ = peaks[0]
    sec = 0.0
    for s2, y2, dx2, dy2, H2 in peaks:
        Hm = H2.copy()
        i, j = int(round((dy + srch) / bin_m)), int(round((dx + srch) / bin_m))
        k = int(1.0 / bin_m)
        Hm[max(0, i - k):i + k + 1, max(0, j - k):j + k + 1] = 0
        ii, jj = np.unravel_index(np.argmax(Hm), Hm.shape)
        sec = max(sec, float(Hm[max(0, ii - 1):ii + 2, max(0, jj - 1):jj + 2].sum()))
    return {"score": sc, "second": sec, "yaw_img": yaw, "shift_ab": [round(dx, 2), round(dy, 2)], "seeds": len(obs),
            "matches": len(hits)}


def restart(S, pids=None):
    from scipy.optimize import least_squares

    Fl = AreaFlats(S, keep=60)
    targets = pids or [p for p in S.pids if Fl.has(p) and S.status(p) != "used"]
    good = [p for p in S.pids if Fl.has(p) and S.status(p) == "used" and p not in targets]
    cams = {p: S.frame(S.pano(p, S.pose_current(p)).centre)[0, :2] for p in S.pids}
    L = np.load(S.root / "cache" / "lidar_intensity_10cm.npy")
    G = S.E.G
    out = {}
    f = S.out / "starts.json"
    prev = json.loads(f.read_text()) if f.exists() else {}
    for pid in targets:
        t0 = time.time()
        g, ok, _, a0, b0 = _gray10(S, Fl, pid, 16.0)
        c_px = ((cams[pid][0] - a0) / 0.1, (cams[pid][1] - b0) / 0.1)
        pad = int(RESTART_M / 0.1)
        H, W = g.shape
        # reference: the good neighbours' ground on this camera's window + the pad (nearest camera wins)
        ra0, rb0 = a0 - RESTART_M, b0 - RESTART_M
        ref = np.zeros((H + 2 * pad, W + 2 * pad), np.float32)
        refr = np.full(ref.shape, 99.0, np.float32)
        for q in good:
            if np.linalg.norm(cams[q] - cams[pid]) > 45:
                continue
            gq, okq, rq, qa0, qb0 = _gray10(S, Fl, q, BLUR_R)
            oi, oj = int(round((qb0 - rb0) / 0.1)), int(round((qa0 - ra0) / 0.1))
            i0, j0 = max(0, oi), max(0, oj)
            i1, j1 = min(ref.shape[0], oi + gq.shape[0]), min(ref.shape[1], oj + gq.shape[1])
            if i1 <= i0 or j1 <= j0:
                continue
            sub = (slice(i0 - oi, i1 - oi), slice(j0 - oj, j1 - oj))
            win = okq[sub] & (rq[sub] < refr[i0:i1, j0:j1])
            ref[i0:i1, j0:j1] = np.where(win, gq[sub], ref[i0:i1, j0:j1])
            refr[i0:i1, j0:j1] = np.where(win, rq[sub], refr[i0:i1, j0:j1])
        refok = refr < 98
        R = _lcn(ref, refok, 8.0)
        # lidar intensity on the same reference window
        li, lj = int(round((rb0 - G.b0) / 0.1)), int(round((ra0 - G.a0) / 0.1))
        Lw = np.full(ref.shape, np.nan, np.float32)
        i0, j0 = max(0, li), max(0, lj)
        i1, j1 = min(L.shape[0], li + ref.shape[0]), min(L.shape[1], lj + ref.shape[1])
        Lw[i0 - li:i1 - li, j0 - lj:j1 - lj] = L[i0:i1, j0:j1]
        Lok = np.isfinite(Lw)
        Lr = _lcn(np.nan_to_num(Lw), Lok, 8.0)
        best = {"photo": [], "lidar": []}
        for yaw in range(-RESTART_YAW, RESTART_YAW + 1):
            M = cv2.getRotationMatrix2D(c_px, yaw, 1.0)
            gr = cv2.warpAffine(g, M, (W, H), flags=cv2.INTER_LINEAR)
            okr = cv2.warpAffine(ok.astype(np.uint8), M, (W, H), flags=cv2.INTER_NEAREST) > 0
            A = _lcn(gr, okr, 8.0)
            for name, (B, mB) in (("photo", (R, refok)), ("lidar", (Lr, Lok))):
                sc = masked_ncc(A, okr, B, mB, min_overlap=3000)
                i, j = np.unravel_index(np.argmax(sc), sc.shape)
                best[name].append((float(sc[i, j]), yaw, (j - pad) * 0.1, (i - pad) * 0.1, sc))
        rows = {}
        for name, lst in best.items():
            lst.sort(key=lambda t: -t[0])
            s, yaw, dx, dy, sc = lst[0]
            # the second-best peak (any yaw) farther than 1 m from the best
            sec = -1.0
            for s2, y2, dx2, dy2, sc2 in lst:
                i, j = int(round(dy / 0.1)) + pad, int(round(dx / 0.1)) + pad
                m = sc2.copy()
                m[max(0, i - 10):i + 11, max(0, j - 10):j + 11] = -1
                sec = max(sec, float(m.max()))
            rows[name] = {"score": round(s, 3), "second": round(sec, 3), "yaw_img": yaw, "shift_ab": [round(dx, 2), round(dy, 2)]}
        rows["votes"] = _restart_votes(S, Fl, pid, good, cams)
        # pose start from the seed votes (the image registrations are the check)
        reg = rows["votes"]
        phi, t = np.radians(reg["yaw_img"]), np.asarray(reg["shift_ab"])
        Mrot = cv2.getRotationMatrix2D((0, 0), reg["yaw_img"], 1.0)[:, :2]
        p0 = S.pose_current(pid)
        th = np.linspace(0, 2 * np.pi, 24, endpoint=False)
        ring = np.concatenate([cams[pid] + rr * np.c_[np.cos(th), np.sin(th)] for rr in (4, 7, 10, 13)])
        Xc = S.world(ring)
        tgt_ab = (ring - cams[pid]) @ Mrot.T + cams[pid] + t
        Wp, Hp = 8192, 4096
        uv0 = S.pano(pid, p0).project(Xc, (Wp, Hp))
        Xt = S.world(tgt_ab)

        def res(x):
            q = {**p0, "yaw": p0["yaw"] + x[0], "da": p0["da"] + x[1], "db": p0["db"] + x[2]}
            u, v, _ = S.pano(pid, q).project(Xt, (Wp, Hp))
            return np.r_[(u - uv0[0] + Wp / 2) % Wp - Wp / 2, v - uv0[1]]

        best_x, best_c = None, np.inf
        for ys in (-abs(reg["yaw_img"]) - 1, 0.0, abs(reg["yaw_img"]) + 1):
            r = least_squares(res, [ys, t[0], t[1]], x_scale=[1.0, 1.0, 1.0])
            if r.cost < best_c:
                best_x, best_c = r.x, r.cost
        x = best_x
        start = {**p0, "yaw": round(p0["yaw"] + x[0], 4), "da": round(p0["da"] + x[1], 4), "db": round(p0["db"] + x[2], 4)}
        agree = float(np.hypot(*(np.asarray(rows["votes"]["shift_ab"]) - np.asarray(rows["lidar"]["shift_ab"]))))
        clear = reg["score"] >= 6 and reg["score"] >= 2.0 * max(reg["second"], 1)
        # used only where the seed votes and the lidar-intensity registration agree (two independent measures)
        use = bool(clear and agree <= 1.5 and (np.hypot(*t) > 0.4 or abs(reg["yaw_img"]) >= 1))
        out[pid] = {"date": S.date[pid], "status": S.status(pid), "photo": rows["photo"], "lidar": rows["lidar"], "votes": rows["votes"],
                    "photo_vs_lidar_m": round(agree, 2), "fit_rms_px": round(float(np.sqrt(2 * best_c / len(Xt) / 2)), 2),
                    "pose": {k: v for k, v in start.items() if k != "warp"}, "use": use,
                    "why": ("clear peak" if clear else "no clear peak") + ("" if use or not clear else ", no move needed"),
                    "seconds": round(time.time() - t0, 1)}
        print(f"  {pid[:8]} {S.date[pid]} {S.status(pid)}: photo {rows['photo']} lidar {rows['lidar']} -> use {use} "
              f"(photo vs lidar {agree:.2f} m) start yaw {x[0]:+.2f} da {x[1]:+.2f} db {x[2]:+.2f}", flush=True)
    prev.update(out)
    f.write_text(json.dumps(prev, indent=1))
    return out


# ------------------------------------------------------------------------------------------------ report
def report(S, rnd, tag=""):
    """Feature-based G1 for bundle round rnd: per camera pass / fail / unvalidated, hold-outs per camera, and the
    candidate control (validated cameras get their refined nudges; restarted cameras that pass are switched on)."""
    B = json.loads((S.out / f"bundle_r{rnd}{tag}.json").read_text())
    cams = B["cams"]
    hb, ha = {}, {}
    for h in B["holdout_before"]:
        hb.setdefault(h["pano"], []).append(h["cm"])
    for h in B["holdout_after"]:
        ha.setdefault(h["pano"], []).append(h["cm"])
    verdict = {}
    for p, c in cams.items():
        a = c["after_px"] or {}
        am = c["after_m"] or {}
        hold = np.median(ha[p]) if p in ha else None
        h_ok = c["h_eff_after"] is None or abs(c["h_eff_after"] - c["rig"]) <= S.GE.RIG_TOL
        if c["n_obs"] < MIN_OBS or c["n_ties"] < 4:
            v = "unvalidated"
        elif a.get("rms", 99) <= GATE_PX and am.get("median", 9) <= GATE_M and (hold is None or hold <= GATE_HOLD * 100) and h_ok:
            v = "pass"
        else:
            v = "fail"
        why = []
        if a.get("rms", 99) > GATE_PX:
            why.append(f"rms {a.get('rms', 0):.1f} px")
        if am.get("median", 9) > GATE_M:
            why.append(f"median {am.get('median', 0) * 100:.1f} cm")
        if hold is not None and hold > GATE_HOLD * 100:
            why.append(f"hold-out {hold:.0f} cm")
        if not h_ok:
            why.append(f"height {c['h_eff_after']:.2f}")
        verdict[p] = {"verdict": v, "why": why, "holdout_before_cm": None if p not in hb else round(float(np.median(hb[p])), 1),
                      "holdout_after_cm": None if hold is None else round(float(hold), 1)}
    # candidate control: validated (pass) cameras take their refined nudges; restarted / switched-off / step cameras
    # that pass are switched on; everything else stays as it is
    c = json.loads(json.dumps(S.control))
    moved = []
    for p, v in verdict.items():
        if v["verdict"] != "pass":
            continue
        pose = B["poses"][p]
        pc = c.setdefault("panos", {}).setdefault(p, {})
        pc["pose"] = {k: round(float(pose[k]), 4) for k in KEYS_}
        pc["pose_fit"] = {"source": f"tools.featarea bundle round {rnd} (feature ties, lidar paint anchors, rig height, lidar-fit prior)",
                          "n_obs": cams[p]["n_obs"], "rms_px": (cams[p]["after_px"] or {}).get("rms"),
                          "median_m": (cams[p]["after_m"] or {}).get("median")}
        if pc.get("on") is False:
            pc.pop("on")
            moved.append(p)
    (S.out / f"control_candidate_r{rnd}{tag}.json").write_text(json.dumps(c, indent=1))
    import collections
    n = collections.Counter(v["verdict"] for v in verdict.values())
    allb = [h["cm"] for h in B["holdout_before"]]
    alla = [h["cm"] for h in B["holdout_after"]]
    res = {"round": rnd, "verdicts": dict(n), "switched_on": moved, "per_camera": verdict,
           "holdout_all": {"before": _stats(allb), "after": _stats(alla)},
           "holdout_by_date": {d: {"before": _stats([h["cm"] for h in B["holdout_before"] if h["date"][:4] == d]),
                                   "after": _stats([h["cm"] for h in B["holdout_after"] if h["date"][:4] == d])}
                               for d in sorted({h["date"][:4] for h in B["holdout_before"]})},
           "px_before_median_of_cams": round(float(np.median([c_["before_px"]["rms"] for c_ in cams.values() if c_["before_px"]])), 2),
           "px_after_median_of_cams": round(float(np.median([c_["after_px"]["rms"] for c_ in cams.values() if c_["after_px"]])), 2)}
    (S.out / f"report_r{rnd}{tag}.json").write_text(json.dumps(res, indent=1))
    print(json.dumps({k: v for k, v in res.items() if k != "per_camera"}, indent=1))
    for p, v in sorted(verdict.items(), key=lambda kv: kv[1]["verdict"]):
        if v["verdict"] != "pass":
            print(f"  {v['verdict']:11s} {p[:8]} {cams[p]['date']} {cams[p]['status']} n {cams[p]['n_obs']} {', '.join(v['why'])}")
    return res


# ------------------------------------------------------------------------------------------------ list
def run_list(S):
    Fl = AreaFlats(S) if (S.out / "flats" / "index.json").exists() else None
    GE = S.GE
    GE.ring_ground(S.E, None)
    rows = []
    for p in S.pids:
        ab = S.frame(S.pano(p, S.pose_current(p)).centre)[0]
        hc, he, rig = GE.height_of(S.E, S.control, p)
        st = GE.on_step(S.E, S.control, p)
        seen = Fl.idx["panos"].get(p, {}).get("seen_m2") if Fl else None
        rows.append({"pid": p, "date": S.date[p], "a": round(float(ab[0]), 2), "b": round(float(ab[1]), 2),
                     "status": S.status(p), "h_eff": None if not np.isfinite(he) else round(he, 3),
                     "step_share": None if not np.isfinite(st) else round(st, 2), "seen_m2": seen})
        print(f"{p} {S.date[p]:8s} a {ab[0]:7.1f} b {ab[1]:7.1f} {rows[-1]['status']:5s} h_eff {he:5.2f} step {st:4.2f} seen {seen}")
    (S.out / "panos.json").write_text(json.dumps(rows, indent=1))
    return rows


# ------------------------------------------------------------------------------------------------ fusion and check
# Canonical items: every view's own measurements of a marking or cover (its detections near the item, as rays) put on
# the ground with the given poses, and the item moved as a whole (2D shift, point-to-geometry, robust) where the views
# agree; the item keeps its shape (read by the layer agents), its position comes from the views. Covers: the weighted
# median of the views' cover centres. Only items in `boxes` (issue boxes, areas round cameras whose pose moved).
MARK_KINDS = ("line.pts", "dash.c", "dash.e0", "dash.e1", "pend", "x.c", "x.end", "blob.c", "line.end")
COVER_KINDS = ("manhole", "grate", "service_cover")
FUSE_NEAR, FUSE_MIN_VIEWS, FUSE_MAX_SPREAD, FUSE_MIN_SHIFT, FUSE_MAX_SHIFT = 0.6, 2, 0.08, 0.05, 1.0


def _poses_from(S, control_path):
    c = json.loads(Path(control_path).read_text())
    return {p: S.E.pose_of(c, p) for p in S.pids}, c


def _geom(it):
    g = it.get("line") or it.get("outline")
    g = np.asarray(g, float)
    if it.get("outline") and len(g) > 2:
        g = np.vstack([g, g[:1]])
    return g


def _seg_dist(P, L):
    """Distance of points P (n, 2) to polyline L (m, 2) and the unit normal of the nearest segment (pointing at P)."""
    A, B = L[:-1], L[1:]
    AB = B - A
    t = np.clip(((P[:, None, :] - A[None]) * AB[None]).sum(-1) / np.maximum((AB ** 2).sum(-1), 1e-12)[None], 0, 1)
    Q = A[None] + t[..., None] * AB[None]
    D = np.linalg.norm(P[:, None, :] - Q, axis=-1)
    k = D.argmin(1)
    q = Q[np.arange(len(P)), k]
    n = P - q
    return D[np.arange(len(P)), k], n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)


def _views_of(S, obs_by, item_geom, poses, kinds, near, cams, rmax=BLUR_R):
    """Per panorama: its detections (points) within `near` of the geometry, on the ground under `poses`."""
    from p3d.featobs import ray_ground

    ctr = item_geom.mean(0)
    out = {}
    for pid, fs in obs_by.items():
        if np.linalg.norm(cams[pid] - ctr) > rmax:
            continue
        pts, uvs = [], []
        for f in fs:
            if f["kind"] not in kinds:
                continue
            P0 = np.asarray(f["pts"] if f["kind"] == "line.pts" else [f["ab0"]], float)
            U0 = np.asarray(f["uv"] if f["kind"] == "line.pts" else [f["uv"]], float)
            d, _ = _seg_dist(P0, item_geom) if len(item_geom) > 1 else (np.linalg.norm(P0 - item_geom[0], axis=1), None)
            sel = d < near + 0.5  # loose under the old pose; tightened under the new pose below
            if sel.any():
                pts.append(P0[sel])
                uvs.append(U0[sel])
        if not pts:
            continue
        U = np.vstack(uvs)
        g, _ = ray_ground(S, pid, U, poses.get(pid, S.pose_current(pid)))
        out[pid] = (g, U)
    return out


def run_fuse(S, control_path, boxes, layer_out=None):
    """Canonical markings and covers in the boxes under the poses of control_path; writes the fused layers to
    out/featalign/<area>/area/fused/ (markings.json, furniture.json in the layers' own format) and a summary."""
    poses, _ = _poses_from(S, control_path)
    obs = load_obs(S)
    obs_by = {}
    for f in obs:
        obs_by.setdefault(f["pano"], []).append(f)
    Fl = AreaFlats(S)
    cams = {p: S.frame(S.pano(p, poses.get(p)).centre)[0, :2] for p in S.pids if Fl.has(p)}
    obs_by = {p: v for p, v in obs_by.items() if p in cams}
    import importlib

    from tools.common import layer_dirs
    own, _ = layer_dirs(importlib.import_module(f"models.{S.model}"))
    M = json.loads((own / "markings.json").read_text())
    Fu = json.loads((own / "furniture.json").read_text())
    inbox = lambda q: any(b[0] <= q[0] <= b[1] and b[2] <= q[1] <= b[3] for b in boxes)
    rows = []
    for it in M["markings"]:
        g = _geom(it)
        if not inbox(g.mean(0)):
            continue
        V = _views_of(S, obs_by, g, poses, MARK_KINDS, FUSE_NEAR, cams)
        # newest date set that sees it (paint is repainted)
        V = {p: v for p, v in V.items()}
        if not V:
            rows.append({"id": it["id"], "action": "none", "why": "no view measures it"})
            continue
        newest = max(S.date[p][:7] for p in V)
        V = {p: v for p, v in V.items() if S.date[p][:7] == newest}
        shift = np.zeros(2)
        for _ in range(6):  # point-to-geometry ICP, translation only, robust (Huber 5 cm)
            P = np.vstack([v[0] for v in V.values()]) - shift
            d, n = _seg_dist(P, g)
            keep = d < FUSE_NEAR
            if keep.sum() < 6:
                break
            w = np.minimum(1.0, 0.05 / np.maximum(d[keep], 1e-6))
            A = n[keep] * np.sqrt(w)[:, None]
            bb = d[keep] * np.sqrt(w)
            N = A.T @ A
            lam = 0.05 * np.trace(N) / 2 + 1e-6  # damped: along a straight line nothing fixes the shift, it stays 0
            step = np.linalg.solve(N + lam * np.eye(2), A.T @ bb)
            nrm = np.linalg.norm(step)
            shift = shift + (step if nrm <= 0.3 else step * 0.3 / nrm)
        P = np.vstack([v[0] for v in V.values()]) - shift
        d, _ = _seg_dist(P, g)
        per = {}
        for p, v in V.items():
            dv, _ = _seg_dist(v[0] - shift, g)
            dv = dv[dv < FUSE_NEAR]
            if len(dv) >= 2:
                per[p] = float(np.median(dv))
        spread = float(np.median(d[d < FUSE_NEAR])) if (d < FUSE_NEAR).sum() else 9.0
        nv = len(per)
        ok = nv >= FUSE_MIN_VIEWS and spread <= FUSE_MAX_SPREAD and np.linalg.norm(shift) <= FUSE_MAX_SHIFT
        apply_ = ok and np.linalg.norm(shift) >= FUSE_MIN_SHIFT
        rows.append({"id": it["id"], "action": "moved" if apply_ else ("agrees" if ok else "unclear"),
                     "shift_m": shift.round(3).tolist(), "views": nv, "spread_m": round(spread, 3), "date": newest})
        if apply_:
            key = "line" if it.get("line") else "outline"
            it[key] = (np.asarray(it[key]) + shift).round(3).tolist()
            it["canonical"] = {"method": "featarea/1 (tools.featarea: per-panorama detections as rays, area bundle poses, "
                                         "robust shift of the item to the views)", "poses": str(Path(control_path)),
                               "source_date": newest, "n_views": nv, "spread_m": round(spread, 3),
                               "shift_m": shift.round(3).tolist(), "confidence": round(float(np.clip(0.5 + 0.15 * (nv - 1) - 2 * max(0, spread - 0.03), 0.2, 0.95)), 2),
                               "observations": [{"pano": p, "date": S.date[p], "residual_m": round(r, 3)} for p, r in per.items()]}
            it["evidence"] = (f"featarea: moved {np.linalg.norm(shift) * 100:.0f} cm to where {nv} panoramas ({newest}) put it under "
                              f"the area bundle poses, spread {spread * 100:.0f} cm; was: " + str(it.get("evidence", ""))[:120])
    items = Fu.get("items", [])
    for it in items:
        if it.get("kind") not in COVER_KINDS or not inbox(it["at"]):
            continue
        g = np.asarray([it["at"]], float)
        V = _views_of(S, obs_by, g, poses, ("cover.c",), 0.8, cams)
        C_ = {p: v[0][np.argmin(np.linalg.norm(v[0] - g[0], axis=1))] for p, v in V.items()}
        C_ = {p: q for p, q in C_.items() if np.linalg.norm(q - g[0]) < 0.8}
        if len(C_) < FUSE_MIN_VIEWS:
            rows.append({"id": it["id"], "action": "none" if not C_ else "unclear", "views": len(C_)})
            continue
        Q = np.array(list(C_.values()))
        med = np.median(Q, 0)
        spread = float(np.median(np.linalg.norm(Q - med, axis=1)))
        shift = med - g[0]
        ok = spread <= 0.1
        apply_ = ok and np.linalg.norm(shift) >= FUSE_MIN_SHIFT
        rows.append({"id": it["id"], "action": "moved" if apply_ else ("agrees" if ok else "unclear"), "shift_m": shift.round(3).tolist(),
                     "views": len(C_), "spread_m": round(spread, 3)})
        if apply_:
            it["at"] = med.round(3).tolist()
            it["canonical"] = {"method": "featarea/1 (cover centres of every view under the area bundle poses, median)",
                               "poses": str(Path(control_path)), "n_views": len(C_), "spread_m": round(spread, 3),
                               "shift_m": shift.round(3).tolist(),
                               "observations": [{"pano": p, "date": S.date[p], "ab": q.round(3).tolist()} for p, q in C_.items()]}
    d = S.out / "fused"
    d.mkdir(exist_ok=True)
    (d / "markings.json").write_text(json.dumps(M, indent=1))
    (d / "furniture.json").write_text(json.dumps(Fu, indent=1))
    (d / "fuse.json").write_text(json.dumps({"control": str(control_path), "boxes": boxes, "items": rows}, indent=1))
    import collections
    print("fusion:", dict(collections.Counter(r["action"] for r in rows)))
    for r in rows:
        if r["action"] in ("moved", "unclear"):
            print("  ", r)
    return rows


def run_check(S, control_before, control_after, layers_before, layers_after, boxes, name="round9"):
    """Reprojection into the photos: per item in the boxes and per view that measures it, the distance (cm) between the
    view's own detections (rays on the ground) and the layer geometry, and the pixel distance in the photo; before =
    the old layer under the old poses, after = the new layer under the new poses."""
    from tools.featalign import reproj

    pb, _ = _poses_from(S, control_before)
    pa, _ = _poses_from(S, control_after)
    obs = load_obs(S)
    obs_by = {}
    for f in obs:
        obs_by.setdefault(f["pano"], []).append(f)
    Fl = AreaFlats(S)
    cams = {p: S.frame(S.pano(p, pb.get(p)).centre)[0, :2] for p in S.pids if Fl.has(p)}
    obs_by = {p: v for p, v in obs_by.items() if p in cams}
    inbox = lambda q: any(b[0] <= q[0] <= b[1] and b[2] <= q[1] <= b[3] for b in boxes)
    out = []
    for lab, lay, poses in (("before", layers_before, pb), ("after", layers_after, pa)):
        M = json.loads((Path(lay) / "markings.json").read_text())
        Fu = json.loads((Path(lay) / "furniture.json").read_text())
        for it in M["markings"]:
            g = _geom(it)
            if not inbox(g.mean(0)):
                continue
            V = _views_of(S, obs_by, g, poses, MARK_KINDS, FUSE_NEAR, cams)
            for p, (ab, uv) in V.items():
                d, px = reproj(S, p, poses.get(p), (ab, uv), [g])
                k = d < FUSE_NEAR
                if k.sum() >= 2:
                    out.append({"state": lab, "id": it["id"], "pano": p, "date": S.date[p], "cm": round(float(np.median(d[k])) * 100, 1),
                                "px": round(float(np.median(px[k])), 1), "n": int(k.sum())})
        for it in Fu.get("items", []):
            if it.get("kind") not in COVER_KINDS or not inbox(it["at"]):
                continue
            g = np.asarray([it["at"]], float)
            V = _views_of(S, obs_by, g, poses, ("cover.c",), 0.8, cams)
            for p, (ab, uv) in V.items():
                dd = np.linalg.norm(ab - g[0], axis=1)
                i = int(np.argmin(dd))
                if dd[i] < 0.8:
                    W, H = S.size(p)
                    u, v, _ = S.pano(p, poses.get(p)).project(S.world(g), (W, H))
                    k8 = 8192.0 / W
                    px = float(np.hypot(((u[0] - uv[i, 0] + W / 2) % W - W / 2) * k8, (v[0] - uv[i, 1]) * k8))
                    out.append({"state": lab, "id": it["id"], "pano": p, "date": S.date[p], "cm": round(float(dd[i]) * 100, 1),
                                "px": round(px, 1), "n": 1})
    d = S.out / "check"
    d.mkdir(exist_ok=True)
    summ = {}
    for lab in ("before", "after"):
        v = [r["cm"] for r in out if r["state"] == lab]
        summ[lab] = _stats(v)
    (d / f"{name}.json").write_text(json.dumps({"boxes": boxes, "summary": summ, "rows": out}, indent=1))
    print(name, json.dumps(summ))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("--pids", nargs="*", help="panorama id prefixes (default: all)")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--flats", action="store_true")
    ap.add_argument("--detect", action="store_true")
    ap.add_argument("--lidarpaint", action="store_true")
    ap.add_argument("--lidarfit", action="store_true")
    ap.add_argument("--restart", action="store_true")
    ap.add_argument("--ties", type=int, nargs="?", const=1)
    ap.add_argument("--sheets", type=int, nargs="?", const=1)
    ap.add_argument("--bundle", type=int, nargs="?", const=1)
    ap.add_argument("--report", type=int, nargs="?", const=1)
    ap.add_argument("--nfev", type=int, default=60)
    ap.add_argument("--tag", default="", help="suffix of the bundle / report / candidate files (variants)")
    ap.add_argument("--no-lidar-prior", action="store_true", help="bundle without the per-camera lidar-fit prior")
    ap.add_argument("--prior-scale", type=float, default=1.0, help="pose prior sigma x this (0.1: held near the current poses)")
    ap.add_argument("--fuse", metavar="CONTROL", help="canonical markings / covers in --boxes under this control's poses")
    ap.add_argument("--check", nargs=4, metavar=("CONTROL_BEFORE", "CONTROL_AFTER", "LAYERS_BEFORE", "LAYERS_AFTER"),
                    help="reprojection of the layer items in --boxes into the photos, before / after")
    ap.add_argument("--boxes", type=json.loads, default=None, help='[[a0, a1, b0, b1], ...]')
    ap.add_argument("--name", default="round9")
    ap.add_argument("--export-ties", type=int, nargs="?", const=1, metavar="N",
                    help="accepted ties of round N + lidar paint anchors -> area/ties_export_rN.json (for "
                         "tools.groundedit --bundle --ties; TIE_HOLDOUT of the points held out)")
    ap.add_argument("--tieres", nargs=2, metavar=("TIES_FILE", "CONTROL"),
                    help="per-camera tie residuals (fit and held-out points) under this control's poses -> area/tieres_<tag>.json")
    a = ap.parse_args(argv)
    S = AreaSession(a.model)
    sel = [p for p in S.pids if any(p.startswith(q) for q in a.pids)] if a.pids else None
    if a.list:
        run_list(S)
    if a.flats:
        make_flats(S, sel)
    if a.detect:
        detect(S)
    if a.lidarpaint:
        run_lidarpaint(S)
    if a.lidarfit:
        lidar_fits(S, sel)
    if a.restart:
        restart(S, sel)
    if a.ties:
        make_ties(S, a.ties)
    if a.sheets:
        doubt_sheets(S, a.sheets)
    if a.bundle:
        run_bundle(S, a.bundle, max_nfev=a.nfev, tag=a.tag, lidar_prior=not a.no_lidar_prior, prior_scale=a.prior_scale)
    if a.report:
        report(S, a.report, a.tag)
    if a.fuse:
        run_fuse(S, a.fuse, a.boxes)
    if a.check:
        run_check(S, *a.check, a.boxes, a.name)
    if a.export_ties:
        export_ties(S, a.export_ties)
    if a.tieres:
        tie_residuals(S, a.tieres[0], a.tieres[1], a.tag or "control")


if __name__ == "__main__":
    main()
