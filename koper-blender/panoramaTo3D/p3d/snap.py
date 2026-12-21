"""Snap a roughly drawn kerb line onto the kerb step in the raw lidar ground points.

Kerbs are drawn by hand within ~0.5 m (from the zoom sheets); the lidar knows where the step is to a few
centimetres. Each segment of the drawn line is checked every `every` metres: the ground points in a thin strip
across it are fitted with a step (two levels), giving the step's offset and height. The segment then moves (shift
and slight turn, a straight-line fit of the offsets along it) onto the step, and neighbouring segments are joined
where their moved lines meet, so corners stay sharp and curves stay smooth. Segments without a clear step (holes
under cars, dropped kerbs) take the shift of their neighbours.
"""
from __future__ import annotations

import numpy as np
from scipy.spatial import cKDTree

_TREES: dict[int, tuple] = {}


def _tree(frame, terrain):
    key = id(terrain)
    if key not in _TREES:
        ab = frame.to_frame(terrain.points)
        _TREES[key] = (cKDTree(ab[:, :2]), ab)
    return _TREES[key]


def profile_step(ab, z, centre, normal, search):
    """Offset (along normal) and height of the best two-level step in the points, or None."""
    t = (ab - centre) @ normal
    best = None
    for o in np.arange(-search + 0.1, search - 0.1, 0.02):
        lo, hi = z[t < o], z[t >= o]
        if len(lo) < 4 or len(hi) < 4:
            continue
        ml, mh = np.median(lo), np.median(hi)
        cost = np.abs(lo - ml).sum() + np.abs(hi - mh).sum()
        if best is None or cost < best[0]:
            best = (cost, o, mh - ml)
    return None if best is None else (best[1], best[2])


def _meet(p, d, q, e):
    """Intersection of lines p + s d and q + t e, or None if nearly parallel."""
    M = np.array([d, -e]).T
    if abs(np.linalg.det(M)) < 0.15:
        return None
    s, _ = np.linalg.solve(M, q - p)
    return p + s * d


def snap_line(frame, terrain, line, search=0.8, every=0.4, strip=0.25, min_h=0.05, closed=False):
    """Returns (line, raised, height, found): line moved onto the step, raised 'left'/'right' of its direction,
    the median step height and the fraction of stations where a step was found."""
    tree, ab_all = _tree(frame, terrain)
    P = np.asarray(line, float)
    if closed and np.linalg.norm(P[0] - P[-1]) > 1e-6:
        P = np.vstack([P, P[:1]])
    segs = []
    for p, q in zip(P[:-1], P[1:]):
        L = np.linalg.norm(q - p)
        d = (q - p) / L
        n = np.array([-d[1], d[0]])
        m = max(2, int(L / every) + 1)
        s_all = np.linspace(0, L, m)
        res = []
        for s in s_all:
            c = p + d * s
            idx = tree.query_ball_point(c, search + 0.1)
            if len(idx) < 10:
                continue
            ab, z = ab_all[idx, :2], ab_all[idx, 2]
            k = np.abs((ab - c) @ d) < strip
            if k.sum() < 10:
                continue
            r = profile_step(ab[k], z[k], c, n, search)
            if r is not None and min_h <= abs(r[1]) <= 0.4:
                res.append((s, r[0], r[1]))
        segs.append({"p": p, "q": q, "d": d, "n": n, "L": L, "res": np.array(res).reshape(-1, 3), "m": m})
    hts = np.concatenate([g["res"][:, 2] for g in segs]) if segs else np.array([])
    total = sum(g["m"] for g in segs)
    if len(hts) < 2:
        return [list(map(float, p)) for p in P], None, 0.0, len(hts) / max(total, 1)
    sign = np.sign(np.median(hts))
    found = 0
    for g in segs:
        r = g["res"]
        r = r[np.sign(r[:, 2]) == sign] if len(r) else r
        if len(r) >= 3:
            med = np.median(r[:, 1])
            r = r[np.abs(r[:, 1] - med) < 0.25]  # drop stations that caught something else
        found += len(r)
        if len(r) >= 3 and g["L"] > 1.5:
            k, c0 = np.polyfit(r[:, 0], r[:, 1], 1)
            k = float(np.clip(k, -0.15, 0.15))
            g["o0"], g["o1"] = c0, c0 + k * g["L"]
        elif len(r):
            g["o0"] = g["o1"] = float(np.median(r[:, 1]))
        else:
            g["o0"] = g["o1"] = None
    # segments without a step: take the neighbours' shift
    known = [i for i, g in enumerate(segs) if g["o0"] is not None]
    for i, g in enumerate(segs):
        if g["o0"] is None:
            j = min(known, key=lambda j: abs(j - i))
            g["o0"] = g["o1"] = 0.5 * (segs[j]["o0"] + segs[j]["o1"])
    # moved segments, joined where they meet
    lines = []
    for g in segs:
        a, b = g["p"] + g["n"] * g["o0"], g["q"] + g["n"] * g["o1"]
        lines.append((a, b))
    out = [lines[0][0]]
    for (a0, b0), (a1, b1) in zip(lines[:-1], lines[1:]):
        x = _meet(a0, b0 - a0, a1, b1 - a1)
        out.append(x if x is not None and np.linalg.norm(x - 0.5 * (b0 + a1)) < 1.0 else 0.5 * (b0 + a1))
    out.append(lines[-1][1])
    if closed:
        x = _meet(lines[-1][0], lines[-1][1] - lines[-1][0], lines[0][0], lines[0][1] - lines[0][0])
        if x is not None:
            out[0] = out[-1] = x
    return ([[round(float(x), 3), round(float(y), 3)] for x, y in out], "left" if sign > 0 else "right",
            float(np.median(np.abs(hts))), found / max(total, 1))
