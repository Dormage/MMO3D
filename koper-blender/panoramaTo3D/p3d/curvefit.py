"""Clean curves through traced points: kerbs, path edges and region outlines are laid in smooth runs.

Traced or measured lines carry the noise of their source (lidar cells, orthophoto pixels, step fits): a few cm to
20 cm of zigzag that reads as a wobbly kerb. fit_curve keeps real corners and replaces the rest with smooth
curves:
  1. drop points that turn back on the line (spikes from joining fits),
  2. find real corners on a simplified copy (Douglas-Peucker at `corner_tol`, turn > `corner_deg`),
  3. between corners: a straight line if the points stay within `tol` of it, else a smoothing spline whose
     RMS distance to the points is about `tol`,
  4. resample every `step` metres.
"""
from __future__ import annotations

import numpy as np
from scipy.interpolate import splev, splprep
from shapely.geometry import LineString


def _turn(a, b, c):
    u, v = b - a, c - b
    nu, nv = np.linalg.norm(u), np.linalg.norm(v)
    if nu < 1e-9 or nv < 1e-9:
        return 0.0
    return float(np.degrees(np.arccos(np.clip(u @ v / (nu * nv), -1, 1))))


def _despike(P, max_turn=150.0):
    P = [p for i, p in enumerate(P) if i == 0 or np.linalg.norm(p - P[i - 1]) > 1e-6]
    changed = True
    while changed and len(P) > 2:
        changed = False
        for i in range(1, len(P) - 1):
            if _turn(P[i - 1], P[i], P[i + 1]) > max_turn:
                del P[i]
                changed = True
                break
    return P


def _piece(P, tol, step, periodic=False):
    P = np.asarray(P, float)
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    if len(P) <= 2 or L[-1] < 1e-6:
        return P
    a, b = P[0], P[-1]
    d = (b - a) / max(np.linalg.norm(b - a), 1e-9)
    off = np.abs((P - a) @ np.array([-d[1], d[0]]))
    n = max(2, int(np.ceil(L[-1] / step)) + 1)
    if not periodic and np.linalg.norm(b - a) > 1e-6 and off.max() <= tol * 1.5:
        return np.linspace(a, b, n)
    # dense even resampling first, so the spline weights the line by length, not by vertex count
    m = max(4, int(L[-1] / 0.1))
    Q = np.c_[np.interp(np.linspace(0, L[-1], m), L, P[:, 0]), np.interp(np.linspace(0, L[-1], m), L, P[:, 1])]
    k = 3 if m > 4 else 1
    try:
        if periodic:
            Q = np.vstack([Q[:-1], Q[:1]])
        tck, _ = splprep([Q[:, 0], Q[:, 1]], s=m * tol ** 2, k=k, per=int(periodic))
        x, y = splev(np.linspace(0, 1, n), tck)
        out = np.c_[x, y]
        if periodic:
            out[-1] = out[0]
        else:
            out[0], out[-1] = a, b  # pieces meet at their corners
        return out
    except (ValueError, TypeError):
        return P


def fit_curve(points, tol=0.05, step=0.5, closed=False, corner_deg=40.0, corner_tol=0.25):
    """Smooth list of [a, b] through the points (see module doc). Closed rings come back closed."""
    out = _fit(points, tol, step, closed, corner_deg, corner_tol)
    if len(out) < (4 if closed else 2):
        return [[float(p[0]), float(p[1])] for p in points]
    return out


def _fit(points, tol, step, closed, corner_deg, corner_tol):
    P = [np.asarray(p[:2], float) for p in points]
    if closed and len(P) > 2 and np.linalg.norm(P[0] - P[-1]) < 1e-6:
        P = P[:-1]
    P = _despike(P)
    if len(P) < 3:
        return [[round(float(x), 3), round(float(y), 3)] for x, y in P]
    ring = P + [P[0]] if closed else P
    simple = np.asarray(LineString(ring).simplify(corner_tol).coords)
    corners = [i for i in range(1, len(simple) - 1) if _turn(simple[i - 1], simple[i], simple[i + 1]) > corner_deg]
    if closed and len(simple) > 3 and _turn(simple[-2], simple[0], simple[1]) > corner_deg:
        corners = [0] + corners
    R = np.asarray(ring)
    # indices of the corners in the original points (nearest vertex)
    cut = sorted({int(np.argmin(np.linalg.norm(R - simple[i], axis=1))) for i in corners})
    if closed:
        if not cut:  # smooth ring without corners: start anywhere, fit as one periodic piece
            out = _piece(R, tol, step, periodic=True)
            return [[round(float(x), 3), round(float(y), 3)] for x, y in out]
        s = cut[0]
        R = np.r_[R[s:-1], R[:s + 1]]
        cut = [c - s if c >= s else c - s + len(ring) - 1 for c in cut]
        cut = sorted(set(cut + [0, len(R) - 1]))
    else:
        cut = sorted(set([0] + cut + [len(R) - 1]))
    out = []
    for i0, i1 in zip(cut[:-1], cut[1:]):
        seg = _piece(R[i0:i1 + 1], tol, step)
        out += list(seg if not out else seg[1:])
    return [[round(float(x), 3), round(float(y), 3)] for x, y in out]


def wobble(points):
    """(p90 turn per vertex in degrees, max deviation in m from the fitted curve) — a wobble measure."""
    P = np.asarray([p[:2] for p in points], float)
    if len(P) < 3:
        return 0.0, 0.0
    turns = [_turn(P[i - 1], P[i], P[i + 1]) for i in range(1, len(P) - 1)]
    f = LineString(fit_curve(points))
    from shapely.geometry import Point
    dev = max(f.distance(Point(p)) for p in P)
    return float(np.percentile(turns, 90)), float(dev)
