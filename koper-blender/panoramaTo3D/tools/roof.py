"""Roof sheet: the orthophoto of the building's top, in the building frame, with a metre grid and lidar heights.

    uv run python -m tools.roof <model> [--px 0.05] [--shift DX DY]

The orthophoto is not a true orthophoto: it is rectified on the terrain, so roofs are displaced away from
the image centre by their height (several metres for a 20 m roof is normal). The tool finds that
displacement by matching the photo's edges to the lidar's roof edges and shifts the photo before resampling;
it prints the shift. Parts of the roof at very different heights shift differently: use --shift to sheet
them separately if needed. Writes out/<model>/sheets/ROOF.png + ROOF.json, ROOF_grid.jpg (+ crops) and
ROOF_heights.jpg (lidar height map on the same grid, labelled, for reading levels, plant and parapets).
"""
from __future__ import annotations

import argparse
import json

import cv2
import numpy as np
from PIL import Image, ImageDraw

from tools.common import Model, ground_and_top, split_wide


def lidar_dsm(xy, z, lo, res, shape):
    ij = ((xy - lo) / res).astype(int)
    ok = (ij[:, 0] >= 0) & (ij[:, 1] >= 0) & (ij[:, 0] < shape[1]) & (ij[:, 1] < shape[0])
    dsm = np.full(shape, np.nan)
    order = np.argsort(z[ok])
    dsm[ij[ok][order, 1], ij[ok][order, 0]] = z[ok][order]
    return dsm


def find_shift(m: Model, search=10.0):
    """Shift (dx, dy) in metres that moves the orthophoto onto the lidar roof edges."""
    img, meta = m.job.ortho
    px = meta["pixel_m"]
    L = m.job.lidar
    keep = L["cls"] == 6
    lo = np.array([meta["top_left_e_n"][0] - m.job.origin[0], meta["top_left_e_n"][1] - m.job.origin[1] - img.shape[0] * px])
    dsm = lidar_dsm(L["xyz"][keep, :2], L["xyz"][keep, 2], lo, px, img.shape[:2])[::-1]  # row 0 = north
    ground, _ = ground_and_top(m.job)
    dsm = np.where(np.isnan(dsm), ground, dsm)
    dsm = cv2.morphologyEx(dsm.astype(np.float32), cv2.MORPH_CLOSE, np.ones((3, 3)))
    e_l = np.hypot(cv2.Sobel(dsm, cv2.CV_32F, 1, 0), cv2.Sobel(dsm, cv2.CV_32F, 0, 1))
    e_l = np.clip(e_l / 4.0, 0, 1)  # height jumps of a metre or more
    g = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY).astype(np.float32)
    e_o = np.hypot(cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1))
    e_o = cv2.GaussianBlur(e_o / (e_o.mean() + 1e-6), (0, 0), 1.0)
    r = int(search / px)
    best, arg = -1.0, (0, 0)
    H, W = g.shape
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            a = e_l[max(0, dy):H + min(0, dy), max(0, dx):W + min(0, dx)]
            b = e_o[max(0, -dy):H + min(0, -dy), max(0, -dx):W + min(0, -dx)]
            v = float((a * b).sum() / (a.sum() + 1e-6))
            if v > best:
                best, arg = v, (dx, dy)
    # photo pixel (c + dx, r + dy) shows the roof point at lidar pixel (c, r): photo is displaced by +dx east, -dy north
    return arg[0] * px, -arg[1] * px


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("--px", type=float, default=0.05)
    ap.add_argument("--shift", nargs=2, type=float)
    a = ap.parse_args(argv)
    m = Model(a.model)
    if m.job.ortho is None:
        raise SystemExit("this job has no ortho/ortho.jpg")
    img, meta = m.job.ortho
    shift = tuple(a.shift) if a.shift else find_shift(m)
    print(f"orthophoto displacement of the roof: {shift[0]:+.2f} m east, {shift[1]:+.2f} m north"
          + ("" if a.shift else " (found by matching edges; check that the outline sits on the roof edges)"))
    F = m.frame
    ring = F.to_frame(np.c_[m.job.outline, np.zeros(len(m.job.outline))])[:, :2]
    lo, hi = ring.min(0) - 3, ring.max(0) + 3
    A = np.arange(lo[0], hi[0], a.px) + a.px / 2
    Bv = np.arange(lo[1], hi[1], a.px) + a.px / 2
    aa, bb = np.meshgrid(A, Bv)  # row = b (into the building, so the street facade is at the top), col = a
    xy = F.to_world(np.stack([aa, bb, np.zeros_like(aa)], -1))[..., :2]
    # the photo shows each roof point displaced by `shift`, so look it up there
    c, r = m.job.world_to_ortho_px(xy, shift_xy=(-shift[0], -shift[1]))
    sheet = cv2.remap(img, (c - 0.5).astype(np.float32), (r - 0.5).astype(np.float32), cv2.INTER_CUBIC, borderValue=(0, 0, 0))
    out = m.out / "sheets"
    out.mkdir(exist_ok=True)
    Image.fromarray(sheet).save(out / "ROOF.png")
    info = {"a0": float(lo[0]), "b0": float(lo[1]), "px": a.px, "shift_xy": list(shift), "note": "row = b, column = a"}
    (out / "ROOF.json").write_text(json.dumps(info))
    # lidar heights on the same grid
    P, cls = m.frame_points()
    keep = (cls == 6) & np.all((P[:, :2] >= lo) & (P[:, :2] < hi), axis=1)  # neighbours' points can lie outside
    res = 0.25
    hmap = np.full((int((hi[1] - lo[1]) / res) + 1, int((hi[0] - lo[0]) / res) + 1), np.nan)
    ij = ((P[keep, :2] - lo) / res).astype(int)
    order = np.argsort(P[keep, 2])
    hmap[ij[order, 1], ij[order, 0]] = P[keep, 2][order]
    ground, top = ground_and_top(m.job)
    norm = np.clip((hmap - ground) / (top - ground), 0, 1)
    col = (cv2.applyColorMap((np.nan_to_num(norm) * 255).astype(np.uint8), cv2.COLORMAP_TURBO)[..., ::-1]).copy()
    col[np.isnan(hmap)] = 0
    heights = cv2.resize(col, (sheet.shape[1], sheet.shape[0]), interpolation=cv2.INTER_NEAREST)

    def grid(im_arr, labels=None):
        im = Image.fromarray(im_arr).convert("RGBA")
        ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)
        for v in np.arange(np.ceil(lo[0]), hi[0], 1.0):
            x = (v - lo[0]) / a.px
            major = int(round(v)) % 5 == 0
            d.line([(x, 0), (x, im.height)], fill=(255, 255, 0, 150 if major else 40), width=2 if major else 1)
            if major:
                d.text((x + 3, 2), f"a{int(round(v))}", fill=(255, 255, 0, 255))
        for v in np.arange(np.ceil(lo[1]), hi[1], 1.0):
            y = (v - lo[1]) / a.px
            major = int(round(v)) % 5 == 0
            d.line([(0, y), (im.width, y)], fill=(0, 255, 255, 150 if major else 40), width=2 if major else 1)
            if major:
                d.text((2, y + 2), f"b{int(round(v))}", fill=(0, 255, 255, 255))
        pts = [((p[0] - lo[0]) / a.px, (p[1] - lo[1]) / a.px) for p in ring]
        d.line(pts, fill=(255, 0, 255, 200), width=2)
        for (x, y), t in labels or []:
            d.text((x, y), t, fill=(255, 255, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0, 255))
        return Image.alpha_composite(im, ov).convert("RGB")

    split_wide(grid(sheet), out / "ROOF_grid")
    labels = []
    step = int(4 / res)
    for i in range(step // 2, hmap.shape[0], step):
        for j in range(step // 2, hmap.shape[1], step):
            win = hmap[max(0, i - 2):i + 3, max(0, j - 2):j + 3]
            if np.isfinite(win).sum() > 8:
                labels.append((((j * res) / a.px, (i * res) / a.px), f"{np.nanmedian(win):.1f}"))
    split_wide(grid(heights, labels), out / "ROOF_heights")
    print(f"wrote {out / 'ROOF_grid.jpg'} and ROOF_heights.jpg ({sheet.shape[1]}x{sheet.shape[0]} px, {a.px} m per pixel); "
          "magenta = cadastral outline")


if __name__ == "__main__":
    main()
