#!/usr/bin/env python3
"""Generate deterministic textures for the sawmill-yard asset family.

The sawmill shares the project's procedural/OpenGL-normal material language but
owns a separate texture directory and material prefix.  All source PNGs are
tileable and baked into the GLBs by the builders.

Run:  python3 tools/generate_sawmill_textures.py
"""

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import generate_explorer_textures as g

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "art" / "sawmill" / "textures"
OUT.mkdir(parents=True, exist_ok=True)
g.OUT = OUT

hx = g.hx
mix = g.mix
fbm = g.fbm
aniso_fbm = g.aniso_fbm
value_noise = g.value_noise
normalize = g.normalize
coords = g.coords
save_albedo = g.save_albedo
save_normal = g.save_normal


def make_skin():
    n = 512
    u, v = coords(n)
    macro = fbm(n, 7, 811, 5)
    pores = normalize(fbm(n, 34, 812, 3))
    flush = np.clip((fbm(n, 4, 813, 4) - 0.55) * 1.8, 0, 1)
    fine = (value_noise(n, 150, 814) > 0.992) * 0.005
    height = normalize(0.22 * pores + 0.12 * macro)
    light, mid, dark, red = hx("e2b58a"), hx("c99a6d"), hx("9f7049"), hx("c48a65")
    t = np.clip(0.48 + 0.16 * macro + 0.06 * pores, 0.0, 1.0)
    col = mix(dark, mid, t)
    col = mix(col, light, np.clip((pores - 0.55) * 1.2, 0, 0.25))
    col = mix(col, red, 0.10 * flush)
    col = np.clip(col - fine[..., None], 0, 1)
    # Sawmill workers: a little sun/soot speckle rather than a clean studio skin.
    freckle = ((value_noise(n, 90, 815) > 0.994) * 0.025)[..., None]
    col = np.clip(col - freckle * np.array([0.55, 0.40, 0.26])[None, None, :], 0, 1)
    save_albedo("skin", col)
    save_normal("skin", height, 0.15)


def make_hair(name, dark, mid, light, hl, seed, strength=1.25):
    n = 512
    u, v = coords(n)
    strands = aniso_fbm(n, (110, 18), seed, 4)
    fine = aniso_fbm(n, (180, 26), seed + 1, 3)
    clump = fbm(n, 8, seed + 2, 4)
    height = normalize(0.58 * strands + 0.28 * fine + 0.14 * clump)
    dark, mid, light, hl = hx(dark), hx(mid), hx(light), hx(hl)
    t = np.clip(0.20 + 0.56 * strands + 0.24 * clump, 0.0, 1.0)
    col = mix(dark, mid, t)
    col = mix(col, light, np.clip((strands - 0.56) * 1.15, 0, 0.42))
    col = mix(col, hl, np.clip((fine - 0.78) * 1.7, 0, 0.14))
    save_albedo(name, col)
    save_normal(name, height, strength)


def make_flannel(name, dark_hex, mid_hex, light_hex, accent_hex, seed):
    n = 1024
    u, v = coords(n)
    warp_u = (fbm(n, 6, seed, 4) - 0.5) * 0.06
    warp_v = (fbm(n, 6, seed + 1, 4) - 0.5) * 0.06

    def band(freq, phase, lo, hi, uu):
        raw = 0.5 + 0.5 * np.cos(2 * np.pi * (uu * freq + phase))
        t = np.clip((raw - lo) / max(hi - lo, 1e-6), 0, 1)
        return t * t * (3 - 2 * t)

    # Broad shadow bands in both directions with thin bright overchecks.
    dark_u = band(5.5, 0.05, 0.56, 0.80, u + warp_u)
    dark_v = band(5.5, 0.16, 0.56, 0.80, v + warp_v)
    light_u = band(11.0, 0.22, 0.84, 0.96, u - warp_u * 0.6)
    light_v = band(11.0, 0.09, 0.84, 0.96, v - warp_v * 0.6)
    accent_u = band(22.0, 0.10, 0.90, 0.98, u + warp_u * 0.4)
    accent_v = band(22.0, 0.30, 0.90, 0.98, v + warp_v * 0.4)

    dark = hx(dark_hex)
    mid = hx(mid_hex)
    light = hx(light_hex)
    accent = hx(accent_hex)

    twill = 0.5 + 0.5 * np.cos(2 * np.pi * ((u + v) * 128 + (warp_u + warp_v) * 4))
    weave = 0.58 * twill + 0.42 * fbm(n, 140, seed + 2, 3)
    macro = fbm(n, 7, seed + 3, 4)
    folds = normalize(fbm(n, 6, seed + 4, 4))

    t = np.clip(0.30 + 0.38 * weave + 0.32 * macro, 0, 1)
    col = mix(dark, mid, t)
    darkness = np.clip(dark_u + dark_v - 0.35 * dark_u * dark_v, 0, 1)
    col = mix(col, dark, 0.55 * darkness)
    lightness = np.clip(light_u + light_v, 0, 1)
    col = mix(col, light, 0.34 * lightness)
    small = np.clip(accent_u + accent_v, 0, 1)
    col = mix(col, accent, 0.26 * small)
    # Soft folds and a breath of mill dust keep it from reading as flat print.
    col = col * (1.0 - 0.10 * folds[..., None])
    dust = np.clip((fbm(n, 14, seed + 5, 4) - 0.60) * 1.8, 0, 1)
    col = mix(col, hx("b9a681"), 0.075 * dust)

    height = normalize(0.50 * weave + 0.30 * macro + 0.20 * fbm(n, 60, seed + 6, 3))
    save_albedo(name, col)
    save_normal(name, height, 2.0)


def make_pants():
    n = 1024
    u, v = coords(n)
    warp = (fbm(n, 7, 841, 4) - 0.5) * 0.08
    diag = 0.5 + 0.5 * np.cos(2 * np.pi * ((u + v) * 112 + warp * 4.0))
    cross = 0.5 + 0.5 * np.cos(2 * np.pi * ((u - v) * 84 + warp * 3.0))
    twill = 0.58 * diag + 0.24 * cross + 0.18 * fbm(n, 150, 842, 3)
    macro = fbm(n, 7, 843, 5)
    creases = normalize(fbm(n, 6, 844, 4))
    height = normalize(0.52 * twill + 0.28 * macro + 0.20 * fbm(n, 58, 845, 3))
    dark, mid, light, dust = hx("1b2735"), hx("2b3b4e"), hx("3e5269"), hx("7d7c70")
    t = np.clip(0.38 + 0.48 * twill + 0.14 * macro, 0, 1)
    col = mix(dark, mid, t)
    col = mix(col, light, np.clip((diag - 0.60) * 1.6, 0, 0.28))
    col = col * (1.0 - 0.17 * creases[..., None])
    wear = np.clip((fbm(n, 16, 846, 4) - 0.61) * 2.0, 0, 1)
    col = mix(col, dust, 0.10 * wear)
    # A little sawdust and sap staining.
    stain = np.clip((fbm(n, 5, 847, 4) - 0.60) * 2.2, 0, 1)
    col = mix(col, hx("9e7f54"), 0.08 * stain)
    save_albedo("pants", col)
    save_normal("pants", height, 2.5)


def make_bark():
    n = 1024
    u, v = coords(n)
    # Deep vertical furrows (fast across U, slow along V), with broken plates.
    ridge = aniso_fbm(n, (46, 5), 851, 5)
    fine = aniso_fbm(n, (120, 8), 852, 4)
    cracks = 1.0 - np.abs(2.0 * ridge - 1.0)
    cracks = np.clip((cracks - 0.48) * 2.4, 0, 1)
    plates = fbm(n, 9, 853, 4)
    height = normalize(0.58 * ridge + 0.24 * fine + 0.18 * cracks)
    dark, mid, light, moss, pale = (
        hx("231a13"), hx("403125"), hx("5e4935"), hx("606345"), hx("8a7253"))
    t = np.clip(0.18 + 0.56 * ridge + 0.32 * plates, 0, 1)
    col = mix(dark, mid, t)
    col = mix(col, light, np.clip((ridge - 0.62) * 1.7, 0, 0.38))
    col = mix(col, moss, 0.11 * np.clip((fbm(n, 6, 854, 4) - 0.55) * 2.0, 0, 1))
    col = col * (1.0 - 0.38 * cracks[..., None])
    col = mix(col, pale, 0.14 * np.clip((fine - 0.70) * 1.6, 0, 1))
    save_albedo("bark", col)
    save_normal("bark", height, 3.1)


def make_cutwood():
    n = 512
    u, v = coords(n)
    cx, cy = u - 0.5, v - 0.5
    # Slight elliptical grain and a wobbly ring radius.
    r = np.sqrt((cx * 1.00) ** 2 + (cy * 0.94) ** 2)
    wobble = (fbm(n, 6, 861, 4) - 0.5) * 0.035
    rings = 0.5 + 0.5 * np.cos(2 * np.pi * ((r + wobble) * 25.0))
    fine_rings = 0.5 + 0.5 * np.cos(2 * np.pi * ((r - wobble * 0.7) * 55.0))
    grain = aniso_fbm(n, (70, 14), 862, 4)
    cracks = np.zeros_like(r)
    for ang, length, width in ((0.15, 0.46, 0.004), (1.25, 0.28, 0.003), (2.65, 0.36, 0.0035),
                              (4.05, 0.32, 0.0028), (5.25, 0.22, 0.0025)):
        dx = cx * np.cos(ang) + cy * np.sin(ang)
        dy = -cx * np.sin(ang) + cy * np.cos(ang)
        cracks += np.exp(-((dy / width) ** 2)) * np.clip((length - dx) * 4.0, 0, 1)
    cracks = np.clip(cracks, 0, 1)
    height = normalize(0.46 * rings + 0.20 * fine_rings + 0.22 * grain - 0.30 * cracks)
    light, mid, dark, crack = hx("ddbd84"), hx("bd9660"), hx("946c42"), hx("533b25")
    t = np.clip(0.30 + 0.38 * rings + 0.22 * grain + 0.18 * fine_rings, 0, 1)
    col = mix(dark, mid, t)
    col = mix(col, light, np.clip((rings - 0.64) * 1.4, 0, 0.40))
    col = mix(col, crack, 0.80 * cracks)
    # Distinct dark heartwood/pith.
    pith = np.exp(-(r / 0.045) ** 2)
    col = mix(col, hx("6f4d30"), 0.65 * pith)
    save_albedo("cutwood", col)
    save_normal("cutwood", height, 1.9)


def make_roof():
    n = 1024
    u, v = coords(n)
    rows, cols = 8, 12
    rowf = v * rows
    row = np.floor(rowf).astype(np.int32)
    lv = rowf - row
    # Alternate rows have a half-shingle offset.
    uu = (u + 0.5 * (row % 2) / cols) * cols
    col_i = np.floor(uu).astype(np.int32)
    lu = uu - col_i
    # Small random brightness per shingle using a deterministic hash.
    hsh = (np.sin((row + 1) * 37.17 + (col_i + 1) * 17.31) * 43758.5453) % 1.0
    gap_u = np.clip((0.065 - lu) * 24, 0, 1) + np.clip((lu - 0.945) * 24, 0, 1)
    gap_v = np.clip((0.075 - lv) * 20, 0, 1)
    gap = np.clip(gap_u + gap_v, 0, 1)
    edge = np.clip((0.20 - lv) * 7, 0, 1)  # lower edge of each shingle lifts slightly
    split = np.clip((fbm(n, 13, 872, 4) - 0.62) * 2.5, 0, 1)
    grain = aniso_fbm(n, (68, 8), 873, 4)
    height = normalize(0.42 * hsh + 0.24 * grain + 0.20 * (1 - gap) - 0.35 * gap - 0.12 * split)
    dark, mid, light, moss, gapc = (
        hx("3e3529"), hx("665747"), hx("89725a"), hx("56613f"), hx("1e1a15"))
    col = mix(dark, mid, np.clip(0.28 + 0.32 * hsh + 0.34 * grain, 0, 1))
    col = mix(col, light, np.clip((grain - 0.58) * 1.6, 0, 0.28))
    col = mix(col, moss, 0.16 * np.clip((fbm(n, 7, 874, 4) - 0.52) * 2.0, 0, 1))
    col = col * (1.0 - 0.28 * edge[..., None])
    col = mix(col, gapc, 0.82 * gap)
    col = mix(col, gapc, 0.40 * split)
    save_albedo("roof", col)
    save_normal("roof", height, 2.5)


def make_sawdust():
    n = 512
    u, v = coords(n)
    fine = normalize(fbm(n, 120, 881, 3))
    macro = fbm(n, 10, 882, 4)
    chips = (value_noise(n, 180, 883) > 0.72).astype(np.float32)
    fleck = (value_noise(n, 230, 884) > 0.90).astype(np.float32)
    height = normalize(0.55 * fine + 0.25 * macro + 0.20 * chips)
    light, mid, dark, pale = hx("dec69a"), hx("c3a675"), hx("987b50"), hx("eedcb8")
    t = np.clip(0.26 + 0.44 * fine + 0.30 * macro, 0, 1)
    col = mix(dark, mid, t)
    col = mix(col, light, np.clip((fine - 0.58) * 1.4, 0, 0.34))
    col = mix(col, pale, 0.18 * fleck)
    col = col * (1.0 - 0.08 * chips[..., None])
    save_albedo("sawdust", col)
    save_normal("sawdust", height, 1.8)


def make_ground():
    n = 1024
    u, v = coords(n)
    macro = fbm(n, 6, 891, 5)
    soil = normalize(fbm(n, 45, 892, 4))
    grit = (value_noise(n, 190, 893) > 0.84).astype(np.float32)
    stones = (value_noise(n, 90, 894) > 0.965).astype(np.float32)
    # Trampled sawdust/sap patches and damp dark areas.
    dust = np.clip((fbm(n, 5, 895, 4) - 0.54) * 2.2, 0, 1)
    puddle = np.clip((fbm(n, 4, 896, 4) - 0.64) * 3.0, 0, 1)
    height = normalize(0.44 * soil + 0.26 * macro + 0.18 * grit + 0.12 * stones - 0.10 * puddle)
    dark, mid, light, pale, damp = (
        hx("3e3122"), hx("5c4935"), hx("7d664a"), hx("a68a60"), hx("2c261d"))
    t = np.clip(0.28 + 0.46 * soil + 0.30 * macro, 0, 1)
    col = mix(dark, mid, t)
    col = mix(col, light, np.clip((soil - 0.58) * 1.4, 0, 0.30))
    col = mix(col, pale, 0.36 * dust)
    col = mix(col, damp, 0.60 * puddle)
    col = col * (1.0 - 0.08 * grit[..., None])
    stone_col = hx("9b9585")
    col = mix(col, stone_col, 0.70 * stones)
    save_albedo("ground", col)
    save_normal("ground", height, 2.2)


def make_texture_sheet():
    names = ["skin", "hair_brown", "hair_ginger", "flannel_red", "flannel_blue", "pants",
             "leather", "canvas", "wood", "bark", "cutwood", "roof", "sawdust", "ground"]
    size = 300
    pad = 30
    cols, rows = 4, 7
    sheet = Image.new("RGB", (cols * size, rows * (size + pad)), "#171a18")
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/lato/Lato-Semibold.ttf", 16)
    except Exception:
        font = ImageFont.load_default()
    i = 0
    for name in names:
        for suffix, label in (("", "albedo"), ("_normal", "normal")):
            file = OUT / (name + suffix + ".png")
            if not file.exists():
                continue
            im = Image.open(file).convert("RGB").resize((size, size), Image.Resampling.LANCZOS)
            x = (i % cols) * size
            y = (i // cols) * (size + pad)
            sheet.paste(im, (x, y))
            draw.text((x + 6, y + size + 4), "%s - %s" % (name, label), font=font,
                      fill="#e7dfc5")
            i += 1
    sheet.save(OUT / "texture_sheet.png")


def main():
    make_skin()
    make_hair("hair_brown", "2b1b11", "4a2c1b", "6d4528", "895c37", 821)
    make_hair("hair_ginger", "3b1f10", "642f16", "87401d", "a25325", 831)
    make_flannel("flannel_red", "2a1517", "661c1b", "9a3428", "c9ad88", 841)
    make_flannel("flannel_blue", "111c28", "1d3448", "345b78", "c9b790", 846)
    make_pants()
    g.make_wood()
    g.make_leather()
    g.make_canvas("canvas")
    make_bark()
    make_cutwood()
    make_roof()
    make_sawdust()
    make_ground()
    make_texture_sheet()
    print("SAWMILL_TEXTURES", sorted(p.name for p in OUT.glob("*.png")))


if __name__ == "__main__":
    main()
