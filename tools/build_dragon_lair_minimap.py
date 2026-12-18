#!/usr/bin/env python3
"""Build the minimap chart for the Black Dragon Lair.

The shipped minimaps are 0.5 m/pixel top-down charts.  This draws a stylised
chart at 4x supersampling so the cave outline, rune circle, portal, crystal
stations and the boss remain legible at the 100 px size the HUD uses.

Run from the project root:
    python3 tools/build_dragon_lair_minimap.py
"""
from __future__ import annotations

import base64
import json
import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "art" / "dragon_lair" / "minimap.png"
DATA = ROOT / "data" / "minimaps.json"

FINAL = 200
SS = 4
SIZE = FINAL * SS
HALF = 25.0                    # chart covers world x/z [-25, 25]
PX = SIZE / (HALF * 2.0)       # 16 px per metre at 8x supersampling
TAU = math.tau


def p(x: float, z: float) -> tuple[float, float]:
    return ((x + HALF) * PX, (z + HALF) * PX)


def cave_radius(theta: float, scale: float = 1.0) -> float:
    c, s = abs(math.cos(theta)), abs(math.sin(theta))
    return scale * 20.0 / ((c ** 3.2 + s ** 3.2) ** (1.0 / 3.2))


def cave_polygon(scale: float = 1.0, steps: int = 720) -> list[tuple[float, float]]:
    pts = []
    for i in range(steps):
        t = TAU * i / steps
        r = cave_radius(t, scale)
        pts.append(p(r * math.cos(t), r * math.sin(t)))
    return pts


def ellipse_ring(draw: ImageDraw.ImageDraw, r0: float, r1: float, color, width=None):
    """Flat ring on the floor, centre (0,0)."""
    if width is None:
        width = max(1, int(round((r1 - r0) * PX)))
    rr = (r0 + r1) * 0.5
    draw.ellipse([p(-rr, -rr), p(rr, rr)], outline=color, width=width)


def arc_ring(draw, r0, r1, color, width=None):
    ellipse_ring(draw, r0, r1, color, width)


# ---------------------------------------------------------------------------
# Floor
# ---------------------------------------------------------------------------
img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
d = ImageDraw.Draw(img)

# Wall mass.  The cave itself is a rounded square with a 20 m inradius.
d.polygon(cave_polygon(1.07), fill=(11, 9, 22, 255))
d.polygon(cave_polygon(1.0), fill=(40, 32, 74, 255))

# A soft violet pool of light from the rune floor.
glow = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
gd = ImageDraw.Draw(glow)
for r in (23.0, 19.0, 15.0, 10.0, 5.0):
    a = int(5 + (15 - r) * 0.9)
    gd.ellipse([p(-r, -r), p(r, r)], fill=(80, 45, 150, a))
glow = glow.filter(ImageFilter.GaussianBlur(55))
mask = Image.new("L", (SIZE, SIZE), 0)
ImageDraw.Draw(mask).polygon(cave_polygon(1.0), fill=255)
img.alpha_composite(Image.composite(glow, Image.new("RGBA", glow.size, (0, 0, 0, 0)), mask))

# Broken stone and cracks, kept quiet so the rune circle and dragon read.
rng = random.Random(4701)
for _ in range(220):
    a = rng.uniform(0, TAU)
    rr = rng.uniform(4.0, 19.2)
    x, z = rr * math.cos(a), rr * math.sin(a)
    if rr > cave_radius(a) - 0.8:
        continue
    s = rng.uniform(0.08, 0.4)
    col = rng.choice([(30, 26, 54, 80), (7, 6, 16, 90), (86, 62, 130, 35)])
    d.line([p(x - s, z - s * 0.3), p(x + s * 0.8, z + s * 0.5)], fill=col, width=max(1, int(s * PX * 0.35)))
for i in range(26):
    a0 = rng.uniform(0, TAU)
    rr = rng.uniform(9.0, 19.0)
    segs = rng.randint(3, 6)
    pts = []
    x, z = rr * math.cos(a0), rr * math.sin(a0)
    for _ in range(segs):
        pts.append(p(x, z))
        x += rng.uniform(-1.1, 1.1)
        z += rng.uniform(-1.1, 1.1)
        if math.hypot(x, z) > 19.5:
            break
    if len(pts) > 1:
        d.line(pts, fill=(5, 5, 13, 150), width=max(1, int(PX * 0.22)))

# Inner lip of the wall.
d.line(cave_polygon(1.015) + [cave_polygon(1.015)[0]], fill=(128, 92, 198, 255), width=max(2, int(PX * 0.36)))
d.line(cave_polygon(1.09) + [cave_polygon(1.09)[0]], fill=(27, 21, 48, 255), width=max(1, int(PX * 0.22)))

# ---------------------------------------------------------------------------
# Rune circle (the real geometry: rings at 2.2-3.2 m and 8.7-14.45 m)
# ---------------------------------------------------------------------------
VIOLET = (162, 88, 255, 255)
CYAN = (74, 214, 255, 255)
PINK = (255, 92, 224, 255)
DARK_RUNE = (24, 14, 48, 255)

d.ellipse([p(-14.45, -14.45), p(14.45, 14.45)], fill=(24, 16, 46, 255))
d.ellipse([p(-13.55, -13.55), p(13.55, 13.55)], fill=(40, 32, 74, 255))
d.ellipse([p(-8.78, -8.78), p(8.78, 8.78)], fill=DARK_RUNE)
d.ellipse([p(-8.65, -8.65), p(8.65, 8.65)], fill=(40, 32, 74, 255))

# Rings: exaggerate the real 0.1 m bands to about half a metre so they survive
# the 2 px/metre final resolution.
for r0, r1, col in (
    (13.72, 13.98, VIOLET),
    (14.10, 14.32, CYAN),
    (8.68, 8.82, VIOLET),
    (3.10, 3.29, CYAN),
    (2.20, 2.33, VIOLET),
):
    ellipse_ring(d, r0, r1, col)

# 48 radial ticks.
for i in range(48):
    th = TAU * i / 48
    c, s = math.cos(th), math.sin(th)
    a = p(12.95 * c, 12.95 * s)
    b = p(13.65 * c, 13.65 * s)
    d.line([a, b], fill=VIOLET, width=max(1, int(PX * 0.28)))
# 24 glyph marks.
for i in range(24):
    th = TAU * (i + 0.5) / 24
    c, s = math.cos(th), math.sin(th)
    radial = (c, s)
    tangent = (-s, c)
    col = CYAN if i % 3 == 0 else VIOLET
    for off, half_t in ((0.0, 0.26), (-0.32, 0.18)):
        cx, cz = 12.25 * c + off * radial[0] - off * 0.0, 12.25 * s
        cx = 12.25 * c + off * radial[0]
        cz = 12.25 * s + off * radial[1]
        px, pz = cx + tangent[0] * 0.0, cz + tangent[1] * 0.0
        pts = []
        for sr, st in ((-0.14, -half_t), (0.14, -half_t), (0.14, half_t), (-0.14, half_t)):
            pts.append(p(px + radial[0] * sr + tangent[0] * st,
                         pz + radial[1] * sr + tangent[1] * st))
        d.polygon(pts, fill=col)
# Eight-point star in the middle.
for i in range(8):
    th = TAU * i / 8
    radial = (math.cos(th), math.sin(th))
    tangent = (-math.sin(th), math.cos(th))
    pts = []
    for rr, tt in ((2.35, 0.0), (3.05, 0.16), (3.05, -0.16)):
        pts.append(p(radial[0] * rr + tangent[0] * tt, radial[1] * rr + tangent[1] * tt))
    d.polygon(pts, fill=VIOLET)

# ---------------------------------------------------------------------------
# Portal threshold in the south wall and the six crystal stations.
# ---------------------------------------------------------------------------
# The portal is a vertical arch; its floor footprint is a line at z=18.7.
d.rounded_rectangle([p(-4.1, 17.5), p(4.1, 19.7)], radius=0.8 * PX,
                    fill=(20, 14, 38, 255), outline=(77, 55, 118, 255), width=max(2, int(PX * 0.25)))
# soft portal pool
portal_glow = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
pgd = ImageDraw.Draw(portal_glow)
pgd.ellipse([p(-4.4, 16.4), p(4.4, 21.0)], fill=(95, 45, 210, 150))
portal_glow = portal_glow.filter(ImageFilter.GaussianBlur(24))
img.alpha_composite(portal_glow)
d = ImageDraw.Draw(img)
d.line([p(-3.5, 18.7), p(3.5, 18.7)], fill=(124, 72, 255, 255), width=max(2, int(PX * 0.55)))
d.line([p(-2.7, 18.7), p(2.7, 18.7)], fill=(140, 240, 255, 255), width=max(1, int(PX * 0.20)))
for sx in (-3.55, 3.55):
    d.ellipse([p(sx - 0.55, 18.2 - 0.55), p(sx + 0.55, 18.2 + 0.55)], fill=(210, 170, 255, 255))

# Crystal stations: angles in the builder are degrees in (x,z).
# Godot angles (x,z) match the exported light anchors:
# 0/180/135 are Blue_01/04/05, 315/225/45 are Violet_02/03/06.
CLUSTERS = [(0, "blue"), (315, "violet"), (225, "violet"), (180, "blue"),
            (135, "blue"), (45, "violet")]
for deg, tint in CLUSTERS:
    th = math.radians(deg)
    cx, cz = 17.2 * math.cos(th), 17.2 * math.sin(th)
    for k in range(5):
        a = rng.uniform(0, TAU)
        off = rng.uniform(0.0, 1.5)
        bx, bz = cx + math.cos(a) * off, cz + math.sin(a) * off
        length = rng.uniform(1.1, 2.6)
        widen = rng.uniform(0.3, 0.7)
        tipx, tipz = bx + rng.uniform(-0.5, 0.5), bz + rng.uniform(-0.5, 0.5)
        base = (tint == "blue")
        col = (65, 150, 255, 255) if base else (186, 91, 255, 255)
        hi = (150, 230, 255, 255) if base else (240, 170, 255, 255)
        # A tiny top-down shard as a triangle.
        px1, pz1 = p(bx - widen, bz - widen * 0.5)
        px2, pz2 = p(bx + widen, bz - widen * 0.5)
        px3, pz3 = p(tipx, tipz)
        d.polygon([(px1, pz1), (px2, pz2), (px3, pz3)], fill=col)
        d.line([p(tipx, tipz), p(bx, bz)], fill=hi, width=max(1, int(PX * 0.18)))

# Gold hoards at 58 and 122 degrees, radius 17 m.
# Blender +y and Godot +z have opposite signs, so the hoards sit north of
# the dragon at Godot angles -58 and -122.
for deg in (-58, -122):
    th = math.radians(deg)
    cx, cz = 17.0 * math.cos(th), 17.0 * math.sin(th)
    for k in range(11):
        a = rng.uniform(0, TAU)
        rr = rng.uniform(0.0, 2.6)
        x, z = cx + math.cos(a) * rr, cz + math.sin(a) * rr
        s = rng.uniform(0.7, 1.6)
        d.ellipse([p(x - s, z - s * 0.7), p(x + s, z + s * 0.7)],
                  fill=rng.choice([(245, 177, 62, 255), (204, 135, 41, 255), (255, 209, 108, 255)]))

# ---------------------------------------------------------------------------
# The dragon, top-down.  It stands at z = -3 (shifted north of the rune
# circle centre), head south toward the portal and tail to the north wall.
# ---------------------------------------------------------------------------
Z = -3.0
BODY = (22, 16, 40, 255)
BODY2 = (30, 22, 54, 255)
WING = (31, 22, 60, 235)
EDGE = (116, 84, 196, 255)
HORN = (150, 115, 230, 255)


def wing(side: int):
    # side = +1 (east) or -1 (west).  A swept bat wing with two finger points.
    pts = [
        (0.0, 0.8),               # shoulder, north of the neck
        (3.0, 3.1),               # leading wrist
        (9.7, 4.7),               # first finger tip (south-east)
        (8.2, 1.1),               # trailing notch
        (10.0, -2.3),             # second finger tip (north-east)
        (6.6, -3.8),              # trailing notch
        (4.8, -6.4),              # third finger tip
        (2.0, -7.2),              # wing root against the flank
        (0.0, -5.4),
    ]
    return [p(side * x, Z + z) for x, z in pts]


for side in (-1, 1):
    d.polygon(wing(side), fill=WING)
    d.line(wing(side) + [wing(side)[0]], fill=EDGE, width=max(1, int(PX * 0.25)))
    # Finger struts.
    for end in ((side * 9.7, Z + 4.7), (side * 8.2, Z + 1.1), (side * 10.0, Z - 2.3)):
        d.line([p(0.0, Z + 0.8), p(end[0], end[1])], fill=(85, 60, 150, 220),
               width=max(1, int(PX * 0.12)))

# Tail, tapering from the rump north to z=-18.8, with a slight curl.
tail = [p(0.0, Z - 4.5), p(0.5, Z - 6.8), p(0.2, Z - 9.8), p(-0.6, Z - 12.3),
        p(-0.3, Z - 14.2), p(0.3, Z - 15.2)]
for i in range(len(tail) - 1):
    w = max(2, int(PX * (1.65 - i * 0.28)))
    d.line([tail[i], tail[i + 1]], fill=BODY, width=w)
    d.line([tail[i], tail[i + 1]], fill=EDGE, width=max(1, int(w * 0.22)))
# Tail spade.
sx, sz = 0.3, Z - 15.2
d.polygon([p(sx - 0.8, sz + 0.5), p(sx, sz - 1.2), p(sx + 0.8, sz + 0.5), p(sx, sz - 0.1)],
          fill=HORN)

# Body.
d.ellipse([p(-2.7, Z - 6.4), p(2.7, Z + 1.1)], fill=BODY, outline=EDGE, width=max(1, int(PX * 0.22)))
# Shoulder plates.
for zz in (-2.0, 0.0):
    d.ellipse([p(-3.0, Z + zz - 0.85), p(3.0, Z + zz + 0.85)], fill=BODY2,
              outline=(72, 50, 130, 255), width=max(1, int(PX * 0.16)))

# Neck and head (shifted with the body).
d.polygon([p(-1.5, Z + 0.8), p(1.5, Z + 0.8), p(2.2, Z + 4.3), p(-2.2, Z + 4.3)],
          fill=BODY, outline=EDGE)
d.polygon([p(-2.1, Z + 4.0), p(2.1, Z + 4.0), p(1.8, Z + 7.0), p(0.0, Z + 8.4), p(-1.8, Z + 7.0)],
          fill=BODY, outline=EDGE, width=max(1, int(PX * 0.22)))
# Horns sweep back over the neck.
for side in (-1, 1):
    d.line([p(side * 1.35, Z + 5.2), p(side * 2.4, Z + 2.0)], fill=HORN, width=max(1, int(PX * 0.22)))
    d.line([p(side * 0.9, Z + 4.8), p(side * 1.7, Z + 1.4)], fill=HORN, width=max(1, int(PX * 0.12)))
# Bright eyes.
for side in (-1, 1):
    d.ellipse([p(side * 0.85 - 0.28, Z + 4.85 - 0.28), p(side * 0.85 + 0.28, Z + 4.85 + 0.28)],
              fill=(216, 172, 255, 255))

# Spine ridge glints down the middle of the back.
for zz in [-5.6, -4.2, -2.8, -1.4, 0.0, 1.4, 2.8, 4.0, 5.4, 6.6]:
    d.ellipse([p(-0.42, Z + zz - 0.32), p(0.42, Z + zz + 0.32)], fill=(142, 113, 226, 220))

# A few skirt spikes at the wing roots.
for side in (-1, 1):
    for zz, xx in ((0.8, 2.8), (-1.0, 3.0), (-2.8, 2.3)):
        d.line([p(side * xx, Z + zz), p(side * (xx + 0.9), Z + zz + 0.7)], fill=HORN,
               width=max(1, int(PX * 0.16)))

# Small glow around the dragon to lift it off the dark floor.
glow2 = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
gd2 = ImageDraw.Draw(glow2)
gd2.ellipse([p(-7.0, Z - 7.0), p(7.0, Z + 5.0)], fill=(96, 62, 190, 55))
glow2 = glow2.filter(ImageFilter.GaussianBlur(40))
img.alpha_composite(glow2)

# ---------------------------------------------------------------------------
# Downsample and write
# ---------------------------------------------------------------------------
chart = img.resize((FINAL, FINAL), Image.LANCZOS)
OUT.parent.mkdir(parents=True, exist_ok=True)
chart.save(OUT, optimize=True)

# A larger inspection copy for docs/review.
chart.resize((FINAL * 4, FINAL * 4), Image.NEAREST).save(ROOT / "art" / "dragon_lair" / "minimap_preview.png")

# Insert the base64 chart into the registry without reformatting the other
# (large) chart entries.
payload = base64.b64encode(OUT.read_bytes()).decode("ascii")
data_text = DATA.read_text()
parsed = json.loads(data_text)
if "dragon_lair" in parsed:
    raise SystemExit("data/minimaps.json already has dragon_lair; remove the entry before rerunning")
entry = (
    '  "dragon_lair": {\n'
    '    "x": -50,\n'
    '    "y": -50,\n'
    '    "step": 500,\n'
    f'    "png": "{payload}"\n'
    '  }'
)
marker = data_text.rfind("\n}")
if marker < 0:
    raise SystemExit("could not find the end of data/minimaps.json")
updated = data_text[:marker].rstrip() + ",\n" + entry + data_text[marker:]
json.loads(updated)
DATA.write_text(updated)
print(f"wrote {OUT} ({chart.size}) and added dragon_lair to {DATA}")
