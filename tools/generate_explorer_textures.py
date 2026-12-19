#!/usr/bin/env python3
"""Generate the shared tileable textures for Stefan "Croc" Hartley's field set.

The normal maps use the OpenGL/glTF tangent convention.  Everything here is
procedural and deterministic; the images are source art for the Blender builder
and are also packed into each exported GLB.
"""

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "art" / "explorer_camp" / "textures"
OUT.mkdir(parents=True, exist_ok=True)

FONT_LATO = "/usr/share/fonts/truetype/lato/Lato-Bold.ttf"
FONT_LATO_SEMI = "/usr/share/fonts/truetype/lato/Lato-Semibold.ttf"
FONT_SCRIPT = "/usr/share/fonts/opentype/urw-base35/Z003-MediumItalic.otf"


# ---------------------------------------------------------------------------
# Small colour and noise helpers
# ---------------------------------------------------------------------------
def hx(value):
    value = value.lstrip("#")
    return np.array([int(value[i:i + 2], 16) for i in (0, 2, 4)], dtype=np.float32) / 255.0


def mix(a, b, t):
    a = np.asarray(a, dtype=np.float32)
    b = np.asarray(b, dtype=np.float32)
    if a.ndim == 1:
        a = a[None, None, :]
    if b.ndim == 1:
        b = b[None, None, :]
    t = np.asarray(t, dtype=np.float32)
    if t.ndim == 2:
        t = t[..., None]
    return a * (1.0 - t) + b * t


def smoothstep(t):
    return t * t * (3.0 - 2.0 * t)


def value_noise(n, cells, seed, stretch=(1, 1)):
    """Periodic bilinear value noise.

    cells is the number of lattice cells across the tile.  stretch lets grain
    run longer in one direction; values are integrated through smoothstep so
    that the normal maps stay soft rather than showing the lattice.
    """
    cxs, cys = (cells, cells) if isinstance(cells, int) else cells
    rng = np.random.default_rng(seed)
    grid = rng.random((cys, cxs), dtype=np.float32)
    x = np.arange(n, dtype=np.float32) * cxs / n
    y = np.arange(n, dtype=np.float32) * cys / n
    xi = np.floor(x).astype(np.int32)
    yi = np.floor(y).astype(np.int32)
    xf = smoothstep(x - xi)
    yf = smoothstep(y - yi)
    x0, x1 = xi % cxs, (xi + 1) % cxs
    y0, y1 = yi % cys, (yi + 1) % cys
    top = grid[y0][:, x0] * (1 - xf)[None, :] + grid[y0][:, x1] * xf[None, :]
    bot = grid[y1][:, x0] * (1 - xf)[None, :] + grid[y1][:, x1] * xf[None, :]
    return top * (1 - yf)[:, None] + bot * yf[:, None]


def fbm(n, cells, seed, octaves=5, gain=0.5, lacunarity=2.0):
    out = np.zeros((n, n), dtype=np.float32)
    amp = 1.0
    total = 0.0
    c = cells
    for i in range(octaves):
        out += amp * value_noise(n, (max(1, int(c)), max(1, int(c))), seed + i * 977)
        total += amp
        amp *= gain
        c *= lacunarity
    return out / total


def aniso_fbm(n, cells, seed, octaves=4, gain=0.55):
    """A stretched noise field: more cells in Y than X for long fibres."""
    out = np.zeros((n, n), dtype=np.float32)
    amp = 1.0
    total = 0.0
    cx, cy = cells
    for i in range(octaves):
        out += amp * value_noise(n, (max(1, int(cx)), max(1, int(cy))), seed + i * 421)
        total += amp
        amp *= gain
        cx *= 2
        cy *= 2
    return out / total


def normalize(a, lo=1.0, hi=99.0):
    a = np.asarray(a, dtype=np.float32)
    p0, p1 = np.percentile(a, [lo, hi])
    return np.clip((a - p0) / max(p1 - p0, 1e-6), 0.0, 1.0)


def save_albedo(name, rgb):
    arr = np.clip(rgb, 0.0, 1.0)
    Image.fromarray((arr * 255.0 + 0.5).astype(np.uint8), "RGB").save(OUT / f"{name}.png")


def save_normal(name, height, strength=2.0):
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5
    nx = -dx * strength
    ny = -dy * strength
    nz = np.ones_like(height)
    length = np.sqrt(nx * nx + ny * ny + nz * nz)
    n = np.stack([nx / length, ny / length, nz / length], axis=-1)
    Image.fromarray(((n * 0.5 + 0.5) * 255.0 + 0.5).astype(np.uint8), "RGB").save(
        OUT / f"{name}_normal.png"
    )


def coords(n):
    y, x = np.mgrid[0:n, 0:n].astype(np.float32)
    return x / n, y / n


# ---------------------------------------------------------------------------
# Fabric, hide, wood and paper maps
# ---------------------------------------------------------------------------
def make_khaki():
    n = 1024
    u, v = coords(n)
    warp = (fbm(n, 7, 211, 4) - 0.5) * 0.08
    diag = 0.5 + 0.5 * np.cos(2 * np.pi * ((u + v) * 54 + warp * 5))
    cross = 0.5 + 0.5 * np.cos(2 * np.pi * ((u - v) * 88 + warp * 6))
    weave = 0.62 * diag + 0.26 * cross + 0.12 * fbm(n, 150, 212, 3)
    macro = fbm(n, 9, 213, 5)
    creases = normalize(fbm(n, 5, 214, 4))
    height = normalize(0.52 * weave + 0.30 * macro + 0.18 * fbm(n, 55, 215, 3))
    light, mid, dark, dust = hx("c2b086"), hx("a9946a"), hx("7e6e4d"), hx("938260")
    t = np.clip(0.25 + 0.55 * weave + 0.35 * macro, 0.0, 1.0)
    col = mix(dark, mid, t)
    col = mix(col, light, np.clip((weave - 0.62) * 1.9, 0, 0.38))
    # Worn, dusty shoulders and a little ground-in dirt in the creases.
    wear = np.clip((fbm(n, 13, 216, 4) - 0.56) * 2.1, 0, 1)
    col = mix(col, dust, 0.20 * wear)
    col = col * (1.0 - 0.17 * creases[..., None])
    gri = ((value_noise(n, 150, 217) > 0.92) * 0.018)[..., None]
    col = np.clip(col + gri, 0, 1)
    save_albedo("khaki", col)
    save_normal("khaki", height, 2.6)


def make_canvas(name, dark=False):
    n = 1024 if not dark else 512
    u, v = coords(n)
    warp_u = (fbm(n, 5, 311, 3) - 0.5) * 0.10
    warp_v = (fbm(n, 5, 312, 3) - 0.5) * 0.10
    cu = 0.5 + 0.5 * np.cos(2 * np.pi * (u * 46 + warp_u * 2.0))
    cv = 0.5 + 0.5 * np.cos(2 * np.pi * (v * 46 + warp_v * 2.0))
    weave = 0.58 * np.maximum(cu, cv) + 0.24 * np.minimum(cu, cv) + 0.18 * fbm(n, 130, 313, 3)
    macro = fbm(n, 8, 314, 5)
    height = normalize(0.48 * weave + 0.34 * macro + 0.18 * fbm(n, 50, 315, 3))
    stains = normalize(fbm(n, 6, 316, 4))
    if dark:
        light, mid, deep, dust = hx("6f6953"), hx("54513f"), hx("36372c"), hx("7d7457")
    else:
        light, mid, deep, dust = hx("beb18b"), hx("a29772"), hx("766b4f"), hx("c2b48d")
    t = np.clip(0.34 + 0.38 * weave + 0.36 * macro, 0.0, 1.0)
    col = mix(deep, mid, t)
    col = mix(col, light, np.clip((weave - 0.62) * 1.8, 0, 0.30))
    # Broad, soft damp patches and dirty seams.
    col = col * (0.82 + 0.18 * (1.0 - np.clip((stains - 0.35) * 1.2, 0, 0.5)))[..., None]
    col = mix(col, dust, 0.11 * np.clip((fbm(n, 12, 317, 4) - 0.54) * 2.2, 0, 1))
    # Pin-prick weave holes and flecks.
    fleck = ((value_noise(n, 160, 318) > 0.91) * 0.035)[..., None]
    col = np.clip(col - fleck, 0, 1)
    save_albedo(name, col)
    save_normal(name, height, 2.2)


def make_wood():
    n = 1024
    u, v = coords(n)
    # Long straight-ish grain: fine growth lines across V, warped slowly along U.
    warp = (fbm(n, 5, 411, 4) - 0.5) * 0.30
    streak = aniso_fbm(n, (3, 96), 412, 5)
    grain = 0.60 * (0.5 + 0.5 * np.cos(2 * np.pi * (v * 24 + warp * 3.4 + (streak - 0.5) * 0.7)))
    grain += 0.28 * (0.5 + 0.5 * np.cos(2 * np.pi * (v * 57 + warp * 5.0 + (streak - 0.5) * 0.5)))
    grain += 0.12 * (0.5 + 0.5 * np.cos(2 * np.pi * (v * 118 + warp * 7.0)))
    fibre = aniso_fbm(n, (2, 120), 413, 4)
    macro = fbm(n, 8, 414, 4)
    height = normalize(0.56 * grain + 0.26 * fibre + 0.18 * macro)
    # One small knot, embedded in the grain rather than a field of bark cracks.
    knot = np.zeros_like(grain)
    for cx, cy, rx, ry, strength in ((0.28, 0.37, 0.060, 0.019, 1.0), (0.82, 0.74, 0.038, 0.014, 0.7)):
        dx = (u - cx + 0.5) % 1.0 - 0.5
        dy = (v - cy + 0.5) % 1.0 - 0.5
        r = np.sqrt((dx / rx) ** 2 + (dy / ry) ** 2)
        knot += strength * np.exp(-(r ** 2) * 3.0)
    height = normalize(height - np.clip(knot, 0, 1) * 0.08)
    light, mid, dark, grey = hx("c39e6d"), hx("9b774e"), hx("6f5034"), hx("ab9675")
    t = np.clip(0.32 + 0.56 * grain + 0.20 * height, 0.0, 1.0)
    col = mix(dark, mid, t)
    col = mix(col, light, np.clip((grain - 0.65) * 1.8, 0, 0.34))
    col = col * (1.0 - 0.24 * np.clip(knot, 0, 1))[..., None]
    dust = np.clip((fbm(n, 7, 415, 4) - 0.54) * 1.9, 0, 1)
    col = mix(col, grey, 0.10 * dust)
    # Sparse hairline checks, not the big cellular bark field.
    checks = (1.0 - np.abs(2.0 * aniso_fbm(n, (2, 44), 416, 3) - 1.0)) ** 8
    col = col * (1.0 - 0.12 * checks[..., None])
    save_albedo("wood", col)
    save_normal("wood", height, 2.6)


def make_leather():
    n = 512
    u, v = coords(n)
    ridge = 1.0 - np.abs(2.0 * fbm(n, 34, 511, 4) - 1.0)
    pores = normalize(fbm(n, 90, 512, 3))
    macro = fbm(n, 8, 513, 4)
    creases = (1.0 - np.abs(2.0 * fbm(n, 11, 514, 4) - 1.0)) ** 5
    height = normalize(0.58 * ridge + 0.24 * pores + 0.18 * macro)
    light, mid, dark, scuff = hx("8d6443"), hx("68482f"), hx("402b1c"), hx("a27d57")
    t = np.clip(0.22 + 0.55 * ridge + 0.28 * macro, 0.0, 1.0)
    col = mix(dark, mid, t)
    col = mix(col, light, np.clip((ridge - 0.63) * 1.7, 0, 0.30))
    col = col * (1.0 - 0.30 * creases[..., None])
    wear = np.clip((fbm(n, 9, 515, 4) - 0.58) * 2.0, 0, 1)
    col = mix(col, scuff, 0.12 * wear)
    col = np.clip(col + ((value_noise(n, 130, 516) > 0.94) * 0.015)[..., None], 0, 1)
    save_albedo("leather", col)
    save_normal("leather", height, 3.3)


def make_rope():
    n = 512
    u, v = coords(n)
    twist = 0.5 + 0.5 * np.cos(2 * np.pi * (u * 16 + v * 5 + (fbm(n, 7, 611, 3) - 0.5) * 0.5))
    second = 0.5 + 0.5 * np.cos(2 * np.pi * (u * 31 - v * 10))
    fibers = aniso_fbm(n, (12, 45), 612, 4)
    height = normalize(0.48 * twist + 0.25 * second + 0.27 * fibers)
    light, mid, dark, fray = hx("dcc08b"), hx("b99962"), hx("82653e"), hx("ead8ac")
    t = np.clip(0.30 + 0.48 * twist + 0.32 * fibers, 0.0, 1.0)
    col = mix(dark, mid, t)
    col = mix(col, light, np.clip((twist - 0.55) * 1.6, 0, 0.38))
    col = mix(col, fray, 0.10 * np.clip((fbm(n, 10, 613, 4) - 0.55) * 1.9, 0, 1))
    save_albedo("rope", col)
    save_normal("rope", height, 2.8)


def make_skin():
    n = 512
    u, v = coords(n)
    macro = fbm(n, 7, 711, 5)
    pores = normalize(fbm(n, 36, 712, 3))
    flush = np.clip((fbm(n, 4, 713, 4) - 0.55) * 1.8, 0, 1)
    fine = (value_noise(n, 150, 714) > 0.992) * 0.005
    height = normalize(0.30 * pores + 0.20 * macro)
    light, mid, dark, red = hx("e6b58d"), hx("d3a179"), hx("b78661"), hx("ce8f6a")
    t = np.clip(0.40 + 0.28 * macro + 0.10 * pores, 0.0, 1.0)
    col = mix(dark, mid, t)
    col = mix(col, light, np.clip((pores - 0.55) * 1.2, 0, 0.25))
    col = mix(col, red, 0.18 * flush)
    col = np.clip(col - fine[..., None], 0, 1)
    # A few dark sun freckles; the geometry also has a small hand-placed set.
    freckle = ((value_noise(n, 90, 715) > 0.995) * 0.04)[..., None]
    col = np.clip(col - freckle * np.array([0.6, 0.45, 0.3])[None, None, :], 0, 1)
    save_albedo("skin", col)
    save_normal("skin", height, 0.26)


def make_hair():
    n = 512
    u, v = coords(n)
    # Long, fine fibres running vertically with a slower clumping layer.
    strands = aniso_fbm(n, (110, 18), 721, 4)
    fine = aniso_fbm(n, (180, 26), 722, 3)
    clump = fbm(n, 8, 723, 4)
    height = normalize(0.58 * strands + 0.28 * fine + 0.14 * clump)
    light, mid, dark, hl = hx("5f3f29"), hx("452c1c"), hx("2e1d12"), hx("744c31")
    t = np.clip(0.18 + 0.58 * strands + 0.24 * clump, 0.0, 1.0)
    col = mix(dark, mid, t)
    col = mix(col, light, np.clip((strands - 0.56) * 1.15, 0, 0.46))
    col = mix(col, hl, np.clip((fine - 0.78) * 1.8, 0, 0.14))
    save_albedo("hair", col)
    save_normal("hair", height, 1.15)


def make_paper():
    n = 512
    u, v = coords(n)
    fibers = aniso_fbm(n, (10, 42), 811, 4)
    cloud = fbm(n, 6, 812, 4)
    height = normalize(0.45 * fibers + 0.35 * cloud + 0.20 * fbm(n, 88, 813, 3))
    stain = np.clip((fbm(n, 5, 814, 4) - 0.54) * 1.8, 0, 1)
    light, mid, dark, fox = hx("eee4cb"), hx("dfd2b4"), hx("c4b392"), hx("b89d73")
    col = mix(mid, light, np.clip(0.35 + 0.4 * fibers + 0.25 * cloud, 0, 1))
    col = mix(col, dark, 0.10 * stain)
    # Foxing spots.
    spots = ((value_noise(n, 18, 815) > 0.91) * 0.26)[..., None]
    col = mix(col, fox, spots)
    save_albedo("paper", col)
    save_normal("paper", height, 1.6)


def make_frogskin():
    n = 256
    u, v = coords(n)
    macro = fbm(n, 5, 911, 4)
    fine = fbm(n, 22, 912, 4)
    bumps = normalize(fbm(n, 42, 913, 3))
    height = normalize(0.65 * bumps + 0.35 * fine)
    light, mid, dark, yellow = hx("92b757"), hx("62913e"), hx("335c2a"), hx("c7c66a")
    t = np.clip(0.20 + 0.45 * macro + 0.32 * fine, 0, 1)
    col = mix(dark, mid, t)
    col = mix(col, light, np.clip((macro - 0.55) * 1.5, 0, 0.34))
    spots = ((value_noise(n, 23, 914) > 0.77) * 0.50)[..., None]
    col = mix(col, dark, spots)
    col = mix(col, yellow, 0.13 * np.clip((fbm(n, 9, 915, 4) - 0.52) * 2.0, 0, 1))
    save_albedo("frogskin", col)
    save_normal("frogskin", height, 2.3)


def make_banner():
    n = 512
    u, v = coords(n)
    warp_u = (fbm(n, 5, 1011, 3) - 0.5) * 0.10
    warp_v = (fbm(n, 5, 1012, 3) - 0.5) * 0.10
    cu = 0.5 + 0.5 * np.cos(2 * np.pi * (u * 34 + warp_u * 2.0))
    cv = 0.5 + 0.5 * np.cos(2 * np.pi * (v * 34 + warp_v * 2.0))
    weave = 0.56 * np.maximum(cu, cv) + 0.26 * np.minimum(cu, cv) + 0.18 * fbm(n, 120, 1013, 3)
    macro = fbm(n, 7, 1014, 4)
    height = normalize(0.50 * weave + 0.32 * macro + 0.18 * fbm(n, 60, 1015, 3))
    light, mid, dark, stain = hx("eadfc3"), hx("d9cbab"), hx("b7a57f"), hx("a89164")
    t = np.clip(0.36 + 0.40 * weave + 0.30 * macro, 0, 1)
    col = mix(dark, mid, t)
    col = mix(col, light, np.clip((weave - 0.64) * 1.7, 0, 0.30))
    col = mix(col, stain, 0.14 * np.clip((fbm(n, 8, 1016, 4) - 0.54) * 2.0, 0, 1))
    save_albedo("banner", col)
    save_normal("banner", height, 2.0)


# ---------------------------------------------------------------------------
# Unique hand-drawn notebook spread
# ---------------------------------------------------------------------------
def draw_pages():
    W, H = 1024, 640
    # Base paper sheet, generated at the final resolution so it tiles with the
    # drawn ink properly.
    paper = value_noise(1024, 5, 815)
    cloud = fbm(1024, 8, 816, 4)
    rgb = mix(hx("c6b48f"), hx("eee3c7"), np.clip(0.45 + 0.4 * paper + 0.25 * cloud, 0, 1))
    arr = (np.clip(rgb, 0, 1) * 255).astype(np.uint8)
    base = Image.fromarray(arr, "RGB").resize((W, H), Image.Resampling.LANCZOS)

    # Inner gutter, page oxidation and a few stains.
    shade = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(shade)
    for x in range(W):
        t = 1.0 - min(abs(x - W / 2) / 10.0, 1.0)
        if t > 0:
            d.line([(x, 0), (x, H)], fill=int(65 * t))
    # Darker outer page edges.
    border = Image.new("L", (W, H), 0)
    bd = ImageDraw.Draw(border)
    bd.rectangle([0, 0, W - 1, H - 1], outline=30, width=6)
    base = Image.composite(Image.new("RGB", (W, H), "#b19a70"), base, shade.point(lambda p: min(255, p * 3)))
    base = Image.composite(Image.new("RGB", (W, H), "#c7b189"), base, border.point(lambda p: min(255, p * 2)))
    base = base.convert("RGBA")

    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)

    title_font = ImageFont.truetype(FONT_LATO, 52)
    sub_font = ImageFont.truetype(FONT_LATO_SEMI, 26)
    hand_font = ImageFont.truetype(FONT_SCRIPT, 34)
    small_font = ImageFont.truetype(FONT_SCRIPT, 28)
    green = (47, 82, 48, 255)
    ink = (57, 50, 38, 255)
    faded = (102, 91, 63, 255)
    blue = (58, 88, 104, 255)
    ochre = (145, 109, 52, 255)

    # ------------------------------------------------------------------ left
    draw.text((76, 44), "FIELD NOTES", font=title_font, fill=green)
    draw.text((78, 104), "S. HARTLEY  /  CAMP 6", font=sub_font, fill=faded)
    draw.line([(76, 142), (474, 142)], fill=(93, 110, 77, 160), width=2)

    # Frog watercolour wash.
    frog_fill = (111, 148, 82, 65)
    frog_outline = (47, 82, 48, 255)
    draw.ellipse((160, 286, 356, 426), fill=frog_fill, outline=frog_outline, width=4)
    draw.ellipse((196, 244, 330, 348), fill=frog_fill, outline=frog_outline, width=4)
    # Eyes.
    for ex, ey in ((220, 270), (292, 268)):
        draw.ellipse((ex - 20, ey - 20, ex + 20, ey + 20), fill=(218, 190, 106, 235),
                     outline=(47, 82, 48, 255), width=4)
        draw.ellipse((ex - 17, ey - 5, ex + 17, ey + 5), fill=(35, 37, 27, 255))
    # Smile and nostrils.
    draw.arc((208, 294, 308, 352), start=22, end=158, fill=(47, 82, 48, 255), width=3)
    draw.ellipse((230, 314, 238, 322), fill=(47, 82, 48, 255))
    draw.ellipse((278, 313, 286, 321), fill=(47, 82, 48, 255))
    # Back spots.
    for x, y, r in ((178, 330, 7), (212, 374, 8), (252, 388, 6), (296, 372, 9), (328, 334, 7)):
        draw.ellipse((x - r, y - r, x + r, y + r), fill=(49, 86, 44, 180))
    # Hind legs.
    draw.polygon([(156, 344), (108, 326), (94, 366), (136, 388), (166, 376)], fill=(108, 146, 80, 90),
                 outline=frog_outline)
    draw.polygon([(352, 342), (398, 324), (416, 366), (376, 390), (346, 376)], fill=(108, 146, 80, 90),
                 outline=frog_outline)
    draw.line([(108, 366), (74, 388), (60, 418)], fill=frog_outline, width=8)
    draw.line([(398, 366), (430, 390), (448, 418)], fill=frog_outline, width=8)
    for bx, by, dx, dy in ((60, 418, -18, 9), (60, 418, -4, 16), (60, 418, 11, 7),
                            (448, 418, 18, 9), (448, 418, 4, 16), (448, 418, -11, 7)):
        draw.ellipse((bx + dx - 7, by + dy - 7, bx + dx + 7, by + dy + 7), fill=(86, 123, 65, 235),
                     outline=frog_outline)
    # Front legs.
    draw.line([(196, 374), (170, 400), (158, 430)], fill=frog_outline, width=8)
    draw.line([(318, 374), (342, 402), (354, 430)], fill=frog_outline, width=8)
    for bx, by, dx, dy in ((158, 430, -16, 8), (158, 430, -2, 16), (158, 430, 12, 6),
                            (354, 430, 16, 8), (354, 430, 2, 16), (354, 430, -12, 6)):
        draw.ellipse((bx + dx - 7, by + dy - 7, bx + dx + 7, by + dy + 7), fill=(86, 123, 65, 235),
                     outline=frog_outline)
    # Magnified toe pad callout.
    draw.ellipse((350, 186, 456, 292), outline=ink, width=2)
    draw.ellipse((404, 237, 432, 265), fill=(196, 156, 80, 150), outline=frog_outline, width=3)
    for dx, dy in ((-16, -5), (16, -5), (-14, 13), (16, 13)):
        draw.ellipse((409 + dx, 246 + dy, 423 + dx, 258 + dy), fill=(199, 165, 92, 190),
                     outline=frog_outline)
    draw.line([(350, 238), (326, 248)], fill=ink, width=2)
    draw.line([(456, 238), (466, 228)], fill=ink, width=2)
    draw.text((364, 294), "toe pads", font=small_font, fill=ink)

    draw.text((76, 454), "Green tree frog", font=hand_font, fill=green)
    draw.text((76, 494), "toe pads grip wet leaves", font=small_font, fill=ink)
    draw.text((76, 528), "soft trill at dusk", font=small_font, fill=ink)
    draw.text((76, 562), "pond north of camp", font=small_font, fill=ink)
    draw.text((424, 590), "4", font=sub_font, fill=faded)

    # ----------------------------------------------------------------- right
    draw.text((560, 44), "OBSERVATIONS", font=title_font, fill=green)
    draw.line([(560, 142), (948, 142)], fill=(93, 110, 77, 160), width=2)

    # Hand-drawn camp map.
    draw.rectangle((574, 170, 928, 462), outline=(93, 78, 54, 210), width=2)
    # Water and path.
    draw.ellipse((770, 222, 866, 300), fill=(94, 139, 145, 70), outline=blue, width=3)
    draw.text((786, 242), "POND", font=small_font, fill=blue)
    for i in range(8):
        draw.arc((782 + i * 10, 250, 832 + i * 10, 276), start=0, end=180, fill=(56, 94, 100, 90), width=1)
    draw.line([(640, 400), (700, 360), (746, 330), (778, 288)], fill=ochre, width=4)
    for i in range(0, 6):
        x = 640 + i * 26
        y = 400 - i * 20
        draw.line([(x, y), (x + 9, y + 15)], fill=ochre, width=2)
    draw.polygon([(620, 388), (650, 404), (640, 428), (610, 414)], fill=(163, 126, 74, 100),
                 outline=(100, 78, 48, 255))
    draw.text((600, 432), "CAMP", font=small_font, fill=ink)
    draw.text((612, 376), "HARTLEY", font=small_font, fill=green)
    # North arrow.
    draw.line([(900, 198), (900, 250)], fill=ink, width=3)
    draw.polygon([(900, 182), (889, 214), (911, 214)], fill=ink)
    draw.text((892, 150), "N", font=sub_font, fill=ink)
    # Compass mark.
    draw.ellipse((574, 170, 620, 216), outline=ink, width=2)
    draw.line([(597, 178), (597, 208)], fill=ink, width=2)
    draw.line([(582, 193), (612, 193)], fill=ink, width=2)

    draw.text((560, 484), "Specimen 04 — released after sketch", font=small_font, fill=ink)
    draw.text((560, 520), "Tadpoles at north bank", font=small_font, fill=ink)
    draw.text((560, 556), "Wind: SW, light", font=small_font, fill=ink)
    draw.text((560, 592), "Call: three soft pulses", font=small_font, fill=ink)
    draw.text((900, 590), "5", font=sub_font, fill=faded)

    # Pencil smudge and page crease.
    smudge = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(smudge)
    sd.ellipse((438, 530, 490, 558), fill=(76, 71, 57, 16))
    sd.ellipse((590, 310, 636, 340), fill=(76, 71, 57, 12))
    layer = Image.alpha_composite(layer, smudge)
    base = Image.alpha_composite(base, layer)

    # Soft centre fold and top light falloff.
    fold = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fold)
    for x in range(W // 2 - 4, W // 2 + 5):
        fd.line([(x, 0), (x, H)], fill=(55, 46, 31, 35))
    base = Image.alpha_composite(base, fold).convert("RGB")
    base.save(OUT / "notebook_spread.png")


# ---------------------------------------------------------------------------
# A labelled contact sheet for the documentation
# ---------------------------------------------------------------------------
def make_sheet():
    entries = [
        ("khaki", "Khaki twill"), ("canvas", "Tent canvas"), ("wood", "Crate wood"),
        ("leather", "Leather"), ("rope", "Rope"), ("skin", "Skin"),
        ("paper", "Paper"), ("frogskin", "Frog skin"), ("banner", "Banner cloth"),
    ]
    size = 360
    cols = 3
    rows = (len(entries) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * size, rows * (size + 34)), "#1e2118")
    d = ImageDraw.Draw(sheet)
    label_font = ImageFont.truetype(FONT_LATO_SEMI, 20)
    for i, (key, label) in enumerate(entries):
        x = (i % cols) * size
        y = (i // cols) * (size + 34)
        im = Image.open(OUT / f"{key}.png").convert("RGB").resize((size, size), Image.Resampling.LANCZOS)
        sheet.paste(im, (x, y))
        d.text((x + 10, y + size + 6), label, font=label_font, fill="#e7dfc5")
    sheet.save(OUT / "texture_sheet.png")


def main():
    make_khaki()
    make_canvas("canvas")
    make_canvas("canvas_dark", dark=True)
    make_wood()
    make_leather()
    make_rope()
    make_skin()
    make_hair()
    make_paper()
    make_frogskin()
    make_banner()
    draw_pages()
    make_sheet()
    print("EXPLORER_TEXTURES", sorted(p.name for p in OUT.glob("*.png")))


if __name__ == "__main__":
    main()
