"""List overlapping coplanar faces (the ones that flicker in a viewer).

    uv run python -m tools.zfight <model> [--gap 0.02]

Groups the overlaps by material pair and by place (building frame a, b, z, rounded to 0.5 m), so each line
points at one modelling mistake: two elements drawn on the same plane. Fix them in the model file by
leaving one face out (Wall.box faces=..., skip_edges=...), moving one face a few centimetres, or cutting a
hole. Exit code 1 when any overlap is left, so it can gate a build.
"""
from __future__ import annotations

import argparse
import sys
from collections import defaultdict

import numpy as np

from p3d.zfight import find_overlaps
from tools.common import Model
from tools.build import completed_build, facade_context


def report(m: Model, B, gap=0.005, limit=40):
    ov = find_overlaps(B, gap=gap)
    if not ov:
        print("z-fighting: none")
        return ov
    groups = defaultdict(lambda: [0, 0.0, 0.0])
    for o in ov:
        a, b, z = m.frame.to_frame(np.array(o["centre"]))
        key = (tuple(sorted(o["materials"])), round(a * 2) / 2, round(b * 2) / 2, round(z * 2) / 2)
        g = groups[key]
        g[0] += 1
        g[1] += o["area"]
        g[2] = max(g[2], o["gap"])
    total = sum(o["area"] for o in ov)
    print(f"z-fighting: {len(ov)} overlapping triangle pairs, {total:.2f} m2, in {len(groups)} places "
          f"(faces within {gap * 1000:.0f} mm of each other)")
    for (pair, a, b, z), (k, area, g) in sorted(groups.items(), key=lambda kv: -kv[1][1])[:limit]:
        print(f"  {pair[0]:>12s} / {pair[1]:<12s} at a={a:6.1f} b={b:6.1f} z={z:5.1f}: {area:6.2f} m2, {k} pairs, gap {g * 100:.1f} cm")
    if len(groups) > limit:
        print(f"  ... {len(groups) - limit} more places")
    return ov


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("--gap", type=float, default=0.005)
    a = ap.parse_args(argv)
    m = Model(a.model)
    builder, _ = completed_build(m.mod, facade_context(m))
    ov = report(m, builder, a.gap)
    sys.exit(1 if ov else 0)


if __name__ == "__main__":
    main()
