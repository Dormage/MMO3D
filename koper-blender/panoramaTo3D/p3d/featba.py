"""Joint pose refinement on feature tie points (tools.featalign): a small bundle adjustment.

Unknowns: per panorama the six pose nudges of tools.groundedit (yaw, tilt_fwd, tilt_side in degrees, dz, da, db in
metres: Editor.adjusted), on top of its current pose; per ground tie point its frame position (a, b) and height z;
per facade corner its frame position (a, b) (a vertical edge).

Residuals (each divided by its sigma, robust soft-L1 loss):
  ground obs     the point's predicted panorama pixel minus the observed pixel (u, v), in px of an 8192-wide panorama;
                 sigma = max(SIG_PX, the feature's ground sigma x px per metre at that pixel): near views are held
                 to the flat's few cm, far grazing views to their pixels
  facade obs     the corner's predicted column minus the measured vertical edge column (u only)
  rig height     effective camera height above the lidar ground (tools.groundedit.eff_height) minus its rig height,
                 sigma RIG_SIGMA (4 cm)
  pose prior     each nudge change, weak (POSE_SIG)
  lidar pose     the pose minus the camera's own lidar-intensity fit (LIDAR_SIG): the absolute anchor of the ground
  point height   z minus the lidar terrain: 3 cm where the lidar has ground, 15 cm where the terrain is filled
  lidar paint    a paint point minus where the lidar intensity shows that paint (sigma per anchor, ~10 cm)
  facade prior   a corner minus the building footprint's vertex (sigma FACADE_SIG: footprints are cadastre lines)
"""
from __future__ import annotations

import numpy as np

SIG_PX = 1.5  # px (8192-wide): what a photo position is good to (blur, compression, stitching)
POSE_SIG = np.array([2.0, 1.0, 1.0, 0.3, 1.0, 1.0])  # yaw, tilt_fwd, tilt_side (deg), dz, da, db (m)
FACADE_SIG = 0.30
# a camera's own lidar-intensity fit (whole visible ground, colours mapped to intensity) as an absolute anchor: weak where
# the lidar sees little ground (under trees: the cost 1 - R^2 stays ~0.9), so loose
LIDAR_SIG = np.array([0.5, 0.5, 0.5, 0.1, 0.3, 0.3])
FACADE_PX = 3.0
KEYS = ("yaw", "tilt_fwd", "tilt_side", "dz", "da", "db")


class Problem:
    def __init__(self, S, pids, points, obs, facades=(), fobs=(), anchors=(), rig=True, fixed=(), lidar=None):
        """points: {pid_point: {"ab": [a, b], "z": z0, "z_sig": s}}; obs: [{"pano", "point", "uv", "sig_m"}];
        facades: {cid: {"ab": [a, b], "z0": ground z, "prior": [a, b]}}; fobs: [{"pano", "corner", "u", "h": height
        above ground of the measured span's middle}]; anchors: [{"point", "ab", "sig"}]; fixed: panoramas held."""
        from tools import groundedit as GE

        self.S, self.GE = S, GE
        self.pids = [p for p in pids if p not in fixed]
        self.fixed = set(fixed)
        self.pose0 = {p: S.pose0(p) for p in pids}
        self.pkeys = sorted(points)
        self.points = points
        self.obs = list(obs)
        self.fkeys = sorted(facades)
        self.facades = facades
        self.fobs = list(fobs)
        self.anchors = list(anchors)
        self.rig = rig
        self.lidar = lidar or {}
        self.np_, self.npt, self.nf = len(self.pids), len(self.pkeys), len(self.fkeys)
        self.pi = {p: i for i, p in enumerate(self.pids)}
        self.ti = {k: i for i, k in enumerate(self.pkeys)}
        self.fi = {k: i for i, k in enumerate(self.fkeys)}
        self.g_rig = {p: GE.ring_ground(S.E, p) for p in pids}
        self.h_rig = {p: GE.rig_target(S.E, S.control, p) for p in pids}

    # ---------------------------------------------------------------- packing
    def x0(self):
        x = np.zeros(6 * self.np_ + 3 * self.npt + 2 * self.nf)
        for k, i in self.ti.items():
            P = self.points[k]
            x[6 * self.np_ + 3 * i: 6 * self.np_ + 3 * i + 3] = [P["ab"][0], P["ab"][1], P["z"]]
        for k, i in self.fi.items():
            x[6 * self.np_ + 3 * self.npt + 2 * i: 6 * self.np_ + 3 * self.npt + 2 * i + 2] = self.facades[k]["ab"]
        return x

    def pose(self, x, pid):
        p0 = self.pose0[pid]
        if pid not in self.pi:
            return p0
        d = x[6 * self.pi[pid]: 6 * self.pi[pid] + 6]
        return {**p0, **{k: p0[k] + float(v) for k, v in zip(KEYS, d)}}

    def point(self, x, k):
        i = 6 * self.np_ + 3 * self.ti[k]
        return x[i:i + 3]

    def corner(self, x, k):
        i = 6 * self.np_ + 3 * self.npt + 2 * self.fi[k]
        return x[i:i + 2]

    # ---------------------------------------------------------------- residuals
    def _project(self, pano, X, W, H):
        u, v, _ = pano.project(X, (W, H))
        return u, v

    def residuals(self, x, parts=False):
        S = self.S
        out = {"obs": [], "fobs": [], "rig": [], "prior": [], "lidar": [], "z": [], "anchor": [], "fprior": []}
        panos = {p: S.pano(p, self.pose(x, p)) for p in self.pose0}
        F = S.E.F
        for o in self.obs:
            P = self.point(x, o["point"])
            X = F.to_world(np.array([[P[0], P[1], P[2]]]))
            W, H = S.size(o["pano"])
            u, v = self._project(panos[o["pano"]], X, W, H)
            k = 8192.0 / W
            du = ((u[0] - o["uv"][0] + W / 2) % W - W / 2) * k
            dv = (v[0] - o["uv"][1]) * k
            out["obs"] += [du / o["sig_px"], dv / o["sig_px"]]
        for o in self.fobs:
            c = self.corner(x, o["corner"])
            z = self.facades[o["corner"]]["z0"] + o["h"]
            X = F.to_world(np.array([[c[0], c[1], z]]))
            W, H = S.size(o["pano"])
            u, _ = self._project(panos[o["pano"]], X, W, H)
            k = 8192.0 / W
            out["fobs"].append(((u[0] - o["u"] + W / 2) % W - W / 2) * k / o.get("sig_px", FACADE_PX))
        if self.rig:
            for p in self.pids:
                g = self.g_rig[p]
                if np.isfinite(g):
                    out["rig"].append((self.GE.eff_height(panos[p], g) - self.h_rig[p]) / self.GE.RIG_SIGMA)
        for p in self.pids:
            out["prior"] += list(x[6 * self.pi[p]: 6 * self.pi[p] + 6] / POSE_SIG)
        for p in self.pids:
            if p in self.lidar:
                L = self.lidar[p]
                d = np.array([self.pose(x, p)[k] - L["pose"][k] for k in KEYS])
                out["lidar"] += list(d / np.asarray(L.get("sig", LIDAR_SIG)))
        for k in self.pkeys:
            P = self.point(x, k)
            zt = float(S.terrain()(F.to_world(np.array([[P[0], P[1], 0.0]]))[:, :2])[0])
            out["z"].append((P[2] - zt) / self.points[k].get("z_sig", 0.03))
        for a in self.anchors:
            P = self.point(x, a["point"])
            out["anchor"] += list((P[:2] - np.asarray(a["ab"])) / a["sig"])
        for k in self.fkeys:
            c = self.corner(x, k)
            out["fprior"] += list((c - np.asarray(self.facades[k]["prior"])) / self.facades[k].get("sig", FACADE_SIG))
        if parts:
            return out
        return np.concatenate([np.asarray(v, float) for v in out.values()])

    def sparsity(self):
        """Which unknowns each residual depends on (for the finite-difference Jacobian)."""
        from scipy.sparse import lil_matrix

        n = len(self.x0())
        rows = []
        for o in self.obs:
            cols = list(range(6 * self.pi[o["pano"]], 6 * self.pi[o["pano"]] + 6)) if o["pano"] in self.pi else []
            i = 6 * self.np_ + 3 * self.ti[o["point"]]
            cols += [i, i + 1, i + 2]
            rows += [cols, cols]
        for o in self.fobs:
            cols = list(range(6 * self.pi[o["pano"]], 6 * self.pi[o["pano"]] + 6)) if o["pano"] in self.pi else []
            i = 6 * self.np_ + 3 * self.npt + 2 * self.fi[o["corner"]]
            rows.append(cols + [i, i + 1])
        if self.rig:
            for p in self.pids:
                if np.isfinite(self.g_rig[p]):
                    rows.append(list(range(6 * self.pi[p], 6 * self.pi[p] + 6)))
        for p in self.pids:
            for q in range(6):
                rows.append([6 * self.pi[p] + q])
        for p in self.pids:
            if p in self.lidar:
                for q in range(6):
                    rows.append([6 * self.pi[p] + q])
        for k in self.pkeys:
            i = 6 * self.np_ + 3 * self.ti[k]
            rows.append([i, i + 1, i + 2])
        for a in self.anchors:
            i = 6 * self.np_ + 3 * self.ti[a["point"]]
            rows += [[i], [i + 1]]
        for k in self.fkeys:
            i = 6 * self.np_ + 3 * self.npt + 2 * self.fi[k]
            rows += [[i], [i + 1]]
        A = lil_matrix((len(rows), n), dtype=int)
        for r, cols in enumerate(rows):
            for c in cols:
                A[r, c] = 1
        return A

    def solve(self, f_scale=2.0, max_nfev=60):
        from scipy.optimize import least_squares

        x0 = self.x0()
        scale = np.r_[np.tile([0.2, 0.1, 0.1, 0.03, 0.1, 0.1], self.np_), np.full(3 * self.npt, 0.05),
                      np.full(2 * self.nf, 0.1)]
        r = least_squares(self.residuals, x0, jac_sparsity=self.sparsity(), loss="soft_l1", f_scale=f_scale,
                          x_scale=scale, max_nfev=max_nfev, verbose=0)
        return r

    # ---------------------------------------------------------------- reporting
    def obs_errors(self, x):
        """Per ground observation: pixel error (8192-wide px) and the ground error it means (m: where the observed ray
        meets the ground under the pose x, against the point)."""
        from p3d.featobs import ray_ground

        S = self.S
        rows = []
        r = self.residuals(x, parts=True)["obs"]
        for i, o in enumerate(self.obs):
            du, dv = r[2 * i] * o["sig_px"], r[2 * i + 1] * o["sig_px"]
            ab, _ = ray_ground(S, o["pano"], [o["uv"]], self.pose(x, o["pano"]))
            P = self.point(x, o["point"])
            rows.append({"pano": o["pano"], "point": o["point"], "px": float(np.hypot(du, dv)),
                         "m": float(np.linalg.norm(ab[0] - P[:2])), "range_m": o.get("range_m"), "kind": o.get("kind")})
        return rows

    def fobs_errors(self, x):
        r = self.residuals(x, parts=True)["fobs"]
        return [{"pano": o["pano"], "corner": o["corner"], "px": float(abs(r[i] * o.get("sig_px", FACADE_PX)))}
                for i, o in enumerate(self.fobs)]


# ------------------------------------------------------------------------------------------------ area scale
# The same unknowns and residuals for a whole area (tools.featarea): hundreds of cameras and thousands of tie points.
# The residuals are computed per camera on arrays (one projection call per camera, not per observation), the Jacobian
# by grouped finite differences on its sparsity pattern. No facade corners (the prototype found them useless).
AREA_LIDAR_SIG = 2.0 * LIDAR_SIG  # the lidar fit is a weak prior at area scale: ties decide where they exist


class AreaProblem:
    def __init__(self, S, pids, points, obs, anchors=(), lidar=None, fixed=(), rig=True, pose0=None, prior_scale=1.0):
        """points: {key: {"ab", "z", "z_sig"}}; obs: [{"pano", "point", "uv", "sig_px"}]; anchors: [{"point", "ab",
        "sig"}]; lidar: {pid: {"pose", "sig"?}}; fixed: cameras held; pose0: {pid: nudges} (default S.pose0)."""
        from tools import groundedit as GE

        self.S, self.GE = S, GE
        self.all = list(pids)
        self.pids = [p for p in pids if p not in set(fixed)]
        self.pi = {p: i for i, p in enumerate(self.pids)}
        self.pose0 = {p: dict((pose0 or {}).get(p) or S.pose0(p)) for p in pids}
        self.pkeys = sorted(points)
        self.ti = {k: i for i, k in enumerate(self.pkeys)}
        self.points = points
        self.obs = list(obs)
        self.anchors = list(anchors)
        self.lidar = {p: v for p, v in (lidar or {}).items() if p in self.pi}
        self.rig = rig
        self.np_, self.npt = len(self.pids), len(self.pkeys)
        o = self.obs
        idx_all = {p: i for i, p in enumerate(self.all)}
        self.o_cam = np.array([idx_all[x["pano"]] for x in o], int)
        self.o_pt = np.array([self.ti[x["point"]] for x in o], int)
        self.o_uv = np.array([x["uv"] for x in o], float).reshape(-1, 2)
        self.o_sig = np.array([x["sig_px"] for x in o], float)
        self.by_cam = {i: np.flatnonzero(self.o_cam == i) for i in range(len(self.all))}
        self.sizes = {p: S.size(p) for p in self.all}
        self.g_rig = {p: GE.ring_ground(S.E, p) for p in self.pids}
        self.h_rig = {p: GE.rig_target(S.E, S.control, p) for p in self.pids}
        self.rig_p = [p for p in self.pids if rig and np.isfinite(self.g_rig[p])]
        self.a_pt = np.array([self.ti[a["point"]] for a in self.anchors], int)
        self.a_ab = np.array([a["ab"] for a in self.anchors], float).reshape(-1, 2)
        self.a_sig = np.array([a["sig"] for a in self.anchors], float)
        self.z_sig = np.array([points[k].get("z_sig", 0.03) for k in self.pkeys], float)
        self.lid_p = sorted(self.lidar)
        self.pose_sig = POSE_SIG * prior_scale  # < 1: a tie correction held close to the current poses

    def x0(self):
        x = np.zeros(6 * self.np_ + 3 * self.npt)
        P = np.array([[*self.points[k]["ab"], self.points[k]["z"]] for k in self.pkeys], float).reshape(-1, 3)
        x[6 * self.np_:] = P.ravel()
        return x

    def pose(self, x, pid):
        p0 = self.pose0[pid]
        if pid not in self.pi:
            return p0
        d = x[6 * self.pi[pid]: 6 * self.pi[pid] + 6]
        return {**p0, **{k: p0[k] + float(v) for k, v in zip(KEYS, d)}}

    def pts(self, x):
        return x[6 * self.np_:].reshape(-1, 3)

    def residuals(self, x, parts=False):
        S, F = self.S, self.S.E.F
        P = self.pts(x)
        Xw = F.to_world(P)
        du = np.zeros(len(self.obs))
        dv = np.zeros(len(self.obs))
        panos = {}
        for ci, p in enumerate(self.all):
            ii = self.by_cam[ci]
            if not len(ii) and p not in self.pi:
                continue
            pano = S.pano(p, self.pose(x, p))
            panos[p] = pano
            if not len(ii):
                continue
            W, H = self.sizes[p]
            u, v, _ = pano.project(Xw[self.o_pt[ii]], (W, H))
            k = 8192.0 / W
            du[ii] = ((u - self.o_uv[ii, 0] + W / 2) % W - W / 2) * k
            dv[ii] = (v - self.o_uv[ii, 1]) * k
        out = {"obs": np.c_[du / self.o_sig, dv / self.o_sig].ravel()}
        out["rig"] = np.array([(self.GE.eff_height(panos[p], self.g_rig[p]) - self.h_rig[p]) / self.GE.RIG_SIGMA
                               for p in self.rig_p])
        D = x[:6 * self.np_].reshape(-1, 6)
        out["prior"] = (D / self.pose_sig).ravel()
        lid = []
        for p in self.lid_p:
            L = self.lidar[p]
            d = np.array([self.pose(x, p)[k] - L["pose"][k] for k in KEYS])
            lid.append(d / np.asarray(L.get("sig", AREA_LIDAR_SIG)))
        out["lidar"] = np.concatenate(lid) if lid else np.zeros(0)
        zt = S.terrain()(Xw[:, :2])
        out["z"] = (P[:, 2] - zt) / self.z_sig
        out["anchor"] = ((P[self.a_pt, :2] - self.a_ab) / self.a_sig[:, None]).ravel() if len(self.a_pt) else np.zeros(0)
        if parts:
            return out
        return np.concatenate([out[k] for k in ("obs", "rig", "prior", "lidar", "z", "anchor")])

    def sparsity(self):
        from scipy.sparse import coo_matrix

        n = 6 * self.np_ + 3 * self.npt
        R, C = [], []
        row = 0
        cams = [self.all[c] for c in self.o_cam]
        for i in range(len(self.obs)):
            cols = [6 * self.np_ + 3 * self.o_pt[i] + q for q in range(3)]
            if cams[i] in self.pi:
                cols += list(range(6 * self.pi[cams[i]], 6 * self.pi[cams[i]] + 6))
            for r in (row, row + 1):
                R += [r] * len(cols)
                C += cols
            row += 2
        for p in self.rig_p:
            R += [row] * 6
            C += list(range(6 * self.pi[p], 6 * self.pi[p] + 6))
            row += 1
        for j in range(6 * self.np_):
            R.append(row)
            C.append(j)
            row += 1
        for p in self.lid_p:
            for q in range(6):
                R.append(row)
                C.append(6 * self.pi[p] + q)
                row += 1
        for t in range(self.npt):
            R += [row] * 3
            C += [6 * self.np_ + 3 * t + q for q in range(3)]
            row += 1
        for t in self.a_pt:
            for q in range(2):
                R.append(row)
                C.append(6 * self.np_ + 3 * t + q)
                row += 1
        return coo_matrix((np.ones(len(R), int), (R, C)), shape=(row, n)).tocsr()

    def solve(self, x0=None, f_scale=2.0, max_nfev=80):
        from scipy.optimize import least_squares

        x0 = self.x0() if x0 is None else x0
        scale = np.r_[np.tile([0.2, 0.1, 0.1, 0.03, 0.1, 0.1], self.np_), np.full(3 * self.npt, 0.05)]
        return least_squares(self.residuals, x0, jac_sparsity=self.sparsity(), loss="soft_l1", f_scale=f_scale,
                             x_scale=scale, max_nfev=max_nfev, verbose=0, tr_solver="lsmr")

    def obs_errors(self, x):
        """Per observation: pixel error (8192-wide) and ground error (m: the observed ray on the ground under the pose
        against the point)."""
        from p3d.featobs import ray_ground

        r = self.residuals(x, parts=True)["obs"].reshape(-1, 2) * self.o_sig[:, None]
        px = np.hypot(r[:, 0], r[:, 1])
        P = self.pts(x)
        m = np.zeros(len(self.obs))
        for ci, p in enumerate(self.all):
            ii = self.by_cam[ci]
            if not len(ii):
                continue
            ab, _ = ray_ground(self.S, p, self.o_uv[ii], self.pose(x, p))
            m[ii] = np.linalg.norm(ab - P[self.o_pt[ii], :2], axis=1)
        return px, m
