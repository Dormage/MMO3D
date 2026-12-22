"""Measure things in the lidar, in a model's building frame.

    uv run python -m tools.probe <model> grid  A0 A1 B0 B1 [STEP]         median height per cell (dm)
    uv run python -m tools.probe <model> levels A0 A1 B0 B1               height percentiles in a box
    uv run python -m tools.probe <model> hist  a|b|z A0 A1 B0 B1 Z0 Z1    histogram of one coordinate in a box
    uv run python -m tools.probe <model> wall  LA LB RA RB Z0 Z1          where the wall points sit relative to a line

Use --building for building returns including local survey corrections, or --cls N for a single
raw lidar class (6 building, 2 ground). Wall points are best taken between the
first floor and the parapet, where balconies and shopfronts do not interfere.
"""
from __future__ import annotations

import argparse

import numpy as np

from p3d.building_points import building_mask
from tools.common import Model


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("cmd", choices=["grid", "levels", "hist", "wall"])
    ap.add_argument("args", nargs="+")
    select = ap.add_mutually_exclusive_group()
    select.add_argument("--cls", type=int)
    select.add_argument("--building", action="store_true")
    ap.add_argument("--step", type=float, default=0.1)
    a = ap.parse_args(argv)
    m = Model(a.model)
    P, cls = m.frame_points()
    if a.building:
        P = P[building_mask(m.job.lidar["xyz"] + m.job.origin, cls)]
    elif a.cls is not None:
        P = P[cls == a.cls]
    A, B, Z = P.T
    box = lambda a0, a1, b0, b1: (A >= a0) & (A < a1) & (B >= b0) & (B < b1)

    if a.cmd == "grid":
        a0, a1, b0, b1 = map(float, a.args[:4])
        st = float(a.args[4]) if len(a.args) > 4 else 1.0
        xs, ys = np.arange(a0, a1, st), np.arange(b0, b1, st)
        print(f"median z per {st} m cell in decimetres; columns are a, rows are b")
        print("    b\\a" + "".join(f"{x:6.1f}" for x in xs))
        for y in ys:
            cells = []
            for x in xs:
                k = box(x, x + st, y, y + st)
                cells.append(f"{np.median(Z[k]) * 10:6.0f}" if k.sum() >= 3 else "     .")
            print(f"{y:7.1f}" + "".join(cells))
    elif a.cmd == "levels":
        k = box(*map(float, a.args[:4]))
        print(f"n={k.sum()}  z p5/p25/p50/p75/p95: {np.percentile(Z[k], [5, 25, 50, 75, 95]).round(2)}" if k.any() else "no points")
    elif a.cmd == "hist":
        ax = {"a": A, "b": B, "z": Z}[a.args[0]]
        a0, a1, b0, b1, z0, z1 = map(float, a.args[1:7])
        k = box(a0, a1, b0, b1) & (Z >= z0) & (Z < z1)
        v = ax[k]
        if not len(v):
            print("no points")
            return
        h, e = np.histogram(v, bins=np.arange(v.min(), v.max() + a.step, a.step))
        top = h.max()
        for c, x in zip(h, e):
            if c > 0.03 * top:
                print(f"  {x:7.2f}  {c:5d}  " + "#" * int(60 * c / top))
    elif a.cmd == "wall":
        la, lb, ra, rb, z0, z1 = map(float, a.args[:6])
        p0, p1 = np.array([la, lb]), np.array([ra, rb])
        Ln = np.linalg.norm(p1 - p0)
        d = (p1 - p0) / Ln
        # FRAME reverses handedness. Transform the kit's world outward
        # normal back to (a, b), where +b points down on the map.
        n = np.array([-d[1], d[0]])
        q = np.c_[A, B] - p0
        s, t = q @ d, q @ n
        k = (s > 0.5) & (s < Ln - 0.5) & (np.abs(t) < 2.5) & (Z > z0) & (Z < z1)
        if k.sum() < 10:
            print("too few points near this line")
            return
        h, e = np.histogram(t[k], bins=np.arange(-2.5, 2.6, 0.1))
        pk = e[np.argmax(h)] + 0.05
        kk = k & (np.abs(t - pk) < 0.3)
        slope, icpt = np.polyfit(s[kk], t[kk], 1)
        print(f"{k.sum()} points; offset from the line (+ = outward): peak {pk:+.2f} m; fitted {icpt:+.2f} m at the left end, "
              f"{icpt + slope * Ln:+.2f} m at the right end")
        print("offset histogram:", " ".join(f"{x:+.1f}:{c}" for x, c in zip(e, h) if c > 0.05 * h.max()))


if __name__ == "__main__":
    main()
