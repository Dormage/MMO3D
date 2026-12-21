"""Facade materials with more of the look of a real, lived-in building: uneven render with faint soiling, run-off
streak decals under sills, dark loggia glazing, frosted grey balcony panels, roller blinds and shopfronts with an
interior and reflections. Everything is generated (no photo pixels); colours are daylight colours read on the
facade sheets. Built on the helpers in p3d/textures.py, which stays unchanged.
"""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageFilter

from .textures import _img, _periodic_noise, _slats


def _blur(a: np.ndarray, r: float) -> np.ndarray:
    lo, hi = float(a.min()), float(a.max())
    u8 = ((a - lo) / (hi - lo + 1e-9) * 255).astype(np.uint8)
    return np.asarray(Image.fromarray(u8).filter(ImageFilter.GaussianBlur(r)), float) / 255 * (hi - lo) + lo


def _blur_rgb(a: np.ndarray, r: float) -> np.ndarray:
    return np.asarray(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r)), float)


def render_plaster(base, n=512, mottle=0.025, streak=0.018, fine=0.012, seed=0) -> Image.Image:
    """Painted render seen from the street: large soft tone patches (repairs, uneven drying), faint vertical
    run-off streaks, trowel grain. Tiles in both directions; use a large tile (5-6 m) so it does not repeat visibly."""
    rng = np.random.default_rng(seed)
    big = _periodic_noise(n, 2.2, seed)                     # broad patches
    mid = _periodic_noise(n, 1.5, seed + 1)
    x = _periodic_noise(n, 1.1, seed + 2)                   # streaks: noise smeared downwards, thin across
    s = sum(np.roll(x, k, axis=0) for k in range(0, n // 4, 3)) / len(range(0, n // 4, 3))
    s = s / (s.std() + 1e-9)
    v = 1 + mottle * big + 0.4 * mottle * mid - streak * np.clip(s, 0, None) + fine * rng.normal(size=(n, n))
    a = np.asarray(base, float)[None, None, :] * v[..., None]
    a[..., 2] *= 1 - 0.25 * mottle * np.clip(-big, 0, None)  # darker patches are a little warmer (dirt)
    h = 0.5 + 0.15 * mid + 0.35 * rng.random((n, n))
    return _img(a, relief=0.0015, height=h)


def streak_decal(w=384, h=256, dirt=(88, 84, 78), strength=0.34, seed=0) -> Image.Image:
    """RGBA run-off below a sill or slab edge: strongest at the top, fading downwards in uneven drips.
    uv "fit": the whole image spans one decal quad (top row = the sill)."""
    rng = np.random.default_rng(seed)
    x = np.linspace(0, 1, w)
    cols = np.zeros(w)
    for _ in range(24):  # drips of different length and width, wrapping round (decals take random slices)
        c, wd, ln = rng.uniform(0, 1), rng.uniform(0.004, 0.02), rng.uniform(0.15, 1.0)
        dx = (x - c + 0.5) % 1.0 - 0.5
        cols = np.maximum(cols, ln * np.exp(-(dx / wd) ** 2))
    y = np.linspace(0, 1, h)[:, None]
    length = 0.15 + 0.85 * cols[None, :]
    fade = np.clip(1 - y / np.maximum(length, 1e-3), 0, 1) ** 1.6
    band = np.clip(1 - y / 0.12, 0, 1) ** 2 * 0.5  # an even grey line right under the sill
    alpha = strength * np.clip(0.55 * fade + band, 0, 1)
    alpha *= 1 + 0.25 * rng.normal(size=(h, w)).clip(-1.5, 1.5) * 0.4
    rgb = np.broadcast_to(np.asarray(dirt, float), (h, w, 3))
    return Image.fromarray(np.dstack([rgb, np.clip(alpha, 0, 1) * 255]).astype(np.uint8), "RGBA")


def rail_panel(n=256, base=(176, 178, 176), alpha=0.86, panel=0.5, seed=0) -> Image.Image:
    """Frosted / satin grey balcony panel (RGBA) on a steel frame: posts at the panel joints, a handrail along
    the top, a darker rail at the slab edge, faint horizontal brushing and a light-to-dark vertical gradient.
    uv "tile_u": one tile per `1/panel` panels along the balcony, stretched over its height."""
    rng = np.random.default_rng(seed)
    y = np.linspace(0, 1, n)[:, None]
    rows = 1 + 0.03 * np.repeat(rng.normal(size=(n // 4, 1)), 4, axis=0)  # horizontal brushing in bands
    v = (1.05 - 0.15 * y) * rows
    rgb = np.broadcast_to(np.asarray(base, float)[None, None, :] * v[..., None], (n, n, 3)).copy()
    a = np.full((n, n), alpha) * (0.95 + 0.08 * y)
    yy, xx = np.mgrid[0:n, 0:n]
    holes = ((xx % 4) < 2) & (((yy + 2 * (xx // 4 % 2)) % 4) < 2)  # perforation, finer than a pixel at street distance
    rgb[holes] *= 0.85
    a[holes] *= 0.85
    steel = np.asarray(base, float) * 0.55
    rgb[: int(n * 0.05)] = steel * 1.1          # handrail
    a[: int(n * 0.05)] = 1.0
    rgb[int(n * 0.9):] = np.asarray(base, float) * 0.7  # panel shoe on the slab edge
    a[int(n * 0.9):] = 1.0
    step = int(n * panel)
    for x0 in range(0, n, step):
        rgb[:, x0:x0 + 3] = steel
        a[:, x0:x0 + 3] = 1.0
    im = Image.fromarray(np.dstack([rgb, a * 255]).clip(0, 255).astype(np.uint8), "RGBA")
    hgt = np.full((n, n), 0.5)
    hgt[: int(n * 0.05)] = 1.0
    for x0 in range(0, n, step):
        hgt[:, x0:x0 + 3] = 1.0
    im.info["height"], im.info["relief"] = hgt, 0.006
    return im


def loggia_glazing(n=256, seed=0, frame=(50, 53, 58), room=(26, 29, 32), sky=(120, 132, 144)) -> Image.Image:
    """Back of a loggia seen from the street: full-width sliding doors, dark room behind, a pale reflection of
    the railing and sky in the upper panes, curtains in some panels, a dark blind box on top.
    uv "tile_u" (one tile = one door leaf pair, ~2.4 m), v = loggia height (floor at the bottom)."""
    rng = np.random.default_rng(seed)
    y = np.linspace(0, 1, n)[:, None, None]
    x = np.linspace(0, 1, n)[None, :, None]
    room_, sky_ = np.asarray(room, float), np.asarray(sky, float)
    refl = np.clip(1 - y / 0.55, 0, 1) ** 1.5 * 0.45 * (0.7 + 0.3 * np.sin(x * 6.3 + 1.0))
    a = room_ * (1 - refl) + sky_ * refl
    a = np.broadcast_to(a, (n, n, 3)).copy()
    a += 6 * np.clip(_periodic_noise(n, 2.4, seed), 0, None)[..., None] * (y > 0.4)  # furniture shapes
    half = n // 2
    for k in range(2):  # a light curtain behind one leaf now and then
        if rng.random() < 0.45:
            x0 = k * half + int(rng.uniform(0.05, 0.4) * half)
            x1 = x0 + int(rng.uniform(0.25, 0.5) * half)
            folds = 0.85 + 0.1 * np.sin(np.arange(x1 - x0) * 0.9)
            a[int(n * 0.12):, x0:x1] = np.array([150, 150, 146.0]) * folds[None, :, None] * np.linspace(0.85, 0.6, n - int(n * 0.12))[:, None, None]
    fr = np.asarray(frame, float)
    a[: int(n * 0.1)] = fr * 0.8                        # blind box / lintel
    a[int(n * 0.1): int(n * 0.1) + 3] = fr * 1.3
    a[-4:] = fr
    for x0 in (0, half - 2, half + 2, n - 4):           # leaf frames
        a[:, max(0, x0 - 2):x0 + 4] = fr
    return _img(a)


def blind_rolled(base=(54, 60, 72), h=256, w=64, slats=26, seed=5) -> Image.Image:
    """External roller/venetian blind closed: fine slats, a dark guide rail at each side and the bottom rail."""
    rng = np.random.default_rng(seed)
    a = _slats(h, w, base, slats, rng)
    a[:, :3] = np.asarray(base, float) * 0.6
    a[:, -3:] = np.asarray(base, float) * 0.6
    a[-6:] = np.asarray(base, float) * 0.7
    a *= (1 + 0.04 * np.linspace(-1, 1, h))[:, None, None]
    return _img(a, relief=0.01)


def blind_part(base=(54, 60, 72), h=256, w=64, down=0.55, seed=6, room=(28, 32, 38), sky=(96, 110, 128)) -> Image.Image:
    """Blind lowered over the upper `down` of the window, dark glass with a sky reflection below."""
    rng = np.random.default_rng(seed)
    y = np.linspace(0, 1, h)[:, None, None]
    g = np.asarray(sky, float) * (1 - y) * 0.6 + np.asarray(room, float) * (0.4 + 0.6 * y)
    g = np.broadcast_to(g, (h, w, 3)).copy()
    cut = int(h * down)
    g[:cut] = _slats(cut, w, base, max(4, int(26 * down)), rng)
    g[cut - 5:cut] = np.asarray(base, float) * 0.7
    hgt = np.full((h, w), 0.2)
    hgt[:cut] = np.asarray(g[:cut], float).mean(-1) / 255
    return _img(g, relief=0.008, height=hgt)


def window_glass(h=256, w=128, seed=7, sky=(150, 166, 184), room=(30, 34, 40)) -> Image.Image:
    """Uncovered window: reflection of sky and the buildings opposite in the upper part, dark room below with
    a hint of a curtain edge. uv "fit"."""
    rng = np.random.default_rng(seed)
    y = np.linspace(0, 1, h)[:, None]
    x = np.linspace(0, 1, w)[None, :]
    xs = np.linspace(0, 2 * np.pi, w)
    skyline = (0.38 + 0.06 * np.sin(xs * 1.3 + rng.uniform(0, 6)) + 0.03 * np.sin(xs * 3.7 + rng.uniform(0, 6)))[None, :]
    refl = (y < skyline) * (1 - y / 0.6).clip(0, 1) * 0.8
    a = np.asarray(sky, float) * refl[..., None] + np.asarray(room, float) * (1 - refl)[..., None]
    a += 18 * np.exp(-((x - 0.3 - 0.4 * y) ** 2) / 0.01)[..., None]  # soft diagonal glint
    side = (x < 0.12) | (x > 0.88)
    a[np.broadcast_to(side, (h, w)) & np.broadcast_to(y > 0.45, (h, w))] *= 1.6  # curtain edges
    return _img(a)


def shopfront(n=256, w=512, seed=9, sky=(150, 164, 174), tree=(70, 84, 64), room=(54, 58, 60),
              floor=(120, 118, 110), light=(205, 205, 196)) -> Image.Image:
    """Shop glazing seen from the street: sky and a band of trees reflected in the upper part, the room behind
    (ceiling with light panels, shelves, desks, people-height objects), a light floor and lawn reflection at the
    bottom. uv "tile_u" over ~5 m, stretched over the glazing height."""
    rng = np.random.default_rng(seed)
    y = np.linspace(0, 1, n)[:, None]
    x = np.linspace(0, 1, w)[None, :]
    a = np.broadcast_to(np.asarray(room, float), (n, w, 3)).copy()
    # ceiling of the room: a little lighter, with light panels in a row
    ceil = (y < 0.32)
    a[np.broadcast_to(ceil, (n, w))] *= 1.25
    for c in rng.uniform(0, 1, 7):
        x0, x1 = int(c * w), int(c * w) + int(w * 0.04)
        a[int(n * 0.12):int(n * 0.15), x0:x1] = light
    # objects in the room: shelves, screens, desks (vertical and horizontal blocks)
    for _ in range(22):
        x0 = int(rng.uniform(0, w))
        ww = int(rng.uniform(0.01, 0.07) * w)
        y0 = int(rng.uniform(0.4, 0.75) * n)
        hh = int(rng.uniform(0.08, 0.35) * n)
        tone = rng.choice([0.6, 0.8, 1.2, 1.5, 1.9]) * np.asarray(room, float)
        a[y0:min(n, y0 + hh), x0:x0 + ww] = tone
    # floor
    fl = (y > 0.8)
    a[np.broadcast_to(fl, (n, w))] = np.asarray(floor, float) * 0.7
    # reflections on top: sky over the trees in the upper third, lawn at the bottom
    xs = np.linspace(0, 2 * np.pi, w)
    treeline = (0.24 + 0.05 * np.sin(xs * 2 + rng.uniform(0, 6)) + 0.025 * np.sin(xs * 7 + rng.uniform(0, 6))
                + 0.01 * np.sin(xs * 23))[None, :]
    r_sky = (y < treeline) * np.clip(1 - y / 0.45, 0, 1) * 0.75
    r_tree = ((y >= treeline) & (y < treeline + 0.18)) * 0.55
    r_lawn = np.clip((y - 0.85) / 0.15, 0, 1) * 0.4
    for col, wt in ((sky, r_sky), (tree, r_tree), (np.asarray(tree) * 1.2, r_lawn)):
        wt = np.broadcast_to(wt, (n, w))[..., None]
        a = a * (1 - wt) + np.asarray(col, float) * wt
    a *= (1 + 0.04 * _blur(rng.normal(size=(n, w)), 2))[..., None]
    a = _blur_rgb(a, 2.0)  # seen through glass from the street: nothing is crisp
    return _img(a)


def pergola_steel(base=(62, 64, 68), n=128, seed=11) -> Image.Image:
    """Powder-coated steel with dust and a little run-off: not perfectly clean."""
    rng = np.random.default_rng(seed)
    v = 1 + 0.06 * _periodic_noise(n, 1.6, seed) + 0.03 * rng.normal(size=(n, n))
    return _img(np.asarray(base, float)[None, None, :] * v[..., None], relief=0.001)
