"""Building 100200000100021761 (Koper, Titov trg): the Praetorian Palace, its central part and west tower.

The cadastral building is the middle and west part of the palace's square front (the east tower with the open
staircase is the neighbour 100200000322523917) and the wings behind it:
  - the square (north) facade, a = -0.75 (the neighbour tower's wall in the lidar) to 24.4, all measured:
      central part (a -0.75 to 15.75): ground floor with two round-arched windows and the arched main door in a
      stone surround, stone benches along the foot; piano nobile with seven round-arched French windows (pairs
      and a triple) onto a long iron balcony on stone consoles (lidar: floor 17.46, 1.1 m deep, a 8-19.7); the
      landing door with a Gothic lunette over the porch; arched niches with busts, coats of arms, the lion of
      St Mark and other reliefs; a corbelled parapet with swallow-tail merlons (lidar: crenels 23.85, tips
      25.15) and the statue on its pedestal,
      west tower (a 15.75 to 23.75, flush with the central part): two more arched windows below and the
      balcony's west end, a Gothic window, reliefs, a corbelled cornice (lidar 27.05) and swallow-tail merlons
      (lidar: crenels 28.7, tips 30.2) with the small gabled bell turret at its west end,
      a lower strip west of the tower (a 23.75 to 24.4) up to its own eave,
  - the porch in front of the central part's east end (lidar: landing 17.3, front at b 24.65; a -0.07 to 5.2, the
      part east of that, with the stair, is the neighbour's model): a round arch on piers, a west side arch, a stone
      balustrade on top, and behind it the passage through the
      building into Cevljarska ulica (street level 11.7 at the back),
  - roofs (lidar + orthophoto): central part a gable along the facade (ridge 25.95 at b 15), the tower a gable
    across it (ridge 27.9 at a 19.75), the rear wing (a 20.5-45.7, b 0-10.4) a gable along it (ridge 27.2), the
    low wing along the courtyard (a 24.4-36.7, b 19.1-22.1) a roof falling west (21.9 to 19.3); two roof AC units.

Coordinates: building frame (a, b, z); a along the square facade from the east end westwards, b northwards (the
square is at b > 22.12), z absolute height as the lidar. The facade is read off out/<name>/sheets/N_grid*.jpg in s
= a; heights read on the sheet are corrected to the lidar with zc() (the sheets read 0.2 m high at the foot and
0.6 m high at the central parapet against the lidar's crenels and balcony; up to 0.25 m at the tower top).

Poses: the job's COLMAP poses shifted 1.15 m along the facade (POSE_SHIFT_A, below); the area pose file's ground
fit puts these 2013-14 panoramas metres off. Most panoramas are 2013-14 pedestrian captures; the newest that sees
the facade (2024-10, from the east end of the square) only sees the tower obliquely and agrees with them in
everything modelled (flags and banners, which change, are not modelled).

Everything behind the square front (courtyard, rear wing, back walls, roof plant) is seen by no panorama and is
INFERRED from the lidar massing and the front's style.

Build:  uv run python -m tools.build b100200000100021761   (see .claude/skills/build-building/SKILL.md)
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
from PIL import Image

from p3d import architecture, textures as tx
from p3d.frame import Frame
from p3d.kit import Builder, Wall
from models import praetorian_palace

JOB = "100200000100021761"
ID = "100200000100021761"
MATERIAL_TAGS = {
    "roof_tile": dict(key="roof.clay_tile", component="roof", finish="terracotta"),
    "frame": dict(key="wood.painted", component="window_frame"),
    "iron": dict(key="iron.painted", component="balcony_rail"),
    "iron_solid": dict(key="iron.painted", component="balcony_rail"),
    "door_wood": dict(key="wood.stained", component="door"),
    "baluster": dict(key="stone.limestone", component="baluster"),
}
INFERRED = [
    "everything behind the square front: no panorama sees the courtyard, the back walls or the rear wing",
    "rear wing (a 20.5-45.7, b 0-10.4) walls and windows; its window rows are extrapolated from the front's floors",
    "low courtyard wing (a 24.4-36.7, b 19.1-22.1) walls and windows",
    "back wall of the central part (b 8.1) above the neighbouring roofs, and its windows",
    "passage interior (width from the street behind it, beamed ceiling from the one close view)",
    "porch west side arch (seen obliquely) and the porch's east side wall against the neighbour's landing",
    "roof surfaces' tile type (orthophoto colour only); party walls against the neighbours (hidden)",
    "statue and busts: simplified blocks of the right size and place",
]
FRAME = Frame([14.96, -19.33], [-0.9815356763448685, 0.19127915741716736])

# Poses: the job's COLMAP poses (the area pose file's ground fit puts these panoramas metres off), moved by
# POSE_SHIFT_A along the facade: every single-panorama sheet put the tower edges, the palace's west end and the
# neighbour's tower edge 1.0-1.3 m east of where the lidar has them, from near, frontal and oblique panoramas alike.
AREA_POSES = False
POSE_SHIFT_A = 1.15
_ALIGN = json.loads((Path(__file__).resolve().parents[1] / JOB / "alignment.json").read_text())["refined_poses"]
POSES = {pid: {"centre": (np.asarray(v["centre"], float) + np.r_[POSE_SHIFT_A * FRAME.u, 0.0]).tolist(),
               "cam_from_world": v["cam_from_world"]} for pid, v in _ALIGN.items()}

# --- plan (lidar: tools.probe wall / grid) -------------------------------------------------------------------
BF = 22.12          # square facade (wall points peak at 22.07-22.12)
AE = -0.72          # east end: 3 cm inside the neighbour tower's west wall (lidar -0.75; 100200000322523917)
AT0, AT1 = 15.75, 23.75   # west tower
AW = 24.4           # west end of the front (the white building 100200000315444915 beyond)
BB = 8.1            # back wall of the central part (roof eave at b 7.8-8.0)
BT = 7.0            # back of the tower (outline)
RA0, RA1, RB0, RB1 = 20.5, 45.7, 0.0, 10.4    # rear wing
WA1, WB0 = 36.7, 19.1                         # low courtyard wing: a AW..WA1, b WB0..BF
PA0, PA1 = 0.5, 4.5                           # passage through the central part (street behind: a 1-4.7)
POA0, POA1, POB = -0.035, 5.2, 24.65          # porch: a extent (east end 3 cm off the neighbour's landing wall,
                                              # which that model draws at a = -0.065), front face (lidar 24.6-24.75)

SHEETS = {
    "N": {"left": (0.0, BF), "right": (AW, BF), "z1": 31.0},
}

SHOTS = [
    {"name": "close_porch", "eye": (12, 36, 14.5), "target": (4, 22, 17), "fov_deg": 60},
    {"name": "close_top", "eye": (8, 40, 16), "target": (14, 22, 25), "fov_deg": 55},
    {"name": "aerial_back", "eye": (30, -25, 50), "target": (25, 10, 22), "fov_deg": 55},
]

# Materials pass: photo patches each material should resemble (tools/swatches.py). (WALL, S0, S1, Z0, Z1)
SWATCHES = {
    "plaster": [("N", 7.6, 9.0, 14.2, 15.2), ("N", 15.8, 16.9, 13.0, 14.5), ("N", 17.0, 19.0, 26.0, 27.0),
                ("N", 11.0, 15.0, 22.0, 22.8)],
    "stone": [("N", 12.6, 12.85, 13.0, 15.5), ("N", 15.25, 15.5, 13.0, 15.5), ("N", 9.3, 9.45, 14.2, 15.4)],
    "door_wood": [("N", 13.2, 14.0, 12.6, 13.6)],
    "roof_tile": [("ROOF", 3.0, 12.0, 16.0, 20.0), ("ROOF", 27.0, 40.0, 1.0, 4.0), ("ROOF", 17.0, 22.0, 12.0, 18.0)],
}

# --- levels -------------------------------------------------------------------------------------------------
GROUND = 12.08      # square at the facade (lidar class 2); 11.7 in the street behind, 12.75 in the courtyard
G = 11.35           # walls start 0.3 m below the lowest adjacent ground
BAL, BAL_T, RAIL = 17.46, 0.2, 18.6           # balcony floor (lidar), slab, railing top (lidar)
LAND, LAND_RAIL = 17.3, 18.35                 # porch landing (lidar) and its balustrade top
PAR0, CREN, NOTCH, TIP = 22.38, 23.85, 24.8, 25.15     # central parapet: corbel course, crenels, merlons (lidar)
T_CORN, T_CREN, T_NOTCH, T_TIP = 27.05, 28.7, 29.8, 30.2   # tower cornice and merlons (lidar)
C_RIDGE, C_RB, SLOPE = 25.95, 15.0, 0.48      # central roof: ridge height, ridge line b, pitch (lidar)
T_EAVE, T_RIDGE = 26.0, 27.9                  # tower roof (gable across, ridge at a 19.75)
R_EAVE, R_RIDGE, R_RB = 25.85, 27.2, 5.2      # rear wing roof
W_EAST, W_WEST = 21.9, 19.3                   # low wing roof at a AW and WA1
ANNEX = 24.6        # eave of the strip west of the tower (sheet, corrected)
PASS_TOP = 16.3     # passage ceiling


def zc(z, tower=False):
    """Height read on the sheet -> true height. Anchors: foot (12.25 -> 12.08), balcony (18.0 -> 17.55), central
    crenels and merlon tips (24.55 -> 23.85, 25.7 -> 25.15); on the tower its crenels and tips (28.9 -> 28.7,
    30.45 -> 30.2)."""
    if tower and z > 25.7:
        return float(np.interp(z, [25.7, 28.9, 30.45, 32.0], [25.3, 28.7, 30.2, 31.75]))
    return float(np.interp(z, [12.25, 18.0, 24.55, 25.7], [12.08, 17.55, 23.85, 25.15]))


# --- facade, read off the N sheet (s = a; heights as read, through zc) ------------------------------------------
GF_WIN = [(6.38, 7.27), (9.47, 10.53), (17.4, 18.3), (20.25, 21.25)]   # ground floor arched windows (inside the frames)
GF_SILL, GF_CROWN = zc(13.9), zc(16.1)
DOOR = (12.9, 15.2)                                                     # main door, arched, stone surround
DOOR_CROWN = zc(16.4)
PN_WIN = [(8.15, 9.15), (9.4, 10.4), (11.65, 12.65), (13.1, 14.1), (14.55, 15.5), (16.8, 17.8), (18.1, 19.05)]
PN_CROWN = zc(20.55)
BALCONY = (7.75, 20.0)
CONSOLES = [7.95, 9.2, 10.5, 11.6, 12.9, 14.1, 15.5, 16.9, 17.9, 19.25]   # under the balcony (sheet)
LAND_DOOR = (1.3, 2.9)                                                   # door onto the landing
LUNETTE = (1.05, 3.1, zc(20.6), zc(22.4))                                # Gothic lunette over it, bust inside
NICHES = [(-0.65, 0.15), (3.95, 4.95), (6.5, 7.6), (19.7, 20.75)]        # arched niches with busts (the first
# kept 4 cm clear of the neighbour model's block face at a = -0.01, which stands in front of it)
NICHE_Z = (zc(20.9), zc(22.1))
C_MERLONS = [(-0.56 + 1.35 * k, -0.56 + 1.35 * k + 0.85) for k in range(12) if k != 5]   # k = 5: the statue
STATUE = (5.95, 7.2)
T_MERLONS = [(AT0, 16.69), (16.96, 18.03), (18.31, 19.56), (20.0, 20.94), (21.37, 21.78), (23.22, AT1)]
TURRET = (21.8, 23.2)
T_WIN = (19.85, 20.6, zc(23.7), zc(25.9, True))                         # Gothic window on the tower
# raised stone panels (s0, s1, z0, z1 as read on the sheet): reliefs, coats of arms, inscriptions
PLAQUES = [
    (1.3, 2.9, 22.9, 24.75), (5.75, 7.4, 21.7, 22.9), (0.8, 1.2, 22.0, 22.5), (5.3, 6.1, 20.75, 21.4),
    (5.25, 6.2, 19.1, 20.1), (3.7, 5.3, 21.75, 22.5),
    (8.0, 8.9, 15.6, 17.1), (11.1, 12.1, 15.5, 17.1), (16.1, 17.2, 15.4, 17.06), (18.9, 19.8, 15.3, 17.0),
    (21.2, 21.9, 16.4, 17.75), (21.3, 22.0, 18.4, 19.7),
    (11.6, 12.6, 21.05, 21.4), (13.1, 14.1, 21.05, 21.4),
    (17.5, 18.4, 24.9, 25.9), (17.5, 18.3, 23.3, 24.2), (19.0, 19.4, 25.4, 25.9), (21.0, 21.9, 23.6, 25.3),
    (18.85, 19.45, 22.4, 23.4), (21.95, 22.6, 23.3, 24.0),
]
BENCHES = [(5.8, 11.4), (18.45, 23.8)]
BENCH_TOP = 12.75

# --- generated textures -------------------------------------------------------------------------------------


def roof_tiles(base, n=256, rows=4, cols=6, seed=61):
    """Mediterranean canal tiles (coppi) for a 1 m tile: channels down the slope (v), rows overlapping."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:n, 0:n] / n
    u = (xx * cols) % 1.0
    v = (yy * rows) % 1.0
    col = np.floor(xx * cols).astype(int)
    row = np.floor(yy * rows).astype(int)
    h = 0.5 + 0.5 * np.cos((u - 0.5) * 2 * np.pi)            # round cap tiles over the joints
    h = h * (0.75 + 0.25 * v)                                   # each tile thickens towards its lower end
    tone = rng.uniform(0.92, 1.07, size=(rows, cols))[row, col]
    img = np.asarray(base, float)[None, None] * tone[..., None]
    img *= (0.88 + 0.12 * h)[..., None]
    img[(v > 0.95)] *= 0.85                                     # shadow line under each row
    img *= (1 + 0.05 * tx._periodic_noise(n, 1.4, seed + 1))[..., None]
    return tx._img(img, relief=0.03, height=np.clip(h, 0, 1))


def railing(n=256, bars=8):
    """Iron railing: top and bottom rails and vertical bars, transparent between (tile_u: one tile per metre)."""
    a = np.zeros((n, n, 4), np.uint8)
    a[..., :3] = (38, 38, 40)
    al = np.zeros((n, n))
    al[:10] = 255
    al[-8:] = 255
    al[int(n * 0.12):int(n * 0.12) + 4] = 255
    for k in range(bars):
        x = int((k + 0.5) * n / bars)
        al[:, max(0, x - 2):x + 2] = 255
    a[..., 3] = al.astype(np.uint8)
    return Image.fromarray(a, "RGBA")


def balusters(base=(214, 208, 192), n=128):
    """Stone balusters (vase profile), one per tile, transparent between (tile_u 0.24 m)."""
    a = np.zeros((n, n, 4), np.uint8)
    yy, xx = np.mgrid[0:n, 0:n]
    t = yy / n
    prof = 0.18 + 0.2 * np.exp(-((t - 0.62) / 0.16) ** 2) + 0.06 * np.exp(-((t - 0.2) / 0.05) ** 2)
    prof[(t < 0.06) | (t > 0.94)] = 0.42
    inside = np.abs(xx / n - 0.5) < prof
    shade = 0.8 + 0.2 * np.cos((xx / n - 0.5) / np.maximum(prof, 1e-3) * np.pi / 2).clip(0, 1)
    a[..., :3] = (np.asarray(base, float)[None, None] * shade[..., None]).clip(0, 255).astype(np.uint8)
    a[..., 3] = np.where(inside, 255, 0)
    return Image.fromarray(a, "RGBA")


def materials(B: Builder):
    praetorian_palace.materials(B, wall="plaster", trim="stone")
    tile = (178, 124, 104)   # orthophoto medians (174, 130, 128) with the blue haze taken out
    B.material("roof_tile", tile, uv="fit", texture=roof_tiles(tile), sem=("roof", "base", "stone"))
    B.material("door_wood", (70, 50, 38), rough=0.7, texture=tx.planks((70, 50, 38), boards=8, seed=64), tile=(1.2, 1.2),
               sem=("door", "object", "wood"))
    B.material("wood", (82, 58, 40), rough=0.8, texture=tx.planks((82, 58, 40), boards=16, seed=65), tile=(2.0, 2.0),
               sem=("soffit", "base", "wood"))
    B.material("frame", (92, 64, 44), rough=0.6, sem=("metal", "object", "wood"))
    B.material("glass", (44, 48, 52), rough=0.12, metal=0.4, texture=tx.glass_dark(), uv="fit")   # less blue: old panes, rooms behind
    B.material("iron", (38, 38, 40), rough=0.5, metal=0.6, texture=railing(), uv="tile_u", tile=(1.0, 1),
               sem=("ironwork", "object", "metal"))
    B.material("iron_solid", (38, 38, 40), rough=0.5, metal=0.6, sem=("ironwork", "object", "metal"))
    B.material("baluster", (214, 208, 192), texture=balusters(), uv="tile_u", tile=(0.24, 1), sem=("plaster", "object", "stone"))
    B.material("dark", (26, 26, 28), sem=("other", "object", "metal"))
    B.material("bronze", (70, 58, 40), rough=0.4, metal=0.7, sem=("metal", "object", "metal"))
    B.material("plant", (186, 188, 186), rough=0.5, metal=0.3, sem=("metal", "object", "metal"))


# --- helpers ------------------------------------------------------------------------------------------------
UP = np.array([0.0, 0.0, 1.0])


def arc_pts(s0, s1, zs, zt, nseg=10):
    """Arch outline from the left springing over the top to the right one: round if zt - zs equals the half width,
    pointed (two arcs meeting at zt) if higher."""
    h = (s1 - s0) / 2
    H = zt - zs
    if abs(H - h) < 1e-6:
        ts = np.linspace(math.pi, 0, nseg + 1)
        return [((s0 + s1) / 2 + h * math.cos(t), zs + h * math.sin(t)) for t in ts]
    R = (h * h + H * H) / (2 * h)
    half = nseg // 2
    t_top = math.atan2(H, h - R)          # left arc centred at (s0 + R, zs)
    out = [(s0 + R + R * math.cos(t), zs + R * math.sin(t)) for t in np.linspace(math.pi, t_top, half + 1)]
    out += [(s1 - R + R * math.cos(t), zs + R * math.sin(t)) for t in np.linspace(math.pi - t_top, 0, half + 1)[1:]]
    return out


def _tri(B, mat, pts, out):
    B.poly3_out(mat, pts, out)


def _inward(w: Wall, a, b):
    """Direction from an arch segment a -> b (left to right over the top) into the opening."""
    ds, dz = b[0] - a[0], b[1] - a[1]
    return dz * w.d - ds * UP


def outer_arc(s0, s1, zs, zt, width, nseg=10):
    """Outer edge of a stone frame `width` wide around the arch s0..s1 (springing zs, crown zt)."""
    round_ = abs((zt - zs) - (s1 - s0) / 2) < 1e-6
    return arc_pts(s0 - width, s1 + width, zs, zt + width if round_ else zt + width * 1.1, nseg)


def arched(w: Wall, s0, s1, z0, zs, zt, depth, reveal_mat="stone", back=None, nseg=10, register=True, kind="window",
           open_through=False, sill_mat=None, frame=None):
    """Arched opening (window, door, niche or open arch) s0..s1 from z0, springing zs, crown zt, `depth` deep.

    Cuts a rectangular hole into w (filled again above the arch), draws the reveal and either a back face of
    material `back` (glass, wood, plaster for a niche) or, with open_through, the wall's inner face instead.
    frame = (width, sill): a stone frame (surround()) will cover the wall that far around the opening, so the
    hole is cut that much larger and the wall filled only outside the frame's outer arc."""
    B = w.b
    arc = arc_pts(s0, s1, zs, zt, nseg)
    if register:
        w._opening(kind, s0, s1, z0, zt, 0.0)
    if frame:
        fw, fsill = frame
        fill = outer_arc(s0, s1, zs, zt, fw, nseg)
        h0, h1, ht = s0 - fw, s1 + fw, fill[len(fill) // 2][1]
        w.holes.append((h0, h1, z0 - (0.12 if fsill else 0.0), ht))
    else:
        fill, h0, h1, ht = arc, s0, s1, zt
        w.holes.append((s0, s1, z0, zt))
    half = len(fill) // 2
    faces = [(0.0, w.n)] + ([(depth, -w.n)] if open_through else [])
    for d, out in faces:
        for corner, part in (((h0, ht), fill[: half + 1]), ((h1, ht), fill[half:])):
            for (sa, za), (sb, zb) in zip(part[:-1], part[1:]):
                _tri(B, w.mat, [w.pt(*corner, d), w.pt(sa, za, d), w.pt(sb, zb, d)], out)
    if zs > z0:
        w.side(reveal_mat, s0, 0.0, depth, z0, zs, face=1)
        w.side(reveal_mat, s1, 0.0, depth, z0, zs, face=-1)
    if not open_through:
        w.hquad(sill_mat or reveal_mat, s0, s1, 0.0, depth, z0, face=1)
    for a, b in zip(arc[:-1], arc[1:]):
        B.poly3_out(reveal_mat, [w.pt(*a, 0), w.pt(*b, 0), w.pt(*b, depth), w.pt(*a, depth)], _inward(w, a, b))
    if back and not open_through:
        uv = lambda s, z: [(s - s0) / (s1 - s0), (z - z0) / (zt - z0)]
        if zs > z0:
            P = [w.pt(s0, z0, depth), w.pt(s1, z0, depth), w.pt(s1, zs, depth), w.pt(s0, zs, depth)]
            B.poly3(back, np.asarray(P), [uv(s0, z0), uv(s1, z0), uv(s1, zs), uv(s0, zs)])
        sc = (s0 + s1) / 2
        for (sa, za), (sb, zb) in zip(arc[:-1], arc[1:]):
            pts = [w.pt(sc, zs, depth), w.pt(sa, za, depth), w.pt(sb, zb, depth)]
            uvs = [uv(sc, zs), uv(sa, za), uv(sb, zb)]
            if np.dot(np.cross(pts[1] - pts[0], pts[2] - pts[0]), w.n) < 0:
                pts, uvs = pts[::-1], uvs[::-1]
            B.poly3(back, np.asarray(pts), uvs)
    return arc


def surround(w: Wall, s0, s1, z0, zs, zt, width, proud=0.04, mat="stone", nseg=10, sill=True):
    """Stone frame `proud` in front of the wall around an arched opening: jambs, arch ring, edge faces, sill."""
    B = w.b
    d = -proud
    inner = arc_pts(s0, s1, zs, zt, nseg)
    outer = outer_arc(s0, s1, zs, zt, width, nseg)
    zb = z0 - (0.12 if sill else 0.0)
    w.rect(mat, s0 - width, s0, zb, zs, d, face=1)
    w.rect(mat, s1, s1 + width, zb, zs, d, face=1)
    for (a, b), (c, e) in zip(zip(inner[:-1], inner[1:]), zip(outer[:-1], outer[1:])):
        B.poly3_out(mat, [w.pt(*a, d), w.pt(*b, d), w.pt(*e, d), w.pt(*c, d)], w.n)
    w.side(mat, s0 - width, d, 0.0, zb, zs, face=-1)
    w.side(mat, s1 + width, d, 0.0, zb, zs, face=1)
    for a, b in zip(outer[:-1], outer[1:]):
        B.poly3_out(mat, [w.pt(*a, d), w.pt(*b, d), w.pt(*b, 0), w.pt(*a, 0)], -_inward(w, a, b))
    w.side(mat, s0, d, 0.0, z0, zs, face=1)
    w.side(mat, s1, d, 0.0, z0, zs, face=-1)
    for a, b in zip(inner[:-1], inner[1:]):
        B.poly3_out(mat, [w.pt(*a, d), w.pt(*b, d), w.pt(*b, 0), w.pt(*a, 0)], _inward(w, a, b))
    if sill:
        w.box(mat, s0 - width - 0.04, s1 + width + 0.04, zb - 0.08, zb, -proud - 0.06, 0.0, faces="ftuLR")
        w.hquad(mat, s0, s1, -proud, 0.0, z0, face=1)
        w.rect(mat, s0, s1, zb, z0, d, face=1)


def plaque(w: Wall, s0, s1, z0, z1, proud=0.04, mat="relief"):
    w.box(mat, s0, s1, z0, z1, -proud, 0.0, faces="ftuLR")


def merlon(w: Wall, s0, s1, zb, zn, zt, d0, d1, mat="plaster", cap="stone", sides="LR"):
    """Swallow-tail merlon: two horns with a V notch between them, from the crenel top zb."""
    B = w.b
    sm = (s0 + s1) / 2
    for d, out in ((d0, w.n), (d1, -w.n)):   # poly3 orders polygons of more than four points itself: split them
        _tri(B, mat, [w.pt(s0, zb, d), w.pt(s1, zb, d), w.pt(s1, zn, d), w.pt(s0, zn, d)], out)
        _tri(B, mat, [w.pt(s0, zn, d), w.pt(sm, zn, d), w.pt(s0, zt, d)], out)
        _tri(B, mat, [w.pt(sm, zn, d), w.pt(s1, zn, d), w.pt(s1, zt, d)], out)
    if "L" in sides:
        w.side(mat, s0, d0, d1, zb, zt, face=-1)
    if "R" in sides:
        w.side(mat, s1, d0, d1, zb, zt, face=1)
    for (sa, za), (sb, zb2) in (((s0, zt), (sm, zn)), ((sm, zn), (s1, zt))):
        up = -(zb2 - za) * w.d + (sb - sa) * UP
        B.poly3_out(cap, [w.pt(sa, za, d0), w.pt(sb, zb2, d0), w.pt(sb, zb2, d1), w.pt(sa, za, d1)], up)


def gable_roof_b(B, a0, a1, b0, b1, z_eave, z_ridge, over=0.25, mat="roof_tile"):
    """Gable roof whose ridge runs along b (at the middle of a0..a1): two slopes with soffits under the overhang."""
    am = (a0 + a1) / 2
    architecture.ridge(B, mat, (am,b0,z_ridge-0.045), (am,b1,z_ridge-0.045))
    k = (z_ridge - z_eave) / (am - a0)
    ze = z_eave - k * over
    for ae, sgn in ((a0 - over, 1), (a1 + over, -1)):
        P = B.W([[ae, b0, ze], [ae, b1, ze], [am, b1, z_ridge], [am, b0, z_ridge]])
        L = abs(am - ae) / math.cos(math.atan(k))
        out = np.r_[B.frame.u * (-sgn), 0] + UP
        B.poly3_out(mat, P, out, uvs=[[b0, 0], [b1, 0], [b1, L], [b0, L]])
        t = 0.12
        under = B.W([[ae, b0, ze - t], [ae, b1, ze - t], [ae + sgn * over, b1, z_eave - t], [ae + sgn * over, b0, z_eave - t]])
        B.poly3_out("wood", under, -out)
        B.poly3_out("wood", B.W([[ae, b0, ze - t], [ae, b1, ze - t], [ae, b1, ze], [ae, b0, ze]]), np.r_[B.frame.u * (-sgn), 0])


def gable_roof_a(B, a0, a1, b0, b1, z_eave0, z_eave1, z_ridge, b_ridge, over=0.25, mat="roof_tile", ends=(True, True)):
    """Gable roof whose ridge runs along a at b_ridge: slopes to the eaves at b0 (z_eave0) and b1 (z_eave1)."""
    architecture.ridge(B, mat, (a0,b_ridge,z_ridge-0.045), (a1,b_ridge,z_ridge-0.045))
    for be, ze_, sgn in ((b0, z_eave0, 1), (b1, z_eave1, -1)):
        k = (z_ridge - ze_) / abs(b_ridge - be)
        bo = be - sgn * over
        zo = ze_ - k * over
        P = B.W([[a0, bo, zo], [a1, bo, zo], [a1, b_ridge, z_ridge], [a0, b_ridge, z_ridge]])
        L = abs(b_ridge - bo) / math.cos(math.atan(k))
        out = np.r_[B.frame.v * (-sgn), 0] + UP
        B.poly3_out(mat, P, out, uvs=[[a0, 0], [a1, 0], [a1, L], [a0, L]])
        if over > 0:
            t = 0.12
            under = B.W([[a0, bo, zo - t], [a1, bo, zo - t], [a1, be, ze_ - t], [a0, be, ze_ - t]])
            B.poly3_out("wood", under, -out)
            B.poly3_out("wood", B.W([[a0, bo, zo - t], [a1, bo, zo - t], [a1, bo, zo], [a0, bo, zo]]), np.r_[B.frame.v * (-sgn), 0])
    for a, out, on in ((a0, -B.frame.u, ends[0]), (a1, B.frame.u, ends[1])):
        if on:
            P = B.W([[a, b0, z_eave0], [a, b1, z_eave1], [a, b_ridge, z_ridge]])
            B.poly3_out("plaster", P, np.r_[out, 0])


def tile_quad(B, abz, along="a"):
    """A roof quad (a, b, z corners) in roof_tile, facing up, with tile UVs in metres (rows run along `along`)."""
    P = B.W(np.asarray(abz, float))
    uv = [[p[0], p[1]] if along == "a" else [p[1], p[0]] for p in abz]
    if np.cross(P[1] - P[0], P[2] - P[0])[2] < 0:
        P, uv = P[::-1], uv[::-1]
    B.poly3("roof_tile", P, uv)


def window_rows(w: Wall, s0, s1, rows, width=0.9, pitch=3.0, kind="glass"):
    """INFERRED: plain rectangular windows with stone sills, evenly over s0..s1 on the given (sill, head) rows."""
    n = int((s1 - s0) // pitch)
    if n < 1:
        return
    m = (s1 - s0 - n * pitch) / 2
    for z0, z1 in rows:
        for i in range(n):
            c = s0 + m + (i + 0.5) * pitch
            w.window(c - width / 2, c + width / 2, z0, z1, kind=kind, panes=2, reveal=0.2)
            w.box("stone", c - width / 2 - 0.05, c + width / 2 + 0.05, z0 - 0.08, z0, -0.05, 0.0, faces="ftuLR")


def wall_facing(B: Builder, p, q, inside_ab, name):
    """A Wall between p and q whose outward side is away from inside_ab (left/right picked automatically)."""
    w = Wall(B, p, q, name)
    if np.dot(B.W([*inside_ab, 0.0]) - w.pt(w.length / 2, 0.0), w.n) > 0:
        w = Wall(B, q, p, name)
    return w


def bust(w: Wall, s, z, depth):
    """Simplified bust in a niche: socle, shoulders and head."""
    w.box("stone", s - 0.14, s + 0.14, z, z + 0.12, depth - 0.25, depth - 0.02, faces="ftLR")
    w.box("stone", s - 0.2, s + 0.2, z + 0.12, z + 0.38, depth - 0.24, depth - 0.04, faces="ftLR")
    w.box("stone", s - 0.09, s + 0.09, z + 0.38, z + 0.62, depth - 0.2, depth - 0.06, faces="ftLR")


def statue(w: Wall, s, z, d):
    """Simplified statue on the parapet (about 1.6 m): robe, torso and head as tapered octagons."""
    B = w.b
    ca, cb = B.frame.to_frame(w.pt(s, 0.0, d)[None])[0][:2]
    ring = lambda r, zz: [[ca + r * math.cos(k * math.pi / 4), cb + r * math.sin(k * math.pi / 4), zz] for k in range(8)]
    for z0, z1, r0, r1 in ((z, z + 0.9, 0.32, 0.24), (z + 0.9, z + 1.35, 0.24, 0.2), (z + 1.35, z + 1.6, 0.11, 0.1)):
        lo, hi = ring(r0, z0), ring(r1, z1)
        mid = B.W([[ca, cb, (z0 + z1) / 2]])[0]
        for k in range(8):
            j = (k + 1) % 8
            P = B.W([lo[k], lo[j], hi[j], hi[k]])
            B.poly3_out("stone", P, P.mean(0) - mid)
        B.flat("stone", [(p[0], p[1]) for p in hi], z1, up=True)


# --- the building -----------------------------------------------------------------------------------------------


def square_front(B: Builder):
    w = Wall(B, (0.0, BF), (AW, BF), "N")
    w.check_outward((10, 15))

    # ground floor: arched windows and the main door in stone surrounds
    for s0, s1 in GF_WIN:
        r = (s1 - s0) / 2
        zs = GF_CROWN - r
        arched(w, s0, s1, GF_SILL, zs, GF_CROWN, 0.3, back="glass_curtain" if s0 < 12 else "glass", frame=(0.17, True))
        surround(w, s0, s1, GF_SILL, zs, GF_CROWN, 0.17)
        w.rect("frame", (s0 + s1) / 2 - 0.03, (s0 + s1) / 2 + 0.03, GF_SILL, zs, 0.28)
        w.rect("frame", s0, s1, zs - 0.03, zs + 0.03, 0.28)
    s0, s1 = DOOR
    r = (s1 - s0) / 2
    zs = DOOR_CROWN - r
    arched(w, s0, s1, GROUND, zs, DOOR_CROWN, 0.35, back="glass", kind="door", sill_mat="stone", frame=(0.22, False))
    surround(w, s0, s1, GROUND, zs, DOOR_CROWN, 0.22, proud=0.06, sill=False)
    w.rect("door_wood", s0, s1, GROUND, zs, 0.33)                 # the door leaves; the arched head is a fanlight
    w.rect("door_wood", s0, s1, zs, zs + 0.1, 0.33)
    w.rect("frame", (s0 + s1) / 2 - 0.02, (s0 + s1) / 2 + 0.02, GROUND, zs, 0.32)

    # stone benches along the foot
    for b0, b1 in BENCHES:
        w.box("stone", b0, b1, BENCH_TOP - 0.12, BENCH_TOP, -0.45, 0.0, faces="ftuLR")
        w.box("stone", b0 + 0.1, b1 - 0.1, G, BENCH_TOP - 0.12, -0.35, 0.0, faces="fLR")

    # balcony on consoles, iron railing
    a0, a1 = BALCONY
    dep = 1.1
    w.box("stone", a0, a1, BAL - BAL_T, BAL, -dep, 0.0, faces="ftuLR")
    zl = BAL - BAL_T
    for c in CONSOLES:
        B.poly3_out("stone", [w.pt(c - 0.1, zl, -0.9), w.pt(c - 0.1, zl, 0.0), w.pt(c - 0.1, BAL - 0.75, 0.0)], -w.d)
        B.poly3_out("stone", [w.pt(c + 0.1, zl, -0.9), w.pt(c + 0.1, zl, 0.0), w.pt(c + 0.1, BAL - 0.75, 0.0)], w.d)
        B.poly3_out("stone", [w.pt(c - 0.1, zl, -0.9), w.pt(c + 0.1, zl, -0.9), w.pt(c + 0.1, BAL - 0.75, 0.0),
                              w.pt(c - 0.1, BAL - 0.75, 0.0)], w.n - UP)
    w.rect("iron", a0 + 0.04, a1 - 0.04, BAL, RAIL, -dep + 0.04)
    w.side("iron", a0 + 0.04, -dep + 0.04, -0.02, BAL, RAIL)
    w.side("iron", a1 - 0.04, -dep + 0.04, -0.02, BAL, RAIL)
    w.box("iron_solid", a0 + 0.02, a1 - 0.02, RAIL, RAIL + 0.04, -dep + 0.02, -dep + 0.08)

    # piano nobile: round-arched French windows onto the balcony, stone frames
    for s0, s1 in PN_WIN:
        r = (s1 - s0) / 2
        zs = PN_CROWN - r
        arched(w, s0, s1, BAL, zs, PN_CROWN, 0.28, back="glass", frame=(0.12, False))
        surround(w, s0, s1, BAL, zs, PN_CROWN, 0.12, proud=0.03, sill=False)
        w.rect("frame", (s0 + s1) / 2 - 0.03, (s0 + s1) / 2 + 0.03, BAL, zs, 0.26)
        w.rect("frame", s0, s1, zs - 0.03, zs + 0.03, 0.26)
        w.rect("frame", s0, s1, BAL + 0.9, BAL + 0.95, 0.26)

    # landing door with its Gothic lunette (bust inside)
    s0, s1 = LAND_DOOR
    zd = zc(20.5)
    w.window(s0, s1, LAND, zd, kind="door_wood", panes=2, reveal=0.25)
    w.box("stone", s0 - 0.15, s1 + 0.15, zd, zd + 0.12, -0.06, 0.0, faces="ftuLR")
    w.rect("stone", s0 - 0.15, s0, LAND, zd, -0.04, face=1)
    w.rect("stone", s1, s1 + 0.15, LAND, zd, -0.04, face=1)
    w.side("stone", s0 - 0.15, -0.04, 0.0, LAND, zd, face=-1)
    w.side("stone", s1 + 0.15, -0.04, 0.0, LAND, zd, face=1)
    w.side("stone", s0, -0.04, 0.0, LAND, zd, face=1)
    w.side("stone", s1, -0.04, 0.0, LAND, zd, face=-1)
    l0, l1, lz0, lz1 = LUNETTE
    lzs = lz0 + 0.45
    arched(w, l0, l1, lz0, lzs, lz1, 0.25, back="plaster", register=False, frame=(0.1, False))
    surround(w, l0, l1, lz0, lzs, lz1, 0.1, proud=0.04, sill=False)
    bust(w, (l0 + l1) / 2, lz0, 0.25)

    # niches with busts
    for s0, s1 in NICHES:
        r = (s1 - s0) / 2
        z0, z1 = NICHE_Z
        arched(w, s0, s1, z0, z1 - r, z1, 0.22, back="plaster", register=False)
        w.box("stone", s0 - 0.08, s1 + 0.08, z0 - 0.12, z0, -0.1, 0.0, faces="ftuLR")
        bust(w, (s0 + s1) / 2, z0, 0.22)

    # raised panels: reliefs, coats of arms, inscriptions
    for s0, s1, z0, z1 in PLAQUES:
        t = s0 > AT0 - 0.1
        plaque(w, s0, s1, zc(z0, t), zc(z1, t))

    # tower: Gothic window
    s0, s1, z0, z1 = T_WIN
    arched(w, s0, s1, z0, z1 - 0.55, z1, 0.25, back="glass_curtain", frame=(0.1, True))
    surround(w, s0, s1, z0, z1 - 0.55, z1, 0.1, proud=0.04)
    w.rect("frame", s0, s1, z1 - 0.58, z1 - 0.52, 0.23)

    # the passage opening behind the porch (its walls in passage())
    w.holes.append((PA0, PA1, G, PASS_TOP))

    # wall surfaces (the openings above cut out)
    w.panel("plaster", AE, AT0, G, PAR0)
    w.panel("plaster", AT0, AT1, G, T_CREN)
    w.panel("plaster", AT1, AW, G, ANNEX)

    # central parapet: corbelled out 0.28 m, swallow-tail merlons, the statue on its pedestal
    d0, d1 = -0.28, 0.37
    w.box("plaster", AE, AT0, PAR0, CREN, d0, d1, faces="ftL")
    w.side("plaster", AT0, d0, 0.0, PAR0, CREN, face=1)
    w.rect("plaster", AE, AT0, 22.75, CREN, d1, face=-1)
    w.hquad("stone", AE, AT0, d0, 0.0, PAR0, face=-1)
    for k in range(int((AT0 - AE) / 0.36)):
        s = AE + 0.12 + k * 0.36
        w.box("stone", s, s + 0.12, PAR0 - 0.16, PAR0, -0.2, 0.0, faces="fuLR")
    for s0, s1 in C_MERLONS:
        s0, s1 = max(s0, -0.53), min(s1, AT0 - 0.02)   # 3 cm off the neighbour tower's west face (a = -0.56 in its model)
        if s1 - s0 > 0.2:
            merlon(w, s0, s1, CREN, NOTCH, TIP, d0, d1, sides="LR")
    s0, s1 = STATUE
    w.box("stone", s0, s1, CREN, CREN + 0.35, d0 - 0.05, d1, faces="fbtLR")
    statue(w, (s0 + s1) / 2, CREN + 0.35, (d0 + d1) / 2)

    # tower: cornice on corbels, swallow-tail merlons, the bell turret
    w.box("stone", AT0 - 0.25, AT1 + 0.25, T_CORN - 0.3, T_CORN, -0.25, 0.0, faces="ftuLR")
    for k in range(int((AT1 - AT0) / 0.36)):
        s = AT0 + 0.12 + k * 0.36
        w.box("stone", s, s + 0.12, T_CORN - 0.45, T_CORN - 0.3, -0.18, 0.0, faces="fuLR")
    td = 0.57
    w.rect("plaster", AT0, AT1, T_EAVE - 0.3, T_CREN, td, face=-1)
    w.hquad("plaster", AT0, AT1, 0.0, td, T_CREN, face=1)
    w.side("plaster", AT0, 0.0, td, T_EAVE, T_CREN, face=-1)
    w.side("plaster", AT1, 0.0, td, ANNEX, T_CREN, face=1)
    for s0, s1 in T_MERLONS:
        merlon(w, s0, s1, T_CREN, T_NOTCH, T_TIP, 0.0, td, sides=("L" if s0 > AT0 else "") + ("R" if s1 < AT1 else ""))
    s0, s1 = TURRET
    td2 = 1.2
    tz1, tz2 = zc(29.9, True), zc(31.0, True)
    w.box("plaster", s0, s1, T_EAVE, T_CREN, td, td2, faces="bLR")
    tur = Wall(B, (s0, BF), (s1, BF), "turret")
    bz0, bz1 = zc(28.8, True), zc(29.75, True)
    arched(tur, 0.45, 0.95, bz0, bz1 - 0.25, bz1, 0.6, back="dark", register=False, reveal_mat="plaster")
    tur.panel("plaster", 0.0, s1 - s0, T_CREN, tz1)
    w.rect("plaster", s0, s1, T_CREN, tz1, td2, face=-1)
    w.side("plaster", s0, 0.0, td2, T_CREN, tz1, face=-1)
    w.side("plaster", s1, 0.0, td2, T_CREN, tz1, face=1)
    w.box("bronze", s0 + 0.55, s1 - 0.55, bz0 + 0.15, bz1 - 0.25, 0.25, 0.5)
    sm = (s0 + s1) / 2
    for d, out in ((0.0, w.n), (td2, -w.n)):
        _tri(B, "plaster", [w.pt(s0, tz1, d), w.pt(s1, tz1, d), w.pt(sm, tz2, d)], out)
    zA = tz1 - 0.05 * (tz2 - tz1) / (sm - s0)
    for sa in (s0 - 0.05, s1 + 0.05):
        P = [w.pt(sa, zA, -0.05), w.pt(sm, tz2, -0.05), w.pt(sm, tz2, td2 + 0.05), w.pt(sa, zA, td2 + 0.05)]
        out = UP + (w.d if sa > sm else -w.d)
        B.poly3_out("roof_tile", P, out, uvs=[[0, 0], [1, 0], [1, 1.2], [0, 1.2]])
        B.poly3_out("stone", [p - 0.06 * UP for p in P], -out)

    # strip west of the tower: its eave
    w.box("stone", AT1, AW + 0.05, ANNEX - 0.15, ANNEX, -0.2, 0.0, faces="ftuR")
    return w


def porch(B: Builder):
    """The porch in front of the passage: round arch on piers, side arches, landing with a stone balustrade."""
    th = 0.5
    soff = LAND - 0.35
    f = Wall(B, (POA0, POB), (POA1, POB), "porch")
    f.check_outward((2, 23))
    o0, o1 = 0.45 - POA0, 4.6 - POA0          # the arch's east pier stands against the neighbour's landing
    r = (o1 - o0) / 2
    arched(f, o0, o1, G, 14.3, 14.3 + r, th, reveal_mat="plaster", open_through=True, register=False, nseg=14)
    f.panel("plaster", 0.0, f.length, G, LAND)
    fi = Wall(B, (POA1, POB - th), (POA0, POB - th), "porch_in")
    fi.panel("plaster", 0.0, fi.length, G, soff, holes=[(f.length - o1, f.length - o0, G, 14.3 + r)])
    # east side: a plain wall 3 cm off the neighbour's landing wall (its stair side is the neighbour's)
    # (from b 22.33: north of the neighbour model's block face at a = -0.01, which runs to b 22.3)
    ea = wall_facing(B, (POA0, 22.33), (POA0, POB), (2, 23), "porch_side_e")
    ea.panel("plaster", 0.0, ea.length, G, LAND)
    ei = wall_facing(B, (POA0 + th, 22.33), (POA0 + th, POB - th), (POA0, 23), "porch_side_e_in")
    ei.panel("plaster", 0.0, ei.length, G, soff)
    for a in (POA1,):
        s = wall_facing(B, (a, BF), (a, POB), (2, 23), "porch_side")
        L = s.length
        b_at0 = B.frame.to_frame(s.pt(0, 0)[None])[0][1]
        sb = lambda b: abs(b - b_at0)
        lo, hi = sorted((sb(BF + 0.2), sb(POB - th - 0.02)))   # wide side arch (photo: nearly the porch's depth)
        rr = (hi - lo) / 2
        arched(s, lo, hi, G, 15.3, 15.3 + rr, th, reveal_mat="plaster", open_through=True, register=False)
        s.panel("plaster", 0.0, L, G, LAND)
        si = wall_facing(B, (a + (th if a == POA0 else -th), BF), (a + (th if a == POA0 else -th), POB - th), (a, 23), "porch_side_in")
        b_i0 = B.frame.to_frame(si.pt(0, 0)[None])[0][1]
        si_b = lambda b: abs(b - b_i0)
        lo2, hi2 = sorted((si_b(BF + 0.2), si_b(POB - th - 0.02)))
        si.panel("plaster", 0.0, si.length, G, soff, holes=[(lo2, hi2, G, 15.3 + rr)])
    B.flat("plaster", [(POA0 + th, BF), (POA1 - th, BF), (POA1 - th, POB - th), (POA0 + th, POB - th)], soff, up=False)
    B.flat("stone", [(POA0, BF), (POA1, BF), (POA1, POB), (POA0, POB)], LAND, up=True)
    fb = Wall(B, (POA0, POB), (POA1, POB), "porch_bal")
    fb.box("stone", 0.0, fb.length, LAND, LAND + 0.15, 0.0, 0.3, faces="fbtLR")
    fb.box("stone", 0.0, fb.length, LAND_RAIL - 0.12, LAND_RAIL, -0.03, 0.33, faces="fbtuLR")
    fb.rect("baluster", 0.05, fb.length - 0.05, LAND + 0.15, LAND_RAIL - 0.12, 0.15)
    sb_ = wall_facing(B, (POA1, BF), (POA1, POB - 0.33), (2, 23), "porch_bal_w")
    sb_.box("stone", 0.0, sb_.length, LAND, LAND + 0.15, 0.0, 0.3, faces="fbt")
    sb_.box("stone", 0.0, sb_.length, LAND_RAIL - 0.12, LAND_RAIL, -0.03, 0.33, faces="fbtu")
    sb_.rect("baluster", 0.0, sb_.length, LAND + 0.15, LAND_RAIL - 0.12, 0.15)


def passage(B: Builder):
    """The passage through the central part (a PA0..PA1, b BB..BF): side walls, beamed ceiling. INFERRED inside."""
    for a, inside in ((PA1, (PA0, 15)), (PA0, (PA1, 15))):
        w = wall_facing(B, (a, BB), (a, BF), (2 * a - inside[0], 15), "pass")   # faces into the passage
        w.panel("plaster", 0.0, w.length, G, PASS_TOP)
    B.flat("wood", [(PA0, BB), (PA1, BB), (PA1, BF), (PA0, BF)], PASS_TOP, up=False)


def central_back_and_roof(B: Builder):
    k = wall_facing(B, (AT0, BB), (AE + 0.03, BB), (5, 15), "back")
    a_at0 = B.frame.to_frame(k.pt(0, 0)[None])[0][0]
    sa = lambda a: abs(a - a_at0)
    k.holes.append((*sorted((sa(PA1), sa(PA0))), G, PASS_TOP))     # passage exit into Cevljarska ulica
    lo, hi = sorted((sa(15.0), sa(5.5)))
    window_rows(k, lo, hi, [(18.3, 20.0)], pitch=3.0)               # INFERRED
    z_back = C_RIDGE - SLOPE * (C_RB - BB)
    k.panel("plaster", 0.0, k.length, G, z_back)
    pe = wall_facing(B, (AE + 0.03, BB), (AE + 0.03, BF - 0.37), (5, 15), "party_e")   # hidden by the neighbour's tower
    pe.panel("plaster", 0.0, pe.length, G, z_back)
    zf = C_RIDGE - SLOPE * (BF - 0.37 - C_RB)
    B.poly3_out("plaster", B.W([[AE + 0.03, BB, z_back], [AE + 0.03, C_RB, C_RIDGE], [AE + 0.03, BF - 0.37, zf],
                                [AE + 0.03, BF - 0.37, z_back]]), np.r_[-B.frame.u, 0])
    gable_roof_a(B, AE + 0.03, AT0, BB, BF - 0.37, z_back, zf, C_RIDGE, C_RB, over=0.25, ends=(False, False))
    B.box_ab("plant", 12.75, 15.25, 9.25, 11.25, 23.0, 25.9)   # AC unit (orthophoto: white box, six fans; lidar 25.9)


def tower_body(B: Builder):
    """Tower walls above the central roof and behind the front, its roof, the back gable, the annex."""
    e = wall_facing(B, (AT0, BT), (AT0, BF), (AT0 + 1, 15), "tower_e")
    b_e0 = B.frame.to_frame(e.pt(0, 0)[None])[0][1]
    sb = lambda b: abs(b - b_e0)
    e.panel("plaster", *sorted((sb(BT), sb(BF - 0.4))), 22.3, T_EAVE)
    e.panel("plaster", *sorted((sb(BF - 0.4), sb(BF))), CREN + 0.01, T_EAVE)
    w = wall_facing(B, (AT1, BT), (AT1, BF), (AT1 - 1, 15), "tower_w")
    b_w0 = B.frame.to_frame(w.pt(0, 0)[None])[0][1]
    sw = lambda b: abs(b - b_w0)
    w.panel("plaster", *sorted((sw(BT), sw(BF - 0.57))), ANNEX, T_EAVE)
    # annex (a AT1..AW, b RB1..BF): west face on the courtyard and above the low wing
    x = wall_facing(B, (AW, BF), (AW, RB1), (20, 15), "annex_w")
    b_x0 = B.frame.to_frame(x.pt(0, 0)[None])[0][1]
    sx = lambda b: abs(b - b_x0)
    c0, c1 = sorted((sx(WB0), sx(RB1)))
    window_rows(x, c0 + 0.5, c1 - 0.5, [(14.0, 15.8), (18.3, 20.2), (21.6, 23.2)], pitch=2.8)   # INFERRED
    x.panel("plaster", *sorted((sx(WB0), sx(BF))), W_EAST, ANNEX)
    x.panel("plaster", c0, c1, G, ANNEX)
    tile_quad(B, [(AT1, RB1, ANNEX + 0.25), (AW + 0.05, RB1, ANNEX + 0.02), (AW + 0.05, BF - 0.2, ANNEX + 0.02),
                  (AT1, BF - 0.2, ANNEX + 0.25)], along="b")
    gable_roof_b(B, AT0, AT1, BT, BF - 0.57, T_EAVE, T_RIDGE, over=0.2)
    bk = wall_facing(B, (AT0, BT), (AT1, BT), (19, 15), "tower_back")
    bk.panel("plaster", 0.0, bk.length, 22.3, T_EAVE)
    B.poly3_out("plaster", B.W([[AT0, BT, T_EAVE], [AT1, BT, T_EAVE], [(AT0 + AT1) / 2, BT, T_RIDGE]]), np.r_[-B.frame.v, 0])


def rear_wing(B: Builder):
    """INFERRED walls and windows; roof from the lidar (ridge along a at b 5.2)."""
    n = wall_facing(B, (AW, RB1), (RA1, RB1), (30, 5), "rear_n")       # courtyard face
    window_rows(n, 0.5, n.length - 0.5, [(14.0, 15.9), (18.3, 20.2), (21.6, 23.3)], pitch=3.2)
    n.panel("plaster", 0.0, n.length, G, R_EAVE)
    s = wall_facing(B, (RA1, RB0), (RA0, RB0), (30, 5), "rear_s")      # south face above the lower neighbours
    window_rows(s, 0.5, s.length - 0.5, [(21.6, 23.3)], pitch=3.2)
    s.panel("plaster", 0.0, s.length, G, R_EAVE)
    wv = wall_facing(B, (RA1 - 0.03, RB1), (RA1 - 0.03, RB0), (30, 5), "rear_w")   # against the taller neighbour
    wv.panel("plaster", 0.0, wv.length, G, R_EAVE)
    ev = wall_facing(B, (RA0, RB0), (RA0, BT), (30, 5), "rear_e")
    ev.panel("plaster", 0.0, ev.length, G, R_EAVE)
    gable_roof_a(B, RA0, RA1 - 0.03, RB0, RB1, R_EAVE, R_EAVE, R_RIDGE, R_RB, over=0.3, ends=(True, True))
    B.box_ab("plant", 20.25, 22.0, 3.25, 6.75, 26.6, 29.1)   # AC unit (orthophoto, lidar 29.1)


def low_wing(B: Builder):
    """Low wing along the courtyard (a AW..WA1, b WB0..BF), roof falling west; INFERRED walls."""
    s = wall_facing(B, (AW, WB0), (WA1, WB0), (30, 21), "low_s")
    k = (W_WEST - W_EAST) / (WA1 - AW)
    a_s0 = B.frame.to_frame(s.pt(0, 0)[None])[0][0]
    window_rows(s, 0.5, s.length - 0.5, [(14.0, 15.9)], pitch=3.0)
    s.panel("plaster", 0.0, s.length, G, W_WEST)
    B.poly3_out("plaster", B.W([[AW, WB0, W_WEST], [WA1, WB0, W_WEST], [AW, WB0, W_EAST]]), np.r_[-B.frame.v, 0])
    we = wall_facing(B, (WA1, WB0), (WA1, BF - 0.05), (30, 21), "low_w")
    we.panel("plaster", 0.0, we.length, G, W_WEST)
    z = lambda a: W_EAST + k * (a - AW)
    tile_quad(B, [(AW, WB0 - 0.25, W_EAST), (WA1 + 0.25, WB0 - 0.25, z(WA1 + 0.25)), (WA1 + 0.25, BF - 0.05, z(WA1 + 0.25)),
                  (AW, BF - 0.05, W_EAST)], along="b")
    del a_s0


def build() -> Builder:
    B = Builder(FRAME)
    materials(B)
    square_front(B)
    porch(B)
    passage(B)
    central_back_and_roof(B)
    tower_body(B)
    rear_wing(B)
    low_wing(B)
    return B


if __name__ == "__main__":
    from tools.build import main

    main(["b100200000100021761"])
