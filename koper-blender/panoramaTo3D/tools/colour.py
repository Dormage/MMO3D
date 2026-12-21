"""Median colour of a patch on a facade sheet, for choosing material colours.

    uv run python -m tools.colour <model> WALL S0 S1 Z0 Z1 [WALL S0 S1 Z0 Z1 ...]

S along the wall (0 = left end seen from outside), Z absolute height, as on the sheet grid. Pick patches of
plain wall in light that is neither in hard shadow nor in glare; compare a sunny and a shaded patch of the
same material and choose a value between them.
"""
from __future__ import annotations

import json
import sys

import numpy as np
from PIL import Image

from tools.common import Model


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    m = Model(argv[0])
    rest = argv[1:]
    for k in range(0, len(rest), 5):
        wall, s0, s1, z0, z1 = rest[k], *map(float, rest[k + 1:k + 5])
        meta = json.loads((m.out / "sheets" / f"{wall}.json").read_text())
        im = np.asarray(Image.open(m.out / "sheets" / f"{wall}.png").convert("RGB"))
        t = meta["texel"]
        x0, x1 = int((s0 - meta["s0"]) / t), int((s1 - meta["s0"]) / t)
        y0, y1 = int((meta["z1"] - z1) / t), int((meta["z1"] - z0) / t)
        patch = im[y0:y1, x0:x1].reshape(-1, 3)
        from tools.swatches import SHADE_TO_SUN

        med = np.median(patch, 0)
        print(f"{wall} s {s0}-{s1} z {z0}-{z1}: median rgb {med.astype(int).tolist()} "
              f"(if this patch is in shade, daylight colour {np.clip(med * SHADE_TO_SUN, 0, 255).astype(int).tolist()}), "
              f"spread (p10-p90 of brightness) {np.percentile(patch.mean(1), 10):.0f}-{np.percentile(patch.mean(1), 90):.0f}")


if __name__ == "__main__":
    main()
