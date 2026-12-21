"""Perspective views of each ground tile from panoramas a bit further away, with the ground grid drawn in.

    uv run python -m tools.contextviews <model> [--only T11] [--features]

The ground mosaic (tools.groundsheets) stitches many panoramas flat onto the terrain: sharp, but seams,
smeared cars and pose errors make it hard to read. These views are plain photos instead: for each tile up to
four panoramas 8-45 m away, from different directions and not through a building, looking at the tile.
On the photo: the tile outline (yellow), a ground grid every 5 m with a/b labels (cyan), the build extent
(orange), and with --features the model's FEATURES (red kerbs, white markings, surface outlines green).
Read what is where in the photo, then measure it on the ortho/candidates. Output: sheets/<tile>_views.jpg.
"""
from __future__ import annotations

import argparse
import json

import cv2
import numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import LineString

from tools.groundsheets import building_mask, load
from tools.render import photo_crop

W, H, FOV = 960, 640, 75.0


def project_fn(eye, target, fov=FOV, w=W, h=H):
    fwd = target - eye
    fwd /= np.linalg.norm(fwd)
    right = np.cross(fwd, [0, 0, 1.0])
    right /= np.linalg.norm(right)
    up = np.cross(right, fwd)
    f = (w / 2) / np.tan(np.radians(fov) / 2)

    def P(pts):
        d = np.asarray(pts, float) - eye
        z = d @ fwd
        x, y = d @ right, d @ up
        ok = z > 0.5
        return np.c_[w / 2 + f * x / np.maximum(z, 1e-3), h / 2 - f * y / np.maximum(z, 1e-3)], ok
    return P


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("--only")
    ap.add_argument("--features", action="store_true")
    a = ap.parse_args(argv)
    mod, area, out = load(a.model)
    F = mod.FRAME
    T = area.terrain
    tiles = json.loads((out / "tiles.json").read_text())
    mask, mlo, mres = building_mask(area)

    def blocked(p, q):
        for f in np.linspace(0.1, 0.9, 17):
            x = p[:2] + f * (q[:2] - p[:2])
            ij = ((x - mlo) / mres).astype(int)
            if 0 <= ij[0] < mask.shape[1] and 0 <= ij[1] < mask.shape[0] and mask[ij[1], ij[0]]:
                return True
        return False

    def W3(ab_list):
        ab = np.asarray(ab_list, float)
        xy = F.to_world(np.c_[ab, np.zeros(len(ab))])[:, :2]
        return np.c_[xy, T(xy) + 0.03]

    def polyline(d, P, ab_list, fill, width, step=0.5):
        L = LineString(ab_list)
        if L.length == 0:
            return
        s = np.arange(0, L.length + step, step)
        pts = W3([L.interpolate(v).coords[0] for v in s])
        uv, ok = P(pts)
        for i in range(len(uv) - 1):
            if ok[i] and ok[i + 1]:
                d.line([tuple(uv[i]), tuple(uv[i + 1])], fill=fill, width=width)

    for name, a0, a1, b0, b1 in tiles:
        if a.only and name != a.only:
            continue
        centre_ab = [(a0 + a1) / 2, (b0 + b1) / 2]
        c = W3([centre_ab])[0]
        cands = []
        for p in area.panos.values():
            d = np.linalg.norm(p.centre[:2] - c[:2])
            if 8 <= d <= 45 and not blocked(p.centre, c):
                cands.append((d, p))
        # pick up to four from different directions, preferring 12-30 m
        cands.sort(key=lambda t: abs(t[0] - 20))
        picked, dirs = [], []
        for d, p in cands:
            ang = np.arctan2(*(p.centre[:2] - c[:2])[::-1])
            if all(abs((ang - q + np.pi) % (2 * np.pi) - np.pi) > np.radians(50) for q in dirs):
                picked.append((d, p))
                dirs.append(ang)
            if len(picked) == 4:
                break
        if not picked:
            print(f"{name}: no panorama sees it from 8-45 m")
            continue
        views = []
        for d, p in picked:
            eye = p.centre
            target = c + np.array([0, 0, 0.0])
            img = Image.fromarray(photo_crop(p, eye, target, FOV, W, H))
            P = project_fn(eye, target)
            dr = ImageDraw.Draw(img, "RGBA")
            for v in np.arange(np.floor((a0 - 10) / 5) * 5, a1 + 10.1, 5.0):
                polyline(dr, P, [(v, b0 - 10), (v, b1 + 10)], (0, 255, 255, 110), 1)
            for v in np.arange(np.floor((b0 - 10) / 5) * 5, b1 + 10.1, 5.0):
                polyline(dr, P, [(a0 - 10, v), (a1 + 10, v)], (0, 255, 255, 110), 1)
            for va in np.arange(np.ceil(a0 / 5) * 5, a1 + 0.1, 5.0):
                for vb in np.arange(np.ceil(b0 / 5) * 5, b1 + 0.1, 5.0):
                    uv, ok = P(W3([(va, vb)]))
                    if ok[0] and 0 < uv[0, 0] < W and 0 < uv[0, 1] < H:
                        dr.text(tuple(uv[0] + 2), f"{va:.0f},{vb:.0f}", fill=(0, 255, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0, 255))
            E0, E1, G0, G1 = mod.EXTENT
            polyline(dr, P, [(E0, G0), (E1, G0), (E1, G1), (E0, G1), (E0, G0)], (255, 150, 0, 255), 2)
            polyline(dr, P, [(a0, b0), (a1, b0), (a1, b1), (a0, b1), (a0, b0)], (255, 230, 0, 255), 3)
            if a.features:
                from p3d.groundgen import shape
                for s in mod.FEATURES.get("surfaces", []):
                    g = shape(s)
                    for poly in getattr(g, "geoms", [g]):
                        polyline(dr, P, list(poly.exterior.coords), (60, 255, 60, 200), 2, step=0.3)
                for k in mod.FEATURES.get("kerbs", []):
                    polyline(dr, P, k["line"], (255, 40, 40, 255), 2, step=0.3)
                for m in mod.FEATURES.get("markings", []):
                    if "line" in m:
                        polyline(dr, P, m["line"], (255, 255, 255, 230), 2, step=0.3)
            dr.text((8, 8), f"{name}  from {p.pano_id[:6]}, {d:.0f} m", fill=(255, 255, 0, 255), stroke_width=2, stroke_fill=(0, 0, 0, 255))
            views.append(img)
        sheet = Image.new("RGB", (W * 2 + 8, H * ((len(views) + 1) // 2) + 8 * ((len(views) - 1) // 2)), "black")
        for i, v in enumerate(views):
            sheet.paste(v, ((i % 2) * (W + 8), (i // 2) * (H + 8)))
        sheet.save(out / f"{name}_views{'_features' if a.features else ''}.jpg", quality=88)
        print(f"{name}: {len(views)} views from {', '.join(f'{d:.0f} m' for d, _ in picked)}")


if __name__ == "__main__":
    main()
