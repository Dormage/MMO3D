#!/usr/bin/env python3
"""Generate deterministic tileable textures for the grip-training climber.

OpenGL/glTF tangent-space normals, sRGB albedo, 512-1024 px.  The helper
functions mirror the explorer pipeline so the two asset families sit in the
same world without sharing a material set.

Run:  python3 tools/generate_climber_textures.py
"""

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import generate_explorer_textures as g

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "art" / "climber" / "textures"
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
    macro = fbm(n, 7, 711, 5)
    pores = normalize(fbm(n, 36, 712, 3))
    flush = np.clip((fbm(n, 4, 713, 4) - 0.55) * 1.8, 0, 1)
    fine = (value_noise(n, 150, 714) > 0.992) * 0.005
    height = normalize(0.30 * pores + 0.20 * macro)
    light, mid, dark, red = hx("d9a77c"), hx("c28d63"), hx("9c6e49"), hx("b57a5a")
    t = np.clip(0.48 + 0.25 * macro + 0.10 * pores, 0.0, 1.0)
    col = mix(dark, mid, t)
    col = mix(col, light, np.clip((pores - 0.55) * 1.2, 0, 0.25))
    col = mix(col, red, 0.10 * flush)
    col = np.clip(col - fine[..., None], 0, 1)
    # Sun freckles; the face also gets a few small geometric freckles.
    freckle = ((value_noise(n, 90, 715) > 0.995) * 0.04)[..., None]
    col = np.clip(col - freckle * np.array([0.55, 0.40, 0.26])[None, None, :], 0, 1)
    save_albedo("skin", col)
    save_normal("skin", height, 0.26)


def make_hair_bright():
    n = 512
    u, v = coords(n)
    strands = aniso_fbm(n, (110, 18), 721, 4)
    fine = aniso_fbm(n, (180, 26), 722, 3)
    clump = fbm(n, 8, 723, 4)
    height = normalize(0.58 * strands + 0.28 * fine + 0.14 * clump)
    dark, mid, light, hl = hx("352316"), hx("55361f"), hx("774725"), hx("9f6637")
    t = np.clip(0.22 + 0.55 * strands + 0.23 * clump, 0.0, 1.0)
    col = mix(dark, mid, t)
    col = mix(col, light, np.clip((strands - 0.58) * 1.10, 0, 0.38))
    col = mix(col, hl, np.clip((fine - 0.80) * 1.6, 0, 0.12))
    save_albedo("hair_bright", col)
    save_normal("hair_bright", height, 1.40)


def make_tee():
    n = 1024
    u, v = coords(n)
    warp = (fbm(n, 7, 2111, 4) - 0.5) * 0.07
    wales = 0.5 + 0.5 * np.cos(2 * np.pi * (u * 150 + warp * 2.0))
    courses = 0.5 + 0.5 * np.cos(2 * np.pi * (v * 185 + warp * 1.3))
    fine = fbm(n, 160, 2112, 3)
    knit = 0.50 * wales + 0.30 * courses + 0.20 * fine
    macro = fbm(n, 6, 2113, 5)
    creases = normalize(fbm(n, 5, 2114, 4))
    height = normalize(0.55 * knit + 0.27 * macro + 0.18 * fbm(n, 62, 2115, 3))
    dark, mid, light, heather = hx("0b2e35"), hx("13444c"), hx("1e5d64"), hx("5b8586")
    t = np.clip(0.28 + 0.50 * knit + 0.30 * macro, 0.0, 1.0)
    col = mix(dark, mid, t)
    col = mix(col, light, np.clip((wales - 0.57) * 1.5, 0, 0.30))
    # Subtle marled/heather yarn: short pale speckles and broad soft mottling.
    speck = np.clip((fbm(n, 110, 2116, 3) - 0.58) * 2.2, 0, 1)
    col = mix(col, heather, 0.16 * speck)
    col = col * (1.0 - 0.13 * creases[..., None])
    # Tiny pilling and gym dust.
    pill = ((value_noise(n, 190, 2117) > 0.93) * 0.03)[..., None]
    col = np.clip(col + pill, 0, 1)
    save_albedo("tee", col)
    save_normal("tee", height, 2.35)


def make_pants():
    n = 1024
    u, v = coords(n)
    warp = (fbm(n, 7, 2211, 4) - 0.5) * 0.08
    diag = 0.5 + 0.5 * np.cos(2 * np.pi * ((u + v) * 128 + warp * 4.0))
    cross = 0.5 + 0.5 * np.cos(2 * np.pi * ((u - v) * 96 + warp * 3.0))
    twill = 0.58 * diag + 0.24 * cross + 0.18 * fbm(n, 150, 2212, 3)
    macro = fbm(n, 7, 2213, 5)
    creases = normalize(fbm(n, 6, 2214, 4))
    height = normalize(0.52 * twill + 0.28 * macro + 0.20 * fbm(n, 58, 2215, 3))
    dark, mid, light, dust = hx("1f2226"), hx("30343a"), hx("454b52"), hx("817e74")
    t = np.clip(0.38 + 0.48 * twill + 0.14 * macro, 0.0, 1.0)
    col = mix(dark, mid, t)
    col = mix(col, light, np.clip((diag - 0.60) * 1.6, 0, 0.28))
    # Stretch-pant creases and a little climbing-chalk scuffing.
    col = col * (1.0 - 0.10 * creases[..., None])
    scuff = np.clip((fbm(n, 18, 2216, 4) - 0.63) * 2.3, 0, 1)
    col = mix(col, dust, 0.08 * scuff)
    save_albedo("pants", col)
    save_normal("pants", height, 2.55)


def make_webbing():
    n = 512
    u, v = coords(n)
    warp = (fbm(n, 6, 2311, 3) - 0.5) * 0.10
    ribs = 0.5 + 0.5 * np.cos(2 * np.pi * (v * 70 + warp * 2.0))
    weave = 0.5 + 0.5 * np.cos(2 * np.pi * (u * 96 + warp * 3.0))
    fine = fbm(n, 120, 2312, 3)
    height = normalize(0.58 * ribs + 0.25 * weave + 0.17 * fine)
    dark, mid, light, fleck = hx("17191c"), hx("282c30"), hx("3a3f44"), hx("72777a")
    t = np.clip(0.26 + 0.55 * ribs + 0.27 * weave, 0.0, 1.0)
    col = mix(dark, mid, t)
    col = mix(col, light, np.clip((ribs - 0.62) * 1.5, 0, 0.32))
    # A few safety-orange fibres so the harness reads as climbing-specific.
    fibre = ((value_noise(n, 160, 2313) > 0.965) * 0.18)[..., None]
    col = mix(col, hx("d76a26"), fibre)
    col = np.clip(col + ((value_noise(n, 190, 2314) > 0.94) * 0.02)[..., None], 0, 1)
    save_albedo("webbing", col)
    save_normal("webbing", height, 2.7)


def make_rope_climb():
    n = 512
    u, v = coords(n)
    twist = 0.5 + 0.5 * np.cos(2 * np.pi * (u * 10 + v * 4 + (fbm(n, 7, 2411, 3) - 0.5) * 0.45))
    second = 0.5 + 0.5 * np.cos(2 * np.pi * (u * 21 - v * 8))
    fibres = aniso_fbm(n, (12, 45), 2412, 4)
    height = normalize(0.48 * twist + 0.25 * second + 0.27 * fibres)
    dark, mid, light, fray = hx("6e2707"), hx("b8400b"), hx("d85d12"), hx("e99a4d")
    t = np.clip(0.35 + 0.40 * twist + 0.28 * fibres, 0.0, 1.0)
    col = mix(dark, mid, t)
    col = mix(col, light, np.clip((twist - 0.56) * 1.4, 0, 0.30))
    col = mix(col, fray, 0.06 * np.clip((fbm(n, 10, 2413, 4) - 0.55) * 1.9, 0, 1))
    save_albedo("rope_climb", col)
    save_normal("rope_climb", height, 1.9)


def make_texture_sheet():
    names = ["skin", "hair_bright", "tee", "pants", "webbing", "rope_climb", "wood", "canvas"]
    size = 384
    pad = 34
    cols, rows = 4, 4
    sheet = Image.new("RGB", (cols * size, rows * (size + pad)), "#161a1c")
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/lato/Lato-Semibold.ttf", 18)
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
            draw.text((x + 8, y + size + 5), "%s - %s" % (name, label), font=font, fill="#e7dfc5")
            i += 1
    sheet.save(OUT / "texture_sheet.png")


def main():
    # Reuse the established studio-proven skin/wood/canvas maps, but write
    # them into the climber texture directory under a fresh material set.
    make_skin()
    g.make_wood()
    g.make_canvas("canvas")
    make_hair_bright()
    make_tee()
    make_pants()
    make_webbing()
    make_rope_climb()
    make_texture_sheet()
    print("CLIMBER_TEXTURES", sorted(p.name for p in OUT.glob("*.png")))


if __name__ == "__main__":
    main()
