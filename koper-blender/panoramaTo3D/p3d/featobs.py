"""Feature observations measured on ONE panorama at a time (tools.featalign).

A panorama's ground is projected alone onto the lidar terrain ("flat", 2.5 cm, current pose). On it paint is found by
colour (yellow, white), split into components and turned into features with a kind:

  dash.c / dash.e0 / dash.e1   centre and ends of a short paint dash (ends ordered along the dash's axis, +a first)
  line.end                     a free end of a long paint line (not where the panorama's view of it stops)
  x.c / x.end                  centre and arm ends of a painted cross (two arms fitted by RANSAC)
  blob.c                       centre of a compact paint blob (a cover, a stencil part)
  line.pts                     samples along a long line's centre (for the canonical curve, not a tie point)

Every feature is then turned back into the panorama pixel the flat took it from (`to_ray`): the observation is that
pixel, a ray from the camera, so it does not depend on the pose any more and a pose refinement can use it as is. The
pose only enters through where the ray meets the ground. Positions in the flat are kept as `ab0` (where the current
pose puts it) for association and for sheets.
"""
from __future__ import annotations

import cv2
import numpy as np

PAINT_MIN_M2 = 0.015


def paint_masks(rgb, ok, px):
    """(yellow, white) masks of road paint on a flat. Yellow: hue 12-40 (OpenCV), saturated and bright relative to the
    ground round it; white: unsaturated and clearly brighter than the median of the ground within ~1.2 m."""
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV).astype(np.float32)
    H, S, V = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    k = int(1.2 / px) | 1
    okf = ok.astype(np.float32)
    Vm = cv2.blur(V * okf, (k, k)) / np.maximum(cv2.blur(okf, (k, k)), 1e-3)
    Sm = cv2.blur(S * okf, (k, k)) / np.maximum(cv2.blur(okf, (k, k)), 1e-3)
    yellow = ok & (H >= 12) & (H <= 40) & (S > np.maximum(70, Sm + 40)) & (V > 0.8 * Vm) & (V > 80)
    white = ok & (S < 50) & (V > Vm + np.maximum(28, 0.22 * Vm)) & (V > 120)
    ker = np.ones((3, 3), np.uint8)
    out = []
    for m in (yellow, white):
        m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_OPEN, ker)
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, ker)
        out.append(m > 0)
    return out


def _pca(pts):
    c = pts.mean(0)
    U, s, Vt = np.linalg.svd(pts - c, full_matrices=False)
    ax = Vt[0]
    if ax[0] < 0 or (abs(ax[0]) < 1e-9 and ax[1] < 0):
        ax = -ax
    t = (pts - c) @ ax
    n = (pts - c) @ np.array([-ax[1], ax[0]])
    return c, ax, t, n


def _ransac_two_lines(P, tol, iters=400, seed=1):
    """Two lines through a point set (a painted cross): greedy RANSAC. Returns [(point, dir, inlier mask)] or []."""
    rng = np.random.default_rng(seed)
    out, rest = [], np.ones(len(P), bool)
    for _ in range(2):
        idx = np.flatnonzero(rest)
        if len(idx) < 20:
            return []
        best = None
        for _ in range(iters):
            i, j = rng.choice(idx, 2, replace=False)
            d = P[j] - P[i]
            L = np.linalg.norm(d)
            if L < 0.3:
                continue
            d /= L
            dist = np.abs((P - P[i]) @ np.array([-d[1], d[0]]))
            inl = rest & (dist < tol)
            if best is None or inl.sum() > best[2].sum():
                best = (P[i], d, inl)
        if best is None:
            return []
        c, d = _pca(P[best[2]])[:2]
        dist = np.abs((P - c) @ np.array([-d[1], d[0]]))
        inl = rest & (dist < tol)
        out.append((c, d, inl))
        rest &= ~inl
    return out


def features_on_flat(rgba, rng, a0, b0, px, min_r=1.0):
    """Paint features of one flat (see module doc). Returns a list of dicts with kind, colour, ab0 (frame m), and
    shape data; `cut` marks a feature whose shape the view's edge may have cut (ends there are not used)."""
    rgb = np.ascontiguousarray(rgba[..., :3])
    ok = (rgba[..., 3] > 0) & np.isfinite(rng) & (rng > min_r)
    edge = cv2.dilate((~ok).astype(np.uint8), np.ones((17, 17), np.uint8)) > 0  # within ~20 cm of what the view lacks
    feats = []
    for colour, m in zip(("yellow", "white"), paint_masks(rgb, ok, px)):
        n, lab, stats, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8), connectivity=8)
        for i in range(1, n):
            if stats[i, cv2.CC_STAT_AREA] * px * px < PAINT_MIN_M2:
                continue
            rr, cc = np.nonzero(lab == i)
            P = np.c_[a0 + (cc + 0.5) * px, b0 + (rr + 0.5) * px]
            c, ax, t, nn = _pca(P)
            length = float(np.percentile(t, 99) - np.percentile(t, 1))
            width = float(np.percentile(nn, 95) - np.percentile(nn, 5))
            area = len(P) * px * px
            touch = edge[rr, cc]
            r_med = float(np.median(rng[rr, cc]))
            base = {"colour": colour, "area_m2": round(area, 4), "range_m": round(r_med, 2),
                    "rgb": [int(x) for x in np.median(rgb[rr, cc], 0)]}

            def end(sgn):
                sel = (t * sgn) > (np.percentile(t * sgn, 97) - 0.02)
                q = P[sel].mean(0)
                cut = bool(touch[sel].mean() > 0.05)
                return q, cut

            # a cross: two arms crossing at 50-130 deg (fitted before the elongation test: a cross seen from one
            # side is cut and can look elongated)
            if area > 0.15 and length > 0.8:
                two = _ransac_two_lines(P, tol=0.09)
                if two and min(t2.sum() for _, _, t2 in two) > 0.25 * len(P):
                    (c1, d1, i1), (c2, d2, i2) = two
                    ang = np.degrees(np.arccos(abs(float(d1 @ d2))))
                    if ang > 50:
                        A = np.c_[d1, -d2]
                        s = np.linalg.solve(A, c2 - c1)
                        X = c1 + s[0] * d1
                        arms = []
                        for cl, dl, il in ((c1, d1, i1), (c2, d2, i2)):
                            tt = (P[il] - X) @ dl
                            for sgn in (1, -1):
                                sel = (tt * sgn) > (np.max(tt * sgn) - 0.04)
                                q = P[il][sel].mean(0)
                                arms.append({"ab0": q.tolist(), "cut": bool(touch[il][sel].mean() > 0.05),
                                             "dir": (dl * sgn).tolist()})
                        feats.append({**base, "kind": "x.c", "ab0": X.tolist(), "cut": False,
                                      "angle_deg": round(ang, 1), "arms": arms})
                        for k, a in enumerate(arms):
                            feats.append({**base, "kind": "x.end", "ab0": a["ab0"], "cut": a["cut"], "arm": k,
                                          "dir": a["dir"]})
                        continue
            if length < 1.8 and width < 0.3 and length > 0.25:
                e0, c0_ = end(1)
                e1, c1_ = end(-1)
                cut = c0_ or c1_ or bool(touch.mean() > 0.05)
                feats.append({**base, "kind": "dash.c", "ab0": c.tolist(), "cut": cut, "axis": ax.tolist(),
                              "length_m": round(length, 3), "width_m": round(width, 3)})
                feats.append({**base, "kind": "dash.e0", "ab0": e0.tolist(), "cut": c0_, "axis": ax.tolist()})
                feats.append({**base, "kind": "dash.e1", "ab0": e1.tolist(), "cut": c1_, "axis": ax.tolist()})
            elif length >= 1.8:
                # long line: centreline samples every 10 cm (median of the normal offset per station), free ends
                curve = centreline(P, px)
                if curve is None:
                    continue
                feats.append({**base, "kind": "line.pts", "ab0": curve.mean(0).tolist(), "pts": curve.round(4).tolist(),
                              "cut": bool(touch.mean() > 0.05), "width_m": round(width, 3), "length_m": round(length, 3)})
                for sgn, q in ((1, curve[-1]), (-1, curve[0])):
                    near = np.linalg.norm(P - q, axis=1) < 0.08
                    cut = bool(touch[near].mean() > 0.05) if near.any() else True
                    feats.append({**base, "kind": "line.end", "ab0": q.tolist(), "cut": cut})
            elif area > 0.05 and width > 0.25:
                feats.append({**base, "kind": "blob.c", "ab0": c.tolist(), "cut": bool(touch.mean() > 0.02),
                              "length_m": round(length, 3), "width_m": round(width, 3)})
    return feats


def covers_on_flat(rgba, rng, a0, b0, px, paint=None, min_r=1.0):
    """Cover candidates (manholes, gratings, valve lids) of one flat: compact blobs 0.25-1.0 m across whose colour
    differs from the ground round them (Lab distance from a 1.6 m median), filled and roughly round or square, not paint.
    Stains and shadows come too: the views' agreement and the AI reading sort them out."""
    rgb = np.ascontiguousarray(rgba[..., :3])
    ok = (rgba[..., 3] > 0) & np.isfinite(rng) & (rng > min_r)
    f = 4  # work at 10 cm
    small = cv2.resize(rgb, (rgb.shape[1] // f, rgb.shape[0] // f), interpolation=cv2.INTER_AREA)
    oks = cv2.resize(ok.astype(np.uint8), (small.shape[1], small.shape[0]), interpolation=cv2.INTER_NEAREST) > 0
    lab = cv2.cvtColor(small, cv2.COLOR_RGB2LAB).astype(np.float32)
    k = int(1.6 / (px * f)) | 1
    bg = np.dstack([cv2.medianBlur(np.ascontiguousarray(lab[..., i]).astype(np.uint8), k) for i in range(3)]).astype(np.float32)
    diff = np.linalg.norm((lab - bg) * np.array([0.6, 1.0, 1.0]), axis=-1)
    m = (diff > 14) & oks
    if paint is not None:
        pm = cv2.resize(paint.astype(np.uint8), (small.shape[1], small.shape[0]), interpolation=cv2.INTER_NEAREST) > 0
        m &= ~cv2.dilate(pm.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
    m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    edge = cv2.dilate((~oks).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    n, lab_, stats, cent = cv2.connectedComponentsWithStats(m, connectivity=8)
    out = []
    cpx = px * f
    for i in range(1, n):
        w, h, A = stats[i, cv2.CC_STAT_WIDTH] * cpx, stats[i, cv2.CC_STAT_HEIGHT] * cpx, stats[i, cv2.CC_STAT_AREA] * cpx * cpx
        if not (0.25 <= max(w, h) <= 1.1 and min(w, h) >= 0.2 and A >= 0.05):
            continue
        rr, cc = np.nonzero(lab_ == i)
        P = np.c_[a0 + (cc + 0.5) * cpx, b0 + (rr + 0.5) * cpx]
        c, ax, t, nn = _pca(P)
        L = np.percentile(t, 98) - np.percentile(t, 2)
        Wd = np.percentile(nn, 98) - np.percentile(nn, 2)
        fill = A / max(L * Wd, 1e-6)
        if L / max(Wd, 1e-6) > 1.8 or fill < 0.55:
            continue
        # refine the centre at full resolution: centroid of the same blob up-sampled
        out.append({"kind": "cover.c", "colour": "cover", "ab0": c.tolist(), "cut": bool(edge[rr, cc].any()),
                    "area_m2": round(float(A), 3), "length_m": round(float(L), 3), "width_m": round(float(Wd), 3),
                    "range_m": round(float(np.median(rng[np.clip(rr * f, 0, rng.shape[0] - 1), np.clip(cc * f, 0, rng.shape[1] - 1)])), 2),
                    "rgb": [int(x) for x in np.median(small[rr, cc], 0)], "contrast": round(float(np.median(diff[rr, cc])), 1)})
    return out


def zhang_suen(mask, max_iter=60):
    """Thin a boolean mask to a one-pixel skeleton (Zhang-Suen, vectorised)."""
    m = np.pad(mask.astype(np.uint8), 1)
    for _ in range(max_iter):
        changed = False
        for step in (0, 1):
            P2, P3, P4 = m[:-2, 1:-1], m[:-2, 2:], m[1:-1, 2:]
            P5, P6, P7 = m[2:, 2:], m[2:, 1:-1], m[2:, :-2]
            P8, P9 = m[1:-1, :-2], m[:-2, :-2]
            nb = [P2, P3, P4, P5, P6, P7, P8, P9]
            B = sum(x.astype(np.int16) for x in nb)
            A = sum(((nb[i] == 0) & (nb[(i + 1) % 8] == 1)).astype(np.int16) for i in range(8))
            c = m[1:-1, 1:-1] == 1
            if step == 0:
                cond = c & (B >= 2) & (B <= 6) & (A == 1) & (P2 * P4 * P6 == 0) & (P4 * P6 * P8 == 0)
            else:
                cond = c & (B >= 2) & (B <= 6) & (A == 1) & (P2 * P4 * P8 == 0) & (P2 * P6 * P8 == 0)
            if cond.any():
                m[1:-1, 1:-1][cond] = 0
                changed = True
        if not changed:
            break
    return m[1:-1, 1:-1].astype(bool)


def refine_end(D, p, d, px, half_w=0.12, back=0.7, fwd=0.45):
    """Where a paint stroke ends, to a fraction of a pixel: the profile of the paint signal D (image, px m per cell)
    along the stroke's direction d (unit, image x/y = col/row order) from the end candidate p (col, row), averaged over the
    stroke's width, crosses half way between the paint plateau behind and the ground beyond. Returns (p_end, contrast)
    or None. The same rule on the lidar intensity and on a photo flat, so both put an end at the same place."""
    from scipy.ndimage import map_coordinates

    n = np.array([-d[1], d[0]])
    s = np.arange(-back, fwd + 1e-9, px / 2) / px
    w = np.arange(-half_w, half_w + 1e-9, px / 2) / px
    S_, W_ = np.meshgrid(s, w, indexing="ij")
    X = p[0] + S_ * d[0] + W_ * n[0]
    Y = p[1] + S_ * d[1] + W_ * n[1]
    prof = map_coordinates(D, [Y.ravel(), X.ravel()], order=1, mode="nearest").reshape(S_.shape).mean(1)
    sm = s * px
    plateau = np.median(prof[sm < -0.25])
    base = np.median(prof[sm > 0.2])
    if plateau - base <= 0:
        return None
    half = (plateau + base) / 2
    above = prof >= half
    # the last crossing going outwards, nearest the candidate
    idx = [i for i in range(len(prof) - 1) if above[i] and not above[i + 1]]
    if not idx:
        return None
    i = min(idx, key=lambda k: abs(sm[k]))
    t = sm[i] + (prof[i] - half) / max(prof[i] - prof[i + 1], 1e-9) * (sm[i + 1] - sm[i])
    if abs(t) > 0.4:
        return None
    return np.asarray(p, float) + (t / px) * np.asarray(d, float), float(plateau - base)


def paint_ends(D, mask, a0, b0, px, min_run=0.8, max_w=0.7, min_contrast=None, valid=None):
    """Free ends of painted strokes (bay lines, dashes, zebra bars, stop lines): skeleton end points whose stroke runs
    straight for min_run behind them, refined to the half-maximum crossing of D along the stroke (refine_end). Returns
    [{"ab": [a, b], "dir": unit (a, b) pointing out of the stroke, "width_m", "contrast"}], one per end (spur ends of a
    wide bar merged). The stroke must be narrower than max_w (a filled area has no ends)."""
    m = mask.astype(bool)
    if m.sum() < 10:
        return []
    sk = zhang_suen(m)
    from scipy.ndimage import convolve
    # (cv2.filter2D with a uint8 kernel miscounted on large masks: OpenCV 5.1, Dec 2026)
    nbc = convolve(sk.astype(np.int16), np.ones((3, 3), np.int16), mode="constant") - sk
    ends = np.argwhere(sk & (nbc == 1))
    dist = cv2.distanceTransform(m.astype(np.uint8), cv2.DIST_L2, 3) * px
    run = int(round(min_run / px))
    out = []
    for r, c in ends:
        # walk back along the skeleton
        path = [(r, c)]
        prev = None
        cur = (r, c)
        for _ in range(run + 2):
            rr, cc = cur
            nxt = [(rr + i, cc + j) for i in (-1, 0, 1) for j in (-1, 0, 1) if (i or j)
                   and 0 <= rr + i < sk.shape[0] and 0 <= cc + j < sk.shape[1] and sk[rr + i, cc + j] and (rr + i, cc + j) != prev
                   and (rr + i, cc + j) not in path]
            if len(nxt) > 1 and prev is not None:  # staircase pixels: drop the ones that also touch the previous pixel
                nxt = [q for q in nxt if max(abs(q[0] - prev[0]), abs(q[1] - prev[1])) > 1] or nxt
            if len(nxt) > 1:  # 4- and 8-neighbour of the same step: take the 4-neighbour
                four = [q for q in nxt if abs(q[0] - rr) + abs(q[1] - cc) == 1]
                nxt = four if len(four) == 1 else nxt
            if len(nxt) != 1:
                break
            prev, cur = cur, nxt[0]
            path.append(cur)
        if len(path) < run:
            continue
        P = np.array(path, float)[:, ::-1]  # (col, row)
        ctr = P.mean(0)
        U, s_, Vt = np.linalg.svd(P - ctr)
        dv = Vt[0]
        if s_[1] / max(np.sqrt(len(P)), 1) * px > max(0.03, 0.8 * px):  # not straight (rms off the line, m)
            continue
        if dv @ (P[0] - P[-1]) < 0:
            dv = -dv
        width = 2 * float(np.median([dist[int(q[1]), int(q[0])] for q in P[len(P) // 3:]]))
        if width > max_w:
            continue
        # the stroke's axis through the end: project the end onto the fitted line
        p = ctr + ((P[0] - ctr) @ dv) * dv
        ref = refine_end(D, p, dv, px, half_w=max(0.04, min(0.25, width / 2 * 0.6)))
        if ref is None:
            continue
        q, con = ref
        if min_contrast is not None and con < min_contrast:
            continue
        # a gap, not an end: the stroke goes on within a metre beyond (worn paint, a parked car's edge, noise)
        from scipy.ndimage import map_coordinates
        s = np.arange(0.25, 1.2, px / 2) / px
        prof = map_coordinates(D, [q[1] + s * dv[1], q[0] + s * dv[0]], order=1, mode="nearest")
        base = np.median(prof[: max(2, len(prof) // 4)])
        if (np.convolve(prof, np.ones(3) / 3, mode="same") > base + 0.5 * con).any():
            continue
        if valid is not None:
            ii = np.clip(np.round(q[1] + s * dv[1]).astype(int), 0, valid.shape[0] - 1)
            jj = np.clip(np.round(q[0] + s * dv[0]).astype(int), 0, valid.shape[1] - 1)
            if valid[ii, jj].mean() < 0.8:  # not measured beyond: the end may be where the data stops
                continue
        ab = np.array([a0 + (q[0] + 0.5) * px, b0 + (q[1] + 0.5) * px])
        if any(np.linalg.norm(ab - np.asarray(o["ab"])) < 0.25 for o in out):
            continue
        out.append({"ab": ab.tolist(), "dir": dv.tolist(), "width_m": round(width, 3), "contrast": round(con, 3)})
    return out


def centreline(P, px, step=0.1):
    """Centre samples of a (curved) paint stroke given its pixel centres P (frame m): ordered along the stroke by a
    walk over a coarse graph (handles curves), each sample the mean of the pixels within step of it."""
    from scipy.sparse.csgraph import minimum_spanning_tree, shortest_path
    from scipy.spatial import cKDTree

    g = np.round(P / step).astype(int)
    _, inv = np.unique(g, axis=0, return_inverse=True)
    inv = inv.ravel()
    n = inv.max() + 1
    Q = np.zeros((n, 2))
    np.add.at(Q, inv, P)
    Q /= np.bincount(inv, minlength=n)[:, None]
    if n < 4:
        return None
    T = cKDTree(Q)
    D = T.sparse_distance_matrix(T, step * 2.5).tocsr()
    mst = minimum_spanning_tree(D)
    d0 = shortest_path(mst, directed=False, indices=0)
    d0[~np.isfinite(d0)] = -1
    s = int(np.argmax(d0))
    ds = shortest_path(mst, directed=False, indices=s)
    ds[~np.isfinite(ds)] = -1
    int(np.argmax(ds))
    # samples ordered by distance from one end along the tree; keep the path's geodesic coordinate
    order = np.argsort(ds)
    keep = ds[order] >= 0
    Qo, so = Q[order][keep], ds[order][keep]
    # bin by geodesic distance, mean per bin (branch noise averages out)
    bins = np.round(so / step).astype(int)
    out = np.array([Qo[bins == k].mean(0) for k in np.unique(bins)])
    if len(out) < 3:
        return None
    if out[-1][0] < out[0][0]:
        out = out[::-1]
    return out


def to_ray(S, pid, ab, pose=None):
    """Frame points (as the panorama's flat put them) -> the panorama's pixels (u, v) at its native size, under the
    pose the flat was made with. The flat sampled exactly these pixels, so this is the observation itself."""
    p = S.pano(pid, pose)
    X = S.world(ab)
    W, H = S.size(pid)
    u, v, rng = p.project(X, (W, H))
    return np.c_[u, v], rng


def ray_ground(S, pid, uv, pose, iters=4):
    """Panorama pixels -> where their rays meet the projection terrain under `pose` (frame a, b and world X)."""
    p = S.pano(pid, pose)
    W, H = S.size(pid)
    uv = np.asarray(uv, float).reshape(-1, 2)
    # invert the warp by fixed-point iteration (it is a small smooth correction)
    u, v = uv[:, 0].copy(), uv[:, 1].copy()
    if p.warp is not None:
        from p3d.data import apply_warp
        for _ in range(4):
            uw, vw = apply_warp(u, v, W, H, p.warp)
            u, v = u - (uw - uv[:, 0]), v - (vw - uv[:, 1])
    lon = (u / W - 0.5) * 2 * np.pi
    lat = (0.5 - v / H) * np.pi
    dcam = np.c_[np.cos(lat) * np.sin(lon), -np.sin(lat), np.cos(lat) * np.cos(lon)]
    d = dcam @ np.asarray(p.R, float)
    X = ray_terrain(np.asarray(p.centre, float), d, S.terrain())
    return S.frame(X)[:, :2], X


def ray_terrain(C, d, T, smax=80.0, step=0.1, iters=30):
    """Where rays from C (3,) along d (n, 3) first meet the terrain T (xy -> z): marched outward in `step` m of
    horizontal distance to the first sign change, then bisected. (A fixed-point iteration z -> T(ray at z) does not
    converge on grazing rays over sloping ground: 17 m out over a rising lane it stopped 2.4 m short, 45 px off in
    the photo.) A ray that meets no terrain within smax keeps the level of the terrain under the camera less 2.5 m."""
    d = np.asarray(d, float).reshape(-1, 3)
    h = np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-9)
    dh = d / h[:, None]  # per metre of horizontal distance
    s_all = np.arange(step, smax + step, step)
    n = len(d)
    lo, hi = np.zeros(n), np.full(n, np.nan)
    chunk = max(1, 400000 // len(s_all))
    for i0 in range(0, n, chunk):
        sl = slice(i0, i0 + chunk)
        P = C[None, None, :] + s_all[None, :, None] * dh[sl, None, :]
        above = P[..., 2] - T(P[..., :2].reshape(-1, 2)).reshape(P.shape[:2]) > 0
        below = ~above
        has = below.any(1)
        k = np.argmax(below, 1)
        hi[sl] = np.where(has, s_all[k], np.nan)
        lo[sl] = np.where(has & (k > 0), s_all[np.maximum(k - 1, 0)], 0.0)
    ok = np.isfinite(hi)
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        P = C + mid[:, None] * dh
        a = P[:, 2] - T(P[:, :2]) > 0
        lo = np.where(ok & a, mid, lo)
        hi = np.where(ok & ~a, mid, hi)
    s = np.where(ok, 0.5 * (lo + hi), np.nan)
    X = C + np.nan_to_num(s)[:, None] * dh
    if (~ok).any():  # no crossing: the level 2.5 m under the camera (as before)
        t = (C[2] - 2.5 - C[2]) / np.where(d[~ok, 2] < -1e-6, d[~ok, 2], -1e-6)
        X[~ok] = C + t[:, None] * d[~ok]
    return X


# ------------------------------------------------------------------------------------------------ facade corners
def facade_corners(buildings, box, min_turn=25.0):
    """Convex footprint vertices (building corners seen from the street) inside box (x0, x1, y0, y1, local xy):
    [{"id", "xy", "out": unit vector pointing away from the building (bisector)}]."""
    from shapely.geometry import Polygon

    out = []
    for b in buildings:
        ring = np.asarray(b["ring"], float)[:, :2]
        if np.allclose(ring[0], ring[-1]):
            ring = ring[:-1]
        if len(ring) < 3:
            continue
        poly = Polygon(ring)
        if not poly.is_valid or poly.area < 4:
            continue
        ccw = poly.exterior.is_ccw
        n = len(ring)
        for k in range(n):
            p0, p1, p2 = ring[k - 1], ring[k], ring[(k + 1) % n]
            if not (box[0] <= p1[0] <= box[1] and box[2] <= p1[1] <= box[3]):
                continue
            e1, e2 = p1 - p0, p2 - p1
            if np.linalg.norm(e1) < 1.0 or np.linalg.norm(e2) < 1.0:
                continue
            cross = e1[0] * e2[1] - e1[1] * e2[0]
            turn = np.degrees(np.arccos(np.clip(e1 @ e2 / np.linalg.norm(e1) / np.linalg.norm(e2), -1, 1)))
            convex = cross > 0 if ccw else cross < 0
            if not convex or turn < min_turn:
                continue
            bis = -e1 / np.linalg.norm(e1) + e2 / np.linalg.norm(e2)
            bis = -bis / max(np.linalg.norm(bis), 1e-9)  # away from the building
            out.append({"id": f"{b['id']}_{k}", "xy": p1.tolist(), "out": bis.tolist(), "building": b["id"]})
    return out


def corner_visible(cam_xy, corner, polys, own=None):
    """The sight line from the camera to a point 0.25 m outside the corner crosses no footprint."""
    from shapely.geometry import LineString

    q = np.asarray(corner["xy"]) + 0.25 * np.asarray(corner["out"])
    seg = LineString([tuple(cam_xy), tuple(q)])
    return not any(seg.intersects(P) for P in polys)


def measure_corner(pano, img, X0, z_lo=0.6, z_hi=5.0, search_deg=3.0, n=48):
    """The column of a building corner's vertical edge in a panorama: the strongest horizontal-gradient line along the
    corner's projected vertical (z_lo..z_hi m above its ground X0), searched +-search_deg round the prediction. Returns
    (u of the strongest edge at the middle height, its contrast, second / strongest, fraction of the line in present
    tiles, all candidate edges [{u, strength, sign}]) or None."""
    H, W = img.shape[:2]
    zs = np.linspace(z_lo, z_hi, n)
    X = np.c_[np.full(n, X0[0]), np.full(n, X0[1]), X0[2] + zs]
    u, v, _ = pano.project(X, (W, H))
    s = int(round(search_deg / 360 * W))
    offs = np.arange(-s, s + 1)
    g = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY).astype(np.float32) if img.ndim == 3 else img.astype(np.float32)
    present = (img.reshape(H, W, -1).max(-1) > 0)
    U = (u[None, :] + offs[:, None]).astype(np.float32)
    V = np.repeat(v[None, :], len(offs), 0).astype(np.float32)
    left = cv2.remap(g, (U - 1.5) % W, V, cv2.INTER_LINEAR)
    right = cv2.remap(g, (U + 1.5) % W, V, cv2.INTER_LINEAR)
    pres = cv2.remap(present.astype(np.float32), U % W, V, cv2.INTER_NEAREST) > 0
    frac = float(pres[s].mean())
    if frac < 0.6:
        return None
    grad = (right - left)
    # a straight vertical edge: the same sign all along it; mean signed gradient over the present samples
    prof = np.where(pres, grad, 0).sum(1) / np.maximum(pres.sum(1), 1)
    a = np.abs(prof)
    # candidate edges: local maxima of the profile with >= 35 % of the strongest, strongest first (the AI reading picks
    # the corner among them: poles, signs and drainpipes make vertical edges too)
    k = max(3, int(round(0.25 / 360 * W)))
    peaks = []
    a2 = a.copy()
    m = n // 2
    for _ in range(4):
        i = int(np.argmax(a2))
        if a2[i] <= 0 or a2[i] < 0.35 * a.max() or i in (0, len(a) - 1):
            break
        den = a[i - 1] - 2 * a[i] + a[i + 1]
        di = 0.0 if abs(den) < 1e-9 else 0.5 * (a[i - 1] - a[i + 1]) / den
        peaks.append({"u": float((u[m] + offs[i] + di) % W), "strength": float(a[i]), "sign": int(np.sign(prof[i]))})
        a2[max(0, i - k):i + k + 1] = 0
    if not peaks:
        return None
    ratio = peaks[1]["strength"] / peaks[0]["strength"] if len(peaks) > 1 else 0.0
    return peaks[0]["u"], peaks[0]["strength"], float(ratio), frac, peaks
