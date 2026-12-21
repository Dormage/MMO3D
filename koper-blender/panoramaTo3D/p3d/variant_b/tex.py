"""Version B ground textures: fine TILING detail textures (1-2 mm per pixel) for each ground material.

The broad look of each surface (its measured daylight colour, slow tone patches, gutter grime, mowing stripes)
is carried by vertex colours (glTF COLOR_0, multiplied with the texture); the texture only has to supply what
the eye reads up close: aggregate stones in the asphalt, blades in the grass, sett and paver joints. Tiles carry
no low-frequency structure, so their repetition does not show; every tile has a height field for the normal map.

Every generator returns an RGB image (JPEG-compressed, PIL) with info["height"] (0..1) and info["relief"] (m),
as p3d.textures does, so p3d.textures.surface_maps can derive the normal and roughness maps.
"""
from __future__ import annotations

import cv2
import numpy as np

from ..textures import _img, _periodic_noise


def _wrap_draw(n, items, draw):
    """Call draw(dx, dy, item) for each item and for its copies across the tile edges (tileable result)."""
    for it in items:
        x, y, r = it[0], it[1], it[2]
        for dx in (-n, 0, n):
            if (dx < 0 and x + r < n) or (dx > 0 and x - r > 0):
                continue
            for dy in (-n, 0, n):
                if (dy < 0 and y + r < n) or (dy > 0 and y - r > 0):
                    continue
                draw(dx, dy, it)


def _blur_wrap(img, sx, sy=None):
    """Gaussian blur that wraps around the tile edges (FFT), sigma in px along x and y."""
    sy = sx if sy is None else sy
    H, W = img.shape[:2]
    fy, fx = np.fft.fftfreq(H)[:, None], np.fft.fftfreq(W)[None, :]
    k = np.exp(-2 * np.pi ** 2 * ((fx * sx) ** 2 + (fy * sy) ** 2))
    if img.ndim == 3:
        return np.stack([np.fft.ifft2(np.fft.fft2(img[..., c]) * k).real for c in range(img.shape[2])], -1).astype(np.float32)
    return np.fft.ifft2(np.fft.fft2(img) * k).real.astype(np.float32)


def _highpass(img, sigma):
    """Remove structure larger than ~sigma px (keeps the mean): broad tone comes from vertex colours."""
    low = _blur_wrap(img, sigma)
    return img - low + img.reshape(-1, img.shape[-1]).mean(0) if img.ndim == 3 else img - low + img.mean()


def stones(n=1024, tile_m=2.0, d_mm=(2, 11), cover=0.62, binder=(58, 57, 56), stone_tones=None, seed=1, relief=0.006, polish=0.0):
    """Asphalt: light aggregate stones (sizes d_mm) on a dark binder, rounded stone tops, micro-shadows."""
    rng = np.random.default_rng(seed)
    px_mm = tile_m * 1000 / n
    img = np.zeros((n, n, 3), np.float32)
    img[:] = binder
    img *= (1 + 0.08 * rng.normal(size=(n, n, 1))).astype(np.float32)
    mask = np.zeros((n, n), np.uint8)
    hval = np.zeros((n, n), np.float32)
    tones = stone_tones or [((168, 165, 160), 0.55), ((196, 192, 186), 0.18), ((128, 124, 120), 0.17), ((150, 132, 116), 0.06), ((92, 90, 90), 0.04)]
    cols = np.array([t[0] for t in tones], float)
    p = np.array([t[1] for t in tones], float)
    p /= p.sum()
    # number of stones for the cover: mean area of a stone (pixel units)
    d = np.exp(rng.uniform(np.log(d_mm[0]), np.log(d_mm[1]), 200000)) / px_mm  # diameters in px, log-uniform
    total, k = 0.0, 0
    while total < cover * n * n * 1.25 and k < len(d):
        total += np.pi * (d[k] / 2) ** 2 * 0.8
        k += 1
    d = np.sort(d[:k])[::-1]  # big stones first, small ones fill the gaps on top
    items = []
    for di in d:
        a = max(1.0, di / 2)
        b = a * rng.uniform(0.55, 0.95)
        c = cols[rng.choice(len(cols), p=p)] * rng.uniform(0.86, 1.1) + rng.normal(0, 5, 3)
        items.append((rng.uniform(0, n), rng.uniform(0, n), a, b, rng.uniform(0, 180), c, rng.uniform(0.6, 1.0)))

    def draw(dx, dy, it):
        x, y, a, b, ang, c, h = it
        ctr = (int(round((x + dx) * 4)), int(round((y + dy) * 4)))
        ax = (int(round(a * 4)), int(round(b * 4)))
        cv2.ellipse(img, ctr, ax, ang, 0, 360, c.tolist(), -1, cv2.LINE_AA, 2)
        cv2.ellipse(mask, ctr, ax, ang, 0, 360, 255, -1, cv2.LINE_8, 2)
        cv2.ellipse(hval, ctr, ax, ang, 0, 360, float(h), -1, cv2.LINE_8, 2)

    _wrap_draw(n, items, draw)
    # rounded tops: height grows with the distance from the stone edge
    dist = cv2.distanceTransform((mask > 0).astype(np.uint8), cv2.DIST_L2, 3)
    dome = np.clip(dist / 2.5, 0, 1) ** 0.6
    h = 0.25 + 0.75 * dome * hval
    # stone surfaces: faint speckle; edges a little darker (micro shadow), binder darkest next to the stones
    img *= (1 + 0.05 * rng.normal(size=(n, n, 1))).astype(np.float32)
    img *= (0.82 + 0.18 * dome)[..., None]
    if polish:
        img = img * (1 - polish) + img.mean() * polish
    img = _highpass(img, 40)
    return _img(img, relief=relief, height=h)


def blades(n=1024, tile_m=1.0, count=26000, palette=None, ground=(52, 56, 34), len_mm=(12, 55), width_px=(1, 3), seed=3,
           clover=0.0, straw=0.0, soil=0.0, relief=0.012, stripes=False):
    """Grass seen from a few metres: many blade strokes over dark gaps; optional clover, straw tufts, soil."""
    rng = np.random.default_rng(seed)
    px_mm = tile_m * 1000 / n
    img = np.zeros((n, n, 3), np.float32)
    img[:] = ground
    img *= (1 + 0.15 * _periodic_noise(n, 1.3, seed)[..., None] * 0.5).astype(np.float32)
    h = np.zeros((n, n), np.float32)
    pal = palette or [((86, 122, 46), 0.35), ((104, 140, 54), 0.3), ((70, 104, 40), 0.2), ((128, 150, 70), 0.1), ((150, 150, 92), 0.05)]
    if straw:
        pal = pal + [((168, 154, 104), straw), ((140, 128, 86), straw * 0.6)]
    cols = np.array([q[0] for q in pal], float)
    p = np.array([q[1] for q in pal], float)
    p /= p.sum()
    # tufts: blades cluster around tuft centres
    centres = rng.uniform(0, n, (max(1, count // 40), 2))
    items = []
    for _ in range(count):
        c = centres[rng.integers(len(centres))] + rng.normal(0, 18, 2)
        L = rng.uniform(*len_mm) / px_mm
        ang = rng.uniform(0, np.pi)
        col = cols[rng.choice(len(cols), p=p)] * rng.uniform(0.8, 1.15)
        items.append((c[0] % n, c[1] % n, L, ang, col, int(rng.integers(width_px[0], width_px[1] + 1)), rng.uniform(0.5, 1.0)))
    items.sort(key=lambda t: t[6])  # lower blades first

    def draw(dx, dy, it):
        x, y, L, ang, col, w, z = it
        x0, y0 = x + dx, y + dy
        x1, y1 = x0 + np.cos(ang) * L, y0 + np.sin(ang) * L
        cv2.line(img, (int(x0 * 4), int(y0 * 4)), (int(x1 * 4), int(y1 * 4)), (col * 0.7).tolist(), w, cv2.LINE_AA, 2)
        xm, ym = (x0 + x1) / 2, (y0 + y1) / 2
        cv2.line(img, (int(xm * 4), int(ym * 4)), (int(x1 * 4), int(y1 * 4)), col.tolist(), w, cv2.LINE_AA, 2)  # lit tip
        cv2.line(h, (int(x0 * 4), int(y0 * 4)), (int(x1 * 4), int(y1 * 4)), float(z), w + 1, cv2.LINE_8, 2)

    _wrap_draw(n, [(it[0], it[1], it[2] + 2, *it[3:]) for it in items], lambda dx, dy, it: draw(dx, dy, (it[0], it[1], it[2] - 2, *it[3:])))
    if clover:
        k = int(clover * 400)
        leaves = []
        for _ in range(k):
            cx, cy = rng.uniform(0, n, 2)
            for j in range(3):
                a = 2 * np.pi * j / 3 + rng.uniform(-0.3, 0.3)
                leaves.append((cx + np.cos(a) * 5 / px_mm, cy + np.sin(a) * 5 / px_mm, 5 / px_mm))

        def dl(dx, dy, it):
            cv2.circle(img, (int((it[0] + dx) * 4), int((it[1] + dy) * 4)), int(it[2] * 4), (58, 96, 44), -1, cv2.LINE_AA, 2)
            cv2.circle(h, (int((it[0] + dx) * 4), int((it[1] + dy) * 4)), int(it[2] * 4), 0.9, -1, cv2.LINE_8, 2)

        _wrap_draw(n, leaves, dl)
    if soil:
        m = _periodic_noise(n, 2.2, seed + 7) > (2.2 - 3 * soil)
        img[m] = img[m] * 0.4 + np.array([128, 110, 84], np.float32) * 0.6
    if stripes:
        pass
    img = _highpass(img, 60)
    return _img(img, relief=relief, height=_blur_wrap(h, 0.8))


def setts(n=1024, tile_m=1.0, rows=10, joint_mm=12, base=(222, 216, 210), joint=(84, 80, 82), seed=5):
    """Granite setts ~10 x 10 cm in rows along u (rows follow the circle when u runs round the apron)."""
    rng = np.random.default_rng(seed)
    px = n / tile_m / 1000  # px per mm
    img = np.zeros((n, n, 3), np.float32)
    img[:] = joint
    img *= (1 + 0.15 * rng.normal(size=(n, n, 1))).astype(np.float32)
    h = np.zeros((n, n), np.float32)
    step = n / rows
    jw = joint_mm * px
    for r in range(rows):
        y0, y1 = r * step + jw / 2, (r + 1) * step - jw / 2
        x = rng.uniform(0, step)
        start = x
        while x < start + n - 1e-6:
            w = rng.uniform(0.75, 1.2) * step
            if start + n - x < 1.9 * step:  # the last setts of the row close it exactly (the row wraps round)
                w = start + n - x if start + n - x < 1.2 * step else (start + n - x) / 2
            tone = np.asarray(base, float) * rng.uniform(0.84, 1.08) + rng.normal(0, 1.5, 3) + (np.array([6, 2, -4]) if rng.random() < 0.15 else 0)
            for dx in (-n, 0):
                pts = np.array([[x + jw / 2, y0], [x + w - jw / 2, y0], [x + w - jw / 2, y1], [x + jw / 2, y1]]) + [dx, 0]
                pts += rng.normal(0, jw * 0.12, pts.shape)
                cv2.fillPoly(img, [np.round(pts * 4).astype(np.int32)], tone.tolist(), cv2.LINE_AA, 2)
                cv2.fillPoly(h, [np.round(pts * 4).astype(np.int32)], 1.0, cv2.LINE_8, 2)
            x += w
    dist = cv2.distanceTransform((h > 0).astype(np.uint8), cv2.DIST_L2, 3)
    dome = np.clip(dist / (step * 0.25), 0, 1) ** 0.5
    img *= (0.8 + 0.2 * dome)[..., None] * (1 + 0.06 * rng.normal(size=(n, n, 1))).astype(np.float32)
    # granite speckle
    sp = rng.random((n, n)) > 0.93
    img[sp & (h > 0)] *= 0.75
    return _img(img, relief=0.012, height=0.15 + 0.85 * dome)


def pavers_grass(n=1024, tile_m=1.2, cells=12, rib_frac=0.36, concrete=(212, 206, 190), seed=7):
    """Concrete grass pavers: a lattice of ribs with grass (and bare earth) in the openings, grass creeping over."""
    rng = np.random.default_rng(seed)
    g = np.asarray(blades(n, tile_m, count=30000, seed=seed + 1, straw=0.25, soil=0.15), np.float32)
    yy, xx = np.mgrid[0:n, 0:n]
    step = n / cells
    rib = ((xx % step) < step * rib_frac) | ((yy % step) < step * rib_frac)
    c = np.asarray(concrete, np.float32) * (1 + 0.05 * rng.normal(size=(n, n, 1))).astype(np.float32)
    c *= (1 + 0.06 * _periodic_noise(n, 1.4, seed)[..., None]).astype(np.float32)
    over = _periodic_noise(n, 1.6, seed + 3) > 0.1  # grass growing over the ribs (mostly overgrown, check view T24)
    rib2 = rib & ~over
    img = np.where(rib2[..., None], c, g)
    bare = (_periodic_noise(n, 2.0, seed + 5) > 1.0) & ~rib2
    img[bare] = img[bare] * 0.3 + np.array([120, 104, 80], np.float32) * 0.7
    h = np.where(rib2, 1.0, 0.35 + 0.3 * rng.random((n, n)))
    return _img(_highpass(img, 80), relief=0.025, height=_blur_wrap(h.astype(np.float32), 1.0))


def concrete(n=1024, tile_m=2.0, base=(222, 222, 216), joint_every=1, seed=9, broom=True):
    """Light broom-finished concrete with saw-cut joints at the tile edges (every tile_m / joint_every)."""
    rng = np.random.default_rng(seed)
    img = np.zeros((n, n, 3), np.float32)
    img[:] = base
    v = 0.04 * _periodic_noise(n, 1.0, seed) + 0.03 * rng.normal(size=(n, n))
    if broom:
        streak = _blur_wrap(rng.normal(size=(n, n)).astype(np.float32), 12, 0.7)
        v += 0.5 * streak / (streak.std() + 1e-6) * 0.03
    img *= (1 + v[..., None]).astype(np.float32)
    pores = rng.random((n, n)) > 0.996
    img[pores] *= 0.6
    h = 0.6 + 0.2 * v
    step = n // joint_every
    for k in range(joint_every):
        for sl in (slice(k * step, k * step + 3),):
            img[sl, :] *= 0.55
            img[:, sl] *= 0.55
            h[sl, :] = 0
            h[:, sl] = 0
    return _img(img, relief=0.004, height=h)


def blocks(n=1024, tile_m=1.2, bw=0.2, bh=0.1, base=(206, 200, 182), seed=11):
    """Interlocking concrete blocks 20 x 10 cm in stretcher bond, dark joints with a little green."""
    rng = np.random.default_rng(seed)
    img = np.zeros((n, n, 3), np.float32)
    img[:] = (70, 74, 56)
    h = np.zeros((n, n), np.float32)
    ppm = n / tile_m
    rows, cols = int(round(tile_m / bh)), int(round(tile_m / bw))
    sh, sw, j = n / rows, n / cols, 0.006 * ppm
    for r in range(rows):
        off = (sw / 2) * (r % 2)
        for c in range(-1, cols + 1):
            x0 = c * sw + off
            tone = np.asarray(base, float) * rng.uniform(0.86, 1.08) + (np.array([10, 0, 0]) if rng.random() < 0.12 else 0)
            for dx in (-n, 0, n):
                pts = np.array([[x0 + j, r * sh + j], [x0 + sw - j, r * sh + j], [x0 + sw - j, (r + 1) * sh - j], [x0 + j, (r + 1) * sh - j]]) + [dx, 0]
                cv2.fillPoly(img, [np.round(pts * 4).astype(np.int32)], tone.tolist(), cv2.LINE_AA, 2)
                cv2.fillPoly(h, [np.round(pts * 4).astype(np.int32)], 1.0, cv2.LINE_8, 2)
    img *= (1 + 0.05 * rng.normal(size=(n, n, 1)) + 0.05 * _periodic_noise(n, 1.2, seed)[..., None]).astype(np.float32)
    dist = cv2.distanceTransform((h > 0).astype(np.uint8), cv2.DIST_L2, 3)
    img *= (0.85 + 0.15 * np.clip(dist / 4, 0, 1))[..., None]
    return _img(img, relief=0.008, height=0.2 + 0.8 * np.clip(dist / 4, 0, 1))


def granules(n=1024, tile_m=1.0, d_mm=(6, 22), base=(196, 112, 92), ground=(110, 70, 58), cover=0.85, seed=13, tones=None):
    """Loose granules (red crushed brick, gravel): irregular pieces in tone around `base` over darker ground."""
    tones = tones or [((np.asarray(base) * f).tolist(), w) for f, w in ((1.0, 0.5), (1.12, 0.2), (0.85, 0.2), (0.7, 0.1))]
    return stones(n, tile_m, d_mm, cover, ground, tones, seed, relief=0.012)


def gravel(n=1024, tile_m=1.5, seed=15):
    return granules(n, tile_m, (5, 30), (170, 162, 142), (104, 94, 76), 0.7, seed,
                    tones=[((176, 168, 150), 0.4), ((150, 144, 132), 0.25), ((196, 188, 168), 0.15), ((128, 112, 92), 0.2)])


def litter(n=1024, tile_m=1.0, seed=17):
    """Pine needles and a few cones over dry grass."""
    rng = np.random.default_rng(seed)
    g = np.asarray(blades(n, tile_m, count=12000, seed=seed, straw=0.6, soil=0.3), np.float32) * 0.85
    px_mm = tile_m * 1000 / n
    h = np.full((n, n), 0.3, np.float32)
    for _ in range(9000):
        x, y, a, L = rng.uniform(0, n), rng.uniform(0, n), rng.uniform(0, np.pi), rng.uniform(40, 90) / px_mm
        c = np.array([150, 104, 64]) * rng.uniform(0.6, 1.2)
        p0, p1 = (int(x * 4), int(y * 4)), (int((x + np.cos(a) * L) * 4), int((y + np.sin(a) * L) * 4))
        cv2.line(g, p0, p1, c.tolist(), 1, cv2.LINE_AA, 2)
        cv2.line(h, p0, p1, 0.8, 2, cv2.LINE_8, 2)
    return _img(_highpass(g, 60), relief=0.01, height=h)


def foliage_bed(n=1024, tile_m=1.5, seed=19):
    """Low shrubs over mulch seen from above: leafy clumps with dark gaps."""
    rng = np.random.default_rng(seed)
    img = np.zeros((n, n, 3), np.float32)
    img[:] = (60, 48, 40)
    h = np.zeros((n, n), np.float32)
    for _ in range(14000):
        x, y, r = rng.uniform(0, n), rng.uniform(0, n), rng.uniform(4, 11)
        c = np.array([84, 104, 58]) * rng.uniform(0.6, 1.3)
        cv2.ellipse(img, (int(x * 4), int(y * 4)), (int(r * 4), int(r * 2.2)), rng.uniform(0, 180), 0, 360, c.tolist(), -1, cv2.LINE_AA, 2)
        cv2.circle(h, (int(x * 4), int(y * 4)), int(r * 3), float(rng.uniform(0.5, 1)), -1, cv2.LINE_8, 2)
    return _img(_highpass(img, 80), relief=0.03, height=_blur_wrap(h, 2))


def soil(n=1024, tile_m=1.0, seed=21):
    return granules(n, tile_m, (1, 8), (150, 128, 98), (118, 98, 74), 0.35, seed,
                    tones=[((156, 134, 104), 0.5), ((176, 160, 132), 0.3), ((120, 104, 84), 0.2)])


def kerb(n=512, tile_m=1.0, base=(214, 212, 204), seed=23):
    """Precast concrete kerb, 1 m units: u along the kerb (joint at u = 0), v across; pores, chips, lichen dots."""
    rng = np.random.default_rng(seed)
    img = np.zeros((n, n, 3), np.float32)
    img[:] = base
    v = 0.035 * _periodic_noise(n, 1.2, seed) + 0.035 * rng.normal(size=(n, n))
    img *= (1 + v[..., None]).astype(np.float32)
    agg = rng.random((n, n)) > 0.985
    img[agg] *= 0.8
    lich = _periodic_noise(n, 2.4, seed + 1) > 1.6
    img[lich] = img[lich] * 0.7 + np.array([150, 150, 120], np.float32) * 0.3
    h = 0.7 + 0.3 * v
    img[:, :4] = (70, 68, 64)  # joint between units
    h[:, :4] = 0
    return _img(img, relief=0.004, height=h)


def granite(n=512, tile_m=1.0, base=(200, 196, 190), seed=25):
    rng = np.random.default_rng(seed)
    img = np.zeros((n, n, 3), np.float32)
    img[:] = base
    img *= (1 + 0.1 * rng.normal(size=(n, n, 1)) + 0.03 * _periodic_noise(n, 1.0, seed)[..., None]).astype(np.float32)
    sp = rng.random((n, n))
    img[sp > 0.95] *= 0.55
    img[sp < 0.03] *= 1.15
    img[:, :4] = (80, 78, 74)
    h = np.ones((n, n), np.float32)
    h[:, :4] = 0
    return _img(img, relief=0.003, height=h)


def paint(n=512, tile_m=1.0, base=(240, 240, 236), wear=0.15, seed=27):
    """Road paint over asphalt: white with the tops of dark aggregate and binder pores showing through."""
    rng = np.random.default_rng(seed)
    st = np.asarray(stones(n, tile_m, (2, 9), 0.6, (60, 60, 60), [((120, 118, 114), 1.0)], seed + 1, 0.004), np.float32)
    m = (_periodic_noise(n, 0.6, seed) + 0.8 * rng.normal(size=(n, n)))
    cover = (m > (-2.4 + 3.0 * wear)).astype(np.float32)
    cover = cv2.GaussianBlur(cover, (0, 0), 0.7)[..., None]
    img = np.asarray(base, np.float32) * (1 + 0.03 * rng.normal(size=(n, n, 1))).astype(np.float32) * cover + st * (1 - cover)
    return _img(img, relief=0.003, height=0.5 + 0.5 * cover[..., 0])


def seal(n=256, tile_m=0.5, base=(56, 56, 58), seed=29):
    """Bitumen crack seal: dark, slightly glossy, with fine sand."""
    rng = np.random.default_rng(seed)
    img = np.zeros((n, n, 3), np.float32)
    img[:] = base
    img *= (1 + 0.08 * rng.normal(size=(n, n, 1))).astype(np.float32)
    return _img(img, relief=0.002, height=0.5 + 0.1 * rng.normal(size=(n, n)))


def cover(kind, colour, n=256, seed=31):
    """Opaque cover textures over the unit square: 'manhole' (round, waffle, rim), 'valve' (small round),
    'grate' (gully bars), 'square' (square cover with chequer plate)."""
    rng = np.random.default_rng(seed)
    yy, xx = (np.mgrid[0:n, 0:n] + 0.5) / n - 0.5
    r = np.hypot(xx, yy)
    c = np.asarray(colour, float)
    h = np.full((n, n), 0.6)
    if kind in ("manhole", "valve"):
        v = 0.92 + 0.08 * np.cos(r * 2 * np.pi * (9 if kind == "manhole" else 4))
        grip = ((np.abs((xx + yy) * 14) % 1 < 0.35) | (np.abs((xx - yy) * 14) % 1 < 0.35)) & (r < 0.36)
        v = v * np.where(grip, 1.12, 0.92)
        img = c[None, None, :] * v[..., None]
        rim = (r > 0.43) & (r < 0.5)
        img[rim] = c * 1.3
        img[r >= 0.5] = (150, 148, 144)  # concrete collar
        h = np.where(grip, 0.8, 0.5)
        h[rim] = 1.0
        if kind == "manhole":
            for cx in (-0.22, 0.22):
                img[np.hypot(xx - cx, yy) < 0.02] = 15
    elif kind == "grate":
        bars = (xx * 9 % 1) < 0.5
        frame = (np.abs(xx) > 0.42) | (np.abs(yy) > 0.42)
        img = np.where((bars | frame)[..., None], c * 1.35, np.array([14.0, 14, 14]))
        h = (bars | frame).astype(float)
    else:  # square cover with chequer plate
        cheq = ((np.round(xx * 24) + np.round(yy * 24)) % 2 == 0)
        img = c[None, None, :] * np.where(cheq, 1.08, 0.94)[..., None]
        frame = (np.abs(xx) > 0.44) | (np.abs(yy) > 0.44)
        img[frame] = c * 0.75
        h = np.where(cheq, 0.7, 0.5)
        h[frame] = 1.0
    img = img * (1 + 0.06 * rng.normal(size=(n, n, 1)))
    rust = _periodic_noise(n, 1.8, seed) > 0.9
    img[rust] = img[rust] * 0.7 + np.array([130, 80, 50]) * 0.3
    return _img(img, relief=0.008, height=h)


def flat(colour, n=8):
    """Plain colour (never-seen ground under buildings)."""
    return _img(np.broadcast_to(np.asarray(colour, float), (n, n, 3)).copy(), relief=0.001, height=np.full((n, n), 0.5))


def mean_srgb(im):
    """Mean colour of a texture, averaged in linear light and returned in sRGB 0..255."""
    a = np.asarray(im.convert("RGB"), float) / 255
    lin = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4).reshape(-1, 3).mean(0)
    return np.where(lin <= 0.0031308, lin * 12.92, 1.055 * lin ** (1 / 2.4) - 0.055) * 255
