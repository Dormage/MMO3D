#!/usr/bin/env python3
"""Build the Black Dragon Lair, the closed boss cave and its portal.

Run headless from the project directory:
    BLENDER_USER_CONFIG=... BLENDER_USER_SCRIPTS=... BLENDER_USER_RESOURCES=... \
      blender -b --factory-startup --python-exit-code 1 -P tools/build_dragon_lair.py

Outputs:
    assets/worlds/dragon_lair/dragon_lair.glb
    art/dragon_lair/DragonLair.blend
    art/dragon_lair/textures/*.png
    art/dragon_lair/build_report.json

The cave is a closed, roofed chamber (about 70 x 69 m, deliberately irregular)
with a 35 m vault.  An entrance hall opens through a 4.9 m doorway
in the south wall. The return arch leans against its east wall so it faces
both the players and their overhead camera.

The cave shell uses inward-facing normals and double-sided materials.  The
solid props (boulders, crystals, gold piles, portal frame) are closed meshes and
are recalculated outward; the flat rune and portal surfaces are built upward /
toward the room.
"""
import bpy
import bmesh
import json
import math
import random
import struct
import sys
import zlib
from math import sin, cos, pi, tau, radians, sqrt
from pathlib import Path

import numpy as np
from mathutils import Matrix, Vector as V
from mathutils import noise as mnoise
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[1]
ASSET_DIR = ROOT / "assets/worlds/dragon_lair"
ART_DIR = ROOT / "art/dragon_lair"
TEX_DIR = ART_DIR / "textures"
GLB_OUT = ASSET_DIR / "dragon_lair.glb"
BLEND_OUT = ART_DIR / "DragonLair.blend"
REPORT_OUT = ART_DIR / "build_report.json"
for p in (ASSET_DIR, ART_DIR, TEX_DIR):
    p.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Scene
# ---------------------------------------------------------------------------
if "--factory-startup" in sys.argv:
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for s in list(bpy.data.scenes):
        if s != bpy.context.scene:
            bpy.data.scenes.remove(s)

scene = bpy.data.scenes.new("Dragon Lair")
bpy.context.window.scene = scene
scene.render.fps = 30
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = 1.0

la_col = bpy.data.collections.new("Dragon Lair")
scene.collection.children.link(la_col)
fx_col = bpy.data.collections.new("FX Anchors")
scene.collection.children.link(fx_col)

# ---------------------------------------------------------------------------
# Dimensions and shared functions
# ---------------------------------------------------------------------------
R_IN = 33.5                 # inner radius along the cardinal axes
SUPER_N = 2.8               # superellipse exponent: rounded-square cavern
H_WALL = 18.5               # mean wall shoulder height
H_PEAK = 35.0               # vault apex
N_ANG = 160
NW = 12                     # wall rings
ND = 16                     # vault rings
DOME_END = 0.94
FLOOR_X_HALF = 40.0
FLOOR_NORTH = 36.5
FLOOR_SOUTH = -51.0
FLOOR_RUNE_Z = 0.026
RUNE_SCALE = 1.65
HALL_OPEN_SEGMENTS = 4      # angular segments removed from the south wall
HALL_OPEN_ROWS = 5          # wall rings removed: ~7.2 m tall doorway

# Construct the arch about the origin facing +Y, then mount it on the east wall.
PORTAL_Y = 0.0
PORTAL_Z = 4.00
PORTAL_R_OUT = 4.35
PORTAL_R_IN = 3.10
PORTAL_DEPTH = 1.10
PORTAL_FRONT = PORTAL_Y + PORTAL_DEPTH * 0.5


def smoothstep(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)


def cave_radius(theta):
    c, s = abs(cos(theta)), abs(sin(theta))
    r = R_IN / ((c ** SUPER_N + s ** SUPER_N) ** (1.0 / SUPER_N))
    irr = (1.0 + 0.050 * sin(3.0 * theta + 0.7)
           + 0.030 * sin(5.0 * theta + 2.1)
           + 0.020 * sin(9.0 * theta + 0.3)
           + 0.020 * sin(13.0 * theta + 1.0))
    return r * irr


# ---------------------------------------------------------------------------
# Portal vestibule: a short built room outside the south cave wall
# ---------------------------------------------------------------------------
# All the room's surfaces are part of SM_Cave so the roof, walls and collision
# travel with the lair.  The cave shell's south opening is cut from the same
# angular faces, so the two shells meet without a hidden wall in between.
ROOM_WIDTH = 20.0
ROOM_DEPTH = 14.0
ROOM_HEIGHT = 16.0
ROOM_HALF_W = ROOM_WIDTH * 0.5
ROOM_NORTH_Y = -(cave_radius(-pi * 0.5) + 0.65)
ROOM_SOUTH_Y = ROOM_NORTH_Y - ROOM_DEPTH
DOOR_HALF_W = 2.45
DOOR_HEIGHT = 6.8

SPAWN_GODOT_Z = 41.75
RETURN_GATE_X = 3.25  # clear ground in front of the plinth
PORTAL_BASE_X = 6.0
# Keep the stone footing level. Tip the disc, ornaments and frame as one.
PLINTH = Matrix.Translation((PORTAL_BASE_X, -SPAWN_GODOT_Z, 0)) @ Matrix.Rotation(pi / 2, 4, 'Z')
ARCH = PLINTH @ Matrix.Rotation(radians(22), 4, 'X')


def wall_height(theta):
    return (H_WALL + 1.05 * sin(2.0 * theta + 0.4)
            + 0.55 * sin(4.0 * theta + 1.4))


def wall_radius_at(theta, z):
    r0 = cave_radius(theta)
    hw = wall_height(theta)
    u = max(0.0, min(1.0, (z + 0.8) / (hw + 0.8)))
    r = r0 * (1.0 - 0.12 * u * u)
    s = sin(pi * u)
    if s > 0.0:
        n1 = mnoise.noise(V((cos(theta) * 2.3, sin(theta) * 2.3, u * 3.1 + 5.0)))
        n2 = mnoise.noise(V((cos(theta) * 5.1, sin(theta) * 5.1, u * 5.5 + 17.0)))
        r += (s ** 0.85) * (0.55 * n1 + 0.28 * n2)
        for lu, amp in ((0.28, 0.35), (0.55, 0.30), (0.80, 0.22)):
            r += amp * math.exp(-((u - lu) / 0.06) ** 2) * (0.5 + 0.5 * sin(theta * 5.0 + lu * 17.0))
    return r


def floor_height(x, y):
    # Keep the central arena (and the rune circle) dead flat; only the fringe
    # under the walls gets a little relief so the floor does not read as a plane.
    # The doorway and the whole vestibule are dead flat too, so the safe room
    # never has a lip for a player or a spawn ray to snag on.
    if abs(x) <= ROOM_HALF_W + 1.5 and y <= ROOM_NORTH_Y + 0.9:
        return 0.0
    rr = sqrt(x * x + y * y)
    t = smoothstep(24.0, 34.0, rr)
    return t * (0.12 * sin(x * 0.43 + 0.8) * cos(y * 0.37 - 0.2)
                + 0.07 * sin(y * 0.7 + x * 0.19))


# ---------------------------------------------------------------------------
# Textures (seamless tiling, written as PNG next to the .blend)
# ---------------------------------------------------------------------------
def write_png(path, arr):
    arr = (np.clip(arr, 0.0, 1.0) * 255.0).astype(np.uint8)
    h, w, _ = arr.shape
    raw = b"".join(b"\x00" + arr[y].tobytes() for y in range(h))

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    path.write_bytes(png)


def gray_rgb(gray):
    return np.repeat(np.clip(gray, 0.0, 1.0)[..., None], 3, axis=2)


def normal_from_height(height, strength):
    """Tileable tangent-space normal map (OpenGL / Y+ convention).

    The texture tiles at the UV seam, so central differences use np.roll.
    Height is treated as a displacement in texture space.  Base colour and
    emission stay sRGB; this map is loaded as Non-Color.
    """
    h = height.astype(np.float64)
    dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5
    dy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5
    n = np.stack([-dx * strength, dy * strength, np.ones_like(h)], axis=-1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return n * 0.5 + 0.5


def periodic_noise(n, cells, seed):
    cells_x, cells_y = cells if isinstance(cells, tuple) else (cells, cells)
    rng = np.random.default_rng(seed)
    g = rng.random((cells_y, cells_x))
    yy, xx = np.mgrid[0:n, 0:n]
    u = xx / n * cells_x
    v = yy / n * cells_y
    i = np.floor(u).astype(int)
    j = np.floor(v).astype(int)
    fx = u - i
    fy = v - j
    sx = fx * fx * (3.0 - 2.0 * fx)
    sy = fy * fy * (3.0 - 2.0 * fy)

    def G(a, b):
        return g[b % cells_y, a % cells_x]

    return ((G(i, j) * (1.0 - sx) + G(i + 1, j) * sx) * (1.0 - sy)
            + (G(i, j + 1) * (1.0 - sx) + G(i + 1, j + 1) * sx) * sy)


def fbm(n, base_cells, octaves, seed):
    total = np.zeros((n, n))
    amp = 1.0
    norm = 0.0
    for o in range(octaves):
        if isinstance(base_cells, tuple):
            cells = (base_cells[0] * (2 ** o), base_cells[1] * (2 ** o))
        else:
            cells = base_cells * (2 ** o)
        total += periodic_noise(n, cells, seed + o * 101) * amp
        norm += amp
        amp *= 0.5
    return total / norm


def worley(n, cells, seed):
    rng = np.random.default_rng(seed)
    pts = rng.random((cells, cells, 2))
    yy, xx = np.mgrid[0:n, 0:n]
    gx = xx / n * cells
    gy = yy / n * cells
    f1 = np.full((n, n), 99.0)
    f2 = np.full((n, n), 99.0)
    bi = np.floor(gx).astype(int)
    bj = np.floor(gy).astype(int)
    for oy in (-1, 0, 1):
        for ox in (-1, 0, 1):
            ci = bi + ox
            cj = bj + oy
            p = pts[cj % cells, ci % cells]
            px = ci + p[..., 0]
            py = cj + p[..., 1]
            d = np.sqrt((gx - px) ** 2 + (gy - py) ** 2)
            m = d < f1
            f2 = np.where(m, f1, np.minimum(f2, d))
            f1 = np.where(m, d, f1)
    return f1, f2


def sstep_np(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


TEX_N = 1024

# Rock ----------------------------------------------------------------
n1 = fbm(TEX_N, 6, 6, 11)
n2 = fbm(TEX_N, 14, 5, 22)
rock_grain = fbm(TEX_N, 36, 4, 77)
rock = np.zeros((TEX_N, TEX_N, 3))
# Authored as sRGB albedo.  The first pass wrote linear-looking values into
# an sRGB texture, which made the 8-bit albedo ~0.07 (almost black in linear
# light) and forced the whole cave to be read from speculars and emission.
# A neutral, mid-dark basalt albedo lets the coloured practicals do the work.
rock[..., 0] = 0.185 + 0.060 * n1
rock[..., 1] = 0.170 + 0.050 * n2
rock[..., 2] = 0.195 + 0.065 * n1 + 0.020 * n2
rock *= (0.84 + 0.16 * rock_grain)[..., None]
fleck = sstep_np(0.72, 0.85, n2) * sstep_np(0.30, 0.60, fbm(TEX_N, 22, 3, 99))
rock[..., 0] += fleck * 0.12
rock[..., 1] += fleck * 0.08
rock[..., 2] += fleck * 0.22
rock_path = TEX_DIR / "lair_rock.png"
write_png(rock_path, rock)

# Rock PBR companions.  The wall carries no cast shadows in-engine, so its
# depth comes from the surface itself: layered fbm grain, cool mineral flecks
# and damp roughness breakup.  Fine, organic breakup replaces the large
# cellular plates of the first pass, which read as a tiled pattern at room
# distance.  Normal maps remain a pure data texture.
rock_height = 0.50 + 0.32 * n1 + 0.20 * n2 + 0.08 * rock_grain + 0.05 * fleck
rock_normal = normal_from_height(rock_height, 24.0)
rock_rough = 0.90 + 0.07 * (n2 - 0.5) + 0.06 * (rock_grain - 0.5)
rock_emit = np.stack([fleck * 0.060, fleck * 0.035, fleck * 0.16], axis=-1)
rock_n_path = TEX_DIR / "lair_rock_n.png"
rock_r_path = TEX_DIR / "lair_rock_r.png"
rock_e_path = TEX_DIR / "lair_rock_e.png"
write_png(rock_n_path, rock_normal)
write_png(rock_r_path, gray_rgb(rock_rough))
write_png(rock_e_path, rock_emit)

# Floor ---------------------------------------------------------------
f1 = fbm(TEX_N, 7, 6, 31)
f2 = fbm(TEX_N, 16, 5, 42)
floor_grain = fbm(TEX_N, 38, 4, 87)
broad = fbm(TEX_N, 4, 5, 133)

# Irregular flagstone seams and finer fractures.  The earlier floor was only
# soft fbm and read as flat colour once the room fill sat on it; these seams
# give the albedo, normal and roughness maps something to catch the lights.
seam_a, seam_b = worley(TEX_N, 5, 131)
fine_a, fine_b = worley(TEX_N, 13, 132)
seam = 1.0 - sstep_np(0.018, 0.080, seam_b - seam_a)
fracture = 1.0 - sstep_np(0.012, 0.060, fine_b - fine_a)
crack = np.clip(np.maximum(seam * 0.30, fracture * 0.10), 0.0, 1.0)
mineral = sstep_np(0.70, 0.86, fbm(TEX_N, 24, 4, 134))

floor = np.zeros((TEX_N, TEX_N, 3))
floor[..., 0] = 0.160 + 0.082 * broad + 0.045 * f1
floor[..., 1] = 0.150 + 0.072 * broad + 0.040 * f2
floor[..., 2] = 0.180 + 0.092 * broad + 0.050 * f1
floor += mineral[..., None] * np.array([0.045, 0.040, 0.060])
ash = sstep_np(0.55, 0.80, f2)
floor = floor * (1.0 - 0.30 * ash[..., None]) + np.array([0.10, 0.095, 0.12]) * (0.35 * ash[..., None])
floor *= (0.80 + 0.20 * floor_grain)[..., None]
vein = sstep_np(0.68, 0.78, fbm(TEX_N, 5, 3, 66))
floor[..., 0] += vein * 0.075
floor[..., 1] += vein * 0.018
floor[..., 2] += vein * 0.12
floor *= (1.0 - 0.26 * crack)[..., None]
# Keep the walkable floor a shade darker than the walls so the overhead key
# still reads as a pool of light instead of washing the whole basin out.
floor *= 0.92
floor_path = TEX_DIR / "lair_floor.png"
write_png(floor_path, floor)

# Floor PBR companions.  Low, broad damp patches are polished by the crystal
# and key lights; the dry stone stays rougher.  The seams become real grooves
# in the normal map and the wet patches still lower roughness.
floor_h = (0.48 + 0.24 * f1 + 0.16 * f2 + 0.08 * vein + 0.05 * ash
           + 0.16 * floor_grain + 0.10 * broad - 0.12 * crack)
floor_wet = sstep_np(0.62, 0.78, fbm(TEX_N, 7, 4, 88)) * (1.0 - 0.55 * ash)
floor_normal = normal_from_height(floor_h - 0.16 * floor_wet, 35.0)
floor_rough = (0.92 - 0.16 * floor_wet + 0.04 * (f2 - 0.5)
               + 0.04 * (floor_grain - 0.5) + 0.05 * crack)
# A restrained base glow (less than half of the earlier value) keeps the
# unlit threshold strip from reading as a hole.  The flagstone albedo, normal
# and roughness carry the detail now; the base is intentionally low so it does
# not flatten the basin the way the old 0.28-0.40 emission did.  The vestibule
# still uses its own small floor mesh with a slightly stronger local base.
floor_emit = np.stack([0.14 + vein * 0.06, 0.15 + vein * 0.018,
                       0.19 + vein * 0.11], axis=-1)
floor_n_path = TEX_DIR / "lair_floor_n.png"
floor_r_path = TEX_DIR / "lair_floor_r.png"
floor_e_path = TEX_DIR / "lair_floor_e.png"
write_png(floor_n_path, floor_normal)
write_png(floor_r_path, gray_rgb(floor_rough))
write_png(floor_e_path, floor_emit)
# The vestibule gets its own floor mesh, so it can carry a small local base
# emission without washing out the arena's new flagstone detail.
room_floor_emit = np.stack([0.18 + vein * 0.06, 0.20 + vein * 0.018,
                            0.26 + vein * 0.11], axis=-1)
room_floor_e_path = TEX_DIR / "lair_floor_room_e.png"
write_png(room_floor_e_path, room_floor_emit)

# Stamp overlapping coins in depth order on a seamless ten-metre tile.
# The same dies drive colour, raised rims, the diamond mint mark and polish.
def mint_hoard(n):
    rng = random.Random(123)
    color = np.full((n, n, 3), (0.32, 0.135, 0.042))
    relief = np.zeros((n, n))
    polish = np.full((n, n), 0.56)
    pad = math.ceil(.225 * n / 10 * 1.17)
    grid = np.arange(-pad, pad + 1)
    for _ in range(3100):
        x, y = rng.randrange(n), rng.randrange(n)
        radius = rng.uniform(.125, .225) * n / 10
        a = rng.uniform(0, tau)
        u = (grid[:, None] * cos(a) + grid * sin(a)) / radius
        v = (grid * cos(a) - grid[:, None] * sin(a)) / (radius * rng.uniform(.65, 1))
        r = np.hypot(u, v)
        rim = np.exp(-((r - .83) / .068) ** 2)
        mark = np.exp(-((abs(u) + abs(v) - .42) / .095) ** 2)
        die = .36 * rim + .22 * mark
        shade = .69 + .18 * v + .12 * u + die - .42 * sstep_np(.88, 1., r)
        tint = np.array([1., rng.uniform(.66, .90), rng.uniform(.11, .33)])
        ix = np.ix_((grid + y) % n, (grid + x) % n)
        color[ix] *= (.48 + .52 * sstep_np(.98, 1.17, r))[..., None]
        face = r < 1.
        color[ix] = np.where(face[..., None], shade[..., None] * tint, color[ix])
        relief[ix] = np.where(face, .32 + .14 * u + die - .28 * sstep_np(.86, 1., r), relief[ix])
        polish[ix] = np.where(face, rng.uniform(.26, .47) - .26 * die, polish[ix])
    return color, normal_from_height(relief, 3.5), polish


gold_color, gold_normal, gold_rough = mint_hoard(TEX_N)
gold_path = TEX_DIR / "lair_gold.png"
write_png(gold_path, gold_color)
gold_n_path = TEX_DIR / "lair_gold_n.png"
gold_r_path = TEX_DIR / "lair_gold_r.png"
write_png(gold_n_path, gold_normal)
write_png(gold_r_path, gray_rgb(gold_rough))

# Bone ---------------------------------------------------------------
# Aged ivory, not bleached white: cream ridges, warm mineral staining, dense
# Haversian pores and a few eroded fracture patches.  The maps are authored as
# a tileable set and sampled with explicit UVs along each bone (U = length,
# V = around the bone), so the fine grain follows the rib/skull rather than
# world-space cube projection.  Anisotropic fbm supplies the longitudinal
# fibre; the fracture network is masked to a few patches so the surface does
# not read as a mud-crack pattern.
bn_broad = fbm(TEX_N, 4, 5, 501)
bn_mott = fbm(TEX_N, 9, 5, 502)
bn_fine = fbm(TEX_N, 38, 4, 503)
bn_grain = fbm(TEX_N, (6, 64), 3, 504)
bn_grain2 = fbm(TEX_N, (13, 96), 2, 505)
bn_macro = fbm(TEX_N, 2, 3, 530)

bn_p1, bn_p2 = worley(TEX_N, 86, 506)
bn_q1, bn_q2 = worley(TEX_N, 38, 507)
bn_c1, bn_c2 = worley(TEX_N, 10, 508)
bn_m1, bn_m2 = worley(TEX_N, 27, 509)

bn_pores = 1.0 - sstep_np(0.035, 0.145, bn_p1)
bn_pores *= sstep_np(0.30, 0.58, fbm(TEX_N, 8, 3, 510))
bn_pores *= 0.70
bn_pits = 1.0 - sstep_np(0.045, 0.18, bn_q1)
bn_pits *= sstep_np(0.50, 0.78, fbm(TEX_N, 5, 3, 511)) * 0.55

bn_micro = 1.0 - sstep_np(0.010, 0.050, bn_c2 - bn_c1)
bn_micro *= sstep_np(0.64, 0.86, fbm(TEX_N, 5, 3, 512)) * 0.52
bn_crack = 1.0 - sstep_np(0.010, 0.046, bn_m2 - bn_m1)
bn_crack *= sstep_np(0.72, 0.90, fbm(TEX_N, 4, 3, 513)) * 0.34
bn_fracture = np.clip(np.maximum(bn_micro, bn_crack), 0.0, 1.0)

bn_ivory = np.array([0.670, 0.605, 0.480])
bn_pale = np.array([0.795, 0.740, 0.605])
bn_tan = np.array([0.505, 0.415, 0.295])
bn_umber = np.array([0.255, 0.185, 0.118])
bn_soot = np.array([0.105, 0.090, 0.074])
bn_grey = np.array([0.405, 0.395, 0.355])
bn_mineral = np.array([0.600, 0.525, 0.345])

bn_base = np.zeros((TEX_N, TEX_N, 3))
bn_base[:] = bn_ivory
bn_stain = sstep_np(0.47, 0.80, bn_broad) * 0.50 + sstep_np(0.55, 0.84, bn_mott) * 0.28
bn_base = bn_base * (1 - bn_stain[..., None]) + bn_tan * bn_stain[..., None]
bn_cool = sstep_np(0.58, 0.82, fbm(TEX_N, 6, 4, 520)) * 0.24
bn_base = bn_base * (1 - bn_cool[..., None]) + bn_grey * bn_cool[..., None]
bn_dirt = sstep_np(0.54, 0.82, bn_mott) * sstep_np(0.35, 0.65, bn_fine) * 0.34
bn_base = bn_base * (1 - bn_dirt[..., None]) + bn_umber * bn_dirt[..., None]
bn_ochre = sstep_np(0.74, 0.87, fbm(TEX_N, 23, 3, 521)) * 0.20
bn_base = bn_base * (1 - bn_ochre[..., None]) + bn_mineral * bn_ochre[..., None]
bn_worn = sstep_np(0.55, 0.80, bn_mott) * (1.0 - 0.55 * bn_stain) * 0.32
bn_base = bn_base * (1 - bn_worn[..., None]) + bn_pale * bn_worn[..., None]
bn_base *= (0.92 + 0.13 * bn_grain)[..., None]
bn_base *= (0.97 + 0.06 * bn_grain2)[..., None]
bn_base = bn_base * (1 - 0.50 * bn_fracture[..., None]) + bn_soot * (0.50 * bn_fracture[..., None])
bn_base = bn_base * (1 - 0.44 * bn_pits[..., None]) + bn_soot * (0.44 * bn_pits[..., None])
bn_base = bn_base * (1 - 0.38 * bn_pores[..., None]) + bn_umber * (0.38 * bn_pores[..., None])
bn_base *= (1.0 - 0.10 * np.clip(bn_stain * 0.55 + bn_dirt, 0.0, 1.0))[..., None]
# Large, soft patches keep the texture readable at arena distance; the final
# tint darkens and warms the map slightly so the lair's cool key light does not
# clip the skull to bleached white.  The tile remains phase-periodic.
bn_base *= (0.90 + 0.16 * bn_macro)[..., None]
bn_base *= np.array([0.90, 0.88, 0.84])

bn_height = (
    0.50 + 0.10 * (bn_broad - 0.5) + 0.10 * (bn_mott - 0.5)
    + 0.10 * (bn_fine - 0.5) + 0.10 * (bn_grain - 0.5)
    + 0.06 * (bn_grain2 - 0.5) + 0.06 * (fbm(TEX_N, 80, 3, 522) - 0.5)
    - 0.28 * bn_pits - 0.44 * bn_fracture - 0.07 * bn_pores
)
bn_normal = normal_from_height(bn_height, 13.0)
bn_rough = (
    0.76 + 0.09 * (bn_mott - 0.5) + 0.06 * (bn_fine - 0.5)
    + 0.16 * bn_pores + 0.15 * bn_pits + 0.20 * bn_fracture
    - 0.07 * bn_worn + 0.04 * (bn_broad - 0.5) + 0.04 * (bn_macro - 0.5)
)
bn_rough = np.clip(bn_rough, 0.56, 0.97)
bone_path = TEX_DIR / "lair_bone.png"
bone_n_path = TEX_DIR / "lair_bone_n.png"
bone_r_path = TEX_DIR / "lair_bone_r.png"
write_png(bone_path, bn_base)
write_png(bone_n_path, bn_normal)
write_png(bone_r_path, gray_rgb(bn_rough))

# Portal swirl --------------------------------------------------------
PN = 512
yy, xx = np.mgrid[0:PN, 0:PN]
px = (xx + 0.5) / PN * 2.0 - 1.0
py = (yy + 0.5) / PN * 2.0 - 1.0
rr = np.sqrt(px * px + py * py)
th = np.arctan2(py, px)
sw = np.sin(th * 4.0 + rr * 14.0 + np.sin(rr * 9.0) * 2.0)
sw2 = np.sin(th * 7.0 - rr * 18.0 + 1.3)
core = np.exp(-(rr / 0.55) ** 2)
portal = np.zeros((PN, PN, 3))
portal[..., 0] = 0.45 + 0.35 * sw
portal[..., 1] = 0.20 + 0.30 * core + 0.12 * sw2
portal[..., 2] = 0.95 + 0.05 * sw
portal *= (0.35 + 0.65 * sstep_np(0.15, 0.85, rr))[..., None]
portal *= (1.0 - sstep_np(0.55, 0.97, rr) * 0.95)[..., None]
portal += np.array([0.10, 0.30, 0.50]) * core[..., None] * 0.5
portal *= 0.50
portal_path = TEX_DIR / "lair_portal.png"
write_png(portal_path, portal)


def load_image(path, name, colorspace="sRGB"):
    img = bpy.data.images.load(str(path), check_existing=False)
    img.name = name
    img.colorspace_settings.name = colorspace
    img.pack()
    return img


IMG_ROCK = load_image(rock_path, "T_LairRock")
IMG_ROCK_N = load_image(rock_n_path, "T_LairRockNormal", "Non-Color")
IMG_ROCK_R = load_image(rock_r_path, "T_LairRockRough", "Non-Color")
IMG_ROCK_E = load_image(rock_e_path, "T_LairRockEmit", "sRGB")
IMG_FLOOR = load_image(floor_path, "T_LairFloor")
IMG_FLOOR_N = load_image(floor_n_path, "T_LairFloorNormal", "Non-Color")
IMG_FLOOR_R = load_image(floor_r_path, "T_LairFloorRough", "Non-Color")
IMG_FLOOR_E = load_image(floor_e_path, "T_LairFloorEmit", "sRGB")
IMG_FLOOR_ROOM_E = load_image(room_floor_e_path, "T_LairFloorRoomEmit", "sRGB")
IMG_GOLD = load_image(gold_path, "T_LairGold")
IMG_GOLD_N = load_image(gold_n_path, "T_LairGoldNormal", "Non-Color")
IMG_GOLD_R = load_image(gold_r_path, "T_LairGoldRough", "Non-Color")
IMG_BONE = load_image(bone_path, "T_LairBone")
IMG_BONE_N = load_image(bone_n_path, "T_LairBoneNormal", "Non-Color")
IMG_BONE_R = load_image(bone_r_path, "T_LairBoneRough", "Non-Color")
IMG_PORTAL = load_image(portal_path, "T_LairPortal")

# ---------------------------------------------------------------------------
# Materials.  Names deliberately avoid the region-map glow patterns ("rune",
# "prop_glow", "crystal") so the lair's lighting stays controlled here.
# ---------------------------------------------------------------------------
MATS = {}


def make_material(name, base=(0.5, 0.5, 0.5), rough=0.7, metal=0.0, emission=None,
                  emission_strength=0.0, image=None, emit_image=False,
                  normal_image=None, normal_strength=1.0, rough_image=None,
                  emission_image=None, double_sided=False, alpha=1.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.use_backface_culling = not double_sided
    mat.blend_method = "OPAQUE"
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (base[0], base[1], base[2], 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if alpha < 1.0:
        bsdf.inputs["Alpha"].default_value = alpha
        mat.blend_method = "BLEND"
    if image is not None:
        tex = mat.node_tree.nodes.new("ShaderNodeTexImage")
        tex.image = image
        tex.interpolation = "Linear"
        mat.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        if emit_image:
            mat.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
    if emission is not None:
        bsdf.inputs["Emission Color"].default_value = (emission[0], emission[1], emission[2], 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    elif emit_image or emission_image is not None:
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    if normal_image is not None:
        ntex = mat.node_tree.nodes.new("ShaderNodeTexImage")
        ntex.image = normal_image
        ntex.interpolation = "Linear"
        nmap = mat.node_tree.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = normal_strength
        mat.node_tree.links.new(ntex.outputs["Color"], nmap.inputs["Color"])
        mat.node_tree.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    if rough_image is not None:
        rtex = mat.node_tree.nodes.new("ShaderNodeTexImage")
        rtex.image = rough_image
        rtex.interpolation = "Linear"
        mat.node_tree.links.new(rtex.outputs["Color"], bsdf.inputs["Roughness"])
    if emission_image is not None:
        etex = mat.node_tree.nodes.new("ShaderNodeTexImage")
        etex.image = emission_image
        etex.interpolation = "Linear"
        mat.node_tree.links.new(etex.outputs["Color"], bsdf.inputs["Emission Color"])
    mat.diffuse_color = (base[0], base[1], base[2], 1.0)
    MATS[name] = mat
    return mat


make_material("Lair_Rock", base=(1.0, 1.0, 1.0), rough=0.86, metal=0.0,
              image=IMG_ROCK, normal_image=IMG_ROCK_N, rough_image=IMG_ROCK_R,
              emission_image=IMG_ROCK_E, emission_strength=0.32, double_sided=True)
make_material("Lair_Floor", base=(1.0, 1.0, 1.0), rough=0.78, metal=0.04,
              image=IMG_FLOOR, normal_image=IMG_FLOOR_N, rough_image=IMG_FLOOR_R,
              emission_image=IMG_FLOOR_E, emission_strength=0.28, double_sided=True)
make_material("Lair_FloorRoom", base=(1.0, 1.0, 1.0), rough=0.78, metal=0.04,
              image=IMG_FLOOR, normal_image=IMG_FLOOR_N, rough_image=IMG_FLOOR_R,
              emission_image=IMG_FLOOR_ROOM_E, emission_strength=0.28, double_sided=True)
make_material("Lair_Obsidian", base=(0.035, 0.025, 0.065), rough=0.28, metal=0.20)
make_material("Lair_Slate", base=(0.024, 0.020, 0.032), rough=0.70, metal=0.0)
make_material("Lair_Coin", base=(0.80, 0.38, 0.04), rough=0.42, metal=0.20,
              emission=(1.0, 0.40, 0.06), emission_strength=0.06)
make_material("Lair_Gold", image=IMG_GOLD, metal=0.46, emit_image=True,
              emission_strength=0.27, normal_image=IMG_GOLD_N, normal_strength=1.0,
              rough_image=IMG_GOLD_R)
make_material("Lair_Bronze", base=(0.36, 0.22, 0.06), rough=0.44, metal=0.55,
              emission=(0.35, 0.16, 0.04), emission_strength=0.02)
make_material("Lair_Iron", base=(0.12, 0.11, 0.14), rough=0.46, metal=0.82)
make_material("Lair_Bone", base=(1.0, 1.0, 1.0), rough=0.72, metal=0.0,
              image=IMG_BONE, normal_image=IMG_BONE_N, normal_strength=1.35,
              rough_image=IMG_BONE_R)
# Sockets and foramina use their own nearly-black, very rough matte surface.
# Lair_Slate is intentionally kept for plaques, but its cool specular response
# read as a pair of blue glass eyes inside the skull.
make_material("Lair_BoneCavity", base=(0.006, 0.005, 0.004), rough=0.96, metal=0.0)
make_material("Lair_GlyphViolet", base=(0.08, 0.03, 0.16), rough=0.30, metal=0.0,
              emission=(0.28, 0.06, 1.0), emission_strength=1.1, double_sided=True)
make_material("Lair_GlyphCyan", base=(0.03, 0.10, 0.16), rough=0.30, metal=0.0,
              emission=(0.02, 0.25, 1.0), emission_strength=0.9, double_sided=True)
make_material("Lair_ShardViolet", base=(0.05, 0.015, 0.14), rough=0.24, metal=0.0,
              emission=(0.22, 0.05, 1.0), emission_strength=0.45)
make_material("Lair_ShardBlue", base=(0.01, 0.04, 0.14), rough=0.24, metal=0.0,
              emission=(0.03, 0.12, 1.0), emission_strength=0.40)
make_material("Lair_ShardPale", base=(0.12, 0.09, 0.24), rough=0.20, metal=0.0,
              emission=(0.22, 0.14, 1.0), emission_strength=0.25)
make_material("Lair_PortalSurface", base=(1.0, 1.0, 1.0), rough=0.75, metal=0.0,
              image=IMG_PORTAL, emit_image=True, emission_strength=0.9, double_sided=True)


# ---------------------------------------------------------------------------
# Mesh builder
# ---------------------------------------------------------------------------
class MB:
    """Accumulates faces with per-face materials, then creates one mesh object."""

    def __init__(self, name):
        self.name = name
        self.verts = []
        self.faces = []
        self.fmats = []
        self.smooth = []
        self.uvs = []

    def v(self, x, y, z):
        self.verts.append((float(x), float(y), float(z)))
        return len(self.verts) - 1

    def tri(self, a, b, c, mat, smooth=False, uvs=None):
        self.faces.append((a, b, c))
        self.fmats.append(mat)
        self.smooth.append(smooth)
        self.uvs.append(uvs)

    def quad(self, a, b, c, d, mat, smooth=False, uvs=None):
        self.faces.append((a, b, c, d))
        self.fmats.append(mat)
        self.smooth.append(smooth)
        self.uvs.append(uvs)

    def build(self, uv_mode="tri", uv_scale=10.0, recalc=False, target_col=None):
        used = []
        for m in self.fmats:
            if m not in used:
                used.append(m)
        mesh = bpy.data.meshes.new(self.name + "Mesh")
        mesh.from_pydata(self.verts, [], self.faces)
        mesh.update(calc_edges=True)
        for m in used:
            mesh.materials.append(MATS[m])
        midx = {m: i for i, m in enumerate(used)}
        for poly, m, sm in zip(mesh.polygons, self.fmats, self.smooth):
            poly.material_index = midx[m]
            poly.use_smooth = sm

        uv = mesh.uv_layers.new(name="UVMap")
        loops = mesh.loops
        for poly in mesh.polygons:
            # New bone geometry supplies explicit continuous UVs (one strip per
            # sweep) so the PBR bone maps do not inherit the world-space cube
            # seams used by the rock/gold props.  Everything else falls back to
            # the original triplanar-style projection.
            explicit = self.uvs[poly.index] if poly.index < len(self.uvs) else None
            nx, ny, nz = abs(poly.normal.x), abs(poly.normal.y), abs(poly.normal.z)
            for corner, li in enumerate(poly.loop_indices):
                co = mesh.vertices[loops[li].vertex_index].co
                if explicit is not None:
                    uv.data[li].uv = explicit[corner]
                    continue
                if uv_mode == "floor" or self.fmats[poly.index] == "Lair_Gold":
                    u, v = co.x / uv_scale, co.y / uv_scale
                elif uv_mode == "portal":
                    u = 0.5 + co.x / (2.0 * PORTAL_R_IN)
                    v = 0.5 + (co.z - PORTAL_Z) / (2.0 * PORTAL_R_IN)
                else:
                    if nz >= nx and nz >= ny:
                        u, v = co.x / uv_scale, co.y / uv_scale
                    elif nx >= ny:
                        u, v = co.y / uv_scale, co.z / uv_scale
                    else:
                        u, v = co.x / uv_scale, co.z / uv_scale
                uv.data[li].uv = (u, v)

        if recalc:
            bm = bmesh.new()
            bm.from_mesh(mesh)
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            bm.to_mesh(mesh)
            bm.free()
        mesh.update()

        ob = bpy.data.objects.new(self.name, mesh)
        (target_col or la_col).objects.link(ob)
        return ob


# ---------------------------------------------------------------------------
# Floor
# ---------------------------------------------------------------------------
def build_floor():
    mb = MB("SM_Ground")
    nx, ny = 96, 114
    vids = []
    for iy in range(ny + 1):
        y = FLOOR_SOUTH + (FLOOR_NORTH - FLOOR_SOUTH) * iy / ny
        row = []
        for ix in range(nx + 1):
            x = -FLOOR_X_HALF + 2.0 * FLOOR_X_HALF * ix / nx
            row.append(mb.v(x, y, floor_height(x, y)))
        vids.append(row)
    for iy in range(ny):
        for ix in range(nx):
            a = vids[iy][ix]
            b = vids[iy][ix + 1]
            c = vids[iy + 1][ix + 1]
            d = vids[iy + 1][ix]
            mb.quad(a, b, c, d, "Lair_Floor", smooth=True)
    return mb.build(uv_mode="floor", uv_scale=11.0)


def build_safe_floor():
    """A small visual-only room floor for the Compatibility light budget.

    SM_Ground is one huge mesh, so its per-object light selection drops the
    room fill in this area.  SM_Ground stays the terrain/nav mesh; this shallow
    duplicate gives the vestibule its own AABB and lets the local omnis light
    the real floor textures.  It is 12 mm above the walk plane (inside the 40 mm
    contact tolerance) and has no collision or navigation role.
    """
    mb = MB("SM_SafeFloor")
    nx, ny = 28, 18
    vids = []
    for iy in range(ny + 1):
        y = ROOM_SOUTH_Y + (ROOM_NORTH_Y - ROOM_SOUTH_Y) * iy / ny
        row = []
        for ix in range(nx + 1):
            x = -ROOM_HALF_W + 2.0 * ROOM_HALF_W * ix / nx
            row.append(mb.v(x, y, floor_height(x, y) + 0.012))
        vids.append(row)
    for iy in range(ny):
        for ix in range(nx):
            a = vids[iy][ix]
            b = vids[iy][ix + 1]
            c = vids[iy + 1][ix + 1]
            d = vids[iy + 1][ix]
            mb.quad(a, b, c, d, "Lair_FloorRoom", smooth=True)
    return mb.build(uv_mode="floor", uv_scale=11.0)


# ---------------------------------------------------------------------------
# Cave shell: inward-facing walls and vault
# ---------------------------------------------------------------------------
def add_vestibule_shell(mb):
    """Build the attached safe room as one continuous, inward-facing shell.

    The flat roof leaves headroom for the camera above the arch. All faces
    share the room corners, so the shell is a single island
    except for the open door and open floor edge.
    """
    x0, x1 = -ROOM_HALF_W, ROOM_HALF_W
    y_no, y_so = ROOM_NORTH_Y, ROOM_SOUTH_Y
    z_hi = ROOM_HEIGHT
    z_door = DOOR_HEIGHT

    swb = mb.v(x0, y_so, 0.0)
    seb = mb.v(x1, y_so, 0.0)
    swt = mb.v(x0, y_so, z_hi)
    set_ = mb.v(x1, y_so, z_hi)
    nwb = mb.v(x0, y_no, 0.0)
    neb = mb.v(x1, y_no, 0.0)
    nwt = mb.v(x0, y_no, z_hi)
    net = mb.v(x1, y_no, z_hi)
    # Doorway on the north wall: the jamb bottoms are shared with the floor,
    # while the two head corners are shared with the lintel panel.
    dlb = mb.v(-DOOR_HALF_W, y_no, 0.0)
    drb = mb.v(DOOR_HALF_W, y_no, 0.0)
    dlh = mb.v(-DOOR_HALF_W, y_no, z_door)
    drh = mb.v(DOOR_HALF_W, y_no, z_door)
    dlt = mb.v(-DOOR_HALF_W, y_no, z_hi)
    drt = mb.v(DOOR_HALF_W, y_no, z_hi)

    # South, west, east walls and roof face inward.  The material is
    # double-sided, so a flipped face would still shade; these windings keep
    # the shell clean for QA and for the collision/nav bake.
    mb.quad(set_, seb, swb, swt, "Lair_Rock", smooth=False)          # south wall
    mb.quad(swb, nwb, nwt, swt, "Lair_Rock", smooth=False)           # west wall
    mb.quad(neb, seb, set_, net, "Lair_Rock", smooth=False)          # east wall
    mb.quad(swt, nwt, net, set_, "Lair_Rock", smooth=False)          # roof

    # North wall: left panel, right panel and lintel leave a 4.9 x 6.8 m door.
    mb.quad(nwb, dlb, dlt, nwt, "Lair_Rock", smooth=False)          # left of door
    mb.quad(drb, neb, net, drt, "Lair_Rock", smooth=False)           # right of door
    mb.quad(dlh, drh, drt, dlt, "Lair_Rock", smooth=False)           # above door


def build_cave():
    mb = MB("SM_Cave")
    vids = []
    for i in range(N_ANG):
        theta = tau * i / N_ANG
        th = theta
        r0 = cave_radius(th)
        hw = wall_height(th)
        r1 = r0 * 0.88
        col = []
        for j in range(NW + 1):
            u = j / NW
            z = -0.8 + (hw + 0.8) * u
            s = sin(pi * u)
            r = r0 * (1.0 - 0.12 * u * u)
            if s > 0.0:
                n1 = mnoise.noise(V((cos(th) * 2.3, sin(th) * 2.3, u * 3.1 + 5.0)))
                n2 = mnoise.noise(V((cos(th) * 5.1, sin(th) * 5.1, u * 5.5 + 17.0)))
                r += (s ** 0.85) * (0.55 * n1 + 0.28 * n2)
                for lu, amp in ((0.28, 0.35), (0.55, 0.30), (0.80, 0.22)):
                    r += amp * math.exp(-((u - lu) / 0.06) ** 2) * (0.5 + 0.5 * sin(th * 5.0 + lu * 17.0))
            col.append(mb.v(r * cos(th), r * sin(th), z))
        for k in range(1, ND + 1):
            v = k / ND
            phi = v * DOME_END * pi * 0.5
            r = r1 * cos(phi)
            z = hw + (H_PEAK - hw) * sin(phi)
            amp = sin(pi * v)
            if amp > 0.0:
                r *= 1.0 + 0.09 * amp * mnoise.noise(V((cos(th) * 2.6, sin(th) * 2.6, v * 3.5 + 8.0)))
                z += 0.80 * amp * mnoise.noise(V((cos(th) * 3.3, sin(th) * 3.3, v * 4.2 + 21.0)))
            col.append(mb.v(r * cos(th), r * sin(th), z))
        vids.append(col)

    rows = NW + ND + 1
    # The south wall opening is cut out of the actual wall quad grid.  Four
    # faces straddle the canonical south vertex, so the opening is 5.3 m wide
    # at the floor and about 7.2 m tall; the vestibule doorway sits inside it.
    open_center = (3 * N_ANG) // 4
    open_indices = {(open_center + k) % N_ANG for k in range(-2, 2)}
    for i in range(N_ANG):
        ni = (i + 1) % N_ANG
        for j in range(rows - 1):
            if i in open_indices and j < HALL_OPEN_ROWS:
                continue
            a = vids[i][j]
            b = vids[i][j + 1]
            c = vids[ni][j + 1]
            d = vids[ni][j]
            mb.quad(a, b, c, d, "Lair_Rock", smooth=False)
    apex = mb.v(0.0, 0.0, H_PEAK + 0.30)
    for i in range(N_ANG):
        ni = (i + 1) % N_ANG
        mb.tri(vids[i][rows - 1], apex, vids[ni][rows - 1], "Lair_Rock", smooth=False)
    add_vestibule_shell(mb)
    ob = mb.build(uv_mode="tri", uv_scale=14.0)
    # The open south doorway leaves the wall-grid vertices inside the cut with
    # no incident faces.  Remove those loose verts so the shell is clean.
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
        bm.to_mesh(ob.data)
        ob.data.update()
    bm.free()
    return ob


# ---------------------------------------------------------------------------
# Portal frame, plinth and flat portal surface
# ---------------------------------------------------------------------------
def add_ring_profile(mb, y0, z0, r_mid, radial_half, depth_half, mat, seg=96, sides=8):
    prof = []
    for k in range(sides):
        ang = tau * k / sides
        a = math.cos(ang)
        b = math.sin(ang)
        # squarish cross-section, chamfered at 45 degrees
        ra = radial_half * (1.0 if abs(a) > abs(b) else 0.80)
        rb = depth_half * (1.0 if abs(b) > abs(a) else 0.80)
        prof.append((radial_half * (1 if a > 0 else -1) if abs(a) >= abs(b) else ra * (1 if a > 0 else -1),
                     depth_half * (1 if b > 0 else -1) if abs(b) >= abs(a) else rb * (1 if b > 0 else -1)))
    # Simpler, explicit octagonal profile (radial offset, y offset).
    prof = [(-radial_half * 0.80, -depth_half),
            (radial_half * 0.80, -depth_half),
            (radial_half, -depth_half * 0.60),
            (radial_half, depth_half * 0.60),
            (radial_half * 0.80, depth_half),
            (-radial_half * 0.80, depth_half),
            (-radial_half, depth_half * 0.60),
            (-radial_half, -depth_half * 0.60)]
    vids = []
    for i in range(seg):
        th = tau * i / seg
        row = []
        for a, b in prof:
            rr = r_mid + a
            row.append(mb.v(rr * cos(th), y0 + b, z0 + rr * sin(th)))
        vids.append(row)
    for i in range(seg):
        ni = (i + 1) % seg
        for k in range(sides):
            nk = (k + 1) % sides
            mb.quad(vids[i][k], vids[i][nk], vids[ni][nk], vids[ni][k], mat)


def add_oriented_box(mb, center, u, v, w, half_u, half_v, half_w, mat):
    c = V(center)
    u = V(u).normalized() * half_u
    v = V(v).normalized() * half_v
    w = V(w).normalized() * half_w
    pts = []
    for su in (-1, 1):
        for sv in (-1, 1):
            for sw in (-1, 1):
                pts.append(mb.v(*(c + u * su + v * sv + w * sw)))
    # index layout: index = ((su>0)*4 + (sv>0)*2 + (sw>0))
    idx = {(-1, -1, -1): 0, (-1, -1, 1): 1, (-1, 1, -1): 2, (-1, 1, 1): 3,
           (1, -1, -1): 4, (1, -1, 1): 5, (1, 1, -1): 6, (1, 1, 1): 7}
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1),
         (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    for q in f:
        mb.quad(pts[q[0]], pts[q[1]], pts[q[2]], pts[q[3]], mat)


def add_portal_frame():
    mb = MB("SM_Portal")
    add_ring_profile(mb, PORTAL_Y, PORTAL_Z, (PORTAL_R_OUT + PORTAL_R_IN) * 0.5,
                     (PORTAL_R_OUT - PORTAL_R_IN) * 0.5, PORTAL_DEPTH * 0.5,
                     "Lair_Obsidian", seg=96, sides=8)
    # Front rune inlays.  Each glyph is a small angular pattern of glowing
    # bars just proud of the north face of the ring; the bottom third is left
    # for the threshold.
    glyph_patterns = [
        # Branching stem with a foot.
        [(0.00, 0.00, 0.30, 0.045, 90), (0.07, 0.10, 0.16, 0.038, 55),
         (-0.07, 0.10, 0.16, 0.038, 125), (0.00, -0.12, 0.18, 0.038, 0)],
        # Twin stems, crossbar and a diagonal foot.
        [(-0.06, 0.00, 0.28, 0.040, 90), (0.06, 0.00, 0.28, 0.040, 90),
         (0.00, 0.11, 0.18, 0.036, 0), (0.00, -0.13, 0.16, 0.036, 0),
         (0.07, -0.20, 0.11, 0.032, 45)],
        # Double-chevron tree.
        [(0.00, 0.00, 0.30, 0.044, 90), (0.06, 0.11, 0.15, 0.036, 55),
         (-0.06, 0.11, 0.15, 0.036, 125), (0.06, -0.11, 0.15, 0.036, 55),
         (-0.06, -0.11, 0.15, 0.036, 125)],
        # Triangular cap and a long foot.
        [(0.00, 0.00, 0.28, 0.042, 90), (0.00, 0.15, 0.16, 0.034, 0),
         (0.05, 0.08, 0.14, 0.032, 55), (-0.05, 0.08, 0.14, 0.032, 125),
         (0.00, -0.14, 0.14, 0.034, 0)],
        # Fork with two lower bars.
        [(-0.05, 0.10, 0.26, 0.040, 90), (0.05, 0.10, 0.26, 0.040, 90),
         (0.00, -0.06, 0.16, 0.036, 0), (0.00, -0.17, 0.16, 0.036, 0),
         (0.07, -0.18, 0.11, 0.032, 45)],
        # Spear with two alternating branches.
        [(0.00, 0.00, 0.28, 0.042, 90), (0.06, 0.10, 0.15, 0.036, 55),
         (-0.06, 0.00, 0.15, 0.036, 125), (0.06, -0.10, 0.15, 0.036, 55),
         (0.00, 0.16, 0.14, 0.034, 0)],
    ]
    for j, deg in enumerate([0, 30, 60, 90, 120, 150, 180, 210, 330]):
        th = radians(deg)
        radial = V((cos(th), 0.0, sin(th)))
        tangent = V((-sin(th), 0.0, cos(th)))
        mid = V(((PORTAL_R_OUT + PORTAL_R_IN) * 0.5 * cos(th),
                 PORTAL_FRONT + 0.075,
                 PORTAL_Z + (PORTAL_R_OUT + PORTAL_R_IN) * 0.5 * sin(th)))
        mat = "Lair_GlyphViolet" if (deg // 30) % 2 == 0 else "Lair_GlyphCyan"
        for bi, (ro, to, length, width, ang) in enumerate(glyph_patterns[j % len(glyph_patterns)]):
            ca, sa = cos(radians(ang)), sin(radians(ang))
            u = radial * ca + tangent * sa
            v = radial * (-sa) + tangent * ca
            c = mid + radial * ro + tangent * to
            # Embed the bar backs into the ring face and step each bar 8 mm
            # forward.  The old bars floated 4.5 cm proud and overlapped each
            # other coplanar (QA: 59 glyph z-fight pairs).
            c.y = PORTAL_FRONT + 0.008 * bi
            add_oriented_box(mb, c, u, v, V((0, 1, 0)), length, width, 0.030, mat)
    ring_end = len(mb.verts)
    # Extend the plinth all the way to the wall to close the gap behind the arch.
    sx, sy, sz = 4.9, (ROOM_HALF_W - PORTAL_BASE_X + 1.55) / 2, 0.34
    cy = 1.55 - sy
    cz = 0.17
    add_oriented_box(mb, (0, cy, cz), (1, 0, 0), (0, 1, 0), (0, 0, 1), sx, sy, sz, "Lair_Rock")
    # A few obsidian blocks holding the threshold.
    for sx in (-1, 1):
        # Inset in Y from the rock slab: matching depths made the
        # front and back faces coplanar (QA: 10 Rock/Obsidian z-fight pairs).
        add_oriented_box(mb, (sx * 3.4, PORTAL_Y + 0.55, 0.55),
                         (1, 0, 0), (0, 1, 0), (0, 0, 1), 0.65, 0.80, 0.35, "Lair_Obsidian")
    ob = mb.build(uv_mode="tri", uv_scale=10.0, recalc=True)
    for vertex in ob.data.vertices:
        vertex.co = (ARCH if vertex.index < ring_end else PLINTH) @ vertex.co
    ob.data.update()

    # Flat swirling portal, filling the inner opening.
    mbp = MB("SM_PortalSurface")
    seg = 64
    c = mbp.v(0.0, PORTAL_Y - 0.05, PORTAL_Z)
    ring = []
    for i in range(seg):
        th = tau * i / seg
        ring.append(mbp.v((PORTAL_R_IN - 0.04) * cos(th), PORTAL_Y - 0.05,
                          PORTAL_Z + (PORTAL_R_IN - 0.04) * sin(th)))
    for i in range(seg):
        ni = (i + 1) % seg
        # +Y-facing (front/north) winding
        mbp.tri(c, ring[ni], ring[i], "Lair_PortalSurface")
    # A thin glowing rim around the vortex, just inside the obsidian ring.
    rim_in, rim_out = PORTAL_R_IN - 0.10, PORTAL_R_IN - 0.01
    for i in range(seg):
        t0, t1 = tau * i / seg, tau * (i + 1) / seg
        i0 = mbp.v(rim_in * cos(t0), PORTAL_Y - 0.065, PORTAL_Z + rim_in * sin(t0))
        i1 = mbp.v(rim_in * cos(t1), PORTAL_Y - 0.065, PORTAL_Z + rim_in * sin(t1))
        o1 = mbp.v(rim_out * cos(t1), PORTAL_Y - 0.065, PORTAL_Z + rim_out * sin(t1))
        o0 = mbp.v(rim_out * cos(t0), PORTAL_Y - 0.065, PORTAL_Z + rim_out * sin(t0))
        mbp.quad(i0, i1, o1, o0, "Lair_GlyphCyan")
    mbp.build(uv_mode="portal", uv_scale=1.0).data.transform(ARCH)
    return ob


# ---------------------------------------------------------------------------
# Crystals, rocks, gold and bones
# ---------------------------------------------------------------------------
def add_rock(mb, cx, cy, cz, rx, ry, rz, mat="Lair_Rock", seed=0, sides=8, rings=6, bump=0.18):
    rng = random.Random(seed)
    cols = []
    for k in range(rings - 1):
        lat = -pi * 0.5 + pi * (k + 1) / rings
        c = sin(lat)
        cc = cos(lat)
        row = []
        for i in range(sides):
            ang = tau * i / sides
            fac = 1.0 + bump * (rng.random() - 0.5) * 2.0
            row.append(mb.v(cx + rx * cc * cos(ang) * fac,
                            cy + ry * cc * sin(ang) * fac,
                            cz + rz * c * fac))
        cols.append(row)
    bot = mb.v(cx, cy, cz - rz)
    top = mb.v(cx, cy, cz + rz)
    for i in range(sides):
        ni = (i + 1) % sides
        mb.tri(bot, cols[0][ni], cols[0][i], mat)
        mb.tri(top, cols[-1][i], cols[-1][ni], mat)
    for k in range(len(cols) - 1):
        for i in range(sides):
            ni = (i + 1) % sides
            mb.quad(cols[k][i], cols[k][ni], cols[k + 1][ni], cols[k + 1][i], mat)


def add_spire(mb, bx, by, base_z, height, base_r, tip_r, mat="Lair_Rock", seed=0,
              sides=7, rings=5, direction=1.0, embed=0.35):
    rng = random.Random(seed)
    rows = []
    for k in range(rings + 1):
        u = k / rings
        z = base_z + direction * height * u
        r = base_r + (tip_r - base_r) * (u ** 0.8)
        r *= 1.0 + 0.16 * (rng.random() - 0.5) * (1.0 - u * 0.7)
        ox = rng.uniform(-0.18, 0.18) * base_r * u
        oy = rng.uniform(-0.18, 0.18) * base_r * u
        row = []
        for i in range(sides):
            ang = tau * i / sides + rng.uniform(-0.08, 0.08)
            rr = r * (0.92 + rng.random() * 0.16)
            row.append(mb.v(bx + ox + rr * cos(ang), by + oy + rr * sin(ang), z))
        rows.append(row)
    base_center = mb.v(bx, by, base_z - direction * embed)
    tip_center = mb.v(bx, by, base_z + direction * height)
    # base cap
    for i in range(sides):
        ni = (i + 1) % sides
        mb.tri(base_center, rows[0][ni], rows[0][i], mat)
    for k in range(rings):
        for i in range(sides):
            ni = (i + 1) % sides
            mb.quad(rows[k][i], rows[k][ni], rows[k + 1][ni], rows[k + 1][i], mat)
    for i in range(sides):
        ni = (i + 1) % sides
        mb.tri(rows[-1][i], rows[-1][ni], tip_center, mat)


def add_crystal(mb, base, tip, radius, mat, seed=0, sides=6, base_cap=True):
    rng = random.Random(seed)
    b = V(base)
    t = V(tip)
    axis = t - b
    length = axis.length
    if length < 1e-5:
        return
    tdir = axis / length
    # orthonormal basis around the axis
    helper = V((0, 0, 1)) if abs(tdir.z) < 0.9 else V((1, 0, 0))
    u = tdir.cross(helper).normalized()
    v = tdir.cross(u).normalized()
    stops = [0.0, 0.30, 0.62, 0.86]
    radii = [radius * 0.92, radius, radius * 0.72, radius * 0.30]
    rows = []
    for si, (tt, rr) in enumerate(zip(stops, radii)):
        center = b + tdir * length * tt
        row = []
        twist = rng.uniform(0.0, 0.4)
        for i in range(sides):
            ang = tau * i / sides + twist + si * 0.15
            fac = 0.90 + rng.random() * 0.18
            p = center + (u * cos(ang) + v * sin(ang)) * rr * fac
            row.append(mb.v(*p))
        rows.append(row)
    base_c = mb.v(*(b - tdir * 0.18)) if base_cap else None
    tip_c = mb.v(*t)
    if base_cap:
        for i in range(sides):
            ni = (i + 1) % sides
            mb.tri(base_c, rows[0][ni], rows[0][i], mat,
                   uvs=((0.5, 1), (1, 1), (0, 1)))
    # U spans each facet. glTF flips V, giving the shader a continuous
    # root-to-tip gradient even on small tilted satellite shards.
    for k in range(len(rows) - 1):
        lower, upper = 1 - stops[k], 1 - stops[k + 1]
        for i in range(sides):
            ni = (i + 1) % sides
            mb.quad(rows[k][i], rows[k][ni], rows[k + 1][ni], rows[k + 1][i], mat,
                    uvs=((0, lower), (1, lower), (1, upper), (0, upper)))
    for i in range(sides):
        ni = (i + 1) % sides
        mb.tri(rows[-1][i], rows[-1][ni], tip_c, mat,
               uvs=((0, 1 - stops[-1]), (1, 1 - stops[-1]), (0.5, 0)))


def add_crystal_cluster(mb, cx, cy, base_z, main_mat, seed, anchor_name=None,
                        anchor_color="Violet", anchor_parent=None, count=9, size=1.0):
    rng = random.Random(seed)
    # a low rock plinth of its own
    add_rock(mb, cx, cy, 0.35 * size, 2.3 * size, 2.0 * size, 0.95 * size,
             "Lair_Rock", seed + 1, sides=9, rings=6, bump=0.22)
    z0 = base_z + 0.95 * size
    top = 0.0
    for i in range(count):
        rr = (rng.random() ** 0.65) * 1.9 * size
        aa = rng.uniform(0.0, tau)
        bx = cx + rr * cos(aa)
        by = cy + rr * sin(aa)
        h = rng.uniform(1.6, 5.8) * size
        if rr > 1.2 * size:
            h *= 0.65
        if i == 0:
            h = 6.3 * size
            bx, by = cx + 0.25 * size, cy - 0.15 * size
            rr = 0.4 * size
        r = (0.32 + 0.14 * h / max(1.0, size)) * rng.uniform(0.8, 1.15)
        if h < 2.5:
            r *= 0.8
        out = V((bx - cx, by - cy, 0.0))
        if out.length > 0.01:
            out = out.normalized()
        lean = out * rng.uniform(0.15, 0.65) * size
        tip = (bx + lean.x, by + lean.y, z0 + h)
        mat = main_mat
        if rng.random() < 0.22:
            mat = "Lair_ShardBlue" if main_mat != "Lair_ShardBlue" else "Lair_ShardViolet"
        # The base sits inside the rock plinth; its cap is hidden, and two
        # coincident caps produced a coplanar ShardBlue pair (QA: 1 pair).
        add_crystal(mb, (bx, by, z0 - 0.35 * size), tip, r, mat,
                    seed=seed * 1000 + i, sides=6, base_cap=False)
        top = max(top, z0 + h)
    # Satellite growths make each hero cluster read as one natural formation.
    # They are deliberately small and pale-tipped so they catch the bloom
    # without competing with the main spears or the boss silhouette.
    for j in range(4):
        aa2 = tau * (j + 0.34) / 4.0 + rng.uniform(-0.30, 0.30)
        rr2 = rng.uniform(1.35, 2.05) * size
        bx2 = cx + rr2 * cos(aa2)
        by2 = cy + rr2 * sin(aa2)
        h2 = rng.uniform(0.85, 2.1) * size
        base2 = (bx2, by2, z0 - 0.22 * size)
        tip2 = (bx2 + rng.uniform(-0.25, 0.25) * size,
                by2 + rng.uniform(-0.25, 0.25) * size, z0 + h2)
        add_crystal(mb, base2, tip2, rng.uniform(0.11, 0.20) * size,
                    "Lair_ShardPale" if j % 2 else main_mat,
                    seed=seed * 1000 + 100 + j, sides=5, base_cap=False)
    # Two tiny crown shards around the main spear.
    for j in range(2):
        aa3 = rng.uniform(0.0, tau)
        rr3 = rng.uniform(0.55, 1.10) * size
        bx3 = cx + rr3 * cos(aa3)
        by3 = cy + rr3 * sin(aa3)
        h3 = rng.uniform(1.8, 3.1) * size
        add_crystal(mb, (bx3, by3, z0 - 0.18 * size),
                    (bx3 + 0.22 * size * cos(aa3), by3 + 0.22 * size * sin(aa3),
                     z0 + h3), rng.uniform(0.10, 0.16) * size,
                    main_mat, seed=seed * 1000 + 200 + j,
                    sides=5, base_cap=False)
    if anchor_name:
        add_empty(anchor_name, (cx, cy, max(2.0, 0.5 * top + 1.0)), anchor_parent)
    return top


def add_gold_pile(mb, cx, cy, rx, ry, height, seed):
    rng = random.Random(seed)
    n = 20
    v0 = len(mb.verts)
    f0 = len(mb.faces)
    rows = []
    for k in range(7):
        u = k / 6.0
        z = -0.15 + height * (u ** 0.85)
        fac = (1.0 - u) ** 0.62
        if k == 6:
            # A zero-radius top ring collapsed 20 caps per pile into 40
            # degenerate faces (and 40 zero-area UV faces).  Keep a tiny ring.
            fac = 0.02
        row = []
        for i in range(n):
            ang = tau * i / n
            bump = 1.0 + 0.12 * (rng.random() - 0.5)
            row.append(mb.v(cx + rx * fac * bump * cos(ang),
                            cy + ry * fac * bump * sin(ang),
                            z + 0.06 * (rng.random() - 0.5)))
        rows.append(row)
    top = mb.v(cx, cy, height)
    base_c = mb.v(cx, cy, -0.35)
    for i in range(n):
        ni = (i + 1) % n
        mb.tri(base_c, rows[0][ni], rows[0][i], "Lair_Gold")
    for k in range(len(rows) - 1):
        for i in range(n):
            ni = (i + 1) % n
            mb.quad(rows[k][i], rows[k][ni], rows[k + 1][ni], rows[k + 1][i], "Lair_Gold")
    for i in range(n):
        ni = (i + 1) % n
        mb.tri(rows[-1][i], rows[-1][ni], top, "Lair_Gold")
    # BVH of this pile only, used to seat the scattered coins on its surface.
    pile_verts = [V(v) for v in mb.verts[v0:]]
    pile_tris = []
    for face in mb.faces[f0:]:
        local = tuple(i - v0 for i in face)
        if len(local) == 3:
            pile_tris.append(local)
        else:
            pile_tris.append((local[0], local[1], local[2]))
            pile_tris.append((local[0], local[2], local[3]))
    return BVHTree.FromPolygons(pile_verts, pile_tris, epsilon=0.0)


def add_coin(mb, x, y, surface_z, r, thick, mat="Lair_Coin", seed=0, sides=10):
    """A tilted gold disc seated on the supplied surface height.

    surface_z is the top of the floor/pile under the coin, not the coin's
    centre.  The lowest local point is sunk 1.5 cm below it so the disc always
    penetrates the supporting mesh (QA: no floating coins) instead of hovering
    at the old random heights.  Random tilt prevents overlapping coins from
    presenting exactly coplanar top faces.
    """
    rng = random.Random(seed)
    tx = rng.uniform(-0.18, 0.18)
    ty = rng.uniform(-0.18, 0.18)
    spin = rng.uniform(0.0, tau)
    csp, ssp = cos(spin), sin(spin)
    ctx, stx = cos(tx), sin(tx)
    cty, sty = cos(ty), sin(ty)

    def local(lx, ly, lz):
        x1 = lx * csp - ly * ssp
        y1 = lx * ssp + ly * csp
        y2 = y1 * ctx - lz * stx
        z2 = y1 * stx + lz * ctx
        x3 = x1 * cty + z2 * sty
        z3 = -x1 * sty + z2 * cty
        return x3, y2, z3

    pts = [local(0, 0, -thick), local(0, 0, thick)]
    for i in range(sides):
        a = tau * i / sides + rng.uniform(0, 0.2)
        rr = r * rng.uniform(0.86, 1.06)
        pts.append(local(rr * cos(a), rr * sin(a), -thick * 0.7))
        pts.append(local(rr * cos(a), rr * sin(a), thick * 0.7))
    zc = surface_z - min(p[2] for p in pts) - 0.015
    ids = [mb.v(x + p[0], y + p[1], zc + p[2]) for p in pts]
    bot_c, top_c = ids[0], ids[1]
    ring = [(ids[2 + i * 2], ids[3 + i * 2]) for i in range(sides)]
    for i in range(sides):
        ni = (i + 1) % sides
        mb.tri(bot_c, ring[ni][0], ring[i][0], mat)
        mb.tri(top_c, ring[i][1], ring[ni][1], mat)
        mb.quad(ring[i][0], ring[ni][0], ring[ni][1], ring[i][1], mat)


def add_sphere(mb, center, r, mat, seed=0, sides=8, rings=5):
    add_rock(mb, center[0], center[1], center[2], r, r, r, mat, seed, sides=sides,
             rings=rings, bump=0.08)


def add_capsule(mb, a, b, r1, r2, mat, sides=6):
    a = V(a)
    b = V(b)
    axis = b - a
    L = axis.length
    if L < 1e-5:
        return
    t = axis / L
    helper = V((0, 0, 1)) if abs(t.z) < 0.9 else V((1, 0, 0))
    u = t.cross(helper).normalized()
    v = t.cross(u).normalized()
    rows = []
    for center, rr in ((a, r1), (b, r2)):
        row = []
        for i in range(sides):
            ang = tau * i / sides
            row.append(mb.v(*(center + (u * cos(ang) + v * sin(ang)) * rr)))
        rows.append(row)
    ca = mb.v(*(a - t * r1 * 0.5))
    cb = mb.v(*(b + t * r2 * 0.5))
    for i in range(sides):
        ni = (i + 1) % sides
        mb.tri(ca, rows[0][ni], rows[0][i], mat)
        mb.tri(cb, rows[1][i], rows[1][ni], mat)
        mb.quad(rows[0][i], rows[0][ni], rows[1][ni], rows[1][i], mat)


# ---------------------------------------------------------------------------
# Bone toolkit
# ---------------------------------------------------------------------------
BONE_UV_SCALE = 2.5


def _bone_cr(p0, p1, p2, p3, t):
    t2 = t * t
    t3 = t2 * t
    return 0.5 * ((p1 * 2.0) + (p2 - p0) * t
                  + (p0 * 2.0 - p1 * 5.0 + p2 * 4.0 - p3) * t2
                  + (p1 * 3.0 - p0 - p2 * 3.0 + p3) * t3)


def _bone_spow(value, exponent):
    return math.copysign(abs(value) ** exponent, value)


def _bone_radii_pairs(radii):
    out = []
    for r in radii:
        if isinstance(r, (int, float)):
            out.append((float(r), float(r)))
        else:
            out.append((float(r[0]), float(r[1])))
    return out


def _bone_resample(points, radii, per_segment):
    if per_segment <= 1 or len(points) < 3:
        return points, radii
    n = len(points)
    out_p = []
    out_r = []
    for i in range(n - 1):
        p0, p1 = points[max(i - 1, 0)], points[i]
        p2, p3 = points[i + 1], points[min(i + 2, n - 1)]
        r0, r1 = radii[max(i - 1, 0)], radii[i]
        r2, r3 = radii[i + 1], radii[min(i + 2, n - 1)]
        for s in range(per_segment):
            t = s / per_segment
            out_p.append(_bone_cr(p0, p1, p2, p3, t))
            out_r.append((_bone_cr(r0[0], r1[0], r2[0], r3[0], t),
                          _bone_cr(r0[1], r1[1], r2[1], r3[1], t)))
    out_p.append(points[-1])
    out_r.append(radii[-1])
    return out_p, out_r


def _bone_equal_arc(points, radii, count):
    if count <= 1:
        return [points[0]], [radii[0]]
    arc = [0.0]
    for i in range(1, len(points)):
        arc.append(arc[-1] + (points[i] - points[i - 1]).length)
    total = arc[-1]
    out_p, out_r = [], []
    seg = 0
    for k in range(count):
        target = total * k / (count - 1)
        while seg < len(points) - 2 and arc[seg + 1] < target:
            seg += 1
        span = arc[seg + 1] - arc[seg]
        f = 0.0 if span < 1e-9 else (target - arc[seg]) / span
        out_p.append(points[seg].lerp(points[seg + 1], f))
        out_r.append((radii[seg][0] + (radii[seg + 1][0] - radii[seg][0]) * f,
                      radii[seg][1] + (radii[seg + 1][1] - radii[seg][1]) * f))
    return out_p, out_r


def add_sweep(mb, points, radii, mat="Lair_Bone", sides=10, shape_exp=2.0,
              normal_hint=None, subdivide=0, uv_scale=None, uv_offset=(0.0, 0.0),
              cap_start=True, cap_end=True, smooth=True, v_repeat=None, deform=None):
    """A swept, elliptical or superelliptical tube with continuous UVs.

    Points run along the bone, 'radii' is one (rx, ry) pair per point.  rx is
    the radius along 'normal_hint' (the projected reference), ry along the
    perpendicular.  Parallel transport keeps the cross-section from flipping as
    a rib bends.  The V coordinate wraps an integer number of times around the
    bone, so the tileable bone texture has no visible seam and its pores do not
    stretch along the length.
    """
    pts = [V(p) for p in points]
    if len(pts) < 2:
        return None
    rr = _bone_radii_pairs(radii)
    if len(rr) != len(pts):
        raise ValueError("add_sweep: radii count must match points")
    if subdivide > 0 and len(pts) >= 3:
        pts, rr = _bone_resample(pts, rr, subdivide)

    clean_p, clean_r = [pts[0]], [rr[0]]
    for p, r in zip(pts[1:], rr[1:]):
        if (p - clean_p[-1]).length > 1e-6:
            clean_p.append(p)
            clean_r.append(r)
        else:
            clean_r[-1] = r
    pts, rr = clean_p, clean_r
    if len(pts) < 2:
        return None

    tangents = []
    for i in range(len(pts)):
        if i == 0:
            t = pts[1] - pts[0]
        elif i == len(pts) - 1:
            t = pts[-1] - pts[-2]
        else:
            t = pts[i + 1] - pts[i - 1]
        if t.length < 1e-8:
            return None
        tangents.append(t.normalized())

    if normal_hint is not None:
        hint = V(normal_hint)
    else:
        hint = V((0.0, 0.0, 1.0)) if abs(tangents[0].z) < 0.9 else V((1.0, 0.0, 0.0))
    n = hint - tangents[0] * hint.dot(tangents[0])
    if n.length < 1e-6:
        hint = V((1.0, 0.0, 0.0)) if abs(tangents[0].x) < 0.9 else V((0.0, 1.0, 0.0))
        n = hint - tangents[0] * hint.dot(tangents[0])
    n.normalize()
    normals = [n]
    for i in range(1, len(pts)):
        q = tangents[i - 1].rotation_difference(tangents[i])
        n = q.to_matrix() @ normals[-1]
        n = n - tangents[i] * n.dot(tangents[i])
        if n.length < 1e-6:
            hint = V((1.0, 0.0, 0.0)) if abs(tangents[i].x) < 0.9 else V((0.0, 1.0, 0.0))
            n = hint - tangents[i] * hint.dot(tangents[i])
        n.normalize()
        normals.append(n)

    arc = [0.0]
    for i in range(1, len(pts)):
        arc.append(arc[-1] + (pts[i] - pts[i - 1]).length)
    if uv_scale is None:
        uv_scale = BONE_UV_SCALE
    if v_repeat is None:
        max_circ = 0.0
        for rx, ry in rr:
            max_circ = max(max_circ, pi * (rx + ry))
        v_repeat = max(1, int(round(max_circ / max(uv_scale, 1e-4))))
    v_repeat = max(1, int(v_repeat))

    ring_ids = []
    exponent = 2.0 / shape_exp if shape_exp != 2.0 else 1.0
    for i in range(len(pts)):
        t = tangents[i]
        nrm = normals[i]
        binormal = t.cross(nrm)
        if binormal.length < 1e-8:
            return None
        binormal.normalize()
        p = pts[i]
        rx, ry = rr[i]
        row = []
        for j in range(sides):
            ang = tau * j / sides
            ca, sa = cos(ang), sin(ang)
            if shape_exp != 2.0:
                ca = _bone_spow(ca, exponent)
                sa = _bone_spow(sa, exponent)
            q = p + nrm * (rx * ca) + binormal * (ry * sa)
            if deform is not None:
                q = deform(q, i, j)
            row.append(mb.v(*q))
        ring_ids.append(row)

    u_base, v_base = uv_offset
    for i in range(len(pts) - 1):
        u_i = arc[i] / uv_scale + u_base
        u_j = arc[i + 1] / uv_scale + u_base
        for j in range(sides):
            jn = (j + 1) % sides
            v_j = v_base + v_repeat * j / sides
            v_jn = v_base + v_repeat * (j + 1) / sides
            mb.quad(ring_ids[i][j], ring_ids[i][jn],
                    ring_ids[i + 1][jn], ring_ids[i + 1][j],
                    mat, smooth=smooth,
                    uvs=((u_i, v_j), (u_i, v_jn), (u_j, v_jn), (u_j, v_j)))

    # Caps are normally hidden in a joint or a skull.  They use the mesh's
    # world-space triplanar fallback rather than explicit (U, V) corners: a
    # radial projection of a flat fan to the strip UVs would be degenerate and
    # showed up as zero-area UV faces.  The fallback still samples the bone set.
    if cap_start:
        ci = mb.v(*(pts[0] - tangents[0] * (min(rr[0]) * 0.22)))
        for j in range(sides):
            jn = (j + 1) % sides
            mb.tri(ci, ring_ids[0][jn], ring_ids[0][j], mat, smooth=smooth)
    if cap_end:
        ci = mb.v(*(pts[-1] + tangents[-1] * (min(rr[-1]) * 0.22)))
        for j in range(sides):
            jn = (j + 1) % sides
            mb.tri(ci, ring_ids[-1][j], ring_ids[-1][jn], mat, smooth=smooth)
    return {"points": pts, "tangents": tangents, "normals": normals, "radii": rr, "arc": arc}


def add_ellipsoid(mb, center, u, v, w, radii, mat, sides=16, rings=8,
                  smooth=True, seed=0, bump=0.0):
    """A smooth closed ellipsoid for dark eye sockets / nasal cavities."""
    c = V(center)
    u = V(u).normalized()
    v = V(v).normalized()
    w = V(w).normalized()
    ru, rv, rw = radii
    rng = random.Random(seed)
    rows = []
    for k in range(1, rings):
        lat = -pi * 0.5 + pi * k / rings
        cl, sl = cos(lat), sin(lat)
        row = []
        for i in range(sides):
            lon = tau * i / sides
            fac = 1.0 + bump * (rng.random() - 0.5) * 2.0
            p = c + (u * (ru * cl * cos(lon)) + v * (rv * cl * sin(lon))
                     + w * (rw * sl)) * fac
            row.append(mb.v(*p))
        rows.append(row)
    bot = mb.v(*(c - w * rw * (1.0 + bump * (rng.random() - 0.5) * 2.0)))
    top = mb.v(*(c + w * rw * (1.0 + bump * (rng.random() - 0.5) * 2.0)))
    for i in range(sides):
        ni = (i + 1) % sides
        mb.tri(bot, rows[0][ni], rows[0][i], mat, smooth=smooth)
        mb.tri(top, rows[-1][i], rows[-1][ni], mat, smooth=smooth)
    for k in range(len(rows) - 1):
        for i in range(sides):
            ni = (i + 1) % sides
            mb.quad(rows[k][i], rows[k][ni], rows[k + 1][ni], rows[k + 1][i],
                    mat, smooth=smooth)
    return c


def add_bone(mb, a, b, r, mat="Lair_Bone", seed=0):
    """A slightly bowed long bone with a narrow waist and flared ends."""
    a = V(a)
    b = V(b)
    axis = b - a
    length = axis.length
    if length < 1e-5:
        return
    t = axis / length
    helper = V((0.0, 0.0, 1.0)) if abs(t.z) < 0.9 else V((1.0, 0.0, 0.0))
    bow = t.cross(helper).normalized()
    rng = random.Random(seed)
    control_t = (0.0, 0.22, 0.50, 0.78, 1.0)
    profile = (1.28, 0.80, 0.62, 0.78, 1.10)
    points = []
    radii = []
    for c, p in zip(control_t, profile):
        offset = bow * (r * 0.70 * math.sin(pi * c))
        points.append(a + axis * c + offset)
        radii.append((r * p, r * p * 0.92))
    add_sweep(mb, points, radii, mat=mat, sides=9, shape_exp=2.0,
              normal_hint=bow, subdivide=2,
              uv_scale=max(0.55, min(2.2, r * 10.0)),
              uv_offset=(rng.random(), rng.random()))


def add_torus(mb, center, u, v, major_r, minor_r, mat, major=10, minor=5):
    c = V(center)
    u = V(u).normalized()
    v = V(v).normalized()
    normal = u.cross(v).normalized()
    rows = []
    for i in range(major):
        a = tau * i / major
        radial = u * cos(a) + v * sin(a)
        ring_center = c + radial * major_r
        row = []
        for j in range(minor):
            b = tau * j / minor
            row.append(mb.v(*(ring_center + radial * minor_r * cos(b)
                              + normal * minor_r * sin(b))))
        rows.append(row)
    for i in range(major):
        ni = (i + 1) % major
        for j in range(minor):
            nj = (j + 1) % minor
            mb.quad(rows[i][j], rows[ni][j], rows[ni][nj], rows[i][nj], mat)


def add_chain(mb, top, length, link_r, wire_r, mat, spacing):
    count = max(1, int(length / spacing))
    for i in range(count):
        cy = -spacing * (i + 0.5)
        center = V(top) + V((0.0, 0.0, cy))
        if i % 2 == 0:
            u, v = V((1.0, 0.0, 0.0)), V((0.0, 0.0, 1.0))
        else:
            u, v = V((0.0, 1.0, 0.0)), V((0.0, 0.0, 1.0))
        add_torus(mb, center, u, v, link_r, wire_r, mat, major=8, minor=4)


def wall_point(theta, z, inset=0.0):
    r = wall_radius_at(theta, z) - inset
    return V((r * cos(theta), r * sin(theta), z))


def add_crystal_sconce(mb, wall_anchor, inward, seed, main_mat):
    inward = V(inward).normalized()
    tangent = V((0.0, 0.0, 1.0)).cross(inward).normalized()
    anchor = V(wall_anchor)
    bracket = anchor + inward * 0.16
    add_rock(mb, bracket.x, bracket.y, bracket.z, 0.52, 0.62, 0.78,
             "Lair_Rock", seed, sides=7, rings=5, bump=0.14)
    rng = random.Random(seed)
    for j in range(3):
        lateral = (-0.38, 0.42, 0.05)[j]
        base = (anchor + inward * (0.36 + 0.12 * j) + tangent * lateral
                + V((0.0, 0.0, 0.24 + 0.08 * j)))
        tip = (base + inward * rng.uniform(0.55, 1.0)
               + tangent * rng.uniform(-0.22, 0.22)
               + V((0.0, 0.0, rng.uniform(0.85, 1.35))))
        add_crystal(mb, base, tip, rng.uniform(0.13, 0.22), main_mat, seed * 10 + j, sides=5, base_cap=False)


def add_wall_crystal_bloom(mb, theta_deg, z, seed):
    """A crystal heart growing out of the wall above the fossil.

    This is the cold counterpoint to the warm hoard practicals and gives the
    north wall a luminous focal point instead of a black void.  It is in the
    decoration mesh; it cannot obstruct the fight or navigation.
    """
    th = radians(theta_deg)
    boss = wall_point(th, z, 0.0)
    inward = V((-cos(th), -sin(th), 0.0))
    tangent = V((-sin(th), cos(th), 0.0))
    add_rock(mb, boss.x, boss.y, boss.z, 2.55, 1.30, 2.05, "Lair_Rock",
             seed, sides=10, rings=6, bump=0.15)
    # A broken plinth of matrix around the bloom ties the shards to the wall.
    for j, (tx, tz, rr) in enumerate([(-1.7, -1.0, 0.85), (1.8, -0.6, 0.75),
                                      (-0.7, 1.4, 0.65), (1.3, 1.2, 0.58)]):
        p = boss + tangent * tx + V((0.0, 0.0, tz)) + inward * 0.25
        add_rock(mb, p.x, p.y, p.z, rr, rr * 0.8, rr * 0.9, "Lair_Rock",
                 seed + 10 + j, sides=7, rings=5, bump=0.12)
    rng = random.Random(seed)
    shards = [
        (0.00, 0.10, 0.48, 0.42, 2.95, "Lair_ShardViolet"),
        (-1.05, 0.25, 0.33, 0.36, 2.20, "Lair_ShardBlue"),
        (1.10, 0.18, 0.35, 0.39, 2.40, "Lair_ShardPale"),
        (-0.62, 0.78, 0.27, 0.30, 1.90, "Lair_ShardPale"),
        (0.66, 0.88, 0.29, 0.33, 2.05, "Lair_ShardViolet"),
        (-1.55, -0.58, 0.22, 0.28, 1.55, "Lair_ShardViolet"),
        (1.50, -0.42, 0.22, 0.27, 1.65, "Lair_ShardBlue"),
    ]
    for j, (tx, tz, rr, _tilt, length, mat) in enumerate(shards):
        base = (boss + tangent * tx + inward * 0.78
                + V((0.0, 0.0, tz)))
        tip = (base + inward * (length * 0.80 + rng.uniform(0.0, 0.25))
               + tangent * (tx * 0.16 + rng.uniform(-0.24, 0.24))
               + V((0.0, 0.0, length * 0.72 + rng.uniform(0.0, 0.30))))
        add_crystal(mb, base, tip, rr, mat,
                    seed * 100 + j, sides=5, base_cap=False)


def add_fossil(mb, theta_a_deg=72.0, theta_b_deg=110.0, spine_z=13.2):
    """Half-buried dragon fossil above the north hoards.

    A relief: the spine is sunk into the wall, the rib cage bows up to about
    1.2 m into the room, and the skull projects out over the arena.  The new
    skeleton is articulated (spool-shaped vertebrae with neural spines and
    transverse bosses), the ribs are smooth bowed blades of varying length and
    breakage, and the caudal chain now leaves the *tail* end rather than the
    skull end.  The skull has a lofted cranium/snout, orbital and temporal
    cavities, separate mandible rami, teeth and swept horns.  All bone faces
    use continuous per-bone UVs, so the PBR bone set follows each element.
    It stays in the decoration mesh high above the walkable floor.
    """
    theta_a = radians(theta_a_deg)
    theta_b = radians(theta_b_deg)
    up = V((0.0, 0.0, 1.0))
    down = V((0.0, 0.0, -1.0))
    rng_bone = random.Random(2400)

    # ------------------------------------------------------------------
    # Axial skeleton: fifteen articulated vertebrae following the wall arc.
    # ------------------------------------------------------------------
    n_spine = 15
    spine_centers = []
    spine_thetas = []
    spine_r = []
    for i in range(n_spine):
        t = i / (n_spine - 1)
        th = theta_a + (theta_b - theta_a) * t
        zz = spine_z + 0.18 * math.sin(i * 0.58 + 0.30)
        spine_centers.append(wall_point(th, zz, 0.15))
        spine_thetas.append(th)
        spine_r.append(0.295 + 0.065 * math.sin(pi * t))

    spine_tangents = []
    for i in range(n_spine):
        if i == 0:
            tv = spine_centers[1] - spine_centers[0]
        elif i == n_spine - 1:
            tv = spine_centers[-1] - spine_centers[-2]
        else:
            tv = spine_centers[i + 1] - spine_centers[i - 1]
        spine_tangents.append(tv.normalized())

    rib_indices = list(range(2, 11))
    rib_set = set(rib_indices)

    for i, c in enumerate(spine_centers):
        t = i / (n_spine - 1)
        th = spine_thetas[i]
        radial = V((cos(th), sin(th), 0.0))
        inward = -radial
        tdir = spine_tangents[i]
        if i == 0:
            spacing = (spine_centers[1] - c).length
        elif i == n_spine - 1:
            spacing = (c - spine_centers[-2]).length
        else:
            spacing = 0.5 * ((spine_centers[i + 1] - c).length
                             + (c - spine_centers[i - 1]).length)
        half_len = spacing * 0.52
        r = spine_r[i]
        # Hourglass centrum with flared end plates.  Adjacent end plates
        # overlap slightly, keeping the articulated chain one connected
        # structure while still reading as individual vertebrae.
        offsets = (-1.0, -0.68, -0.30, 0.30, 0.68, 1.0)
        profiles = (0.96, 0.82, 0.73, 0.73, 0.82, 0.96)
        pts = [c + tdir * (half_len * o) for o in offsets]
        rr = [(r * f, r * f * 0.94) for f in profiles]
        add_sweep(mb, pts, rr, sides=10, shape_exp=2.25,
                  normal_hint=up,
                  uv_offset=(rng_bone.random(), rng_bone.random()))

        # Dorsal neural spine: a flattened plate leaning toward the tail.  Its
        # upper part disappears into the rock seam.  Broad along the spine,
        # thin across it, rather than a row of round thorns.
        spine_len = 0.78 * (0.55 + 0.45 * math.sin(pi * t))
        base = c + up * (r * 0.55) - tdir * (spacing * 0.03)
        tip = base + up * spine_len - tdir * (spacing * 0.20)
        mid = base.lerp(tip, 0.55) + inward * (0.03 * r / 0.35)
        scale = r / 0.35
        add_sweep(mb, [base, mid, tip],
                  [(0.19 * scale, 0.095 * scale),
                   (0.135 * scale, 0.065 * scale),
                   (0.035, 0.018)],
                  sides=7, normal_hint=tdir, subdivide=1,
                  uv_scale=1.3,
                  uv_offset=(rng_bone.random(), rng_bone.random()))

        # Exposed transverse process on neck/sacral/caudal centra.  Rib-bearing
        # centra are already dominated by the rib heads, so those stay cleaner.
        if i not in rib_set:
            proc_len = 0.34 + 0.16 * math.sin(pi * t)
            p0 = c + inward * (r * 0.50) + tdir * (spacing * 0.10)
            p1 = p0 + inward * (proc_len * 0.58) + down * (proc_len * 0.10)
            p2 = p0 + inward * proc_len + down * (proc_len * 0.22)
            add_sweep(mb, [p0, p1, p2],
                      [(0.14, 0.085), (0.095, 0.060), (0.022, 0.014)],
                      sides=7, normal_hint=tdir, subdivide=1,
                      uv_scale=1.3,
                      uv_offset=(rng_bone.random(), rng_bone.random()))

    # ------------------------------------------------------------------
    # Rib cage: nine continuous bowed ribs.  Each one grows out of its
    # vertebra, leans into the room, then curls back toward the wall.  The
    # broad axis of the blade runs along the wall so these read as ribs, not
    # round rods.  Two are eroded short with splintered ends.
    # ------------------------------------------------------------------
    rib_drops = [4.15, 4.50, 4.70, 4.80, 4.75, 4.55, 4.30, 3.95, 3.55]
    rib_master_s = [0.0, 0.12, 0.30, 0.58, 0.82, 1.0]
    rib_master_r = [(0.22, 0.170), (0.175, 0.123), (0.275, 0.152),
                    (0.310, 0.140), (0.245, 0.112), (0.160, 0.083)]

    def rib_radius_at(s):
        for k in range(len(rib_master_s) - 1):
            if rib_master_s[k] <= s <= rib_master_s[k + 1]:
                f = (s - rib_master_s[k]) / (rib_master_s[k + 1] - rib_master_s[k])
                return (rib_master_r[k][0] + (rib_master_r[k + 1][0] - rib_master_r[k][0]) * f,
                        rib_master_r[k][1] + (rib_master_r[k + 1][1] - rib_master_r[k][1]) * f)
        return rib_master_r[-1] if s >= rib_master_s[-1] else rib_master_r[0]

    for qi, i in enumerate(rib_indices):
        t = qi / (len(rib_indices) - 1)
        th = spine_thetas[i]
        c = spine_centers[i]
        radial = V((cos(th), sin(th), 0.0))
        inward = -radial
        tan_wall = V((-sin(th), cos(th), 0.0))
        zroot = c.z
        root = c + inward * 0.20 + down * 0.18
        drop = rib_drops[qi]
        broken = qi in (2, 6)
        if broken:
            s_values = [0.0, 0.14, 0.30, 0.48, 0.58]
        else:
            s_values = [0.0, 0.16, 0.36, 0.60, 0.82, 1.0]
        drift = -0.062 - 0.006 * abs(t - 0.42)
        bow = 0.64 - 0.08 * abs(t - 0.45)
        points = []
        radii = []
        for sv in s_values:
            if sv == 0.0:
                p = root
            else:
                inset = 0.40 + bow * math.sin(pi * (sv ** 0.84)) + 0.22 * sv
                p = wall_point(th + drift * sv, zroot - drop * sv, inset)
            points.append(p)
            radii.append(rib_radius_at(sv))
        res = add_sweep(mb, points, radii, sides=12, shape_exp=2.18,
                        normal_hint=tan_wall, subdivide=3,
                        uv_offset=(rng_bone.random(), rng_bone.random()))
        if broken and res is not None:
            endp = res["points"][-1]
            e_tan = res["tangents"][-1]
            e_n = res["normals"][-1]
            e_b = e_tan.cross(e_n)
            if e_b.length > 1e-6:
                e_b.normalize()
            else:
                e_b = inward
            # Flat shards make the break jagged instead of a clean rounded
            # sausage end.  Their roots sit inside the main rib.
            for k in range(5):
                a = tau * k / 5.0 + rng_bone.uniform(-0.35, 0.35)
                spread = e_n * cos(a) + e_b * sin(a)
                length = rng_bone.uniform(0.14, 0.36)
                sb = endp - e_tan * 0.08 + spread * rng_bone.uniform(0.02, 0.10)
                st = endp + e_tan * (length * 0.88) + spread * rng_bone.uniform(0.03, 0.13)
                add_sweep(mb, [sb, sb.lerp(st, 0.5) + spread * 0.03, st],
                          [(0.090, 0.050), (0.058, 0.032), (0.010, 0.006)],
                          sides=6, normal_hint=tan_wall, subdivide=1,
                          uv_scale=0.9,
                          uv_offset=(rng_bone.random(), rng_bone.random()))

    # ------------------------------------------------------------------
    # Tail: a proper caudal chain leaving the opposite end of the spine.
    # It curves away to the right/down and tapers over eleven centra.  The
    # original fourteen-centum tail was nearly as long as the whole torso and
    # read as a thin whip at arena distance.
    # ------------------------------------------------------------------
    tail_controls = [
        spine_centers[0],
        wall_point(theta_a - 0.022, spine_z - 0.62, 0.33),
        wall_point(theta_a - 0.052, spine_z - 1.30, 0.58),
        wall_point(theta_a - 0.090, spine_z - 2.15, 0.68),
        wall_point(theta_a - 0.130, spine_z - 3.15, 0.58),
        wall_point(theta_a - 0.165, spine_z - 4.00, 0.42),
    ]
    tail_dense, _ = _bone_resample([V(p) for p in tail_controls],
                                   [(1.0, 1.0)] * len(tail_controls), 8)
    tail_count = 11
    tail_centers, _ = _bone_equal_arc(tail_dense, [(1.0, 1.0)] * len(tail_dense), tail_count)
    tail_spacing = (tail_centers[-1] - tail_centers[0]).length / (tail_count - 1)
    tail_arc = [0.0]
    for j in range(1, tail_count):
        tail_arc.append(tail_arc[-1] + (tail_centers[j] - tail_centers[j - 1]).length)
    tail_spacing = tail_arc[-1] / (tail_count - 1)

    for j, c in enumerate(tail_centers):
        t = j / (tail_count - 1)
        if j == 0:
            tdir = tail_centers[1] - c
        elif j == tail_count - 1:
            tdir = c - tail_centers[j - 1]
        else:
            tdir = tail_centers[j + 1] - tail_centers[j - 1]
        tdir.normalize()
        th = math.atan2(c.y, c.x)
        inward = -V((cos(th), sin(th), 0.0))
        r = 0.060 + 0.245 * (1.0 - t) ** 0.85
        half_len = tail_spacing * 0.52
        offsets = (-1.0, -0.68, -0.30, 0.30, 0.68, 1.0)
        profiles = (0.96, 0.82, 0.73, 0.73, 0.82, 0.96)
        pts = [c + tdir * (half_len * o) for o in offsets]
        rr = [(r * f, r * f * 0.94) for f in profiles]
        add_sweep(mb, pts, rr, sides=9, shape_exp=2.20, normal_hint=up,
                  uv_scale=1.4,
                  uv_offset=(rng_bone.random(), rng_bone.random()))

        # Neural spines near the tail base; shorter and then gone on the tip.
        if t < 0.66:
            base = c + up * (r * 0.50)
            tip = base + up * (0.42 * (1.0 - t)) + tdir * (tail_spacing * 0.10)
            add_sweep(mb, [base, base.lerp(tip, 0.55), tip],
                      [(0.16 * r / 0.28, 0.075 * r / 0.28),
                       (0.105 * r / 0.28, 0.050 * r / 0.28),
                       (0.022, 0.010)],
                      sides=6, normal_hint=tdir, subdivide=1,
                      uv_scale=1.0,
                      uv_offset=(rng_bone.random(), rng_bone.random()))

        # Haemal arches (chevrons) under the caudal centra.
        if 2 <= j <= int(tail_count * 0.68):
            clen = 0.30 + 0.26 * (1.0 - t)
            base = c + down * (r * 0.46) + inward * (r * 0.10)
            tip = base + down * clen + inward * (clen * 0.18)
            add_sweep(mb, [base, base.lerp(tip, 0.55) + inward * 0.03, tip],
                      [(0.095 * r / 0.28, 0.055 * r / 0.28),
                       (0.060 * r / 0.28, 0.035 * r / 0.28),
                       (0.014, 0.008)],
                      sides=6, normal_hint=tdir, subdivide=1,
                      uv_scale=1.0,
                      uv_offset=(rng_bone.random(), rng_bone.random()))

    # ------------------------------------------------------------------
    # Skull.  Local coordinates: f = forward (into the room / toward the
    # snout), l = lateral, u = up.  The head is angled away from the spine
    # line so it reads as a dragon head emerging from the wall rather than a
    # lump on the end of a pipe.
    # ------------------------------------------------------------------
    ths = theta_b + 0.030
    radial_s = V((cos(ths), sin(ths), 0.0))
    inward_s = -radial_s
    tangent_s = V((-sin(ths), cos(ths), 0.0))
    f_dir = (inward_s * 0.86 + tangent_s * 0.48 + down * 0.18).normalized()
    u_dir = (up - f_dir * f_dir.z).normalized()
    l_dir = f_dir.cross(u_dir).normalized()
    origin = spine_centers[-1]

    def sk(f, l, u):
        return origin + f_dir * f + l_dir * l + u_dir * u

    # Broad cranium tapering into a long snout.  Cross-sections are
    # (forward, centre-up, half-width, half-height).  The slight narrowing at
    # f=1.55 is the orbit region.
    skull_sections = [
        (-0.35, 0.35, 0.35, 0.42),
        (-0.15, 0.36, 0.72, 0.68),
        (0.15, 0.36, 1.00, 0.88),
        (0.55, 0.36, 1.20, 1.00),
        (0.95, 0.34, 1.26, 1.00),
        (1.30, 0.28, 1.18, 0.94),
        (1.55, 0.23, 1.06, 0.88),
        (1.85, 0.18, 0.94, 0.80),
        (2.15, 0.10, 0.81, 0.70),
        (2.60, 0.02, 0.67, 0.59),
        (3.05, -0.05, 0.54, 0.49),
        (3.55, -0.12, 0.42, 0.40),
        (4.02, -0.18, 0.32, 0.31),
        (4.42, -0.23, 0.22, 0.22),
        (4.70, -0.26, 0.10, 0.10),
    ]

    def skull_section(f):
        for k in range(len(skull_sections) - 1):
            f0, u0, w0, h0 = skull_sections[k]
            f1, u1, w1, h1 = skull_sections[k + 1]
            if f0 <= f <= f1:
                a = (f - f0) / (f1 - f0)
                return (u0 + (u1 - u0) * a, w0 + (w1 - w0) * a,
                        h0 + (h1 - h0) * a)
        if f < skull_sections[0][0]:
            return skull_sections[0][1:]
        return skull_sections[-1][1:]

    skull_shape_power = 2.28

    def skull_surface_lat(f, u):
        """Lateral coordinate of the main skull surface at local (f, u)."""
        uc, hw, hh = skull_section(f)
        tt = max(-1.0, min(1.0, (u - uc) / max(hh, 1e-6)))
        return hw * max(0.0, 1.0 - abs(tt) ** skull_shape_power) ** (1.0 / skull_shape_power)

    def skull_dent(p, i, j):
        # Shallow dishes for the orbit and temporal fenestra.  The dark cavity
        # ellipsoids sit inside these dishes; without the dish the black pieces
        # read as beads stuck on a smooth mask rather than holes in the skull.
        rel = p - origin
        f = rel.dot(f_dir)
        l = rel.dot(l_dir)
        u = rel.dot(u_dir)
        uc = skull_section(f)[0]

        def wgt(cf, cu, fr, ur):
            df = (f - cf) / fr
            du = (u - cu) / ur
            q = df * df + du * du
            return max(0.0, 1.0 - q) ** 2 if q < 1.0 else 0.0

        depth = 0.130 * wgt(1.55, 0.48, 0.50, 0.27)
        depth += 0.075 * wgt(0.92, 0.62, 0.30, 0.23)
        if depth <= 0.0:
            return p
        rl = l
        ru = u - uc
        rlen = math.hypot(rl, ru)
        if rlen < 1e-5:
            return p
        push = (l_dir * (rl / rlen) + u_dir * (ru / rlen)) * depth
        return p - push

    main_points = [sk(f, 0.0, uc) for f, uc, hw, hh in skull_sections]
    main_radii = [(hw, hh) for f, uc, hw, hh in skull_sections]
    add_sweep(mb, main_points, main_radii, sides=26, shape_exp=2.28,
              normal_hint=l_dir, subdivide=0,
              uv_scale=2.5, deform=skull_dent,
              uv_offset=(rng_bone.random(), rng_bone.random()))

    # Brow, cheek and lip ridges are placed on the actual superelliptical
    # skull surface (rather than at a guessed lateral offset) so they are part
    # of the cranial relief instead of pieces of bone hovering beside it.
    for side in (-1.0, 1.0):
        def ridge_pt(f, u, out=0.015):
            return sk(f, side * (skull_surface_lat(f, u) + out), u)

        brow_spec = [(0.75, 0.88), (1.05, 1.02), (1.35, 1.05), (1.65, 0.98),
                     (1.95, 0.85), (2.30, 0.70), (2.70, 0.55)]
        brow_rr = [(0.080, 0.050), (0.120, 0.070), (0.130, 0.075),
                   (0.120, 0.070), (0.100, 0.060), (0.080, 0.050), (0.050, 0.035)]
        add_sweep(mb, [ridge_pt(f, u, 0.020) for f, u in brow_spec], brow_rr,
                  sides=10, shape_exp=2.05, normal_hint=u_dir, subdivide=2,
                  uv_offset=(rng_bone.random(), rng_bone.random()))

        cheek_spec = [(0.85, -0.20), (1.20, -0.35), (1.60, -0.38),
                      (2.00, -0.32), (2.55, -0.33), (3.05, -0.36)]
        cheek_rr = [(0.085, 0.055), (0.115, 0.070), (0.120, 0.075),
                    (0.105, 0.065), (0.085, 0.055), (0.060, 0.040)]
        add_sweep(mb, [ridge_pt(f, u, 0.012) for f, u in cheek_spec], cheek_rr,
                  sides=9, shape_exp=2.05, normal_hint=u_dir, subdivide=2,
                  uv_offset=(rng_bone.random(), rng_bone.random()))

        lip_spec = [(2.25, -0.40), (2.75, -0.45), (3.25, -0.45),
                    (3.75, -0.42), (4.15, -0.38)]
        lip_rr = [(0.065, 0.050), (0.075, 0.055), (0.075, 0.055),
                  (0.060, 0.045), (0.040, 0.032)]
        add_sweep(mb, [ridge_pt(f, u, 0.010) for f, u in lip_spec], lip_rr,
                  sides=8, shape_exp=2.05, normal_hint=u_dir, subdivide=2,
                  uv_offset=(rng_bone.random(), rng_bone.random()))

        # The orbital cavity sits at the bottom of the dish; the brow and
        # cheek ridges plus the residual temporal fenestra give it a bony rim.
        add_ellipsoid(mb, sk(1.55, side * 0.86, 0.46), f_dir, u_dir, l_dir,
                      (0.45, 0.235, 0.12), "Lair_BoneCavity",
                      sides=18, rings=8, seed=2510 + int(side), bump=0.02)
        add_ellipsoid(mb, sk(0.92, side * 1.06, 0.62), f_dir, u_dir, l_dir,
                      (0.23, 0.18, 0.11), "Lair_BoneCavity",
                      sides=16, rings=7, seed=2520 + int(side), bump=0.02)

    # Low sagittal nasal ridge along the snout.  It breaks up the otherwise
    # featureless beak and catches a rim of light along the top of the head.
    nasal_pts = []
    nasal_rr = []
    nasal_spec = [2.65, 2.95, 3.30, 3.70, 4.10, 4.40]
    for k, f in enumerate(nasal_spec):
        uc, hw, hh = skull_section(f)
        t = k / (len(nasal_spec) - 1)
        nasal_pts.append(sk(f, 0.0, uc + hh - 0.03))
        nasal_rr.append((0.105 - 0.050 * t, 0.060 - 0.028 * t))
    add_sweep(mb, nasal_pts, nasal_rr, sides=8, shape_exp=2.0,
              normal_hint=l_dir, subdivide=2,
              uv_scale=1.9,
              uv_offset=(rng_bone.random(), rng_bone.random()))

    # ------------------------------------------------------------------
    # Mandible: two tapered rami that converge at the chin, leaving an open
    # mouth.  The hinge begins inside the cranium on each side.
    # ------------------------------------------------------------------
    jaw_ctrl = [
        (0.50, 0.82, -0.32, 0.15, 0.28),
        (0.90, 0.96, -0.55, 0.14, 0.30),
        (1.30, 0.99, -0.72, 0.13, 0.28),
        (1.80, 0.90, -0.86, 0.12, 0.24),
        (2.40, 0.72, -0.96, 0.11, 0.21),
        (3.00, 0.52, -1.02, 0.10, 0.18),
        (3.60, 0.34, -1.04, 0.08, 0.15),
        (4.15, 0.16, -1.01, 0.06, 0.12),
        (4.50, 0.04, -0.95, 0.045, 0.09),
    ]

    def jaw_section(f):
        for k in range(len(jaw_ctrl) - 1):
            f0, l0, u0, rx0, ry0 = jaw_ctrl[k]
            f1, l1, u1, rx1, ry1 = jaw_ctrl[k + 1]
            if f0 <= f <= f1:
                a = (f - f0) / (f1 - f0)
                return (l0 + (l1 - l0) * a, u0 + (u1 - u0) * a,
                        rx0 + (rx1 - rx0) * a, ry0 + (ry1 - ry0) * a)
        if f < jaw_ctrl[0][0]:
            return jaw_ctrl[0][1:]
        return jaw_ctrl[-1][1:]

    for side in (-1.0, 1.0):
        jaw_pts = [sk(f, side * lc, uc) for f, lc, uc, rx, ry in jaw_ctrl]
        jaw_rr = [(rx, ry) for f, lc, uc, rx, ry in jaw_ctrl]
        add_sweep(mb, jaw_pts, jaw_rr, sides=12, shape_exp=2.25,
                  normal_hint=l_dir, subdivide=2,
                  uv_offset=(rng_bone.random(), rng_bone.random()))
        # Coronoid process: a flattened blade on the top/back of each ramus.
        # This gives the mandible a recognisable skull-jaw silhouette instead
        # of reading as a long toothy tube.
        cor_pts = [
            sk(1.18, side * 0.99, -0.50),
            sk(1.08, side * 1.00, -0.24),
            sk(0.96, side * 1.00, 0.00),
        ]
        add_sweep(mb, cor_pts,
                  [(0.20, 0.085), (0.14, 0.060), (0.045, 0.030)],
                  sides=9, normal_hint=f_dir, subdivide=1,
                  uv_scale=1.5,
                  uv_offset=(rng_bone.random(), rng_bone.random()))
    # Chin bridge that hides the two ramus ends converging at the centre.  It
    # must be added once, outside the side loop; adding it per side produced a
    # perfectly coincident second copy (54 z-fighting triangle pairs).
    add_sweep(mb, [sk(4.50, -0.15, -0.94), sk(4.55, 0.0, -0.93),
                   sk(4.50, 0.15, -0.94)],
              [(0.08, 0.10), (0.10, 0.12), (0.08, 0.10)],
              sides=9, shape_exp=2.2, normal_hint=u_dir, subdivide=1,
              uv_offset=(rng_bone.random(), rng_bone.random()))

    # ------------------------------------------------------------------
    # Teeth.  Uneven recurved cones, with a couple of gaps and chipped stubs.
    # ------------------------------------------------------------------
    # Fewer, larger teeth with two real fangs, plus a couple of gaps and one
    # chipped crown.  The first pass had a uniform comb of eight needles per
    # side, which read as baleen rather than as a predator's dentition.
    upper_f = [2.10, 2.55, 3.00, 3.45, 3.90, 4.20]
    upper_len = [0.20, 0.32, 0.42, 0.36, 0.24, 0.16]
    lower_f = [1.95, 2.40, 2.85, 3.30, 3.75, 4.10]
    lower_len = [0.14, 0.22, 0.30, 0.34, 0.24, 0.16]
    for side in (-1.0, 1.0):
        for ti, f in enumerate(upper_f):
            if (ti == 4 and side > 0) or (ti == 0 and side < 0):
                continue
            uc, hw, hh = skull_section(f)
            length = upper_len[ti] * (0.72 if (ti == 3 and side < 0) else 1.0)
            u_root = uc - hh * 0.80
            # Root laterally on the real maxilla surface; the old guessed
            # 0.80*hw offset left the upper teeth hovering beside the snout.
            root = sk(f, side * (skull_surface_lat(f, u_root) - 0.040), u_root)
            mid = root + down * (length * 0.52) + f_dir * (-0.035)
            tip = root + down * length + f_dir * (-0.075) + l_dir * (side * 0.025)
            add_sweep(mb, [root, mid, tip],
                      [(0.095 * length / 0.29, 0.085 * length / 0.29),
                       (0.060 * length / 0.29, 0.052 * length / 0.29),
                       (0.010, 0.009)],
                      sides=7, normal_hint=u_dir, subdivide=1,
                      uv_scale=0.85,
                      uv_offset=(rng_bone.random(), rng_bone.random()))
        for ti, f in enumerate(lower_f):
            if (ti == 0 and side > 0) or (ti == 5 and side < 0):
                continue
            lc, uc, rx, ry = jaw_section(f)
            length = lower_len[ti] * (0.72 if (ti == 4 and side > 0) else 1.0)
            root = sk(f, side * (lc - 0.015), uc + ry * 0.55)
            mid = root + up * (length * 0.52) + f_dir * (0.025)
            tip = root + up * length + f_dir * (0.060) + l_dir * (side * -0.018)
            add_sweep(mb, [root, mid, tip],
                      [(0.080 * length / 0.27, 0.072 * length / 0.27),
                       (0.050 * length / 0.27, 0.044 * length / 0.27),
                       (0.009, 0.008)],
                      sides=7, normal_hint=l_dir, subdivide=1,
                      uv_scale=0.85,
                      uv_offset=(rng_bone.random(), rng_bone.random()))

    # ------------------------------------------------------------------
    # Horns: a shorter, outward-sweeping main pair with growth rings, a cheek
    # pair, and a low flattened dorsal crest.  The previous tall vertical pair
    # read as a set of rabbit ears rather than as a dragon's horns.
    # ------------------------------------------------------------------
    for side in (-1.0, 1.0):
        horn_ctrl = [
            sk(0.40, side * 0.80, 0.95),
            sk(0.36, side * 0.95, 1.30),
            sk(0.38, side * 1.16, 1.62),
            sk(0.47, side * 1.36, 1.88),
            sk(0.60, side * 1.52, 2.06),
            sk(0.75, side * 1.64, 2.18),
        ]
        horn_ctrl_rr = [(0.33, 0.33), (0.30, 0.30), (0.25, 0.25),
                        (0.19, 0.19), (0.115, 0.115), (0.038, 0.038)]
        horn_dense_p, horn_dense_r = _bone_resample(
            [V(p) for p in horn_ctrl], _bone_radii_pairs(horn_ctrl_rr), 5)
        for k in range(len(horn_dense_p)):
            ht = k / (len(horn_dense_p) - 1)
            ridge = 1.0 + 0.040 * math.cos(ht * tau * 5.0) * math.sin(pi * ht) ** 0.45
            horn_dense_r[k] = (horn_dense_r[k][0] * ridge, horn_dense_r[k][1] * ridge)
        add_sweep(mb, horn_dense_p, horn_dense_r, sides=12, shape_exp=2.0,
                  normal_hint=l_dir, subdivide=0,
                  uv_scale=2.0,
                  uv_offset=(rng_bone.random(), rng_bone.random()))

        cheek_horn_pts = [
            sk(1.32, side * (skull_surface_lat(1.32, -0.02) - 0.06), -0.02),
            sk(1.18, side * 1.40, -0.28),
            sk(1.02, side * 1.65, -0.55),
        ]
        add_sweep(mb, cheek_horn_pts,
                  [(0.17, 0.17), (0.105, 0.105), (0.020, 0.020)],
                  sides=9, normal_hint=u_dir, subdivide=1,
                  uv_scale=1.4,
                  uv_offset=(rng_bone.random(), rng_bone.random()))

    for si, f in enumerate((0.10, 0.48, 0.90, 1.30, 1.70)):
        uc, hw, hh = skull_section(f)
        base = sk(f, 0.0, uc + hh - 0.06)
        ln = 0.36 - 0.035 * si
        tip = base + u_dir * ln + f_dir * (-0.18)
        mid = base.lerp(tip, 0.55) + f_dir * 0.03
        add_sweep(mb, [base, mid, tip],
                  [(0.150, 0.055), (0.095, 0.038), (0.020, 0.012)],
                  sides=8, normal_hint=f_dir, subdivide=1,
                  uv_scale=1.1,
                  uv_offset=(rng_bone.random(), rng_bone.random()))

    # Coarse rock seam above the spine, merging with the crystal heart boss.
    # It buries the neural spines and horn roots so the fossil reads as part
    # of the wall instead of something laid on top of it.
    for j in range(7):
        th = theta_a + (theta_b - theta_a) * (0.02 + 0.96 * j / 6.0)
        bed = wall_point(th, spine_z + 1.02 + 0.09 * math.sin(j * 1.7), -0.18)
        add_rock(mb, bed.x, bed.y, bed.z,
                 1.55 + 0.12 * math.sin(j * 2.3),
                 1.15 + 0.10 * math.cos(j * 1.9),
                 0.96, "Lair_Rock", 2300 + j,
                 sides=9, rings=6, bump=0.18)

    # Extra matrix at the skull roots ties the back of the head and horns into
    # the wall.  It overlaps the existing seam and the cranium.
    for j, (dth, dz, inset, rx, ry, rz) in enumerate((
            (-0.025, 1.00, -0.10, 1.25, 1.05, 0.90),
            (-0.055, 0.55, 0.05, 1.05, 0.90, 0.75),
            (0.020, 0.80, 0.00, 0.95, 0.85, 0.70))):
        p = wall_point(theta_b + dth, spine_z + dz, inset)
        add_rock(mb, p.x, p.y, p.z, rx, ry, rz, "Lair_Rock",
                 2360 + j, sides=8, rings=5, bump=0.20)

# ---------------------------------------------------------------------------
# Empty anchors
# ---------------------------------------------------------------------------
def add_empty(name, pos, parent_col=None):
    ob = bpy.data.objects.new(name, None)
    ob.empty_display_type = "PLAIN_AXES"
    ob.empty_display_size = 0.45
    (parent_col or fx_col).objects.link(ob)
    ob.location = pos
    return ob


# ---------------------------------------------------------------------------
# Build the floor and shell
# ---------------------------------------------------------------------------
floor_ob = build_floor()
safe_floor_ob = build_safe_floor()
cave_ob = build_cave()
portal_ob = add_portal_frame()

# ---------------------------------------------------------------------------
# Rune floor
# ---------------------------------------------------------------------------
def flat_ring(mb, r0, r1, z, mat, segs=120, a0=0.0, a1=tau):
    for i in range(segs):
        t0 = a0 + (a1 - a0) * i / segs
        t1 = a0 + (a1 - a0) * (i + 1) / segs
        inside0 = mb.v(r0 * cos(t0), r0 * sin(t0), z)
        outside0 = mb.v(r1 * cos(t0), r1 * sin(t0), z)
        outside1 = mb.v(r1 * cos(t1), r1 * sin(t1), z)
        inside1 = mb.v(r0 * cos(t1), r0 * sin(t1), z)
        mb.quad(inside0, outside0, outside1, inside1, mat)


def flat_arc_strip(mb, r0, r1, a0, a1, z, mat, segs=8):
    for i in range(segs):
        t0 = a0 + (a1 - a0) * i / segs
        t1 = a0 + (a1 - a0) * (i + 1) / segs
        a = mb.v(r0 * cos(t0), r0 * sin(t0), z)
        b = mb.v(r1 * cos(t0), r1 * sin(t0), z)
        c = mb.v(r1 * cos(t1), r1 * sin(t1), z)
        d = mb.v(r0 * cos(t1), r0 * sin(t1), z)
        mb.quad(a, b, c, d, mat)


def flat_glyph(mb, theta, r, size, mat, z=FLOOR_RUNE_Z + 0.006):
    # small cluster of bars at an angle, tangent + radial
    radial = V((cos(theta), sin(theta), 0))
    tangent = V((-sin(theta), cos(theta), 0))
    c = radial * r
    def bar(offset_r, offset_t, half_r, half_t):
        ctr = c + radial * offset_r + tangent * offset_t
        p = []
        for sr, st in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            p.append(mb.v(ctr.x + radial.x * half_r * sr + tangent.x * half_t * st,
                          ctr.y + radial.y * half_r * sr + tangent.y * half_t * st, z))
        mb.quad(p[0], p[1], p[2], p[3], mat)
    bar(0.0, 0.0, size * 0.34, size * 0.07)
    # The two side bars share their inner tangent edge with the central bar
    # (t = +/-0.07 * size instead of a 5 mm gap).  This keeps each glyph one
    # readable cluster and removes the detached fragments QA flagged after the
    # floor sigil was scaled up.
    bar(-size * 0.08, -size * 0.13, size * 0.20, size * 0.06)
    bar(-size * 0.08, size * 0.13, size * 0.20, size * 0.06)
    # Deliberately no extra detached tail bar here: it read as a floating
    # glyph fragment after the 1.65x floor-sigil scale-up (QA floating errors).
    # The three-bar glyph is enough at this size.


def flat_ring_center(mb, cx, cy, r0, r1, z, mat, segs=64):
    for i in range(segs):
        a0 = tau * i / segs
        a1 = tau * (i + 1) / segs
        p = []
        for rr, aa in ((r0, a0), (r1, a0), (r1, a1), (r0, a1)):
            p.append(mb.v(cx + rr * cos(aa), cy + rr * sin(aa), z))
        mb.quad(p[0], p[1], p[2], p[3], mat)


def flat_glyph_at(mb, cx, cy, theta, radius, size, mat, z):
    radial = V((cos(theta), sin(theta), 0.0))
    tangent = V((-sin(theta), cos(theta), 0.0))
    c = radial * radius

    def bar(offset_r, offset_t, half_r, half_t):
        ctr = c + radial * offset_r + tangent * offset_t
        p = []
        for sr, st in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            p.append(mb.v(cx + ctr.x + radial.x * half_r * sr + tangent.x * half_t * st,
                          cy + ctr.y + radial.y * half_r * sr + tangent.y * half_t * st, z))
        mb.quad(p[0], p[1], p[2], p[3], mat)

    bar(0.0, 0.0, size * 0.34, size * 0.07)
    bar(-size * 0.08, -size * 0.13, size * 0.20, size * 0.06)
    bar(-size * 0.08, size * 0.13, size * 0.20, size * 0.06)


def wall_bar(mb, center, tangent, normal, off_s, off_z, angle_deg, length, width,
             mat, lift=0.105, depth=0.022):
    ang = radians(angle_deg)
    u = tangent * cos(ang) + V((0.0, 0.0, 1.0)) * sin(ang)
    v = tangent * (-sin(ang)) + V((0.0, 0.0, 1.0)) * cos(ang)
    c = V(center) + tangent * off_s + V((0.0, 0.0, off_z)) + normal * lift
    add_oriented_box(mb, c, u, v, normal, length * 0.5, width * 0.5, depth, mat)


def wall_plaque(mb, wall_center, tangent, normal, width, height, mat, accent,
                cols=2, rows=3, seed=0):
    """An obsidian wall panel with a grid of glowing carved glyphs.

    The backing intentionally penetrates the wall by 2 cm.  The bar depth
    steps slightly toward the room per bar, so intersecting runes cannot
    produce coplanar faces.
    """
    wc = V(wall_center)
    tangent = V(tangent).normalized()
    normal = V(normal).normalized()
    add_oriented_box(mb, wc + normal * 0.04, tangent, V((0.0, 0.0, 1.0)), normal,
                     width * 0.5, height * 0.5, 0.060, "Lair_Slate")
    # A thin gold inlay frames the obsidian tablet so it reads as a fitted
    # plaque instead of a glowing decal floating on the cave wall.
    edge = 0.040
    wall_bar(mb, wc, tangent, normal, 0.0, height * 0.5 - edge, 0.0,
             width - edge * 2.0, edge * 0.72, "Lair_Bronze", 0.124, 0.018)
    wall_bar(mb, wc, tangent, normal, 0.0, -height * 0.5 + edge, 0.0,
             width - edge * 2.0, edge * 0.72, "Lair_Bronze", 0.130, 0.018)
    wall_bar(mb, wc, tangent, normal, -width * 0.5 + edge, 0.0, 90.0,
             height - edge * 2.0, edge * 0.72, "Lair_Bronze", 0.136, 0.018)
    wall_bar(mb, wc, tangent, normal, width * 0.5 - edge, 0.0, 90.0,
             height - edge * 2.0, edge * 0.72, "Lair_Bronze", 0.142, 0.018)
    cell_w = width / cols
    cell_h = height / rows
    gs = min(cell_w, cell_h) * 0.56
    idx = 0
    for r in range(rows):
        for c in range(cols):
            s = -width * 0.5 + (c + 0.5) * cell_w
            z = -height * 0.5 + (r + 0.5) * cell_h
            kind = (seed + idx) % 8
            base = wc + tangent * s + V((0.0, 0.0, z))
            # Eight rune families: angular spiral, lozenge, zigzag, gate,
            # hourglass, diagonal star, rooted tree and stepped L.  Varying the
            # silhouette (not just the branches on one vertical stem) keeps the
            # plaques reading as carved script instead of rows of arrows.
            lifts = [0.1055]

            def blade(dx, dz, angle_deg, length, width, material):
                wall_bar(mb, base, tangent, normal, dx * gs, dz * gs,
                         angle_deg, length * gs, width * gs, material,
                         lifts[0], 0.0004)
                lifts[0] += 0.006

            if kind == 0:
                # Angular spiral / meander.
                blade(-0.07, 0.12, 0.0, 0.38, 0.070, mat)
                blade(0.12, -0.04, 90.0, 0.32, 0.070, accent)
                blade(-0.01, -0.20, 0.0, 0.26, 0.070, accent)
                blade(-0.14, -0.11, 90.0, 0.18, 0.066, mat)
                blade(-0.06, -0.02, 0.0, 0.16, 0.064, accent)
            elif kind == 1:
                # Lozenge with an inner stem.
                blade(-0.09, 0.15, 60.0, 0.35, 0.070, mat)
                blade(0.09, 0.15, 120.0, 0.35, 0.070, accent)
                blade(-0.09, -0.15, 120.0, 0.35, 0.068, accent)
                blade(0.09, -0.15, 60.0, 0.35, 0.068, mat)
                blade(0.0, 0.0, 90.0, 0.30, 0.058, accent)
            elif kind == 2:
                # Crown / zigzag with a base bar.
                blade(-0.125, 0.13, -68.0, 0.238, 0.066, mat)
                blade(-0.04, 0.12, 68.0, 0.215, 0.060, accent)
                blade(0.04, 0.12, -68.0, 0.215, 0.066, accent)
                blade(0.125, 0.13, 68.0, 0.238, 0.060, mat)
                blade(0.0, -0.20, 0.0, 0.28, 0.055, accent)
            elif kind == 3:
                # Three uprights between two crossbars.
                blade(-0.14, 0.0, 90.0, 0.56, 0.062, mat)
                blade(0.0, 0.0, 90.0, 0.56, 0.062, accent)
                blade(0.14, 0.0, 90.0, 0.56, 0.062, mat)
                blade(0.0, 0.16, 0.0, 0.34, 0.055, accent)
                blade(0.0, -0.16, 0.0, 0.34, 0.055, accent)
            elif kind == 4:
                # Hourglass / bowtie.
                blade(0.0, 0.23, 0.0, 0.36, 0.065, mat)
                blade(0.0, -0.23, 0.0, 0.36, 0.065, accent)
                blade(0.0, 0.0, -51.0, 0.58, 0.060, accent)
                blade(0.0, 0.0, 51.0, 0.58, 0.060, mat)
            elif kind == 5:
                # Diagonal star with four short nubs.
                blade(0.0, 0.0, 45.0, 0.46, 0.062, accent)
                blade(0.0, 0.0, 135.0, 0.46, 0.062, mat)
                blade(0.0, 0.22, 0.0, 0.16, 0.052, mat)
                blade(0.0, -0.22, 0.0, 0.16, 0.052, accent)
                blade(-0.20, 0.0, 90.0, 0.14, 0.050, accent)
                blade(0.20, 0.0, 90.0, 0.14, 0.050, mat)
            elif kind == 6:
                # Rooted tree rune.
                blade(0.0, 0.02, 90.0, 0.74, 0.074, mat)
                blade(0.0, 0.30, 0.0, 0.30, 0.058, accent)
                blade(0.11, 0.18, 62.0, 0.32, 0.058, accent)
                blade(-0.11, 0.18, 118.0, 0.32, 0.058, accent)
                blade(0.0, -0.28, 0.0, 0.30, 0.060, mat)
            else:
                # Stepped L / meander offcut.
                blade(-0.16, 0.0, 90.0, 0.52, 0.066, mat)
                blade(-0.04, -0.26, 0.0, 0.24, 0.060, accent)
                blade(0.08, -0.11, 90.0, 0.30, 0.060, mat)
                blade(0.17, 0.04, 0.0, 0.18, 0.055, accent)
            idx += 1


rune_mb = MB("SM_Glyphs")
# dark base band under the glowing circles
flat_ring(rune_mb, 13.55, 14.45, 0.015, "Lair_Obsidian")
flat_ring(rune_mb, 8.65, 8.78, 0.016, "Lair_Obsidian")
# glowing rings
flat_ring(rune_mb, 13.72, 13.86, FLOOR_RUNE_Z, "Lair_GlyphViolet")
flat_ring(rune_mb, 14.08, 14.16, FLOOR_RUNE_Z, "Lair_GlyphCyan")
flat_ring(rune_mb, 8.70, 8.76, FLOOR_RUNE_Z, "Lair_GlyphViolet")
# radial ticks and runes
for i in range(48):
    th = tau * i / 48
    flat_arc_strip(rune_mb, 12.95, 13.65, th - 0.006, th + 0.006, FLOOR_RUNE_Z, "Lair_GlyphViolet", segs=1)
for i in range(24):
    th = tau * (i + 0.5) / 24
    mat = "Lair_GlyphViolet" if i % 3 else "Lair_GlyphCyan"
    flat_glyph(rune_mb, th, 12.25, 0.46, mat)
# central ring and a simple eight-point star under the dragon
flat_ring(rune_mb, 3.1, 3.22, FLOOR_RUNE_Z, "Lair_GlyphCyan")
flat_ring(rune_mb, 2.2, 2.27, FLOOR_RUNE_Z, "Lair_GlyphViolet")
for i in range(8):
    th = tau * i / 8
    radial = V((cos(th), sin(th), 0))
    tangent = V((-sin(th), cos(th), 0))
    p = []
    for rr, tt in ((2.35, 0.0), (3.05, 0.14), (3.05, -0.14)):
        q = radial * rr + tangent * tt
        p.append(rune_mb.v(q.x, q.y, FLOOR_RUNE_Z))
    rune_mb.tri(p[0], p[1], p[2], "Lair_GlyphViolet")
rune_mb.build(uv_mode="floor", uv_scale=6.0)
# Scale the whole floor sigil in plan only; its thin z profile stays as built.
# Re-project the floor UVs after the scale so the texel density is unchanged.
rune_scaled = bpy.data.objects["SM_Glyphs"]
rune_scaled.data.transform(Matrix.Diagonal((RUNE_SCALE, RUNE_SCALE, 1.0, 1.0)))
rune_uv = rune_scaled.data.uv_layers.active
for poly in rune_scaled.data.polygons:
    for li in poly.loop_indices:
        co = rune_scaled.data.vertices[rune_scaled.data.loops[li].vertex_index].co
        rune_uv.data[li].uv = (co.x / (6.0 * RUNE_SCALE), co.y / (6.0 * RUNE_SCALE))
rune_scaled.data.update()

# Additional carved set dressing (room sigil, door plaques, portal lintel).
# It is built after the arena sigil has been scaled so none of this detail is
# stretched by that 1.65x transform, then joined into SM_Glyphs.  Reusing the
# same three materials keeps the extra carving in the existing draw group.
glyph_detail_mb = MB("SM_GlyphsDetail")
room_center_y = (ROOM_NORTH_Y + ROOM_SOUTH_Y) * 0.5
# Safe-room floor sigil: a compact violet/cyan ward under the players' feet.
flat_ring_center(glyph_detail_mb, 0.0, room_center_y, 3.08, 3.52, 0.018,
                 "Lair_Obsidian", 96)
flat_ring_center(glyph_detail_mb, 0.0, room_center_y, 3.14, 3.24, 0.026,
                 "Lair_GlyphViolet", 96)
flat_ring_center(glyph_detail_mb, 0.0, room_center_y, 3.34, 3.40, 0.026,
                 "Lair_GlyphCyan", 96)
flat_ring_center(glyph_detail_mb, 0.0, room_center_y, 1.42, 1.52, 0.018,
                 "Lair_Obsidian", 64)
flat_ring_center(glyph_detail_mb, 0.0, room_center_y, 1.46, 1.51, 0.026,
                 "Lair_GlyphCyan", 64)
for i in range(12):
    th = tau * (i + 0.5) / 12.0
    flat_glyph_at(glyph_detail_mb, 0.0, room_center_y, th, 2.70, 0.30,
                  "Lair_GlyphViolet" if i % 2 else "Lair_GlyphCyan", 0.026)
for i in range(8):
    th = tau * (i + 0.5) / 8.0
    radial = V((cos(th), sin(th), 0.0))
    tangent = V((-sin(th), cos(th), 0.0))
    p = []
    for rr, tt in ((1.62, 0.0), (2.18, 0.12), (2.18, -0.12)):
        q = radial * rr + tangent * tt
        p.append(glyph_detail_mb.v(q.x, room_center_y + q.y, 0.026))
    glyph_detail_mb.tri(p[0], p[1], p[2], "Lair_GlyphViolet")
# Door-flanking wall panel on the north wall (the wall faces the room, -Y).
# The east panel was partly buried behind the cave shell at the doorway, which
# left only an L of its bronze border visible.  Keep the clean west plaque and
# the full-width lintel instead of shipping the broken fragment.
for side in (-1.0,):
    primary = "Lair_GlyphViolet" if side < 0.0 else "Lair_GlyphCyan"
    accent = "Lair_GlyphCyan" if side < 0.0 else "Lair_GlyphViolet"
    wall_plaque(glyph_detail_mb, (side * 4.78, ROOM_NORTH_Y, 3.40),
                (1.0, 0.0, 0.0), (0.0, -1.0, 0.0), 2.30, 3.35,
                primary, accent, cols=2, rows=3, seed=1 + int(side > 0.0))
# Lintel above the doorway.
wall_plaque(glyph_detail_mb, (0.0, ROOM_NORTH_Y, 8.02), (1.0, 0.0, 0.0),
            (0.0, -1.0, 0.0), 5.50, 1.05, "Lair_GlyphCyan",
            "Lair_GlyphViolet", cols=5, rows=1, seed=4)
# Ward on the room's south wall (normal points north into the room).
# tangent is -X here so the right-handed (tangent x up = inward normal)
# basis keeps every plaque box outward-facing on the south wall.
wall_plaque(glyph_detail_mb, (0.0, ROOM_SOUTH_Y, 9.72), (-1.0, 0.0, 0.0),
            (0.0, 1.0, 0.0), 7.00, 1.20, "Lair_GlyphViolet",
            "Lair_GlyphCyan", cols=6, rows=1, seed=9)
glyph_detail_ob = glyph_detail_mb.build(uv_mode="tri", uv_scale=4.0)
# Join the detail into SM_Glyphs; the active object keeps its name and the
# material slots collapse onto the three existing Glyphs materials.
bpy.ops.object.select_all(action="DESELECT")
rune_scaled.select_set(True)
glyph_detail_ob.select_set(True)
bpy.context.view_layer.objects.active = rune_scaled
bpy.ops.object.join()
rune_scaled.name = "SM_Glyphs"


# ---------------------------------------------------------------------------
# Solid rocks, crystal clusters, gold
# ---------------------------------------------------------------------------
rocks_mb = MB("SM_Rocks")
props_mb = MB("SM_Props")

# Boulders around the foot of the wall.
BOULDER_ANGLES = [8, 32, 58, 86, 112, 138, 162, 188, 214, 238, 302, 328, 348]
for k, deg in enumerate(BOULDER_ANGLES):
    th = radians(deg)
    rr = (cave_radius(th) - 2.8) * (0.94 + 0.05 * ((k * 7) % 5) / 4.0)
    bx, by = rr * cos(th), rr * sin(th)
    rng = random.Random(300 + k)
    sx = rng.uniform(2.4, 4.4)
    sy = rng.uniform(2.2, 3.8)
    sz = rng.uniform(1.3, 2.5)
    add_rock(rocks_mb, bx, by, sz * 0.52, sx, sy, sz, "Lair_Rock", 400 + k,
             sides=8, rings=5, bump=0.22)

# Tall spires near the walls.  The radius follows the irregular wall now,
# instead of the old fixed 18 m station.
SPIRES = [(64, 0.88, 10.5, 3.8, 0.75), (116, 0.90, 12.5, 4.0, 0.70),
          (242, 0.90, 9.6, 3.5, 0.65), (298, 0.90, 9.2, 3.5, 0.65)]
for k, (deg, frac, h, br, tr) in enumerate(SPIRES):
    th = radians(deg)
    rr = cave_radius(th) * frac
    bx, by = rr * cos(th), rr * sin(th)
    add_spire(rocks_mb, bx, by, -0.4, h, br, tr, "Lair_Rock", 500 + k,
              sides=8, rings=7, direction=1.0, embed=0.4)

# Crystal clusters at the six floor stations, pushed out to keep the enlarged
# rune circle and the central encounter space clear.
CLUSTERS = [
    (0, 0.88, "Lair_ShardBlue", "Blue", 9, 1.25),
    (45, 0.88, "Lair_ShardViolet", "Violet", 9, 1.30),
    (135, 0.88, "Lair_ShardViolet", "Violet", 9, 1.30),
    (180, 0.88, "Lair_ShardBlue", "Blue", 9, 1.25),
    (225, 0.88, "Lair_ShardBlue", "Blue", 9, 1.25),
    (315, 0.88, "Lair_ShardViolet", "Violet", 9, 1.25),
]
for k, (deg, frac, mat, color, count, size) in enumerate(CLUSTERS):
    th = radians(deg)
    rr = cave_radius(th) * frac
    cx, cy = rr * cos(th), rr * sin(th)
    add_crystal_cluster(rocks_mb, cx, cy, 0.0, mat, 700 + k * 17,
                        anchor_name="FX_Light_%s_%02d" % (color, k + 1),
                        anchor_color=color, count=count, size=size)

# Smaller growths fill the gaps between the six hero stations.  They use no
# light anchors; their emission, the crystal shader and bloom carry them.
for k, (deg, size, mat) in enumerate([
        (24, 0.58, "Lair_ShardBlue"), (164, 0.52, "Lair_ShardViolet"),
        (252, 0.56, "Lair_ShardBlue"), (282, 0.48, "Lair_ShardViolet"),
        (338, 0.54, "Lair_ShardBlue")]):
    th = radians(deg)
    rr = cave_radius(th) * 0.935
    cx, cy = rr * cos(th), rr * sin(th)
    add_crystal_cluster(rocks_mb, cx, cy, 0.0, mat, 930 + k * 13,
                        count=5, size=size)

# Two ancient leystones frame the southern approach from the safe room.  They
# are solid (SM_Rocks) so they participate in collision and the nav bake, but
# sit outside the 23.8 m rune circle and never narrow the central approach.
for k, (sx, height, seed, main_mat) in enumerate([
        (-12.0, 8.4, 2101, "Lair_ShardViolet"),
        (12.0, 10.2, 2102, "Lair_ShardBlue")]):
    bx, by = sx, -27.0
    add_rock(rocks_mb, bx, by, 0.52, 2.35, 2.15, 0.95, "Lair_Rock", seed)
    add_spire(rocks_mb, bx, by, -0.35, height, 1.65, 1.12, "Lair_Rock",
              seed + 1, sides=5, rings=6, direction=1.0, embed=0.35)
    # Fallen fragments anchor the monument without closing the approach.
    for j, (fx, fy, fr, fz) in enumerate([
            (1.65, 1.35, 0.85, 0.48), (-1.55, -1.15, 0.70, 0.38),
            (0.85, -1.75, 0.52, 0.31)]):
        add_rock(rocks_mb, bx + fx * (-1.0 if k else 1.0), by + fy, fz,
                 fr, fr * 0.9, fz, "Lair_Rock", seed + 20 + j)
    rng = random.Random(seed + 30)
    for j in range(4):
        aa = tau * (j + 0.2) / 4.0
        rr = 0.62 + 0.18 * (j % 2)
        bx2 = bx + rr * cos(aa)
        by2 = by + rr * sin(aa)
        hh = height - 0.55 + rng.uniform(-0.25, 0.25)
        tip_h = hh + rng.uniform(1.6, 2.9)
        add_crystal(rocks_mb, (bx2, by2, hh), (bx2 + rng.uniform(-0.25, 0.25),
                    by2 + rng.uniform(-0.25, 0.25), tip_h),
                    rng.uniform(0.28, 0.44), main_mat,
                    seed * 100 + j, sides=5, base_cap=False)
    for j in range(3):
        aa = tau * (j + 0.55) / 3.0
        bx2 = bx + 1.9 * cos(aa)
        by2 = by + 1.9 * sin(aa)
        add_crystal(rocks_mb, (bx2, by2, 0.18),
                    (bx2 + rng.uniform(-0.4, 0.4), by2 + rng.uniform(-0.4, 0.4),
                     0.90 + rng.uniform(0.0, 0.8)),
                    rng.uniform(0.16, 0.28), main_mat,
                    seed * 100 + 20 + j, sides=5, base_cap=False)
    # Shards erupting from the room-facing faces of the leystone.  The bases
    # are deliberately buried inside the taper; only the tips emerge.
    for j in range(4):
        hz = 3.2 + 1.15 * j + rng.uniform(-0.20, 0.20)
        rr = 1.65 + (1.12 - 1.65) * (hz + 0.35) / height
        bx2 = bx + rng.uniform(-0.48, 0.48)
        base = (bx2, by - rr * 0.55, hz)
        tip = (bx2 + rng.uniform(-0.55, 0.55),
               base[1] - rng.uniform(0.80, 1.55), hz + rng.uniform(0.60, 1.45))
        add_crystal(rocks_mb, base, tip, rng.uniform(0.16, 0.28), main_mat, seed * 1000 + j, sides=5, base_cap=False)

# Stalactites hanging from the vault.
for k in range(46):
    rng = random.Random(1200 + k)
    th = rng.uniform(0.0, tau)
    # bias toward the outer half so the middle of the vault stays readable
    frac = (rng.random() ** 0.55) * 0.94 + 0.05
    # sample the dome surface at this fraction using the same profile
    r0 = cave_radius(th)
    hw = wall_height(th)
    r1 = r0 * 0.88
    v = max(0.06, min(0.985, frac))
    phi = v * DOME_END * pi * 0.5
    rr = r1 * cos(phi)
    zz = hw + (H_PEAK - hw) * sin(phi)
    bx, by = rr * cos(th), rr * sin(th)
    r = sqrt(bx * bx + by * by)
    min_tip = 29.0 if r < 18.0 else 24.0
    max_len = max(0.0, zz - min_tip)
    length = min(rng.uniform(1.6, 7.0), max_len)
    if length < 0.5:
        continue
    br = rng.uniform(0.32, 1.10)
    add_spire(props_mb, bx, by, zz + 0.25, length, br, 0.02, "Lair_Rock", 1300 + k,
              sides=6, rings=4, direction=-1.0, embed=0.0)

# Gold hoards flanking the tail.  The hold sits far enough out that the coin
# spill reaches the expanded rune but does not cover it.
for k, (deg, frac, seed) in enumerate([(58, 0.82, 1500), (122, 0.82, 1600)]):
    th = radians(deg)
    rr = cave_radius(th) * frac
    gx, gy = rr * cos(th), rr * sin(th)
    pile_bvh = add_gold_pile(rocks_mb, gx, gy, 3.3, 2.8, 1.75, seed)
    add_empty("FX_Light_Hoard_%02d" % (k + 1), (gx, gy, 2.35))
    # Coins spill on the floor around the hoard, not on the pile itself.  Coins
    # seated on the faceted pile faces could be coplanar with them, and randomly
    # overlapping discs shared top faces (QA: 17 Props and 1 Props/Rocks z-fight).
    rng = random.Random(seed + 100)
    placed_here = []
    for i in range(110):
        for attempt in range(40):
            a = rng.uniform(0, tau)
            # A few long spills lead out from the mound. Bias most of the
            # loose coins toward its foot so there is no circular moat.
            edge = math.hypot(3.3 * cos(a), 2.8 * sin(a))
            reach = 1.35 + .75 * sin(3 * a + k) + .25 * cos(5 * a)
            d = edge + rng.random() ** 2 * reach
            px = gx + d * cos(a)
            py = gy + d * sin(a)
            r = rng.uniform(0.115, 0.215)
            hit = pile_bvh.ray_cast(V((px, py, 6.0)), V((0, 0, -1)))
            if hit[0] is not None:
                continue
            if any((px - qx) ** 2 + (py - qy) ** 2 < (r + qr + .04) ** 2
                   for qx, qy, qr in placed_here):
                continue
            break
        else:
            continue
        thick = rng.uniform(0.025, 0.05)
        surf = floor_height(px, py)
        add_coin(props_mb, px, py, surf, r, thick, "Lair_Coin", seed + 1000 + i)
        placed_here.append((px, py, r))
    # a few bones and gems seated on the hoard.  Both used to take a random
    # height above the pile, so some hovered (QA: a floating 22-vertex gem) and
    # a bone at the pile edge crossed the neighbouring crystal plinth (QA: one
    # Rock/Bone z-fight pair).  Ray-cast both ends onto the gold and skip when
    # they leave the hoard.
    for i in range(7):
        a = rng.uniform(0, tau)
        d = rng.uniform(0.6, 1.8)
        bx = gx + d * cos(a)
        by = gy + d * sin(a)
        ang2 = rng.uniform(0, tau)
        length = rng.uniform(0.5, 1.1)
        ax, ay = bx - cos(ang2) * length * 0.5, by - sin(ang2) * length * 0.5
        bx2, by2 = bx + cos(ang2) * length * 0.5, by + sin(ang2) * length * 0.5
        ha = pile_bvh.ray_cast(V((ax, ay, 6.0)), V((0, 0, -1)))
        hb = pile_bvh.ray_cast(V((bx2, by2, 6.0)), V((0, 0, -1)))
        if ha[0] is None or hb[0] is None:
            continue
        add_bone(props_mb, (ax, ay, ha[0].z + 0.03), (bx2, by2, hb[0].z + 0.03),
                 rng.uniform(0.05, 0.09), "Lair_Bone", seed + 2000 + i)
    for i in range(3):
        a = rng.uniform(0, tau)
        d = rng.uniform(0.3, 1.2)
        px, py = gx + d * cos(a), gy + d * sin(a)
        hit = pile_bvh.ray_cast(V((px, py, 6.0)), V((0, 0, -1)))
        if hit[0] is None:
            continue
        base_z = hit[0].z + 0.02
        add_crystal(props_mb, (px, py, base_z),
                    (px + rng.uniform(-0.3, 0.3), py + rng.uniform(-0.3, 0.3),
                     base_z + rng.uniform(0.8, 1.7)),
                    rng.uniform(0.09, 0.18), "Lair_ShardViolet",
                    seed + 3000 + i, sides=5)

# A half-buried dragon fossil in the north wall.  From the safe-room doorway
# it reads behind the living dragon; it is high enough not to interfere with
# the hoards or the nav footprint.
add_fossil(props_mb)

# Crystal sconces in the safe room.  The portal already provides the main
# magenta pool; these blue/violet sources articulate the side walls and the
# space beside the portal without adding more shadow-casting lights.
add_crystal_sconce(props_mb, (-ROOM_HALF_W, room_center_y, 5.0), (1.0, 0.0, 0.0),
                   2401, "Lair_ShardBlue")
add_crystal_sconce(props_mb, (ROOM_HALF_W, room_center_y, 11.0), (-1.0, 0.0, 0.0),
                   2402, "Lair_ShardBlue")
add_crystal_sconce(props_mb, (-5.75, ROOM_SOUTH_Y, 6.30), (0.0, 1.0, 0.0),
                   2403, "Lair_ShardViolet")
add_crystal_sconce(props_mb, (5.75, ROOM_SOUTH_Y, 6.30), (0.0, 1.0, 0.0),
                   2404, "Lair_ShardViolet")

# The cold heart of the chamber on the north wall, above the fossil.  Its
# anchor is also a light source (see OMNIS in dragon_lair.gd).
add_wall_crystal_bloom(props_mb, 90.0, 17.0, 2501)
heart_light_pos = wall_point(pi * 0.5, 17.2, 2.6)
add_empty("FX_Light_WallHeart", (heart_light_pos.x, heart_light_pos.y, heart_light_pos.z))

# ---------------------------------------------------------------------------
# Build the solid/decor meshes.
# ---------------------------------------------------------------------------
rocks_ob = rocks_mb.build(uv_mode="tri", uv_scale=10.0, recalc=True)
props_ob = props_mb.build(uv_mode="tri", uv_scale=6.5, recalc=True)

# Portal crystals: emissive growths around the rim of the arch.
portal_props = MB("SM_PortalProps")
for k, deg in enumerate([38, 64, 90, 116, 142]):
    th = radians(deg)
    radial = V((cos(th), 0.0, sin(th)))
    base = V(((PORTAL_R_OUT - 0.16) * cos(th), PORTAL_FRONT + 0.15,
              PORTAL_Z + (PORTAL_R_OUT - 0.16) * sin(th)))
    tip = base + radial * (0.42 + 0.22 * (k % 2)) + V((0, 0, 0.35 + 0.25 * (k % 2)))
    add_crystal(portal_props, base, tip, 0.16 + 0.05 * (k % 3),
                "Lair_ShardViolet" if k % 2 else "Lair_ShardBlue",
                1900 + k, sides=5)
portal_props_ob = portal_props.build(uv_mode="tri", uv_scale=6.0, recalc=True)
portal_props_ob.data.transform(ARCH)

# ---------------------------------------------------------------------------
# Anchors
# ---------------------------------------------------------------------------
add_empty("FX_Light_Portal", ARCH @ V((0.0, 2.8, PORTAL_Z)))
add_empty("FX_Light_Altar", (0.0, 0.0, 0.6))
add_empty("FX_Light_CaveFill", (0.0, -2.0, 24.0))
add_empty("FX_Spawn", (0.0, -SPAWN_GODOT_Z, 0.0))
add_empty("FX_Portal", ARCH @ V((0.0, PORTAL_Y, PORTAL_Z)))
add_empty("FX_Target_Dragon", (0.0, 0.0, 6.0))
add_empty("FX_Spot_Key", (0.0, 0.0, 31.0))
add_empty("FX_Spot_Rim", (0.0, 12.0, 24.0))
add_empty("FX_Spot_Front", (0.0, -16.0, 12.0))
add_empty("FX_PortalThreshold", PLINTH @ V((0.0, 0.5, 0.4)))


# ---------------------------------------------------------------------------
# Gather stats, export and save
# ---------------------------------------------------------------------------
mesh_objects = [floor_ob, safe_floor_ob, cave_ob, portal_ob, rocks_ob, props_ob, portal_props_ob]
# Include the portal surface object created in add_portal_frame.
portal_surface = bpy.data.objects.get("SM_PortalSurface")
if portal_surface:
    mesh_objects.append(portal_surface)
rune_ob = bpy.data.objects.get("SM_Glyphs")
if rune_ob:
    mesh_objects.append(rune_ob)

# Save all map objects plus anchors as the exported selection.
bpy.ops.object.select_all(action="DESELECT")
for ob in mesh_objects:
    ob.select_set(True)
for ob in fx_col.objects:
    ob.select_set(True)
bpy.context.view_layer.objects.active = cave_ob

stats = {}
for ob in mesh_objects:
    ob.data.calc_loop_triangles()
    stats[ob.name] = {
        "verts": len(ob.data.vertices),
        "tris": len(ob.data.loop_triangles),
        "materials": [m.name for m in ob.data.materials],
    }
total_tris = sum(s["tris"] for s in stats.values())
materials = sorted({m for s in stats.values() for m in s["materials"]})

# Export the GLB with only the map meshes and anchors.
bpy.ops.export_scene.gltf(
    filepath=str(GLB_OUT),
    export_format="GLB",
    use_selection=True,
    export_apply=True,
    export_yup=True,
    export_texcoords=True,
    export_normals=True,
    export_tangents=True,
    export_materials="EXPORT",
    export_image_format="AUTO",
    export_animations=False,
    export_cameras=False,
    export_lights=False,
    export_extras=True,
)

# Collect bounds.
lo = [1e9, 1e9, 1e9]
hi = [-1e9, -1e9, -1e9]
for ob in mesh_objects:
    for v in ob.data.vertices:
        p = ob.matrix_world @ v.co
        for i in range(3):
            lo[i] = min(lo[i], p[i])
            hi[i] = max(hi[i], p[i])

report = {
    "asset": "black dragon lair",
    "blend": str(BLEND_OUT.relative_to(ROOT)),
    "glb": str(GLB_OUT.relative_to(ROOT)),
    "dimensions_m": {"x": round(hi[0] - lo[0], 2), "y": round(hi[1] - lo[1], 2),
                     "z": round(hi[2] - lo[2], 2)},
    "bbox_min": [round(v, 2) for v in lo],
    "bbox_max": [round(v, 2) for v in hi],
    "triangles": total_tris,
    "objects": stats,
    "materials": materials,
    "portal": {"center_blender": list(ARCH @ V((0, 0, PORTAL_Z))),
               "center_godot_z": SPAWN_GODOT_Z,
               "base_godot_x": PORTAL_BASE_X, "return_gate_godot_x": RETURN_GATE_X,
               "radius_outer": PORTAL_R_OUT, "radius_inner": PORTAL_R_IN,
               "spawn_godot_z": SPAWN_GODOT_Z, "spawn_blender_y": -SPAWN_GODOT_Z,
               "return_gate_godot_z": SPAWN_GODOT_Z},
    "vestibule": {"width_m": ROOM_WIDTH, "depth_m": ROOM_DEPTH,
                  "height_m": ROOM_HEIGHT,
                  "north_wall_godot_z": -ROOM_NORTH_Y,
                  "south_wall_godot_z": -ROOM_SOUTH_Y,
                  "door_width_m": DOOR_HALF_W * 2.0,
                  "door_height_m": DOOR_HEIGHT},
    "glb_bytes": GLB_OUT.stat().st_size,
}
REPORT_OUT.write_text(json.dumps(report, indent=2))
print("@@RESULT " + json.dumps(report))

# Save a clean asset file.  Packed images make it self-contained.
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_OUT))
print("@@SAVED " + str(BLEND_OUT))
