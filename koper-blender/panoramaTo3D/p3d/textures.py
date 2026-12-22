"""Generated material textures. Nothing here copies photo pixels: the colours are medians measured on the
facade sheets and the patterns (slats, perforation, joints, reflections) are drawn to resemble what the
photos show. All textures tile horizontally; noise textures tile in both directions.
"""
from __future__ import annotations

import io

import numpy as np
from PIL import Image, ImageFilter


def _periodic_noise(n: int, beta: float, seed: int) -> np.ndarray:
    """1/f^beta noise that wraps around in both directions, unit standard deviation."""
    rng = np.random.default_rng(seed)
    f = np.fft.fftfreq(n)
    fx, fy = np.meshgrid(f, f)
    r = np.hypot(fx, fy)
    r[0, 0] = 1.0
    spec = (rng.normal(size=(n, n)) + 1j * rng.normal(size=(n, n))) / r**beta
    spec[0, 0] = 0
    x = np.fft.ifft2(spec).real
    return x / x.std()


def _img(a: np.ndarray, jpeg: bool = True, relief: float = 0.0, height: np.ndarray | None = None) -> Image.Image:
    """Albedo image. With relief > 0 it also carries a height field (im.info["height"], 0..1, defaulting to the
    albedo's brightness: joints, gaps and holes are dark and low) and its depth in metres (im.info["relief"]),
    from which the kit derives normal, occlusion and roughness maps (surface_maps)."""
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    if jpeg and im.mode == "RGB":  # keep the GLB small: opaque textures are stored as JPEG
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=88)
        buf.seek(0)
        im = Image.open(buf)
        im.load()
    if relief > 0:
        h = np.asarray(a, float).mean(-1) if height is None else np.asarray(height, float)
        h = (h - h.min()) / (np.ptp(h) + 1e-9)
        im.info["height"], im.info["relief"] = h, relief
    return im


def surface_maps(tex: Image.Image, tile_m=(1.0, 1.0), rough=0.9, metal=0.0, *, lossless=False):
    """Normal map (tangent space, +y up as glTF expects), ORM map (R occlusion, G roughness, B metal) and a
    height map, from the height field a generator attached to `tex`. None when it has none."""
    h = tex.info.get("height")
    if h is None:
        return None
    relief = tex.info["relief"]
    H, W = h.shape
    du, dv = tile_m[0] / W, tile_m[1] / H  # metres per pixel
    z = h * relief
    dzdx = (np.roll(z, -1, 1) - np.roll(z, 1, 1)) / (2 * du)
    dzdup = -(np.roll(z, -1, 0) - np.roll(z, 1, 0)) / (2 * dv)  # rows run downwards, "up" is -row
    n = np.dstack([-dzdx, -dzdup, np.ones_like(z)])
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    normal = _img((n + 1) * 127.5, jpeg=not lossless)
    blur = np.asarray(Image.fromarray((h * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3)), float) / 255
    # A normalized height field alone makes fine pores as dark as deep joints.
    ao = 1 - np.clip((blur - h) * 2.0 * tex.info.get("cavity_strength", 1.0), 0, 0.45)
    r = np.clip(rough * (0.92 + 0.16 * (1 - h)), 0.02, 1.0)  # cavities duller
    r = tex.info.get("roughness_map", r)
    if "metallic_map" in tex.info:
        # Lossless packing prevents JPEG chroma bleed across iron/concrete edges.
        orm = _img(np.dstack([ao, r, tex.info["metallic_map"]]) * 255, jpeg=False)
    else:
        orm = _img(np.dstack([ao * 255, r * 255, np.full_like(h, metal * 255)]), jpeg=not lossless)
    height = Image.fromarray((h * 65535).astype(np.uint16))
    return normal, orm, height


def grain(base, n=256, low=0.03, fine=0.012, seed=0) -> Image.Image:
    """Even surface with soft mottling and a little grain: render, concrete, gravel, asphalt."""
    v = 1 + low * _periodic_noise(n, 1.7, seed) + fine * np.random.default_rng(seed + 1).normal(size=(n, n))
    return _img(np.asarray(base, float)[None, None, :] * v[..., None], relief=0.002)


def streaks(base, n=256, amount=0.07, seed=0) -> Image.Image:
    """Weathered panel (rusty steel, stained concrete): soft run-off streaks running down, a little mottling."""
    rng = np.random.default_rng(seed)
    x = _periodic_noise(n, 1.2, seed)
    s = sum(np.roll(x, k, axis=0) for k in range(0, n // 3, 4)) / len(range(0, n // 3, 4))  # smear downwards
    s = s / (s.std() + 1e-9)
    v = 1 + amount * s + 0.25 * amount * _periodic_noise(n, 1.8, seed + 1) + 0.01 * rng.normal(size=(n, n))
    return _img(np.asarray(base, float)[None, None, :] * v[..., None], relief=0.002)


def paving(base, n=256, slabs=4, seed=3) -> Image.Image:
    """Square pavers with dark joints and a slight tone difference between slabs."""
    rng = np.random.default_rng(seed)
    step = n // slabs
    tone = np.kron(1 + 0.035 * rng.normal(size=(slabs, slabs)), np.ones((step, step)))
    v = tone * (1 + 0.02 * _periodic_noise(n, 1.5, seed) + 0.012 * rng.normal(size=(n, n)))
    v[::step, :] *= 0.72
    v[:, ::step] *= 0.72
    return _img(np.asarray(base, float)[None, None, :] * v[..., None], relief=0.008)


def _slats(h, w, base, n_slats, rng):
    """External venetian blind: each slat is lit along its top edge and shadowed along its bottom."""
    base = np.asarray(base, float)
    out = np.zeros((h, w, 3))
    edges = np.linspace(0, h, n_slats + 1).round().astype(int)
    for i in range(n_slats):
        y0, y1 = edges[i], edges[i + 1]
        t = np.linspace(0, 1, max(1, y1 - y0))[:, None]
        prof = (1.12 - 0.3 * t) * (1 + 0.03 * rng.normal())
        prof[:1] = 1.38
        prof[-1:] = 0.5
        out[y0:y1] = base[None, None, :] * prof[..., None]
    for x in (int(w * 0.22), int(w * 0.78)):  # ladder tapes
        out[:, x:x + 1] *= 0.8
    return out


def _glass(h, w, top=(66, 86, 112), bottom=(24, 30, 40)):
    """Dark glazing: the upper part reflects sky, the lower part is the dark room behind."""
    t = np.linspace(0, 1, h)[:, None, None] ** 0.8
    g = np.asarray(top, float) * (1 - t) + np.asarray(bottom, float) * t
    return np.broadcast_to(g, (h, w, 3)).copy()


def _curtain(h, w, rng, colour=(168, 176, 186), part=0.18):
    """Light curtains behind the glass, parted in the middle, with soft vertical folds."""
    x = np.linspace(0, 1, w)
    folds = 0.82 + 0.1 * np.sin(x * np.pi * 14 + rng.uniform(0, 6)) + 0.05 * np.sin(x * np.pi * 37)
    c = np.asarray(colour, float)[None, None, :] * folds[None, :, None] * np.linspace(0.95, 0.7, h)[:, None, None]
    mask = (np.abs(x - 0.5) > part / 2).astype(float)[None, :, None]
    return c, np.broadcast_to(mask, (h, w, 1))


def blind(base=(58, 68, 86), h=256, w=64, slats=18, seed=5) -> Image.Image:
    return _img(_slats(h, w, base, slats, np.random.default_rng(seed)), relief=0.012)


def blind_half(base=(58, 68, 86), h=256, w=64, seed=6) -> Image.Image:
    """Blind lowered over the upper part, glass and a curtain below."""
    rng = np.random.default_rng(seed)
    g = _glass(h, w)
    c, m = _curtain(h, w, rng)
    g = g * (1 - 0.55 * m) + c * 0.55 * m
    cut = int(h * 0.46)
    g[:cut] = _slats(cut, w, base, 10, rng)
    g[cut:cut + 3] = np.asarray(base, float) * 0.45
    return _img(g, relief=0.008)


def glass_dark(h=256, w=64) -> Image.Image:
    g = _glass(h, w)
    x = np.linspace(0, 1, w)[None, :, None]
    y = np.linspace(0, 1, h)[:, None, None]
    g += 22 * np.exp(-((x - 0.25 - 0.5 * y) ** 2) / 0.012) * np.array([0.9, 1.0, 1.15])  # a soft diagonal sky streak
    return _img(g)


def glass_curtain(h=256, w=64, seed=8) -> Image.Image:
    rng = np.random.default_rng(seed)
    g = _glass(h, w, top=(92, 112, 138), bottom=(40, 48, 60))
    c, m = _curtain(h, w, rng)
    return _img(g * (1 - 0.72 * m) + c * 0.72 * m)


def shop_glass(n=256, seed=9, sky=(112, 134, 158), room=(34, 40, 46), lawn=(66, 76, 62)) -> Image.Image:
    """Shopfront: sky reflected at the top, a dark interior, lawn and street reflected at the bottom."""
    y = np.linspace(0, 1, n)[:, None]
    sky, room, lawn = np.array(sky, float), np.array(room, float), np.array(lawn, float)
    w_sky = np.clip(1 - y / 0.3, 0, 1) ** 1.3
    w_lawn = np.clip((y - 0.62) / 0.38, 0, 1) ** 1.2 * 0.75
    a = sky * w_sky[..., None] + lawn * w_lawn[..., None] + room * (1 - w_sky - w_lawn)[..., None]
    a = np.broadcast_to(a, (n, n, 3)).copy()
    blobs = np.clip(_periodic_noise(n, 2.4, seed), 0, None)[..., None]  # dim lights and shapes inside
    a += 16 * blobs * (1 - w_sky - w_lawn)[..., None]
    return _img(a)


def mesh(n=256, base=(132, 138, 142), rails=True) -> Image.Image:
    """Perforated metal panel (RGBA): the holes let about half the light through, the frame is solid."""
    rgb = np.broadcast_to(np.asarray(base, float), (n, n, 3)).copy()
    alpha = np.full((n, n), 0.93)
    yy, xx = np.mgrid[0:n, 0:n]
    pitch = 6  # about 2.3 cm on a one-metre panel: reads as a grey veil from the street, as in the photos
    hole = (((xx % pitch) - pitch / 2) ** 2 + (((yy + (xx // pitch % 2) * pitch // 2) % pitch) - pitch / 2) ** 2) < 3.3
    rgb[hole] = np.asarray(base, float) * 0.72
    alpha[hole] = 0.7
    frame = np.zeros((n, n), bool)
    frame[:, :5] = frame[:, -5:] = True
    if rails:
        frame[:9] = frame[-7:] = True
    rgb[frame] = np.asarray(base, float) * 0.8
    alpha[frame] = 1.0
    im = Image.fromarray(np.dstack([rgb, alpha * 255]).clip(0, 255).astype(np.uint8), "RGBA")
    im.info["height"] = np.where(frame, 1.0, np.where(hole, 0.0, 0.6))
    im.info["relief"] = 0.003
    return im


def glass_rail(n=128, base=(166, 176, 180)) -> Image.Image:
    """Frosted glass railing panel (RGBA) with a handrail along the top and a joint at the panel edge."""
    y = np.linspace(0, 1, n)[:, None, None]
    rgb = np.broadcast_to(np.asarray(base, float) * (1.06 - 0.14 * y), (n, n, 3)).copy()
    alpha = np.broadcast_to(0.5 + 0.12 * y[..., 0], (n, n)).copy()
    alpha[int(n * 0.86):] = 0.8          # the glass covers the slab edge here
    rgb[:5] = (112, 120, 126)
    alpha[:5] = 0.97
    rgb[:, :2] = (118, 128, 134)
    alpha[:, :2] = 0.9
    return Image.fromarray(np.dstack([rgb, alpha * 255]).clip(0, 255).astype(np.uint8), "RGBA")


def ribbed_panel(n=128, base=(178, 177, 168), ribs=0.02) -> Image.Image:
    """Opaque grey balcony panel with fine vertical ribs and a top rail."""
    x = np.arange(n)
    v = 1 + ribs * np.sign(np.sin(x * 2 * np.pi / 6))
    a = np.asarray(base, float)[None, None, :] * v[None, :, None] * np.linspace(1.03, 0.94, n)[:, None, None]
    a = np.broadcast_to(a, (n, n, 3)).copy()
    a[:4] = np.asarray(base, float) * 0.7
    a[:, :2] = np.asarray(base, float) * 0.78
    return _img(a, relief=0.004)


def soften(im: Image.Image, r=0.6) -> Image.Image:
    return im.filter(ImageFilter.GaussianBlur(r))


def planks(base=(160, 136, 118), n=256, boards=8, seed=21) -> Image.Image:
    """Wooden decking: boards along u with dark gaps and a slight tone difference per board."""
    rng = np.random.default_rng(seed)
    step = n // boards
    tone = np.repeat(1 + 0.06 * rng.normal(size=boards), step)[:, None]
    grain_ = 1 + 0.03 * np.sin(np.linspace(0, 40, n))[None, :] * rng.uniform(0.5, 1.5, size=(n, 1))
    v = tone * grain_ * (1 + 0.015 * rng.normal(size=(n, n)))
    v[::step] *= 0.55
    return _img(np.asarray(base, float)[None, None, :] * v[..., None], relief=0.006)


def turf(base=(88, 112, 76), n=256, seed=22) -> Image.Image:
    """Artificial or real lawn seen from above: fine grain, slight mowing stripes."""
    v = 1 + 0.03 * _periodic_noise(n, 1.4, seed) + 0.06 * np.random.default_rng(seed).normal(size=(n, n))
    v *= 1 + 0.03 * np.sign(np.sin(np.linspace(0, 4 * np.pi, n)))[None, :]
    return _img(np.asarray(base, float)[None, None, :] * v[..., None], relief=0.008)


def grass_pavers(n=256, cells=4, concrete=(168, 166, 158), grass=(92, 112, 70), seed=25, rib=0.28) -> Image.Image:
    """Concrete grass pavers: a grid of concrete ribs with grass in the openings."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:n, 0:n]
    step = n // cells
    rib = ((xx % step) < step * rib) | ((yy % step) < step * rib)
    g = np.asarray(grass, float) * (1 + 0.12 * rng.normal(size=(n, n)))[..., None]
    c = np.asarray(concrete, float) * (1 + 0.03 * _periodic_noise(n, 1.6, seed))[..., None]
    a = np.where(rib[..., None], c, g)
    return _img(a, relief=0.02, height=rib.astype(float) + 0.1 * rng.random((n, n)))


def asphalt(base=(96, 99, 103), n=256, seed=26, cracks=True) -> Image.Image:
    """Asphalt: fine aggregate, some larger mottling and a few dark cracks."""
    rng = np.random.default_rng(seed)
    v = 1 + 0.035 * _periodic_noise(n, 1.8, seed) + 0.07 * rng.normal(size=(n, n))
    h = 0.5 + 0.5 * rng.normal(size=(n, n)).clip(-1, 1)
    if cracks:
        for _ in range(3):
            x = rng.uniform(0, n)
            for y in range(n):
                x += rng.normal(0, 0.8)
                xi = int(x) % n
                v[y, xi] *= 0.6
                h[y, xi] = 0
    return _img(np.asarray(base, float)[None, None, :] * v[..., None], relief=0.004, height=h)


def paint(n=64, base=(232, 232, 226), seed=27) -> Image.Image:
    """Road marking paint: worn white with darker aggregate showing through."""
    rng = np.random.default_rng(seed)
    v = 1 - 0.12 * np.clip(rng.normal(size=(n, n)), 0, None) - 0.04 * _periodic_noise(n, 1.5, seed)
    return _img(np.asarray(base, float)[None, None, :] * v[..., None], relief=0.002)


def sign_face(kind: str, n=256) -> Image.Image:
    """Traffic sign faces (RGBA, transparent outside the plate): give_way, no_stopping, no_parking."""
    yy, xx = (np.mgrid[0:n, 0:n] + 0.5) / n
    rgba = np.zeros((n, n, 4))
    red, white, blue = np.array([200, 30, 35, 255.0]), np.array([245, 245, 240, 255.0]), np.array([20, 70, 160, 255.0])
    if kind == "delineator":  # yellow plate with black diagonal bands (keep-left/right marker on islands)
        yellow, black = np.array([235, 190, 20, 255.0]), np.array([25, 25, 25, 255.0])
        band = ((xx + yy) * 4) % 1.0 < 0.5
        rgba[:] = np.where(band[..., None], black, yellow)
        return Image.fromarray(rgba.astype(np.uint8), "RGBA")
    if kind == "right":  # mandatory direction: white arrow pointing right (roundabout islands here)
        r = np.hypot(xx - 0.5, yy - 0.5)
        rgba[r < 0.49] = white
        rgba[r < 0.46] = blue
        x, y = xx - 0.5, yy - 0.5
        shaft = (np.abs(y) < 0.05) & (x > -0.3) & (x < 0.1)
        head = (x >= 0.05) & (x < 0.3) & (np.abs(y) < (0.3 - x) * 0.85)
        rgba[shaft | head] = white
        return Image.fromarray(rgba.astype(np.uint8), "RGBA")
    if kind in ("keep_right", "roundabout"):  # blue disc with white symbols (mandatory signs)
        r = np.hypot(xx - 0.5, yy - 0.5)
        rgba[r < 0.49] = white
        rgba[r < 0.46] = blue
        if kind == "keep_right":  # arrow down to the right
            t = ((xx - 0.5) + (yy - 0.5)) / 1.414
            q = np.abs((xx - 0.5) - (yy - 0.5)) / 1.414
            shaft = (q < 0.05) & (t > -0.28) & (t < 0.12)
            head = (t >= 0.08) & (t < 0.3) & (q < (0.3 - t) * 0.9)
            rgba[shaft | head] = white
        else:  # three arrows chasing round a ring
            ang = (np.degrees(np.arctan2(yy - 0.5, xx - 0.5)) + 360) % 120
            ring = (r > 0.2) & (r < 0.29) & (ang > 25)
            head = (ang <= 25) & (np.abs(r - 0.245) < 0.006 * (25 - ang) + 0.01) & (r > 0.14) & (r < 0.35)
            rgba[ring | head] = white
        return Image.fromarray(rgba.astype(np.uint8), "RGBA")
    if kind == "give_way":  # point-down triangle, red border, white inside
        def inside(m):
            return (yy > m) & (yy < 1 - m * 0.5) & (np.abs(xx - 0.5) < (1 - yy - m * 0.5) / (2 * 0.866) * 0.866 * 1.155 - m * 0.3)
        rgba[inside(0.02)] = red
        rgba[inside(0.15)] = white
    else:  # round: red ring, blue field, red bar(s)
        r = np.hypot(xx - 0.5, yy - 0.5)
        rgba[r < 0.49] = red
        rgba[r < 0.38] = blue
        d1 = np.abs((xx - 0.5) - (yy - 0.5)) / 1.414
        d2 = np.abs((xx - 0.5) + (yy - 0.5)) / 1.414
        bar = (d2 < 0.045) & (r < 0.4)
        if kind == "no_stopping":
            bar |= (d1 < 0.045) & (r < 0.4)
        rgba[bar] = red
    return Image.fromarray(rgba.astype(np.uint8), "RGBA")


def foliage(base=(62, 92, 48), n=256, seed=40) -> Image.Image:
    """Needle or leaf mass seen from a few metres: clumps with light tips and dark gaps between them."""
    rng = np.random.default_rng(seed)
    clumps = _periodic_noise(n, 2.2, seed)
    fine = _periodic_noise(n, 0.9, seed + 1)
    h = np.clip(0.55 + 0.25 * clumps + 0.12 * fine, 0, 1)
    tone = 0.55 + 0.75 * h
    hue = np.asarray(base, float)[None, None, :] * tone[..., None]
    hue[..., 0] += 10 * (h - 0.5)  # tips a little yellower
    # gentle relief: a steep normal map on fine noise tips most normals sideways and the crown renders black
    smooth = np.asarray(Image.fromarray((h * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2)), float) / 255
    return _img(hue, relief=0.012, height=smooth)


def bark(base=(112, 82, 66), n=256, seed=41, plates=7) -> Image.Image:
    """Pine-like bark: vertical plates with dark furrows; u runs around the trunk."""
    rng = np.random.default_rng(seed)
    x = np.linspace(0, plates * 2 * np.pi, n, endpoint=False)
    wob = 0.6 * _periodic_noise(n, 2.5, seed)
    ridge = np.cos(x[None, :] + wob) * 0.5 + 0.5
    h = np.clip(ridge ** 0.6 + 0.15 * _periodic_noise(n, 1.2, seed + 1), 0, 1)
    v = 0.55 + 0.6 * h
    return _img(np.asarray(base, float)[None, None, :] * v[..., None], relief=0.015, height=h)


def soil(base=(118, 98, 76), n=256, seed=42) -> Image.Image:
    """Bare soil / worn earth: clods, small stones."""
    rng = np.random.default_rng(seed)
    h = np.clip(0.5 + 0.2 * _periodic_noise(n, 1.6, seed) + 0.15 * rng.normal(size=(n, n)), 0, 1)
    stones = rng.random((n, n)) > 0.985
    a = np.asarray(base, float)[None, None, :] * (0.75 + 0.5 * h)[..., None]
    a[stones] = (150, 146, 138)
    h[stones] = 1.0
    return _img(a, relief=0.01, height=h)


def litter(base=(120, 92, 62), n=256, seed=43) -> Image.Image:
    """Pine needle and cone litter on the ground."""
    rng = np.random.default_rng(seed)
    img = np.asarray(base, float)[None, None, :] * (0.8 + 0.2 * _periodic_noise(n, 1.8, seed))[..., None]
    h = np.full((n, n), 0.4)
    for _ in range(900):  # needles as short dark and light strokes
        x, y, ang, L = rng.uniform(0, n), rng.uniform(0, n), rng.uniform(0, np.pi), rng.uniform(4, 10)
        t = np.linspace(0, L, 12)
        xs = ((x + np.cos(ang) * t) % n).astype(int)
        ys = ((y + np.sin(ang) * t) % n).astype(int)
        c = rng.choice([0.6, 1.25])
        img[ys, xs] = np.asarray(base, float) * c
        h[ys, xs] = 0.8
    return _img(img, relief=0.008, height=h)


def manhole(n=128, iron=(62, 60, 58), seed=44) -> Image.Image:
    """Round cast-iron cover (RGBA, transparent outside): rim, concentric pattern, two pick holes."""
    yy, xx = (np.mgrid[0:n, 0:n] + 0.5) / n - 0.5
    r = np.hypot(xx, yy)
    rng = np.random.default_rng(seed)
    v = 0.9 + 0.1 * np.cos(r * 2 * np.pi * 14) + 0.05 * rng.normal(size=(n, n))
    v[(np.abs(xx) % 0.08 < 0.02) & (r < 0.38)] *= 0.8  # waffle grip
    rgb = np.asarray(iron, float)[None, None, :] * v[..., None]
    rim = (r > 0.44) & (r < 0.5)
    rgb[rim] = np.asarray(iron, float) * 1.25
    for cx in (-0.2, 0.2):
        rgb[np.hypot(xx - cx, yy) < 0.025] = 20
    a = (r < 0.5).astype(float) * 255
    im = Image.fromarray(np.dstack([rgb, a]).clip(0, 255).astype(np.uint8), "RGBA")
    im.info["height"] = np.clip(v - 0.5, 0, 1) * (r < 0.5)
    im.info["relief"] = 0.006
    return im


def grate(n=128, iron=(46, 46, 46)) -> Image.Image:
    """Gully grate (RGBA): frame and bars with dark gaps."""
    yy, xx = (np.mgrid[0:n, 0:n] + 0.5) / n
    bars = (xx * 10 % 1) < 0.55
    frame = (xx < 0.08) | (xx > 0.92) | (yy < 0.08) | (yy > 0.92)
    rgb = np.where((bars | frame)[..., None], np.asarray(iron, float) * 1.4, 12.0) * np.ones(3)
    im = Image.fromarray(np.dstack([rgb, np.full((n, n), 255.0)]).astype(np.uint8), "RGBA")
    im.info["height"] = (bars | frame).astype(float)
    im.info["relief"] = 0.02
    return im


def setts(base=(150, 148, 142), n=256, rows=8, seed=45) -> Image.Image:
    """Granite setts in running bond (roundabout aprons): grey stones, dark sandy joints."""
    rng = np.random.default_rng(seed)
    step = n // rows
    img = np.zeros((n, n, 3))
    h = np.zeros((n, n))
    for r in range(rows):
        off = (step // 2) * (r % 2)
        for c in range(-1, rows + 1):
            x0, y0 = c * step + off, r * step
            tone = np.asarray(base, float) * (0.85 + 0.3 * rng.random()) + rng.normal(0, 4, 3)
            ys, xs = np.mgrid[y0 + 2:y0 + step - 2, x0 + 2:x0 + step - 2]
            img[ys % n, xs % n] = tone
            h[ys % n, xs % n] = 0.7 + 0.3 * rng.random()
    joint = h == 0
    img[joint] = (96, 90, 80)
    img *= (1 + 0.05 * rng.normal(size=(n, n)))[..., None]
    return _img(img, relief=0.012, height=cv2_blur(h))


def cv2_blur(h):
    return np.asarray(Image.fromarray((h * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2)), float) / 255
