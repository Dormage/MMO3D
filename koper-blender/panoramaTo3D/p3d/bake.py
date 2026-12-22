"""Baked surface textures: one unique, non-repeating texture per surface, blended from several materials.

Real ground is not one material per polygon: a lawn has lush and dry grass, bare and worn spots, needle
litter under the pines; asphalt has wheel tracks, patches, stains. A bake mixes base materials (generated,
tileable, with height fields) using weight fields that you describe per surface: smooth world-space noise,
distance to features (kerbs, paths, tree trunks), and shapes. The result is one image over the surface's
extent (default 3 cm per pixel) with a blended height field, so normal and roughness maps follow the mix.

    recipe = [Layer("grass", tx.turf(...), 2.0, 1.0),                      # base, weight everywhere
              Layer("grass_dry", tx.turf(...), 2.0, lambda f: f.noise(6, 0) > 0.6 soft ...)]
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import cv2
import numpy as np
from PIL import Image
from shapely.geometry import Polygon

from .textures import _img


@dataclass
class Layer:
    name: str
    texture: Image.Image  # tileable, ideally with info["height"]
    tile_m: float  # size of one texture tile on the ground
    weight: float | Callable  # constant, or f(fields) -> array of weights (>= 0)


class Fields:
    """What weight functions can use, all as arrays over the bake grid (metres in the model frame)."""

    def __init__(self, A, B, X, Y, px, seed, frame=None, x0=0.0, y1=0.0):
        self.a, self.b, self.x, self.y, self.px, self.seed = A, B, X, Y, px, seed
        self.frame, self.x0, self.y1 = frame, x0, y1
        self._cache = {}

    def noise(self, scale_m, seed=0, octaves=3):
        """Smooth noise in 0..1 with features about scale_m across, fixed in the world (repeatable)."""
        key = ("n", scale_m, seed, octaves)
        if key not in self._cache:
            out = np.zeros_like(self.x)
            amp, total = 1.0, 0.0
            for o in range(octaves):
                s = scale_m / 2 ** o
                rng = np.random.default_rng(self.seed * 1000 + seed * 10 + o)
                x0, y0 = np.floor(self.x.min() / s) - 2, np.floor(self.y.min() / s) - 2
                gw, gh = int((self.x.max() - self.x.min()) / s) + 5, int((self.y.max() - self.y.min()) / s) + 5
                g = rng.random((gh, gw)).astype(np.float32)
                u = ((self.x / s) - x0).astype(np.float32)
                v = ((self.y / s) - y0).astype(np.float32)
                out += amp * cv2.remap(g, u, v, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
                total += amp
                amp *= 0.5
            out = out / total
            out = (out - out.mean()) / (out.std() + 1e-6) * 0.18 + 0.5
            self._cache[key] = np.clip(out, 0, 1)
        return self._cache[key]

    def _px(self, coords_ab):
        c = np.asarray(coords_ab, float)
        xy = self.frame.to_world(np.c_[c[:, :2], np.zeros(len(c))])[:, :2]
        col = (xy[:, 0] - self.x0) / self.px - 0.5
        row = (self.y1 - xy[:, 1]) / self.px - 0.5
        return np.round(np.c_[col, row] * 4).astype(np.int32)  # 2 bits of sub-pixel precision for cv2

    def dist(self, geom_ab):
        """Distance in metres to a shapely geometry in the model frame (lines, polygons, points); 0 inside polygons."""
        key = ("d", geom_ab.wkb)
        if key not in self._cache:
            H, W = self.a.shape
            mask = np.zeros((H, W), np.uint8)
            for p in getattr(geom_ab, "geoms", [geom_ab]):
                if p.is_empty:
                    continue
                if p.geom_type == "Polygon":
                    cv2.fillPoly(mask, [self._px(p.exterior.coords)], 1, lineType=cv2.LINE_8, shift=2)
                    for h in p.interiors:
                        cv2.fillPoly(mask, [self._px(h.coords)], 0, shift=2)
                elif p.geom_type in ("LineString", "LinearRing"):
                    cv2.polylines(mask, [self._px(p.coords)], False, 1, thickness=1, shift=2)
                elif p.geom_type == "Point":
                    q = self._px([p.coords[0]])[0]
                    cv2.circle(mask, (int(q[0]), int(q[1])), 4, 1, -1, shift=2)
                else:
                    for sub in getattr(p, "geoms", []):
                        mask = np.maximum(mask, (self.dist(sub) == 0).astype(np.uint8))
            d = cv2.distanceTransform((1 - mask).astype(np.uint8), cv2.DIST_L2, 5) * self.px
            self._cache[key] = d
        return self._cache[key]

    @staticmethod
    def soft(v, lo, hi):
        """0 below lo, 1 above hi, smooth in between."""
        t = np.clip((v - lo) / (hi - lo + 1e-9), 0, 1)
        return t * t * (3 - 2 * t)


def _sample(tex: Image.Image, X, Y, tile_m):
    t = np.asarray(tex.convert("RGB"), np.float32)
    h = tex.info.get("height")
    n = t.shape[1]
    u = (np.mod(X / tile_m, 1.0) * t.shape[1]).astype(np.float32)
    v = (np.mod(-Y / tile_m, 1.0) * t.shape[0]).astype(np.float32)
    rgb = cv2.remap(t, u, v, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    hh = cv2.remap(np.asarray(h, np.float32), u, v, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP) if h is not None else np.full(X.shape, 0.5, np.float32)
    return rgb, hh, tex.info.get("relief", 0.0)


def bake(frame, region_ab: Polygon, layers: list[Layer], px=0.03, seed=0, max_px=4096, decals=(), cracks=()):
    """Bake the layers over the region's bounding box (axis-aligned in the local x, y frame).

    Returns (image with info height/relief, (x0, y0, width_m, height_m)) for planar UVs.
    """
    ring = np.array(region_ab.exterior.coords)
    xy = frame.to_world(np.c_[ring, np.zeros(len(ring))])[:, :2]
    x0, y0 = xy.min(0) - 0.5
    x1, y1 = xy.max(0) + 0.5
    px = max(px, (x1 - x0) / max_px, (y1 - y0) / max_px)
    W, H = int(np.ceil((x1 - x0) / px)), int(np.ceil((y1 - y0) / px))
    X, Y = np.meshgrid(x0 + (np.arange(W) + 0.5) * px, y1 - (np.arange(H) + 0.5) * px)  # row 0 = north
    AB = frame.to_frame(np.stack([X, Y, np.zeros_like(X)], -1))
    F = Fields(AB[..., 0], AB[..., 1], X, Y, px, seed, frame, x0, y1)
    acc, hacc, wsum, rel = np.zeros((H, W, 3), np.float32), np.zeros((H, W), np.float32), np.zeros((H, W), np.float32), 0.0
    for L in layers:
        rel = max(rel, L.texture.info.get("relief", 0.0) if L.texture is not None else 0.0)
    for L in layers:
        w = np.full((H, W), float(L.weight), np.float32) if not callable(L.weight) else np.asarray(L.weight(F), np.float32)
        if w.max() <= 0:
            continue
        rgb, hh, r = _sample(L.texture, X, Y, L.tile_m)
        acc += rgb * w[..., None]
        hacc += hh * r * w
        wsum += w
    wsum = np.maximum(wsum, 1e-6)
    albedo = acc / wsum[..., None]
    height = hacc / wsum
    # decals painted on top: (image RGBA with info height, centre_ab, size_m, rotation_deg)
    for img, c_ab, size, rot in decals:
        c = frame.to_world(np.array([*c_ab, 0.0]))[:2]
        ang = np.radians(rot) + np.arctan2(frame.u[1], frame.u[0])
        dx, dy = X - c[0], Y - c[1]
        lu = (np.cos(ang) * dx + np.sin(ang) * dy) / size + 0.5
        lv = 0.5 - (-np.sin(ang) * dx + np.cos(ang) * dy) / size
        k = (lu >= 0) & (lu < 1) & (lv >= 0) & (lv < 1)
        if not k.any():
            continue
        t = np.asarray(img.convert("RGBA"), np.float32)
        u = (lu * t.shape[1]).astype(np.float32)
        v = (lv * t.shape[0]).astype(np.float32)
        smp = cv2.remap(t, u, v, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        al = (smp[..., 3:] / 255.0) * k[..., None]
        albedo = albedo * (1 - al) + smp[..., :3] * al
        dh = img.info.get("height")
        if dh is not None:
            hs = cv2.remap(np.asarray(dh, np.float32), u, v, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
            height = height * (1 - al[..., 0]) + (hs * img.info.get("relief", 0.005) - 0.004) * al[..., 0]
    # cracks: thin dark lines given as shapely lines in the model frame
    for line, width, darkness in cracks:
        d = F.dist(line)
        m = np.clip(1 - d / max(width, px), 0, 1) * darkness
        albedo = albedo * (1 - 0.65 * m[..., None])
        height = height - 0.004 * m
    height = height - height.min()
    rel = max(float(height.max()), 1e-4)
    im = _img(albedo, relief=rel, height=height / rel)
    return im, (float(x0), float(y0), float(W * px), float(H * px))
