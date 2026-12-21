"""Lane arrows fitted to the paint of the panorama ground view, as clean stencil shapes.

    uv run python -m tools.arrowfit [model] [--dry]

Hand-traced arrow outlines came out as zigzags (the turn branch, its head and the shaft traced vertex by vertex).
Real arrows are stencils: every straight+turn arrow of an area is the same shape, only placed (tip, direction,
length, turn side). So the shape is fitted ONCE to all of them together (p3d.paint.turn_arrow_polygon: head, shaft,
the diagonal band from the tail and its turn head, the elongated Slovenian arrow), and each arrow's placement on
its own paint; straight arrows get head / shaft sizes the same way. Paint is the white top-hat of the ground view
(as in tools.markseg); the score is the IoU of the stencil with the paint in a box around the arrow. An arrow whose
paint fits a turn branch on the other side, or none, gets that kind instead of the one written.

Writes the outlines (type polygon, the fitted parameters under "arrow") into the model's markings layer and a
review sheet out/layers_d_review/arrows/arrowfit.jpg (paint | stencil per arrow).
"""
from __future__ import annotations

import argparse
from pathlib import Path
import importlib
import json

import cv2
import numpy as np
from PIL import Image, ImageDraw
from scipy.optimize import minimize

from p3d.paint import TURN_ARROW_SHAPE, straight_arrow_polygon, turn_arrow_polygon
from tools.common import ROOT

PX = 0.025
Image.MAX_IMAGE_PIXELS = None


def paint_mask(rgb):
    """White paint: brighter than the local median of the road (3 m, wider than any head) after smoothing the asphalt grain, and grey.
    (A morphological opening is a lower envelope on grainy asphalt and marks the whole road.)"""
    L = cv2.GaussianBlur(cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)[..., 0], (5, 5), 0)
    sat = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)[..., 1].astype(np.float32)
    sm = cv2.resize(L, (L.shape[1] // 3, L.shape[0] // 3), interpolation=cv2.INTER_AREA)
    bg = cv2.resize(cv2.medianBlur(sm, 41), (L.shape[1], L.shape[0]), interpolation=cv2.INTER_LINEAR).astype(np.float32)  # 3 m
    L = L.astype(np.float32)
    m = ((L - bg > 16) & (L > 1.09 * bg) & (sat < 95)).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    return m.astype(np.float32)


class Crop:
    def __init__(self, gv, a0, b0, centre, half=4.5):
        self.x0 = int((centre[0] - half - a0) / PX)
        self.y0 = int((centre[1] - half - b0) / PX)
        n = int(2 * half / PX)
        self.rgb = np.asarray(gv.crop((self.x0, self.y0, self.x0 + n, self.y0 + n)).convert("RGB"))
        self.paint = paint_mask(self.rgb)
        self.a0, self.b0 = a0, b0

    def raster(self, poly):
        m = np.zeros(self.paint.shape, np.uint8)
        for p in getattr(poly, "geoms", [poly]):
            q = (np.asarray(p.exterior.coords) - [self.a0, self.b0]) / PX - [self.x0 + 0.5, self.y0 + 0.5]
            cv2.fillPoly(m, [np.round(q * 4).astype(np.int32)], 1, shift=2)
        return m.astype(np.float32)

    def iou(self, poly, near):
        m = self.raster(poly)
        p = self.paint * near
        inter = (m * p).sum()
        return inter / max(m.sum() + p.sum() - inter, 1.0)


def place_vec(tip, ang, L):
    return np.r_[tip, ang, L]


def poly_of(kind, x, shape):
    tip, ang, L = x[:2], x[2], x[3]
    d = np.array([np.cos(ang), np.sin(ang)])
    if kind == "straight":
        return straight_arrow_polygon(tip, d, L, shape)
    side = kind.split("_")[1]
    return turn_arrow_polygon(tip, d, L, side, shape)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("model", help="ground model (models/<model>.py); its LAYERS/markings.json")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args(argv)
    mod = importlib.import_module(f"models.{a.model}")
    A0, A1, B0, B1 = mod.EXTENT
    a0, b0 = A0 - 5, B0 - 5
    path = mod.LAYERS / "markings.json"
    M = json.loads(path.read_text())
    gv = Image.open(ROOT / "out" / "groundview" / mod.AREA.split("/")[-1] / "edit" / "groundview.jpg")
    arrows = []
    for m in M["markings"]:
        if m.get("meaning") != "arrow":
            continue
        ar = m.get("arrow")
        if not ar and m.get("outline") and len(m["outline"]) >= 3:
            # traced paint without parameters (tools.markseg): axis and length from its rectangle; which end is the
            # tip is decided by the fit (both are tried)
            (cx, cy), (w, h), ang = cv2.minAreaRect(np.asarray(m["outline"], np.float32))
            L = max(w, h)
            t = np.radians(ang if w >= h else ang + 90)
            d = np.array([np.cos(t), np.sin(t)])
            ar = {"tip": (np.array([cx, cy]) + d * L / 2).tolist(), "direction": d.tolist(), "length": float(L),
                  "both_ends": True}
        if ar and float(ar.get("length", 0)) > 3:
            arrows.append((m, ar))
    if not arrows:
        print("no lane arrows in the markings layer: nothing to fit")
        return
    items = []
    for m, ar in arrows:
        d = np.asarray(ar["direction"], float)
        tip = np.asarray(ar["tip"], float)
        L = float(ar["length"])
        crop = Crop(gv, a0, b0, tip - d * L / 2)
        # paint near the arrow only (not the neighbouring lane's arrow or lines): a box around its axis
        nb = np.zeros(crop.paint.shape, np.float32)
        nrm = np.array([-d[1], d[0]])
        box = [tip + d * 0.4 + nrm * 1.5, tip + d * 0.4 - nrm * 1.5, tip - d * (L + 0.5) - nrm * 1.5, tip - d * (L + 0.5) + nrm * 1.5]
        q = (np.asarray(box) - [a0, b0]) / PX - [crop.x0, crop.y0]
        cv2.fillPoly(nb, [np.round(q).astype(np.int32)], 1)
        kind = m.get("arrow_kind") or ar.get("kind", "straight")
        it = {"m": m, "crop": crop, "near": nb, "kind": kind, "x": place_vec(tip, np.arctan2(d[1], d[0]), L)}
        if ar.get("both_ends"):
            it["alt"] = place_vec(tip - d * L, np.arctan2(-d[1], -d[0]), L)
        items.append(it)

    shape = dict(TURN_ARROW_SHAPE)
    keys = list(shape)

    def total(sv, kinds=None):
        sh = dict(zip(keys, sv))
        return -np.mean([it["crop"].iou(poly_of(kinds[i] if kinds else it["kind"], it["x"], sh), it["near"])
                         for i, it in enumerate(items)])

    for rnd in range(3):
        # each arrow's placement (and its kind: which side the branch is, if any)
        for it in items:
            best = None
            starts = [it["x"]] + ([it.pop("alt")] if "alt" in it else [])
            for kind, x0 in [(k, x) for x in starts for k in ("straight", "straight_right", "straight_left")]:
                f = lambda x: -it["crop"].iou(poly_of(kind, x, shape), it["near"])
                simplex = np.vstack([x0] + [x0 + np.eye(4)[i] * s for i, s in enumerate((0.15, 0.15, 0.03, 0.3))])
                r = minimize(f, x0, method="Nelder-Mead",
                             options={"initial_simplex": simplex, "xatol": 0.005, "fatol": 1e-4, "maxiter": 400})
                if best is None or r.fun < best[0] - 0.01:  # (straight first: a branch must earn its place)
                    best = (r.fun, kind, r.x)
            it["iou"], it["kind"], it["x"] = -best[0], best[1], best[2]
        # the shared stencil
        r = minimize(total, np.array([shape[k] for k in keys]), method="Nelder-Mead",
                     options={"xatol": 0.005, "fatol": 1e-4, "maxiter": 1500})
        shape = dict(zip(keys, np.round(r.x, 3)))
        print(f"round {rnd}: mean IoU {-r.fun:.3f}")

    sheet = []
    for it in items:
        m, x = it["m"], it["x"]
        poly = poly_of(it["kind"], x, shape)
        it["iou"] = it["crop"].iou(poly, it["near"])
        d = [round(float(np.cos(x[2])), 4), round(float(np.sin(x[2])), 4)]
        print(f"{m['id']:18s} {m.get('arrow_kind')} -> {it['kind']:15s} IoU {it['iou']:.2f} L {x[3]:.2f}")
        m["outline"] = np.round(np.asarray(poly.exterior.coords), 3).tolist()
        m.pop("holes", None)
        m["arrow"] = {"tip": np.round(x[:2], 3).tolist(), "direction": d, "length": round(float(x[3]), 3),
                      "kind": it["kind"], "stencil": {k: round(float(v), 3) for k, v in shape.items()},
                      "fit_iou": round(float(it["iou"]), 3)}
        m["arrow_kind"] = it["kind"]
        m["evidence"] = ("tools.arrowfit: one stencil fitted to all lane arrows on the panorama ground view paint, "
                         "placed per arrow (IoU %.2f)" % it["iou"])
        m.pop("note", None)
        m.pop("stage1", None)
        vis = it["crop"].rgb.copy()
        pm = it["crop"].paint * it["near"] > 0
        vis[pm] = (vis[pm] * 0.4 + np.array([255, 0, 200]) * 0.6).astype(np.uint8)
        im = Image.fromarray(vis)
        dr = ImageDraw.Draw(im)
        q = (np.asarray(poly.exterior.coords) - [a0, b0]) / PX - [it["crop"].x0, it["crop"].y0]
        dr.line([tuple(p) for p in q], fill=(0, 255, 0), width=2)
        dr.text((4, 4), f"{m['id']} {it['kind']} {it['iou']:.2f}", fill=(255, 255, 0))
        sheet.append(im.resize((300, 300)))
    S = Image.new("RGB", (900, 300 * ((len(sheet) + 2) // 3)))
    for i, t in enumerate(sheet):
        S.paste(t, ((i % 3) * 300, (i // 3) * 300))
    out = ROOT / "out" / f"{Path(mod.LAYERS).name}_review" / "arrows"  # nw-street D: out/layers_d_review
    out.mkdir(parents=True, exist_ok=True)
    S.save(out / "arrowfit.jpg", quality=90)
    print("stencil", {k: round(float(v), 3) for k, v in shape.items()})
    if not a.dry:
        path.write_text(json.dumps(M, indent=1, ensure_ascii=False))
        print("wrote", path)


if __name__ == "__main__":
    main()
