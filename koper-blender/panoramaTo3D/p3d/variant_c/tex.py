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


def pavers_grass(n=1024, tile_m=1.2, cells=12, rib_frac=0.36, concrete=(212, 206, 190), seed=7, overgrow=0.1, units=2,
                 cover=0.35):
    """Concrete grass pavers: an even lattice of light concrete ribs round square openings, laid in units (`units` per
    tile, a dark joint between them), grass in the openings and creeping over the ribs in fine tufts (`cover`:
    share of the rib area hidden; fine-grained, so the grid stays one even pattern instead of pale blotches; the
    large-scale `overgrow` noise only varies it a little). Ribs stand ~2.5 cm proud (height field -> normal map)."""
    rng = np.random.default_rng(seed)
    g = np.asarray(blades(n, tile_m, count=30000, seed=seed + 1, straw=0.25, soil=0.15), np.float32)
    yy, xx = np.mgrid[0:n, 0:n]
    step = n / cells
    fx, fy = (xx % step) / step, (yy % step) / step
    # rounded square openings: distance into the opening, ribs where the opening is not
    hx, hy = np.abs(fx - 0.5) * 2, np.abs(fy - 0.5) * 2  # 0 centre .. 1 rib centreline
    open_r = 1 - rib_frac
    d = np.maximum(hx, hy) * 0.7 + np.hypot(hx, hy) * 0.3
    rib = d > open_r
    ustep = n / units
    joint = ((xx % ustep) < 3) | ((yy % ustep) < 3)
    c = np.asarray(concrete, np.float32) * (1 + 0.04 * rng.normal(size=(n, n, 1))).astype(np.float32)
    c *= (1 + 0.05 * _periodic_noise(n, 1.4, seed)[..., None]).astype(np.float32)
    # per-unit tone (units laid at different times / weathered differently)
    ut = rng.uniform(0.93, 1.06, (units, units))[(yy // ustep).astype(int) % units, (xx // ustep).astype(int) % units]
    c *= ut[..., None].astype(np.float32)
    fine = _blur_wrap(rng.normal(size=(n, n)).astype(np.float32), 4.0)
    fine = fine / (fine.std() + 1e-6)
    big = _periodic_noise(n, 1.6, seed + 3)
    thr = np.quantile(fine, 1 - cover)
    over = fine + 0.35 * (big - overgrow) > thr
    rib2 = rib & ~over
    img = np.where(rib2[..., None], c, g)
    img[joint & rib2] *= 0.7
    # rib edges: a darker rim where they drop into the opening (the openings are in shadow)
    edge = rib & (d < open_r + 0.06)
    img[edge & rib2] *= 0.82
    img[~rib2] *= 0.85
    bare = (_periodic_noise(n, 2.0, seed + 5) > 1.9) & ~rib2
    img[bare] = img[bare] * 0.3 + np.array([120, 104, 80], np.float32) * 0.7
    h = np.where(rib2, 1.0, np.where(rib, 0.8, 0.25 + 0.3 * rng.random((n, n))))
    return _img(_highpass(img, 80), relief=0.03, height=_blur_wrap(h.astype(np.float32), 1.5))


def worn_footway(n=768, seed=171):
    """Continuous fine aggregate with pale exposed grains, scattered pits and uneven wear."""
    rng = np.random.default_rng(seed)
    grit = rng.normal(size=(n, n)).astype(np.float32)
    aggregate = _blur_wrap(grit, 0.72)
    aggregate /= max(aggregate.std(), 1e-6)
    wear = _periodic_noise(n, 1.18, seed + 1)
    pits = _blur_wrap((rng.random((n, n)) < 0.00055).astype(np.float32), 1.25)
    pits = np.clip(pits * 11, 0, 1)
    tone = 1 + 0.032 * grit + 0.036 * aggregate + 0.045 * wear - 0.44 * pits
    rgb = tone[..., None] * np.array([202, 200, 197])
    # Staining affects colour, not the physical height of the pavement.
    height = 0.58 + 0.065 * aggregate + 0.04 * grit - 0.42 * pits
    return _img(rgb, relief=0.0025, height=height)


def patch_seal(seed=172):
    """A narrow bitumen seam with slightly ragged, weathered margins."""
    rng = np.random.default_rng(seed)
    grit = rng.normal(size=(32, 512))
    edge = np.abs(np.linspace(-1, 1, 32)[:, None]) + 0.08 * grit
    core = np.clip((0.9 - edge) * 4, 0, 1)
    tone = 1.18 - 0.32 * core + 0.09 * grit
    return _img(tone[..., None] * np.array([121, 119, 118]), relief=0.0015, height=core + grit * 0.09)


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


# ================================================================================================ version C additions
# asphalt per aggregate class: (stone sizes mm, cover, relief m, stone contrast). The stones are only a little lighter
# than the binder (photos: light grey specks, +-15 % at 1-2 cm), so the surface reads matt and grainy, not salt and pepper.
ASPHALT = {
    "fine": ((1.5, 6.0), 0.55, 0.004, 0.18),
    "medium": ((2.5, 8.0), 0.58, 0.006, 0.22),
    "coarse": ((3.5, 11.0), 0.60, 0.008, 0.27),
    "vcoarse": ((5.0, 16.0), 0.52, 0.011, 0.34),
}


def asphalt(cls="medium", n=1024, tile_m=1.5, seed=41, sharp=True):
    """Asphalt detail tile. sharp (round 3, user: "still looks pretty bad"): crisper stones (a thin dark
    binder rim round every stone instead of a soft dome falloff), a few bright quartz/limestone chips and
    dark weathered chips, darker pores in the binder; the mean tone stays where it was (vertex colours and
    the grime overlay of p3d.variant_c.asphalt carry everything above ~10 cm)."""
    d_mm, cover, relief, k = ASPHALT[cls]
    binder = np.array([84.0, 83, 82])
    tones = [((binder * (1 + k)).tolist(), 0.6), ((binder * (1 + 1.4 * k)).tolist(), 0.1), ((binder * (1 + 0.5 * k)).tolist(), 0.2),
             ((binder * (1 + k) * np.array([1.06, 1.0, 0.92])).tolist(), 0.06), ((binder * 0.85).tolist(), 0.04)]
    im = stones(n, tile_m, d_mm, cover, tuple(binder * 0.92), tones, seed=seed + int(d_mm[1]), relief=relief)
    a = np.asarray(im, np.float32)
    h = np.asarray(im.info["height"], np.float32)
    rng = np.random.default_rng(seed)
    if sharp:
        mean0 = a.reshape(-1, 3).mean(0)
        # stone edges from the height field: a 1-2 px dark rim (binder in the shadowed gap), lit flat tops
        hb = cv2.GaussianBlur(h, (0, 0), 0.8)
        edge = np.clip((h - hb) * -6.0, 0, 1)  # inside of a step down = gap next to a stone
        a *= (1 - 0.35 * edge)[..., None]
        top = np.clip((h - 0.6) * 2.5, 0, 1)
        a *= (1 + 0.10 * top)[..., None]
        # odd chips: bright quartz/limestone and dark weathered ones (1-4 mm), ~0.4 % of the area each
        px_mm = tile_m * 1000 / n
        for frac, f in ((0.004, 1.55), (0.003, 0.6)):
            m = (rng.random((n, n)) < frac / max(1.0, (2.5 / px_mm) ** 2)).astype(np.uint8)
            m = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))) > 0
            a[m] *= f
        # pores in the binder (dark 1-2 px)
        pores = (rng.random((n, n)) > 0.992) & (h < 0.35)
        a[pores] *= 0.5
        a *= (mean0 / a.reshape(-1, 3).mean(0))[None, None, :]
    # open-graded mixes: dark voids between the stones
    if cls in ("coarse", "vcoarse"):
        voids = (rng.random((n, n)) > (0.985 if cls == "coarse" else 0.97))
        voids = cv2.dilate(voids.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
        a[voids] *= 0.55
    return _img(a, relief=relief, height=h)


def tar_seal(n=256, tile_m=0.5, seed=61):
    """Tar snake / overband crack seal: near-black bitumen, smeared, with sand and grit pressed in by tyres
    (daylight colour ~ (46, 45, 44); glossy: give it rough ~0.35)."""
    rng = np.random.default_rng(seed)
    v = 1 + 0.10 * _periodic_noise(n, 1.4, seed) + 0.05 * rng.normal(size=(n, n))
    img = np.asarray((46, 45, 44), np.float32)[None, None, :] * v[..., None].astype(np.float32)
    grit = rng.random((n, n)) > 0.985
    img[grit] = np.array([120, 114, 104], np.float32) * rng.uniform(0.7, 1.1, (int(grit.sum()), 1)).astype(np.float32)
    h = 0.6 + 0.08 * _periodic_noise(n, 1.0, seed + 1)
    h[grit] += 0.2
    return _img(img, relief=0.002, height=np.clip(h, 0, 1).astype(np.float32))


def ravelled(n=512, tile_m=1.0, seed=63):
    """Ravelled asphalt: the binder worn away between loose coarse stones, deep dark voids, dust in the
    hollows. Darker and rougher than the surrounding surface (daylight mean ~ (105, 103, 100))."""
    rng = np.random.default_rng(seed)
    binder = np.array([70.0, 69, 68])
    tones = [((binder * 1.8).tolist(), 0.5), ((binder * 2.05).tolist(), 0.2), ((binder * 1.45).tolist(), 0.2),
             ((np.array([150.0, 138, 120])).tolist(), 0.1)]
    im = stones(n, tile_m, (5, 16), 0.5, tuple(binder * 0.6), tones, seed=seed, relief=0.014)
    a = np.asarray(im, np.float32)
    h = np.asarray(im.info["height"], np.float32)
    voids = cv2.GaussianBlur((rng.random((n, n)) > 0.95).astype(np.float32), (0, 0), 1.5) > 0.12
    a[voids & (h < 0.5)] *= 0.45
    h = np.where(voids & (h < 0.5), 0.0, h)
    dust = (_periodic_noise(n, 1.6, seed) > 0.9) & (h < 0.4)
    a[dust] = a[dust] * 0.5 + np.array([150, 140, 120], np.float32) * 0.5
    return _img(a, relief=0.014, height=h)


def pothole_fill(n=256, tile_m=0.6, seed=65):
    """Small pothole / cold-patch: very dark, fine, a little lumpy, with loose grit."""
    rng = np.random.default_rng(seed)
    v = 1 + 0.12 * _periodic_noise(n, 1.2, seed) + 0.07 * rng.normal(size=(n, n))
    img = np.asarray((64, 63, 62), np.float32)[None, None, :] * v[..., None].astype(np.float32)
    grit = rng.random((n, n)) > 0.97
    img[grit] *= 1.8
    h = np.clip(0.4 + 0.25 * _periodic_noise(n, 1.8, seed + 2), 0, 1).astype(np.float32)
    return _img(img, relief=0.02, height=h)


def tuft_atlas(n=256, seed=51):
    """Grass tufts seen from the side, four kinds in a row (u = kind / 4): 0 lush mown lawn, 1 mixed verge,
    2 dry straw tufts, 3 weedy (broad leaves, seed heads). RGBA: alpha is the blades, used as an alpha mask."""
    rng = np.random.default_rng(seed)
    kinds = [
        ([(96, 138, 46), (112, 154, 54), (84, 120, 40), (128, 160, 64)], 0.0, 80),
        ([(92, 122, 52), (110, 134, 60), (78, 104, 44), (140, 146, 84)], 0.1, 70),
        ([(150, 142, 92), (128, 128, 76), (100, 116, 56), (172, 160, 110)], 0.0, 56),
        ([(84, 112, 48), (100, 126, 56), (70, 96, 40), (120, 134, 70)], 0.5, 50),
    ]
    S = 4  # supersampling
    out = np.zeros((n, 4 * n, 4), np.float32)
    for i, (pal, leaves, count) in enumerate(kinds):
        img = np.zeros((n * S, n * S, 3), np.float32)
        al = np.zeros((n * S, n * S), np.float32)
        for _ in range(count):
            x0 = rng.normal(0.5, 0.13) * n * S
            h = rng.uniform(0.45, 1.0) * n * S * 0.95
            lean = rng.normal(0, 0.35) * h
            col = np.array(pal[rng.integers(len(pal))], float) * rng.uniform(0.85, 1.12)
            w0 = rng.uniform(3.5, 6.5) * S
            m = 10
            for j in range(m):
                t0, t1 = j / m, (j + 1) / m
                xa, ya = x0 + lean * t0 ** 2, n * S - h * t0
                xb, yb = x0 + lean * t1 ** 2, n * S - h * t1
                w = max(1, int(w0 * (1 - t0 * 0.85)))
                shade = 0.78 + 0.22 * t1
                cv2.line(img, (int(xa), int(ya)), (int(xb), int(yb)), (col * shade).tolist(), w, cv2.LINE_AA)
                cv2.line(al, (int(xa), int(ya)), (int(xb), int(yb)), 1.0, w, cv2.LINE_AA)
        if leaves:
            for _ in range(int(14 * leaves)):
                cx, cy = rng.normal(0.5, 0.18) * n * S, rng.uniform(0.55, 0.95) * n * S
                ax = (int(rng.uniform(5, 11) * S), int(rng.uniform(2.5, 5) * S))
                c = np.array([70, 104, 44], float) * rng.uniform(0.85, 1.15)
                ang = rng.uniform(-40, 40)
                cv2.ellipse(img, (int(cx), int(cy)), ax, ang, 0, 360, c.tolist(), -1, cv2.LINE_AA)
                cv2.ellipse(al, (int(cx), int(cy)), ax, ang, 0, 360, 1.0, -1, cv2.LINE_AA)
        if i == 2 or i == 3:  # a few seed heads
            for _ in range(5):
                cx, cy = rng.normal(0.5, 0.15) * n * S, rng.uniform(0.05, 0.3) * n * S
                c = np.array([176, 162, 118], float)
                cv2.ellipse(img, (int(cx), int(cy)), (int(2 * S), int(7 * S)), rng.uniform(-20, 20), 0, 360, c.tolist(), -1, cv2.LINE_AA)
                cv2.ellipse(al, (int(cx), int(cy)), (int(2 * S), int(7 * S)), 0, 0, 360, 1.0, -1, cv2.LINE_AA)
        img = cv2.resize(img, (n, n), interpolation=cv2.INTER_AREA)
        al = cv2.resize(al, (n, n), interpolation=cv2.INTER_AREA)
        cov = np.maximum(al, 1e-3)[..., None]
        out[:, i * n:(i + 1) * n, :3] = np.clip(img / cov, 0, 255)  # un-premultiply: blade colours right to the edge
        out[:, i * n:(i + 1) * n, 3] = np.clip(al * 255 * 1.3, 0, 255)
    from PIL import Image
    return Image.fromarray(out.astype(np.uint8), "RGBA")


def foliage(n=512, tile_m=0.8, seed=53):
    """Clipped shrub foliage seen up close: small overlapping leaves, dark gaps, lit tops (bush volumes)."""
    rng = np.random.default_rng(seed)
    img = np.zeros((n, n, 3), np.float32)
    img[:] = (34, 44, 26)
    h = np.zeros((n, n), np.float32)
    px_mm = tile_m * 1000 / n
    items = []
    for _ in range(9000):
        r = rng.uniform(6, 14) / px_mm
        c = np.array([78, 102, 52]) * rng.uniform(0.6, 1.35) * np.array([1, 1, rng.uniform(0.85, 1.1)])
        items.append((rng.uniform(0, n), rng.uniform(0, n), r * 1.2, r * 0.6, rng.uniform(0, 180), c, rng.uniform(0.3, 1)))
    items.sort(key=lambda t: t[6])

    def draw(dx, dy, it):
        x, y, a, b, ang, c, z = it
        cv2.ellipse(img, (int((x + dx) * 4), int((y + dy) * 4)), (int(a * 4), int(b * 4)), ang, 0, 360, (c * (0.7 + 0.3 * z)).tolist(), -1, cv2.LINE_AA, 2)
        cv2.ellipse(h, (int((x + dx) * 4), int((y + dy) * 4)), (int(a * 4), int(b * 4)), ang, 0, 360, float(z), -1, cv2.LINE_8, 2)

    _wrap_draw(n, items, draw)
    return _img(img, relief=0.04, height=_blur_wrap(h, 1.0))


def dirt_grass(n=1024, tile_m=1.5, seed=55, grass=0.35):
    """Compacted soil and fine gravel with sparse grass tufts (ragged borders, dirt-and-grass strips)."""
    base = np.asarray(granules(n, tile_m, (1, 10), (150, 132, 104), (112, 96, 74), 0.45, seed,
                               tones=[((156, 138, 108), 0.4), ((178, 164, 136), 0.25), ((124, 110, 90), 0.25), ((140, 140, 132), 0.1)]), np.float32)
    g = np.asarray(blades(n, tile_m, count=int(30000 * grass * 2), seed=seed + 1, straw=0.3, soil=0.0), np.float32)
    m = _blur_wrap((_periodic_noise(n, 1.6, seed + 3) > (0.9 - 1.6 * grass)).astype(np.float32), 3)[..., None]
    img = base * (1 - m) + g * m
    return _img(_highpass(img, 90), relief=0.012, height=0.4 + 0.6 * m[..., 0])


def mulch(n=1024, tile_m=1.0, seed=57):
    """Brown bark mulch under shrubs."""
    rng = np.random.default_rng(seed)
    img = np.zeros((n, n, 3), np.float32)
    img[:] = (62, 46, 34)
    h = np.zeros((n, n), np.float32)
    px_mm = tile_m * 1000 / n
    for _ in range(16000):
        x, y = rng.uniform(0, n, 2)
        L, W = rng.uniform(8, 30) / px_mm, rng.uniform(3, 8) / px_mm
        c = np.array([118, 88, 62]) * rng.uniform(0.55, 1.15)
        ang = rng.uniform(0, 180)
        cv2.ellipse(img, (int(x * 4), int(y * 4)), (int(L * 2), int(W * 2)), ang, 0, 360, c.tolist(), -1, cv2.LINE_AA, 2)
        cv2.ellipse(h, (int(x * 4), int(y * 4)), (int(L * 2), int(W * 2)), ang, 0, 360, float(rng.uniform(0.4, 1)), -1, cv2.LINE_8, 2)
    return _img(_highpass(img, 80), relief=0.015, height=h)


# ================================================================================================ old-town stone
# Parameters measured on the Titov trg area job: p3d/variant_c/vocab.py OLDTOWN (where and how).
def _courses(rng, total, lo, med, hi, spread=0.25):
    """Widths in [lo, hi] (median ~med, lognormal sigma `spread`) that add up to `total` exactly (the tile wraps)."""
    out = []
    while sum(out) < total - lo:
        out.append(float(np.clip(rng.lognormal(np.log(med), spread), lo, hi)))
    out = np.asarray(out) * total / sum(out)
    return out.tolist()


def _fill_wrapped(n, polys, draw):
    """draw(q) for each polygon (pixels) and its copies across the tile edges that reach into the tile."""
    for p in polys:
        for dx in (-n, 0, n):
            for dy in (-n, 0, n):
                q = p + [dx, dy]
                if q[:, 0].max() < 0 or q[:, 0].min() > n or q[:, 1].max() < 0 or q[:, 1].min() > n:
                    continue
                draw(q)


def _jagged(rng, p0, p1, amp, steps=7):
    """A crack: a jagged polyline from p0 to p1 (pixels)."""
    t = np.linspace(0, 1, steps)[:, None]
    pts = p0 + (p1 - p0) * t
    nrm = np.array([-(p1 - p0)[1], (p1 - p0)[0]]) / (np.linalg.norm(p1 - p0) + 1e-9)
    off = rng.normal(0, amp, steps)
    off[0] = off[-1] = 0
    return pts + nrm * off[:, None]


def _worn(mask, ppm, rng, corner_m=0.02, edge_m=0.003, spalls=1.0, scale=0.015):
    """Worn stone edges (the generator rule in vocab.py: no razor-sharp stone): `mask` (bool, tileable) of the stones
    (joints between them False) -> (worn mask, spall depth 0..1). Convex corners rounded to radius `corner_m`
    (opening with a disc), every edge eaten back by 0..2 x `edge_m` along it (smooth noise at `scale` m: edges not
    straight, joints of uneven width), and `spalls` small chips (0.6-2 cm) per metre of edge (shallow, the
    stone's own colour, darker in the height map). Tileable (wrapped padding)."""
    H, W = mask.shape
    r = max(1, int(round(corner_m * ppm)))
    p = r + 4
    m = np.pad(mask.astype(np.uint8), p, mode="wrap")
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, k)[p:-p, p:-p]
    dist = cv2.distanceTransform(np.pad(m, p, mode="wrap"), cv2.DIST_L2, 3)[p:-p, p:-p]
    nz = _blur_wrap(rng.normal(size=(H, W)).astype(np.float32), max(1.0, scale * ppm))
    nz /= nz.std() + 1e-6
    a = np.clip(edge_m * ppm * (1.0 + 0.8 * nz), 0, None)
    out = (m > 0) & (dist > a)
    spall = np.zeros((H, W), np.float32)
    edge = out & (dist < a + 2.5)
    ys, xs = np.nonzero(edge)
    n = rng.poisson(spalls * len(ys) / ppm / 2) if len(ys) else 0
    for i in rng.integers(0, max(len(ys), 1), n) if len(ys) else []:
        rad = rng.uniform(0.006, 0.02) * ppm
        for dx in (-W, 0, W):
            for dy in (-H, 0, H):
                cv2.circle(spall, (int(xs[i] + dx), int(ys[i] + dy)), int(max(1, rad)), 1.0, -1, cv2.LINE_AA)
    spall = np.clip(_blur_wrap(spall, 0.8), 0, 1) * out
    return out, spall


def _tilt(lab, ppm, rng, offset=0.15, slope=0.25):
    """Per-stone height offset and tilt (height units; lab: stone ids, 0 = joint): neighbouring stones not quite level
    (hand-laid, settled), so the normal map breaks their tops apart a little."""
    H, W = lab.shape
    ids = lab.astype(np.int64)
    m = int(ids.max()) + 1
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    cnt = np.maximum(np.bincount(ids.ravel(), minlength=m), 1)
    cx = np.bincount(ids.ravel(), xx.ravel(), m) / cnt
    cy = np.bincount(ids.ravel(), yy.ravel(), m) / cnt
    off = rng.normal(0, offset, m)
    gx, gy = rng.normal(0, slope, m) / ppm, rng.normal(0, slope, m) / ppm
    t = off[ids] + gx[ids] * (xx - cx[ids]) + gy[ids] * (yy - cy[ids])
    t[ids == 0] = 0
    return t.astype(np.float32)


def stone_slabs(n=2048, tile_m=7.2, course_m=(0.30, 0.60, 1.05), length_m=(0.30, 0.70, 1.40), spread=0.42, joint_mm=10,
                base=(178, 172, 162), joint_dark=0.5, joint_light=1.18, light_joints=0.35, tone_sd=0.07, warm=0.35,
                cool=0.25, dark=0.08, wobble_mm=10, split=0.15, crack=0.3, wear=0.8, patch=0.015, stains=0.3, seed=81,
                corner_mm=20, edge_mm=3, spalls=1.0, tilt=0.15, stain_dark=0.42, groove_mm=0, relief_scale=1.0):
    """Stone slabs in courses (old-town squares and streets). Courses run along u (the region's course_deg);
    widths `course_m` (min, median, max) across, lengths `length_m` along, both lognormal with sigma `spread`, each
    course starting at a random point (joints staggered). Hand-laid: every slab corner sits off the course lines by
    ~`wobble_mm` (courses not quite even, joints 0.6-1.7 x `joint_mm` wide and not parallel). Per slab: its own tone
    (`tone_sd`; a share `warm` beige / iron-stained, `cool` blue-grey, `dark` much darker weathered slabs), limestone
    mottling and pores, worn rounded arrises (`wear`: chipped corners, lighter edges, polished top), a share `split`
    laid as two pieces (a straight cut across or along the slab, the pieces' tones differ a little), a crack in a share
    `crack` (jagged, dark, sometimes branched), cement repairs (`patch`: whole slabs, twice as often a corner),
    dark round stains (`stains` per m2, 0.15-0.5 m: gum, oil, damp; `stain_dark` how much darker). Joints: a mix along
    their length of open dark (`joint_dark` x the stone) and light mortar / dust (`joint_light`, share
    `light_joints`). Worn (_worn): corners rounded to `corner_mm`, edges eaten back unevenly by ~`edge_mm`, `spalls`
    chips per metre of edge; each slab a little off level (`tilt`, _tilt). Tileable; the height field carries the
    rounded slab tops, joints, chips, tilts and cracks (`relief_scale` x its depth: below 1 for honed stone).
    info["slabs"]: each stone's outline in tile metres (u along the courses, v across, pixel centres; outlines past
    the tile edge wrap), for stones built as geometry (genc.proud_slabs)."""
    rng = np.random.default_rng(seed)
    ppm = n / tile_m
    base = np.asarray(base, float)
    jw = joint_mm / 1000 * ppm
    wob = wobble_mm / 1000 * ppm
    # joints: light or dark along their length (noise at ~0.3-1 m), drawn as the background
    jn = _periodic_noise(n, 1.8, seed + 1)
    jmix = _blur_wrap((jn > np.quantile(jn, 1 - light_joints)).astype(np.float32), 2.0)
    jcol = base * joint_dark
    lcol = np.minimum(base * joint_light, 235)
    img = (jcol[None, None, :] * (1 - jmix[..., None]) + lcol[None, None, :] * jmix[..., None]).astype(np.float32)
    img *= (1 + 0.08 * rng.normal(size=(n, n, 1))).astype(np.float32)
    h = np.zeros((n, n), np.float32)
    S = 4  # cv2 sub-pixel shift
    cracks, cuts = [], []
    patches = np.zeros((n, n), np.uint8)
    lab = np.zeros((n, n), np.float32)
    nlab = [0]
    PATCH = np.array([200.0, 198, 190])
    stones = []

    def chip(c):
        """Worn, chipped corners: a corner cut off now and then."""
        pts = []
        for k in range(len(c)):
            p, q, o = c[k], c[(k + 1) % len(c)], c[(k - 1) % len(c)]
            if rng.random() < 0.25 * wear:
                cut = rng.uniform(0.01, 0.04) * ppm
                pts += [p + (o - p) / (np.linalg.norm(o - p) + 1e-9) * cut, p + (q - p) / (np.linalg.norm(q - p) + 1e-9) * cut]
            else:
                pts.append(p)
        return np.asarray(pts)

    def slab_tone():
        t = base * rng.normal(1.0, tone_sd)
        r = rng.random()
        if r < warm:
            t = t * np.array([1.02, 1.0, 0.97]) * rng.uniform(0.98, 1.02)  # beige, iron-stained limestone
        elif r < warm + cool:
            t = t * np.array([0.98, 0.995, 1.02])  # blue-grey
        if rng.random() < dark:
            t = t * rng.uniform(0.84, 0.92)  # weathered darker slab (T44; round 5: 0.72-0.86 read as black patches)
        return t

    def fill(polys, tone, mark_patch=False, stone=True):
        nlab[0] += 1
        if stone:
            stones.extend(((np.asarray(q, float) + 0.5) / ppm).round(4).tolist() for q in polys)

        def draw(q):
            qq = np.round(q * S).astype(np.int32)
            cv2.fillPoly(img, [qq], tone.tolist(), cv2.LINE_AA, 2)
            cv2.fillPoly(h, [qq], 1.0, cv2.LINE_8, 2)
            cv2.fillPoly(lab, [qq], float(nlab[0]), cv2.LINE_8, 2)
            if mark_patch:
                cv2.fillPoly(patches, [qq], 1, cv2.LINE_8, 2)
        _fill_wrapped(n, polys, draw)

    y = 0.0
    for cw in _courses(rng, tile_m, *course_m, spread=spread):
        lens = _courses(rng, tile_m, *length_m, spread=spread)
        x = rng.uniform(0, tile_m)
        for L in lens:
            # corners (pixels): the course lines, each corner off them by the hand-laid wobble, joint half-widths
            # that differ per side
            c = np.array([[x, y], [x + L, y], [x + L, y + cw], [x, y + cw]]) * ppm
            hj = jw / 2 * rng.uniform(0.6, 1.7, 4)  # left, top, right, bottom half joints
            c += np.array([[hj[0], hj[1]], [-hj[2], hj[1]], [-hj[2], -hj[3]], [hj[0], -hj[3]]])
            c += np.c_[rng.normal(0, 0.5 * wob, 4), rng.normal(0, wob, 4)]
            tone = slab_tone()
            r = rng.random()
            if r < patch:  # a slab replaced by cement
                fill([chip(c)], PATCH * rng.uniform(0.95, 1.05), True)
            elif r < patch + split:  # laid as two pieces: a straight cut across (mostly) or along the slab
                if rng.random() < 0.7 or cw < 0.4:
                    t0 = rng.uniform(0.3, 0.7)
                    t1 = np.clip(t0 + rng.normal(0, 0.08), 0.2, 0.8)
                    p, q = c[0] + t0 * (c[1] - c[0]), c[3] + t1 * (c[2] - c[3])
                    pieces = [np.array([c[0], p, q, c[3]]), np.array([p, c[1], c[2], q])]
                else:
                    s0 = rng.uniform(0.35, 0.65)
                    s1 = np.clip(s0 + rng.normal(0, 0.06), 0.25, 0.75)
                    p, q = c[0] + s0 * (c[3] - c[0]), c[1] + s1 * (c[2] - c[1])
                    pieces = [np.array([c[0], c[1], q, p]), np.array([p, q, c[2], c[3]])]
                for k, pc in enumerate(pieces):
                    fill([chip(pc)], tone * (rng.normal(1.0, 0.04) if k else 1.0))
                cuts.append((p, q))
            else:
                fill([chip(c)], tone)
                if rng.random() < 2 * patch:  # a cement-repaired corner
                    k = rng.integers(4)
                    p0 = c[k]
                    a = p0 + (c[(k + 1) % 4] - p0) * rng.uniform(0.15, 0.4)
                    b = p0 + (c[(k - 1) % 4] - p0) * rng.uniform(0.2, 0.6)
                    m = (a + b) / 2 + (p0 - (a + b) / 2) * rng.uniform(-0.3, 0.2) + rng.normal(0, 0.01 * ppm, 2)
                    fill([np.array([p0, a, m, b])], PATCH * rng.uniform(0.92, 1.03), True, stone=False)
            if rng.random() < crack:
                # from a point on one long edge to one on the other (or to the end), jagged; a branch now and then
                a0 = c[0] + (c[1] - c[0]) * rng.uniform(0.15, 0.85)
                a1 = c[3] + (c[2] - c[3]) * rng.uniform(0.1, 0.9)
                cl = _jagged(rng, a0, a1, 0.012 * ppm)
                cracks.append(cl)
                if rng.random() < 0.4:
                    m = cl[rng.integers(2, len(cl) - 2)]
                    e = c[1] + (c[2] - c[1]) * rng.uniform(0.2, 0.8) if rng.random() < 0.5 else c[0] + (c[3] - c[0]) * rng.uniform(0.2, 0.8)
                    cracks.append(_jagged(rng, m, e, 0.01 * ppm, 5))
            x += L
        y += cw
    # joints cut through split slabs (drawn as joint: dark, light where the joints are light)
    jimg = (jcol[None, None, :] * (1 - jmix[..., None]) + lcol[None, None, :] * jmix[..., None]).astype(np.float32)
    cutmask = np.zeros((n, n), np.uint8)
    for p, q in cuts:
        for dx in (-n, 0, n):
            for dy in (-n, 0, n):
                qq = np.round(np.array([p, q]) + [dx, dy]).astype(np.int32)
                cv2.line(cutmask, tuple(qq[0]), tuple(qq[1]), 1, max(1, int(round(jw * rng.uniform(0.6, 1.2)))), cv2.LINE_8)
    cm = cutmask > 0
    img[cm] = jimg[cm]
    h[cm] = 0
    lab[cm] = 0
    # worn: rounded corners, uneven edges and joints, chips
    slab, spall = _worn(h > 0, ppm, rng, corner_mm / 1000, edge_mm / 1000, spalls, scale=0.03)
    gone = (h > 0) & ~slab
    img[gone] = jimg[gone]
    h[gone] = 0
    lab[~slab] = 0
    dist = cv2.distanceTransform(np.pad(slab.astype(np.uint8), 8, mode="wrap"), cv2.DIST_L2, 3)[8:-8, 8:-8]
    edge = np.clip(dist / (0.025 * ppm), 0, 1)  # 2.5 cm rounded arris
    # limestone mottling (2-10 cm), weathering across a slab (10-40 cm), pores, polish; worn arrises a little
    # lighter, then darker right at the joint
    mott = _blur_wrap(rng.normal(size=(n, n)).astype(np.float32), 0.008 * ppm)
    mott = mott / (mott.std() + 1e-6)
    weath = _blur_wrap(rng.normal(size=(n, n)).astype(np.float32), 0.07 * ppm)
    weath = weath / (weath.std() + 1e-6)
    fine = rng.normal(size=(n, n)).astype(np.float32)
    v = 1 + 0.03 * mott + 0.035 * weath + 0.035 * fine + 0.018 * _periodic_noise(n, 1.4, seed + 2)
    img[slab] *= v[slab][:, None]
    rim = slab & (edge < 1)
    img[rim] *= (1 + 0.07 * wear * np.sin(np.pi * edge[rim]))[:, None]
    img[rim & (edge < 0.3)] *= 1 + 0.06 * wear  # worn arris: lighter right at the joint (T34: white-edged joints)
    pits = (rng.random((n, n)) > 0.9985) & slab & (patches == 0)
    img[pits] *= 0.75
    # sandy grain of the weathered limestone (1-3 mm)
    grain = cv2.GaussianBlur(rng.normal(size=(n, n)).astype(np.float32), (0, 0), 0.7)
    img[slab] *= (1 + 0.05 * grain[slab] / (grain.std() + 1e-6))[:, None]
    # stains: dark round blotches 0.15-0.5 m (gum, oil, damp: T43, T44), soft edges, a little brown
    st = np.zeros((n, n), np.float32)
    k = rng.poisson(stains * tile_m ** 2)
    for _ in range(k):
        cx, cy = rng.uniform(0, n, 2)
        ax = rng.uniform(0.07, 0.25) * ppm
        ay = ax * rng.uniform(0.6, 1.0)
        d = rng.uniform(0.25, 0.7)
        for dx in (-n, 0, n):
            for dy in (-n, 0, n):
                cv2.ellipse(st, (int((cx + dx) * S), int((cy + dy) * S)), (int(ax * S), int(ay * S)), rng.uniform(0, 180),
                            0, 360, d, -1, cv2.LINE_AA, 2)
    st = np.clip(_blur_wrap(st, 0.03 * ppm), 0, 1)
    img *= (1 - stain_dark * st[..., None] * np.array([0.95, 1.0, 1.05], np.float32))
    img[slab] *= (1 - 0.08 * spall[slab])[:, None]  # fresh chips: a little shadowed
    # the joint's dark hairline core between its light worn arrises / mortar (T34 close up)
    jd = cv2.distanceTransform(np.pad((~slab).astype(np.uint8), 8, mode="wrap"), cv2.DIST_L2, 3)[8:-8, 8:-8]
    # joints: light dust / mortar and worn arris at their sides; along their middle a hairline that is dark where the
    # joint is open (share 1 - light_joints along the joint) and only a little darker where it is filled
    jt = ~slab
    img[jt] = lcol[None, :] * (0.92 + 0.05 * rng.normal(size=(int(jt.sum()), 1)))
    core = jt & (jd >= max(1.5, 0.5 * jw))
    img[core] = (jcol[None, :] * (1 - jmix[core][:, None]) + lcol[None, :] * 0.85 * jmix[core][:, None])
    hh = 0.28 + 0.45 * edge ** 0.6 + 0.03 * mott + _tilt(lab, ppm, rng, tilt * 0.5, tilt) - 0.25 * spall
    for cl in cracks:
        w = int(max(1, round(0.004 * ppm * rng.uniform(0.8, 1.6))))
        for dx in (-n, 0, n):
            for dy in (-n, 0, n):
                q = np.round((cl + [dx, dy]) * S).astype(np.int32)
                cv2.polylines(img, [q], False, (base * 0.5).tolist(), w, cv2.LINE_AA, 2)
                cv2.polylines(hh, [q], False, 0.35, w + 1, cv2.LINE_8, 2)
    if groove_mm > 0:
        # Whole repeats across both axes keep diagonal tooling seamless.
        # Alternate the direction per flag without rotating the actual courses.
        y, x = np.ogrid[:n, :n]
        img[jt] *= 1.18
        cycles = round(tile_m * 1000 / (groove_mm * np.sqrt(2)))
        flute = np.cos((x + np.where(lab % 2, y, -y)) * (2*np.pi*cycles/n))
        img[slab] *= (1 + .078*flute[slab])[:, None]
        hh[slab] += .066*flute[slab]
    hh[~slab] = 0.0
    hh = np.where(slab, np.maximum(hh, 0.08), 0.0)
    pm = patches > 0
    img[pm] = img[pm] * 0.35 + PATCH[None, :] * 0.65 * (v[pm][:, None] + 0.04 * fine[pm][:, None])
    im = _img(img, relief=(0.006 + 0.004 * wear) * relief_scale, height=np.clip(hh, 0, 1).astype(np.float32))
    im.info["slabs"] = stones
    return im


def sett_mortar(n=1024, tile_m=1.05, rows=None, sett_m=0.10, mortar_m=0.025, granite=(164, 166, 168),
                mortar=(206, 204, 198), width_m=None, nu=None, corner=8.0, speckle=(0.12, 0.15), seed=85,
                corner_mm=10, edge_mm=1.5, spalls=0.6, tilt=0.12, edge_mortar_m=0.0):
    """Granite cubes (`sett_m`, light grey salt-and-pepper granite, flat tops with sharp, slightly chipped arrises:
    superellipse exponent `corner`, ~8 = corners rounded by ~1 cm) in light mortar joints (`mortar_m`), rows along
    u, alternate rows offset by half a sett (Koper's sett lines and sett paving, T47). `speckle`: area shares of dark
    (mica) and white (feldspar) grains of 2-4 mm. width_m set: a line texture, v across exactly `rows` rows plus
    their outer joints (nu x n pixels for tile_m along); else a square tile. Worn (_worn): corners rounded to
    `corner_mm`, edges a little uneven, a few chips, each sett slightly tilted. edge_mortar_m: a line's mortar
    border outside the outer rows (a wider light edge against the asphalt, T47)."""
    rng = np.random.default_rng(seed)
    pitch = sett_m + mortar_m
    if width_m is None:
        rows = int(round(tile_m / pitch))
        tile_m = rows * pitch
        nu = nv = n
    else:
        rows = rows or 2
        k = max(1, int(round(tile_m / pitch)))
        tile_m = k * pitch
        nv = n
        nu = nu or int(round(n * tile_m / width_m))
    span_v = width_m if width_m is not None else tile_m
    ppm_u, ppm_v = nu / tile_m, nv / span_v
    img = np.zeros((nv, nu, 3), np.float32)
    img[:] = mortar
    img *= (1 + 0.05 * rng.normal(size=(nv, nu, 1))).astype(np.float32)
    h = np.zeros((nv, nu), np.float32)
    lab = np.zeros((nv, nu), np.float32)
    v0 = (span_v - rows * pitch) / 2 + mortar_m / 2 if width_m is not None else mortar_m / 2
    S = 4
    per_row = int(round(tile_m / pitch))
    for r in range(rows):
        off = (pitch / 2) * (r % 2) + rng.uniform(-0.01, 0.01)
        for j in range(-1, per_row + 1):
            u0 = j * pitch + off + mortar_m / 2
            su = sett_m * rng.uniform(0.88, 1.1)  # hand-cut cubes: sizes +-10 %, square with chipped corners
            sv = sett_m * rng.uniform(0.9, 1.05)
            tone = np.asarray(granite, float) * rng.uniform(0.92, 1.07) + rng.normal(0, 1.5, 3)
            c0 = np.array([u0 + rng.normal(0, 0.003), v0 + r * pitch + rng.normal(0, 0.0025)])
            t = np.linspace(0, 2 * np.pi, 32, endpoint=False)
            ex = 2 / (corner * rng.uniform(0.75, 1.3))  # superellipse: near-square, corners rounded ~1 cm
            cx, cy = np.sign(np.cos(t)) * np.abs(np.cos(t)) ** ex, np.sign(np.sin(t)) * np.abs(np.sin(t)) ** ex
            rot = np.radians(rng.normal(0, 2.5))  # set by hand: a little turned
            ox, oy = cx * su / 2, cy * sv / 2
            ox, oy = ox * np.cos(rot) - oy * np.sin(rot), ox * np.sin(rot) + oy * np.cos(rot)
            pts = c0 + np.c_[su / 2 + ox, sv / 2 + oy] + rng.normal(0, 0.001, (32, 2))
            lid = float(r * (per_row + 2) + j + 2)
            for du in (-tile_m, 0.0, tile_m):
                q = np.round(np.c_[(pts[:, 0] + du) * ppm_u, pts[:, 1] * ppm_v] * S).astype(np.int32)
                cv2.fillPoly(img, [q], tone.tolist(), cv2.LINE_AA, 2)
                cv2.fillPoly(h, [q], 1.0, cv2.LINE_8, 2)
                cv2.fillPoly(lab, [q], lid, cv2.LINE_8, 2)
    ppm_m = min(ppm_u, ppm_v)
    sett, spall = _worn(h > 0, ppm_m, rng, corner_mm / 1000, edge_mm / 1000, spalls, scale=0.006)
    gone = (h > 0) & ~sett
    img[gone] = np.asarray(mortar, np.float32) * (1 + 0.05 * rng.normal(size=(int(gone.sum()), 1))).astype(np.float32)
    lab[~sett] = 0
    dist = cv2.distanceTransform(sett.astype(np.uint8), cv2.DIST_L2, 3)
    dome = np.clip(dist / (0.006 * min(ppm_u, ppm_v)), 0, 1) ** 0.5  # flat top, a 6 mm worn arris
    # granite grains 2-4 mm: a smooth random field at grain size, its tails are the dark and white grains
    g = cv2.GaussianBlur(rng.normal(size=(nv, nu)).astype(np.float32), (0, 0), max(0.5, 0.0012 * min(ppm_u, ppm_v)))
    g = (g - g.mean()) / (g.std() + 1e-6)
    dk, wh = g > np.quantile(g, 1 - speckle[0]), g < np.quantile(g, speckle[1])
    img[sett] *= (1 + 0.06 * g[sett])[:, None]
    img[sett & dk] *= 0.5  # black mica / hornblende
    img[sett & wh] *= 1.22  # white feldspar / quartz
    img[sett] *= (0.86 + 0.14 * dome[sett])[:, None]
    # mortar: a little dirt along the setts and in its pores
    md = np.clip(dist == 0, 0, 1) & (cv2.distanceTransform((~sett).astype(np.uint8), cv2.DIST_L2, 3) < 0.004 * min(ppm_u, ppm_v))
    img[md] *= 0.9
    img[sett] *= (1 - 0.1 * spall[sett])[:, None]
    hh = np.where(sett, 0.4 + 0.5 * dome + _tilt(lab, ppm_m, rng, tilt, tilt * 2) - 0.3 * spall, 0.2).astype(np.float32)
    return _img(img, relief=0.006, height=cv2.GaussianBlur(np.clip(hh, 0, 1), (0, 0), 1.0))


def stone_band(n=128, tile_m=4.0, width_m=0.24, length_m=(0.8, 1.2, 1.6), base=(214, 212, 204), seed=87):
    """Light Istrian limestone strip as a line texture: v across the strip (a dark joint along both edges), u along
    (tile_m), pieces of `length_m` with thin joints; polished, faint veins and pores."""
    rng = np.random.default_rng(seed)
    nv = n
    nu = int(round(n * tile_m / width_m))
    ppm = nv / width_m
    img = np.zeros((nv, nu, 3), np.float32)
    img[:] = np.asarray(base) * 0.78  # joints: dust-filled, not black
    h = np.zeros((nv, nu), np.float32)
    jw = 0.006 * ppm
    x = 0.0
    for L in _courses(rng, tile_m, *length_m):
        tone = np.asarray(base, float) * rng.normal(1.0, 0.03)
        q = np.array([[x * ppm + jw / 2, jw / 2], [(x + L) * ppm - jw / 2, jw / 2], [(x + L) * ppm - jw / 2, nv - jw / 2],
                      [x * ppm + jw / 2, nv - jw / 2]])
        q += rng.normal(0, 0.002 * ppm, q.shape)
        cv2.fillPoly(img, [np.round(q * 4).astype(np.int32)], tone.tolist(), cv2.LINE_AA, 2)
        cv2.fillPoly(h, [np.round(q * 4).astype(np.int32)], 1.0, cv2.LINE_8, 2)
        x += L
    st, spall = _worn(h > 0, ppm, rng, 0.012, 0.002, 0.8, scale=0.01)
    img[(h > 0) & ~st] = np.asarray(base) * 0.78
    v = 1 + 0.02 * rng.normal(size=(nv, nu)) + 0.02 * _blur_wrap(rng.normal(size=(nv, nu)).astype(np.float32), 0.01 * ppm) * 8 - 0.06 * spall
    img[st] *= v[st][:, None]
    pits = (rng.random((nv, nu)) > 0.998) & st
    img[pits] *= 0.7
    dist = cv2.distanceTransform(st.astype(np.uint8), cv2.DIST_L2, 3)
    edge = np.clip(dist / (0.012 * ppm), 0, 1)
    img[st] *= (0.92 + 0.08 * edge[st])[:, None]
    return _img(img, relief=0.004, height=np.where(st, 0.3 + 0.7 * edge - 0.3 * spall, 0.0).astype(np.float32))


def drain_channel(n=256, tile_m=3.0, width_m=0.45, unit_m=1.0, slots=7, grate_every=3, base=(204, 204, 200), seed=89,
                  slot_w_m=0.018, slot_l_m=0.15, slot_pitch_m=0.055):
    """Flush dished drainage gutter of light limestone units (line texture, v across the width, u along tile_m):
    units `unit_m` long, thin worn joints between them and along the edges (dust-filled, like the slab joints, never a
    dark outline: that read as a raised kerb, T33), a faint damp band in the dish, one unit in `grate_every` with a
    group of `slots` transverse slots (`slot_w_m` x `slot_l_m`, T33). The dish itself is geometry (genc: the drape
    lowers the line by DISH_M at its centre); the height map only carries the joints, chips and pores."""
    rng = np.random.default_rng(seed)
    nv = n
    nu = int(round(n * tile_m / width_m))
    ppm = nv / width_m
    vv = (np.arange(nv) + 0.5) / nv - 0.5  # -0.5 .. 0.5 across
    dish = np.clip(1 - (vv / 0.42) ** 2, 0, 1)
    img = np.ones((nv, nu, 3), np.float32) * np.asarray(base, np.float32)
    img *= (1 - 0.06 * dish ** 3)[:, None, None]  # a little darker (damp, dust) along the bottom of the dish
    mott = _blur_wrap(rng.normal(size=(nv, nu)).astype(np.float32), 0.01 * ppm)
    img *= (1 + 0.03 * rng.normal(size=(nv, nu, 1)) + 0.03 * (mott / (mott.std() + 1e-6))[..., None]).astype(np.float32)
    units = int(round(tile_m / unit_m))
    ul = tile_m / units
    body = np.ones((nv, nu), bool)
    jw = max(1, int(round(0.004 * ppm)))
    body[:jw] = body[-jw:] = False
    for k in range(units):
        x = int(round(k * ul * ppm))
        body[:, max(0, x - jw):x + jw] = False
        body[:, int((k * ul) * ppm):int(((k + 1) * ul) * ppm)] &= True
        img[:, int((k * ul) * ppm):int(((k + 1) * ul) * ppm)] *= rng.uniform(0.97, 1.03)
    body, spall = _worn(body, ppm, rng, 0.015, 0.002, 1.0, scale=0.01)
    img[~body] *= 0.82
    img[body] *= (1 - 0.08 * spall[body])[:, None]
    h = np.where(body, 0.7 - 0.3 * spall, 0.35).astype(np.float32)
    for k in range(units):
        if k % grate_every == 0:
            cx = (k + 0.5) * ul * ppm
            for sl in range(slots):
                sx = cx + (sl - (slots - 1) / 2) * slot_pitch_m * ppm
                y0, y1 = int(nv * 0.5 - slot_l_m / 2 * ppm), int(nv * 0.5 + slot_l_m / 2 * ppm)
                x0, x1 = int(sx - slot_w_m / 2 * ppm), int(sx + slot_w_m / 2 * ppm)
                cv2.rectangle(img, (x0, y0), (x1, y1), (30, 29, 28), -1, cv2.LINE_AA)
                cv2.rectangle(h, (x0, y0), (x1, y1), 0.0, -1)
    pits = rng.random((nv, nu)) > 0.997
    img[pits] *= 0.75
    return _img(img, relief=0.01, height=cv2.GaussianBlur(h, (0, 0), 0.8))


def slot_drain(n=64, tile_m=2.0, width_m=0.10, seed=91):
    """Narrow grooved drain / slot between slabs (T44): dark wet groove with stone lips (line texture)."""
    rng = np.random.default_rng(seed)
    nv = n
    nu = int(round(n * tile_m / width_m))
    vv = (np.arange(nv) + 0.5) / nv - 0.5
    groove = np.clip(1 - (np.abs(vv) / 0.28) ** 3, 0, 1)
    img = np.ones((nv, nu, 3), np.float32) * np.array([150.0, 148, 142])
    img *= (1 - 0.72 * groove)[:, None, None]
    img *= (1 + 0.06 * rng.normal(size=(nv, nu, 1))).astype(np.float32)
    h = np.repeat((1 - groove)[:, None], nu, 1).astype(np.float32)
    return _img(img, relief=0.03, height=h)


# ================================================================================================ structure faces
def rubble(n=1024, tile_m=2.0, rows_m=(0.12, 0.18, 0.28), mortar=(150, 144, 132), seed=97):
    """Old rubble-stone wall (retaining and garden walls, T02): irregular roughly coursed stones 0.15-0.45 m long in
    rows of `rows_m`, rounded weathered faces, uneven recessed mortar joints 1-3 cm; tones grey to ochre limestone and
    sandstone, some darker (damp, moss at the joints). Rows run along u (horizontal on a wall face)."""
    from scipy.spatial import cKDTree

    rng = np.random.default_rng(seed)
    ppm = n / tile_m
    seeds = []
    y = 0.0
    for h in _courses(rng, tile_m, *rows_m, spread=0.3):
        x = rng.uniform(0, tile_m)
        for L in _courses(rng, tile_m, h * 1.4, h * 2.2, h * 3.5, spread=0.35):
            seeds.append((x + L / 2 + rng.normal(0, 0.02), y + h / 2 + rng.normal(0, 0.15 * h)))
            x += L
        y += h
    S = np.asarray(seeds) % tile_m
    # anisotropic nearest seed (stones longer than high): scale u by 0.55, wrapped copies
    sc = np.array([0.55, 1.0])
    P = np.vstack([S + [dx, dy] for dx in (-tile_m, 0, tile_m) for dy in (-tile_m, 0, tile_m)]) * sc
    idx = np.tile(np.arange(len(S)), 9)
    g = (np.arange(n) + 0.5) / ppm
    gu, gv = np.meshgrid(g, g)
    # wobbly stone outlines: the lookup is displaced by smooth noise (no straight Voronoi edges)
    wob = 0.012 * ppm
    du = _blur_wrap(rng.normal(size=(n, n)).astype(np.float32), 0.03 * ppm)
    dv = _blur_wrap(rng.normal(size=(n, n)).astype(np.float32), 0.03 * ppm)
    du, dv = du / (du.std() + 1e-6) * wob / ppm, dv / (dv.std() + 1e-6) * wob / ppm
    Q = np.c_[(gu + du).ravel(), (gv + dv).ravel()] * sc
    d, j = cKDTree(P).query(Q, k=2)
    lab = idx[j[:, 0]].reshape(n, n)
    gap = (d[:, 1] - d[:, 0]).reshape(n, n) * ppm  # ~ distance to the joint (px, in scaled units)
    jw = rng.uniform(0.006, 0.016, len(S)) * ppm  # per stone half joint
    stone = gap > jw[lab]
    tones = np.asarray([[150, 146, 138], [168, 158, 138], [132, 128, 122], [176, 170, 156], [120, 112, 98]], float)
    pick = tones[rng.choice(len(tones), len(S), p=[0.32, 0.25, 0.2, 0.13, 0.1])] * rng.normal(1, 0.06, (len(S), 1))
    img = np.where(stone[..., None], pick[lab], np.asarray(mortar, float)).astype(np.float32)
    dome = np.clip((gap - jw[lab]) / (0.035 * ppm), 0, 1) ** 0.5
    mott = _blur_wrap(rng.normal(size=(n, n)).astype(np.float32), 0.01 * ppm)
    mott /= mott.std() + 1e-6
    fine = rng.normal(size=(n, n)).astype(np.float32)
    img *= (1 + 0.05 * mott + 0.04 * fine)[..., None]
    img[stone] *= (0.8 + 0.2 * dome[stone])[:, None]  # rounded faces darker towards the joints
    img[~stone] *= (0.75 + 0.1 * fine[~stone])[:, None]  # recessed mortar in shade
    damp = np.clip(_periodic_noise(n, 0.7, seed + 3), 0, None)
    img *= (1 - 0.15 * damp)[..., None] * np.array([1.0, 1.02, 0.95], np.float32)
    h = np.where(stone, 0.35 + 0.65 * dome + 0.05 * mott, 0.05).astype(np.float32)
    return _img(img, relief=0.03, height=np.clip(h, 0, 1))


def plaster(n=512, tile_m=2.0, base=(206, 202, 192), seed=99):
    """Rendered wall: off-white with a coarse float finish, soft stains and a few hairline cracks."""
    rng = np.random.default_rng(seed)
    img = np.zeros((n, n, 3), np.float32) + np.asarray(base, np.float32)
    v = 0.05 * _periodic_noise(n, 0.6, seed) + 0.025 * _periodic_noise(n, 0.15, seed + 1) + 0.03 * rng.normal(size=(n, n))
    img *= (1 + v[..., None]).astype(np.float32)
    h = (0.5 + 2 * v).astype(np.float32)
    for _ in range(3):
        p0 = rng.uniform(0, n, 2)
        cl = _jagged(rng, p0, p0 + rng.normal(0, 0.15 * n, 2), 0.01 * n, 9)
        cv2.polylines(img, [np.round(cl).astype(np.int32)], False, (base[0] * 0.7, base[1] * 0.7, base[2] * 0.7), 1, cv2.LINE_AA)
    return _img(img, relief=0.003, height=np.clip(h, 0, 1))
