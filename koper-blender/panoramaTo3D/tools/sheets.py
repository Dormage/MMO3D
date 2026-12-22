"""Facade sheets: each wall in the model's SHEETS, flattened from the panoramas, with a metre grid.

    uv run python -m tools.sheets <model> [WALL ...]

Writes out/<model>/sheets/<WALL>.png (plain, 2.5 cm per pixel), <WALL>.json (geometry),
<WALL>_grid.jpg and, for wide walls, <WALL>_grid_1.jpg, _2.jpg ... (1000 px wide crops for reading).
Set only=[pano_id, ...] on a SHEETS entry to use verified views for that wall and its street render.
Grid: yellow verticals every metre along the wall (labelled every 5 m, 0 = the left end as seen from outside),
cyan horizontals every metre of height z (absolute, same datum as the lidar).
"""
from __future__ import annotations

import argparse
import json

import numpy as np
from PIL import Image

from p3d.sheet import draw_grid, sheet
from tools.common import Model, ground_and_top, split_wide


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("walls", nargs="*")
    a = ap.parse_args(argv)
    m = Model(a.model)
    out = m.out / "sheets"
    out.mkdir(exist_ok=True)
    ground, top = ground_and_top(m.job)
    for name in a.walls or m.sheets:
        spec = m.sheets[name]
        z0 = spec.get("z0", np.floor(ground) - 0.5)
        z1 = spec.get("z1", np.ceil(top) + 1.5)
        img, meta = sheet(m.job, m.frame, spec["left"], spec["right"], z0=z0, z1=z1, texel=spec.get("texel", 0.025),
                          margin=spec.get("margin", 3.0), only=spec.get("only"))
        Image.fromarray(img).save(out / f"{name}.png")
        (out / f"{name}.json").write_text(json.dumps(meta))
        files = split_wide(draw_grid(img, meta), out / f"{name}_grid")
        print(f"{name}: {meta['length']:.1f} m wide, {img.shape[1]}x{img.shape[0]} px, from {len(meta['panos'])} panoramas -> "
              + ", ".join(p.name for p in files))


if __name__ == "__main__":
    main()
