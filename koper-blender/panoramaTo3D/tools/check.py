"""Check the model's openings against the facade sheets.

    uv run python -m tools.check <model>

Builds the model, maps every window, shopfront and loggia that lies on a sheet's wall plane onto that sheet,
and slides each one up to +-0.5 m to find where the photo shows a dark opening on a lighter wall.
Writes out/<model>/sheets/<WALL>_check.jpg (+ crops): magenta = modelled, green = best fit in the photo when
it differs by more than 10 cm. Prints the offsets per wall and floor band. Openings hidden by trees or glare
give weak contrast and are left out of the statistics (shown in grey), as are loggias, whose light railings
defeat the dark-box test; check those by eye on the _check images.

The photo is the same one the layout was read from, so this shows consistency, not absolute accuracy.
"""
from __future__ import annotations

import argparse
import json

import numpy as np
from PIL import Image, ImageDraw

from p3d.sheet import draw_grid, to_px
from tools.build import main as build
from tools.common import Model, split_wide

MIN_CONTRAST = 35


def best_shift(I, meta, s0, s1, z0, z1, pad=8, search=0.5):
    t = meta["texel"]
    H, W = I.shape[0] - 1, I.shape[1] - 1

    def mean(x0, y0, x1, y1):
        x0, x1, y0, y1 = max(0, x0), min(W, x1), max(0, y0), min(H, y1)
        if x1 <= x0 or y1 <= y0:
            return np.nan, 0
        n = (x1 - x0) * (y1 - y0)
        return (I[y1, x1] - I[y0, x1] - I[y1, x0] + I[y0, x0]) / n, n

    best = (-1e9, 0.0, 0.0)
    for dz in np.arange(-search, search + 1e-9, t):
        for ds in np.arange(-search, search + 1e-9, t):
            x0, y0 = (int(round(v)) for v in to_px(meta, s0 + ds, z1 + dz))
            x1, y1 = (int(round(v)) for v in to_px(meta, s1 + ds, z0 + dz))
            inner, ni = mean(x0, y0, x1, y1)
            outer, no = mean(x0 - pad, y0 - pad, x1 + pad, y1 + pad)
            if ni == 0 or no <= ni:
                continue
            ring = (outer * no - inner * ni) / (no - ni)
            if ring - inner > best[0]:
                best = (ring - inner, ds, dz)
    return best


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    a = ap.parse_args(argv)
    m = Model(a.model)
    B = build([a.model])
    report = {}
    for name in m.sheets:
        mp = m.out / "sheets" / f"{name}.json"
        if not mp.exists():
            continue
        meta = json.loads(mp.read_text())
        img = np.asarray(Image.open(m.out / "sheets" / f"{name}.png").convert("RGB"))
        g = img.mean(2)
        I = np.pad(g, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
        L, R = np.array(meta["left_xyz"]), np.array(meta["right_xyz"])
        d = (R - L) / np.linalg.norm(R - L)
        n = np.array([d[1], -d[0], 0.0])
        rows, boxes = [], []
        for o in B.openings:
            if o.get("evidence") == "inferred":
                continue
            p0, p1 = np.array(o["p0"]), np.array(o["p1"])
            if abs(np.dot(p0 - L, n)) > 0.6 or abs(np.dot(p1 - L, n)) > 0.6:
                continue
            s0, s1 = sorted([np.dot(p0 - L, d), np.dot(p1 - L, d)])
            z0, z1 = sorted([p0[2], p1[2]])
            if s1 < meta["s0"] or s0 > meta["s0"] + img.shape[1] * meta["texel"]:
                continue
            c, ds, dz = best_shift(I, meta, s0, s1, z0, z1)
            ok = c > MIN_CONTRAST and o["kind"] != "loggia"  # a loggia's light railing defeats the dark-box test
            rows.append((o["kind"], s0, z0, c, ds, dz, ok))
            col = (255, 0, 255, 255) if ok else (150, 150, 150, 255)
            boxes.append((s0, s1, z0, z1, col))
            if ok and max(abs(ds), abs(dz)) > 0.1:
                boxes.append((s0 + ds, s1 + ds, z0 + dz, z1 + dz, (0, 255, 0, 255)))
        if not rows:
            continue
        r = np.array([x[1:6] for x in rows if x[6]], float)
        print(f"{name}: {len(rows)} openings on this wall, {len(r)} clearly visible in the photo")
        if len(r):
            print(f"   along the wall: median {np.median(r[:, 3]):+.3f} m, typical |offset| {np.median(np.abs(r[:, 3])):.3f}, worst {np.abs(r[:, 3]).max():.3f}")
            print(f"   height:         median {np.median(r[:, 4]):+.3f} m, typical |offset| {np.median(np.abs(r[:, 4])):.3f}, worst {np.abs(r[:, 4]).max():.3f}")
            for zb in sorted({round(z, 0) for z in r[:, 1]}):
                k = np.abs(r[:, 1] - zb) < 0.5
                if k.sum() >= 2:
                    print(f"     openings starting near z={zb:4.0f}: n={k.sum():2d}  height offset {np.median(r[k, 4]):+.3f}  along {np.median(r[k, 3]):+.3f}")
            bad = [x for x in rows if x[6] and max(abs(x[4]), abs(x[5])) > 0.15]
            for k, s0, z0, c, ds, dz, _ in bad[:12]:
                print(f"   off by more than 15 cm: {k} at s={s0:.2f} z={z0:.2f}: move {ds:+.2f} along, {dz:+.2f} up")
        report[name] = [dict(zip(["kind", "s0", "z0", "contrast", "ds", "dz", "visible"], map(lambda v: v if isinstance(v, str) else float(v), x))) for x in rows]
        split_wide(draw_grid(img, meta, boxes), m.out / "sheets" / f"{name}_check")
    (m.out / "check.json").write_text(json.dumps(report, indent=0))


if __name__ == "__main__":
    main()
