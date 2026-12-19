#!/usr/bin/env python3
"""Build the minimap chart for the Black Dragon Lair.

The shipped minimaps are 0.5 m/pixel top-down charts.  This draws a stylised
100 x 100 m chart at 4x supersampling, covering the irregular ~70 x 69 m
chamber and the attached 14 x 9 m portal vestibule.  The cave outline, scaled
rune circle, portal, crystal stations and the boss remain legible at the
100 px size the HUD uses.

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
HALF = 50.0                    # chart covers world x/z [-50, 50]
PX = SIZE / (HALF * 2.0)       # 8 px per metre at 4x supersampling
TAU = math.tau

# Keep these in step with tools/build_dragon_lair.py.
R_IN = 33.5
SUPER_N = 2.8
RUNESCALE = 1.65
ROOM_HALF_W = 7.0
ROOM_NORTH_Z = 34.936403006178566
ROOM_SOUTH_Z = 43.936403006178566
PORTAL_Z = 43.03640300617857
SPAWN_Z = 38.03640300617857
DOOR_HALF_W = 2.45


def p(x: float, z: float) -> tuple[float, float]:
    return ((x + HALF) * PX, (z + HALF) * PX)


def cave_radius(theta: float, scale: float = 1.0) -> float:
    """Builder's irregular radius, evaluated at a Godot (x, z) angle.

    The builder works in Blender +Y; Godot stores the same point at -Y, so the
    angle is negated before evaluating the asymmetric noise terms.
    """
    theta = -theta
    c, s = abs(math.cos(theta)), abs(math.sin(theta))
    r = R_IN / ((c ** SUPER_N + s ** SUPER_N) ** (1.0 / SUPER_N))
    irr = (1.0 + 0.050 * math.sin(3.0 * theta + 0.7)
           + 0.030 * math.sin(5.0 * theta + 2.1)
           + 0.020 * math.sin(9.0 * theta + 0.3)
           + 0.020 * math.sin(13.0 * theta + 1.0))
    return scale * r * irr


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

# Wall mass.  The cave itself is an irregular superellipse with a 33.5 m base
# inradius (the actual footprint is about 70.4 x 69.0 m).
d.polygon(cave_polygon(1.07), fill=(11, 9, 22, 255))
d.polygon(cave_polygon(1.0), fill=(40, 32, 74, 255))

# A soft violet pool of light from the rune floor.
glow = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
gd = ImageDraw.Draw(glow)
for r in (37.0, 31.0, 24.5, 16.5, 8.0):
    a = int(5 + (37.0 - r) * 0.45)
    gd.ellipse([p(-r, -r), p(r, r)], fill=(80, 45, 150, a))
glow = glow.filter(ImageFilter.GaussianBlur(90))
mask = Image.new("L", (SIZE, SIZE), 0)
ImageDraw.Draw(mask).polygon(cave_polygon(1.0), fill=255)
img.alpha_composite(Image.composite(glow, Image.new("RGBA", glow.size, (0, 0, 0, 0)), mask))

# Broken stone and cracks, kept quiet so the rune circle and dragon read.
rng = random.Random(4701)
for _ in range(560):
    a = rng.uniform(0, TAU)
    rr = rng.uniform(6.0, 31.8)
    x, z = rr * math.cos(a), rr * math.sin(a)
    if rr > cave_radius(a) - 0.8:
        continue
    s = rng.uniform(0.08, 0.4)
    col = rng.choice([(30, 26, 54, 80), (7, 6, 16, 90), (86, 62, 130, 35)])
    d.line([p(x - s, z - s * 0.3), p(x + s * 0.8, z + s * 0.5)], fill=col, width=max(1, int(s * PX * 0.35)))
for i in range(60):
    a0 = rng.uniform(0, TAU)
    rr = rng.uniform(10.0, 31.0)
    segs = rng.randint(3, 6)
    pts = []
    x, z = rr * math.cos(a0), rr * math.sin(a0)
    for _ in range(segs):
        pts.append(p(x, z))
        x += rng.uniform(-1.1, 1.1)
        z += rng.uniform(-1.1, 1.1)
        if math.hypot(x, z) > 32.5:
            break
    if len(pts) > 1:
        d.line(pts, fill=(5, 5, 13, 150), width=max(1, int(PX * 0.22)))

# Inner lip of the wall.
d.line(cave_polygon(1.015) + [cave_polygon(1.015)[0]], fill=(128, 92, 198, 255), width=max(2, int(PX * 0.36)))
d.line(cave_polygon(1.09) + [cave_polygon(1.09)[0]], fill=(27, 21, 48, 255), width=max(1, int(PX * 0.22)))

VIOLET = (162, 88, 255, 255)
CYAN = (74, 214, 255, 255)
PINK = (255, 92, 224, 255)
DARK_RUNE = (24, 14, 48, 255)

# ---------------------------------------------------------------------------
# Portal vestibule: 14 x 9 m, attached to the south wall through a 4.9 m door.
# The room is shown as a shallow pocket beyond the cave wall; its north wall is
# split around the doorway.
# ---------------------------------------------------------------------------
room_fill = (45, 37, 82, 255)
room_edge = (132, 96, 202, 255)
# Floor first, slightly overlapping the cave wall so the two shells read as one.
d.rectangle([p(-ROOM_HALF_W, ROOM_NORTH_Z - 0.55), p(ROOM_HALF_W, ROOM_SOUTH_Z)],
            fill=room_fill)
# Wall shadow lines.  The north wall is split around the doorway so the safe
# room visibly opens into the arena.
for x0, x1 in ((-ROOM_HALF_W, -DOOR_HALF_W), (DOOR_HALF_W, ROOM_HALF_W)):
    d.line([p(x0, ROOM_NORTH_Z), p(x1, ROOM_NORTH_Z)], fill=(13, 10, 25, 255),
           width=max(4, int(PX * 0.9)))
for x in (-ROOM_HALF_W, ROOM_HALF_W):
    d.line([p(x, ROOM_NORTH_Z), p(x, ROOM_SOUTH_Z)], fill=(13, 10, 25, 255),
           width=max(4, int(PX * 0.9)))
d.line([p(-ROOM_HALF_W, ROOM_SOUTH_Z), p(ROOM_HALF_W, ROOM_SOUTH_Z)],
       fill=(13, 10, 25, 255), width=max(4, int(PX * 0.9)))
# Bright wall edges.  The north edge stops at the door jambs.
for x0, x1 in ((-ROOM_HALF_W, -DOOR_HALF_W), (DOOR_HALF_W, ROOM_HALF_W)):
    d.line([p(x0, ROOM_NORTH_Z), p(x1, ROOM_NORTH_Z)], fill=room_edge,
           width=max(2, int(PX * 0.38)))
for x in (-ROOM_HALF_W, ROOM_HALF_W):
    d.line([p(x, ROOM_NORTH_Z), p(x, ROOM_SOUTH_Z)], fill=room_edge,
           width=max(2, int(PX * 0.38)))
d.line([p(-ROOM_HALF_W, ROOM_SOUTH_Z), p(ROOM_HALF_W, ROOM_SOUTH_Z)],
       fill=room_edge, width=max(2, int(PX * 0.38)))
# Door jambs as short radial marks, making the 4.9 m gap obvious.
for x in (-DOOR_HALF_W, DOOR_HALF_W):
    d.line([p(x, ROOM_NORTH_Z), p(x, ROOM_NORTH_Z + 0.65)], fill=CYAN,
           width=max(2, int(PX * 0.30)))

# ---------------------------------------------------------------------------
# Rune circle.  The real geometry is the original glyph field scaled 1.65x:
# rings at 3.6-5.4 m and 14.3-23.8 m.
# ---------------------------------------------------------------------------
S = RUNESCALE

d.ellipse([p(-14.45 * S, -14.45 * S), p(14.45 * S, 14.45 * S)], fill=(24, 16, 46, 255))
d.ellipse([p(-13.55 * S, -13.55 * S), p(13.55 * S, 13.55 * S)], fill=(40, 32, 74, 255))
d.ellipse([p(-8.78 * S, -8.78 * S), p(8.78 * S, 8.78 * S)], fill=DARK_RUNE)
d.ellipse([p(-8.65 * S, -8.65 * S), p(8.65 * S, 8.65 * S)], fill=(40, 32, 74, 255))

# Rings.
for r0, r1, col in (
    (13.72, 13.98, VIOLET),
    (14.10, 14.32, CYAN),
    (8.68, 8.82, VIOLET),
    (3.10, 3.29, CYAN),
    (2.20, 2.33, VIOLET),
):
    ellipse_ring(d, r0 * S, r1 * S, col)

# 48 radial ticks.
for i in range(48):
    th = TAU * i / 48
    c, s = math.cos(th), math.sin(th)
    a = p(12.95 * S * c, 12.95 * S * s)
    b = p(13.65 * S * c, 13.65 * S * s)
    d.line([a, b], fill=VIOLET, width=max(1, int(PX * 0.42)))
# 24 glyph marks.
for i in range(24):
    th = TAU * (i + 0.5) / 24
    c, s = math.cos(th), math.sin(th)
    radial = (c, s)
    tangent = (-s, c)
    col = CYAN if i % 3 == 0 else VIOLET
    for off, half_t in ((0.0, 0.26 * S), (-0.32 * S, 0.18 * S)):
        cx, cz = 12.25 * S * c + off * radial[0], 12.25 * S * s + off * radial[1]
        pts = []
        for sr, st in ((-0.14 * S, -half_t), (0.14 * S, -half_t),
                       (0.14 * S, half_t), (-0.14 * S, half_t)):
            pts.append(p(cx + radial[0] * sr + tangent[0] * st,
                         cz + radial[1] * sr + tangent[1] * st))
        d.polygon(pts, fill=col)
# Eight-point star in the middle.
for i in range(8):
    th = TAU * i / 8
    radial = (math.cos(th), math.sin(th))
    tangent = (-math.sin(th), math.cos(th))
    pts = []
    for rr, tt in ((2.35 * S, 0.0), (3.05 * S, 0.16 * S), (3.05 * S, -0.16 * S)):
        pts.append(p(radial[0] * rr + tangent[0] * tt, radial[1] * rr + tangent[1] * tt))
    d.polygon(pts, fill=VIOLET)

# ---------------------------------------------------------------------------
# Portal threshold in the vestibule and the six crystal stations.
# ---------------------------------------------------------------------------
# The portal is a vertical arch; its floor footprint is a line at z=43.04.
d.rounded_rectangle([p(-4.4, PORTAL_Z - 1.2), p(4.4, PORTAL_Z + 0.9)],
                    radius=0.8 * PX, fill=(20, 14, 38, 255),
                    outline=(77, 55, 118, 255), width=max(2, int(PX * 0.25)))
# soft portal pool, spilling through the doorway into the arena
portal_glow = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
pgd = ImageDraw.Draw(portal_glow)
pgd.ellipse([p(-4.8, PORTAL_Z - 2.2), p(4.8, PORTAL_Z + 1.6)], fill=(95, 45, 210, 150))
portal_glow = portal_glow.filter(ImageFilter.GaussianBlur(24))
img.alpha_composite(portal_glow)
d = ImageDraw.Draw(img)
d.line([p(-4.0, PORTAL_Z), p(4.0, PORTAL_Z)], fill=(124, 72, 255, 255),
       width=max(2, int(PX * 0.55)))
d.line([p(-2.9, PORTAL_Z), p(2.9, PORTAL_Z)], fill=(140, 240, 255, 255),
       width=max(1, int(PX * 0.20)))
for sx in (-3.95, 3.95):
    d.ellipse([p(sx - 0.55, PORTAL_Z - 1.1 - 0.55), p(sx + 0.55, PORTAL_Z - 1.1 + 0.55)],
              fill=(210, 170, 255, 255))
# A small pale ring marks the team staging point 5 m in front of the portal.
d.ellipse([p(-0.85, SPAWN_Z - 0.85), p(0.85, SPAWN_Z + 0.85)],
          outline=(110, 210, 235, 190), width=max(1, int(PX * 0.20)))

# Crystal stations: angles in the builder are degrees in (x,z).
# Godot angles (x,z) match the exported light anchors:
# 0/180/135 are Blue_01/04/05, 315/225/45 are Violet_02/03/06.
CLUSTERS = [(0, "blue"), (315, "violet"), (225, "violet"), (180, "blue"),
            (135, "blue"), (45, "violet")]
for deg, tint in CLUSTERS:
    th = math.radians(deg)
    rr = cave_radius(th) * 0.88
    cx, cz = rr * math.cos(th), rr * math.sin(th)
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

# Gold hoards at 58 and 122 degrees, at 0.82 of the wall radius.
# Blender +y and Godot +z have opposite signs, so the hoards sit north of
# the dragon at Godot angles -58 and -122.
for deg in (-58, -122):
    th = math.radians(deg)
    rr = cave_radius(th) * 0.82
    cx, cz = rr * math.cos(th), rr * math.sin(th)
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

# Update both lair chart entries.  The 200 px chart is 100 x 100 m at
# 0.5 m/px, so its top-left is (-50,-50) m.  minimap.gd multiplies the
# registry x/y by step, so those fields must be -100 for a -50 m origin.
payload = base64.b64encode(OUT.read_bytes()).decode("ascii")
parsed = json.loads(DATA.read_text())
for key in ("dragon_lair", "dragon_lair_review"):
    parsed[key] = {"x": -100, "y": -100, "step": 500, "png": payload}
DATA.write_text(json.dumps(parsed, indent=2, ensure_ascii=False) + "\n")
print(f"wrote {OUT} ({chart.size}) and updated both lair entries in {DATA}")
