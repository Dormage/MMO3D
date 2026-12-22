"""Facade sheets: rectified wall images with a metre grid, for reading and for checking a layout."""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw

from .data import Job
from .frame import Frame
from .rectify import rectify_best


def sheet(job: Job, frame: Frame, p0_ab, p1_ab, z0=1.5, z1=24.0, texel=0.025, margin=2.0, max_panos=6, only=None):
    """Rectified image of the wall p0->p1 (left to right seen from outside) with `margin` metres either side.

    Returns (image, s_of_x, z_of_y) helpers: s is metres from p0 along the wall.
    """
    p0, p1 = np.asarray(p0_ab, float), np.asarray(p1_ab, float)
    d = (p1 - p0) / np.linalg.norm(p1 - p0)
    q0, q1 = p0 - margin * d, p1 + margin * d
    img, used, best = rectify_best(job, frame, q0, q1, z0, z1, texel, max_panos, only)
    return img, {"s0": -margin, "z1": z1, "texel": texel, "length": float(np.linalg.norm(p1 - p0)), "panos": used,
                 "left_ab": p0.tolist(), "right_ab": p1.tolist(),
                 "left_xyz": frame.to_world([*p0, 0.0]).tolist(), "right_xyz": frame.to_world([*p1, 0.0]).tolist()}


def to_px(meta, s, z):
    return (s - meta["s0"]) / meta["texel"], (meta["z1"] - z) / meta["texel"]


def draw_grid(img: np.ndarray, meta: dict, boxes: list | None = None) -> Image.Image:
    im = Image.fromarray(img).convert("RGBA")
    ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
    dr = ImageDraw.Draw(ov)
    h, w = img.shape[:2]
    t = meta["texel"]
    s_lo, s_hi = meta["s0"], meta["s0"] + w * t
    z_hi, z_lo = meta["z1"], meta["z1"] - h * t
    for s in np.arange(np.ceil(s_lo), s_hi, 1.0):
        x = (s - s_lo) / t
        major = int(round(s)) % 5 == 0
        dr.line([(x, 0), (x, h)], fill=(255, 255, 0, 150 if major else 45), width=2 if major else 1)
        if major:
            dr.text((x + 3, 2), f"{int(round(s))}", fill=(255, 255, 0, 255))
            dr.text((x + 3, h - 14), f"{int(round(s))}", fill=(255, 255, 0, 255))
    for z in np.arange(np.ceil(z_lo), z_hi, 1.0):
        y = (z_hi - z) / t
        major = int(round(z)) % 5 == 0
        dr.line([(0, y), (w, y)], fill=(0, 255, 255, 150 if major else 45), width=2 if major else 1)
        dr.text((2, y + 1), f"{int(round(z))}", fill=(0, 255, 255, 255))
        dr.text((w - 18, y + 1), f"{int(round(z))}", fill=(0, 255, 255, 255))
    for bx in boxes or []:
        s0, s1, zb, zt = bx[:4]
        col = bx[4] if len(bx) > 4 else (255, 0, 255, 255)
        x0, y0 = to_px(meta, s0, zt)
        x1, y1 = to_px(meta, s1, zb)
        dr.rectangle([x0, y0, x1, y1], outline=col, width=2)
    return Image.alpha_composite(im, ov).convert("RGB")
