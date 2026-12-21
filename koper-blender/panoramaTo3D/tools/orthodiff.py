"""Measured check of a ground model against the orthophoto: where markings and grass differ.

    uv run python -m tools.orthodiff <model>      (after tools.renderarea, which writes renders/top.png)

Segments white paint and green vegetation in the orthophoto and in the top-down render of the model, and
writes out/<model>/orthodiff_{markings,grass}.jpg: red = in the photo but not in the model, blue = in the
model but not in the photo, white = both. Prints the overlap (IoU). Shadows and tree crowns in the
orthophoto give false red/blue; everything else red or blue is a modelling error to look at.
"""
from __future__ import annotations

import argparse
import importlib

import cv2
import numpy as np
from PIL import Image

from p3d.area import Area
from tools.common import ROOT
from tools.groundsheets import ortho_tile


def masks(img):
    g = img.astype(np.float32).mean(2)
    sat = cv2.cvtColor(img, cv2.COLOR_RGB2HSV)[..., 1].astype(np.float32)
    bg = cv2.medianBlur(g.astype(np.uint8), 41).astype(np.float32)
    white = ((g - bg) > 30) & (sat < 70) & (g > 120)
    green = (img[..., 1].astype(np.float32) - (img[..., 0].astype(np.float32) + img[..., 2]) / 2) > 6
    return white, green


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    a = ap.parse_args(argv)
    mod = importlib.import_module(f"models.{a.model}")
    area = Area(ROOT / mod.AREA)
    A0, A1, B0, B1 = mod.EXTENT
    o = ortho_tile(area, mod.FRAME, A0, A1, B0, B1, 0.05)
    r = np.asarray(Image.open(ROOT / "out" / a.model / "renders" / "top.png").convert("RGB").resize((o.shape[1], o.shape[0])))
    for name, x, y in zip(("markings", "grass"), masks(o), masks(r)):
        im = np.zeros((*x.shape, 3), np.uint8)
        im[x & ~y], im[y & ~x], im[x & y] = (255, 60, 60), (60, 120, 255), (230, 230, 230)
        Image.fromarray((o * 0.35 + im * 0.65).astype(np.uint8)).save(ROOT / "out" / a.model / f"orthodiff_{name}.jpg", quality=88)
        print(f"{name}: IoU {(x & y).sum() / max(1, (x | y).sum()):.2f}  (photo {x.sum()} px, model {y.sum()} px)")


if __name__ == "__main__":
    main()
