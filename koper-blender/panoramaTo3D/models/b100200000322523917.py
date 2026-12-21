"""Building 100200000322523917 (Koper, Titov trg): the east tower of the Praetorian Palace (Pretorska palaca).

The tower is the crenellated east end of the palace's front on the square: 8 m wide, 13.75 m deep, its front
rising as a parapet of swallowtail (Ghibelline) merlons to 30.05 with a small bell gable (apex 31.2) at its east
end, in front of a low hipped roof (ridge 27.95, eaves 26.3) that only the lidar and the orthophoto see. On the
square face, from the top down:
  - merlons, the bell gable with its bell, and a stone cornice (26.95-27.15) with a row of dentils on it,
  - three carved coat-of-arms panels (a tall shield, a wide panel of three shields under a cap, a framed panel),
  - the Venetian Gothic quadrifora: four pointed windows with leaded glass, colonnettes with capitals, an
    archivolt and a finial over each window and a sill band,
  - the palace's outdoor staircase: a short flight from the square up to a landing with a balustrade, then the
    main flight rising westwards along the wall on a solid base pierced by a round-arched passage, up to the
    loggia balcony of the palace's middle part (the next cadastral building) at 17.3,
  - a small barred window and a wall lantern above the landing.
West of the tower the front belongs to the next building; the 0.55 m strip of this cadastral plot in front of it
is kept as a plain wall up to that building's merlon base (24.6) so that the two meet without a gap.

Coordinates: building frame (a, b, z); a along the square front from the west end eastwards, b southwards into
the building, z absolute height as the lidar (square in front at 11.98). Wall-plane features were read off
out/<name>/sheets/N_grid.jpg and off perspective crops of the 2014 panoramas with a metre grid drawn in the wall
plane (hs3zz75k..., 5NYQOP8O..., I1QPLzdv...); the massing, merlon and roof heights and the staircase, landing
and balcony heights are lidar (tools.probe); the roof shape lidar and orthophoto.

Photos: only the 2013-14 pedestrian panoramas on the square see the tower. The 2018 ones are indoor panoramas
and the 2024 ones stand in the street east of the square, behind the arcaded building, so no newer photo shows
the tower and none disagrees with the old ones. The lidar (2025) is the newest source and decides positions and
heights wherever it sees something (the stair and landing heights, the merlon tops).
Poses: the job's COLMAP poses put the tower's edges and merlons 1.15 m east of the lidar's in every panorama
alike, so the model shifts all cameras by that (POSES below). The area's ground-fitted poses (models/data/poses)
are worse up here (merlons ~2 m too high in the sheet), so they are not used (AREA_POSES = False).

Build:  uv run python -m tools.build b100200000322523917   (see .claude/skills/build-building/SKILL.md)
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from p3d import textures as tx
from p3d.frame import Frame
from p3d.kit import Builder, Wall, triangulate
from models import praetorian_palace

JOB = "100200000322523917"
ID = "100200000322523917"
INFERRED = [
    "south face (b = 13.75) above the neighbouring roofs: plain, no panorama south of the tower",
    "west and east side faces above the neighbouring roofs: plain (only slivers seen obliquely)",
    "party walls against the neighbours (west, east, south): plain",
    "back of the passage under the main flight: a dark arched opening, only glimpsed through the arch",
    "depth of the merlon parapet (1.1 m, from the lidar) and of the bell gable; the bell's shape",
    "roof overhang (0.25 m), soffits and fascias (roof shape and heights are lidar)",
    "staircase steps: count and riser height from the lidar's slope, not counted in a photo",
]
AREA_POSES = False   # the area pose file fits these panoramas to the ground; the job poses fit the facades
# a along the north (square) front from its west end eastwards, b southwards into the building
FRAME = Frame([-0.76, 12.54], [0.9821, -0.1887])


def _poses(shift_a=-1.15):
    """The job's refined poses with every camera moved by shift_a metres along a: the tower's edges and merlons
    sit 1.15 m east of the lidar's in every panorama alike (all 2013-14), so the whole set is shifted."""
    rp = json.loads((Path(__file__).resolve().parents[1] / JOB / "alignment.json").read_text())["refined_poses"]
    d = shift_a * np.r_[FRAME.u, 0.0]
    return {k: {"centre": (np.array(v["centre"]) + d).tolist(), "cam_from_world": v["cam_from_world"]} for k, v in rp.items()}


POSES = _poses()

# wall name -> left and right end as seen from outside, in (a, b). Only the square front is seen.
SHEETS = {
    "N": {"left": (8.6, 0.0), "right": (0.0, 0.0), "z1": 32.0},
}

SHOTS = [
    {"name": "high_nw", "eye": (-25.0, -30.0, 55.0), "target": (4.3, 6.0, 22.0), "fov_deg": 45},
    {"name": "high_se", "eye": (35.0, 40.0, 55.0), "target": (4.3, 6.0, 22.0), "fov_deg": 45},
    {"name": "close_front", "eye": (4.4, -20.0, 15.0), "target": (4.4, 0.0, 21.0), "fov_deg": 60},
    {"name": "close_ne", "eye": (13.0, -16.0, 14.5), "target": (4.0, 0.0, 20.0), "fov_deg": 60},
    {"name": "stair", "eye": (5.0, -12.0, 14.0), "target": (4.0, -1.5, 15.0), "fov_deg": 60},
]

# Materials pass: photo patches each material should resemble (tools/swatches.py). (WALL, S0, S1, Z0, Z1); s = 8.6 - a
SWATCHES = {
    "stone": [("N", 0.3, 1.2, 22.0, 23.5), ("N", 6.4, 7.6, 23.0, 25.0), ("N", 0.2, 0.9, 16.0, 18.5)],
    "stone_trim": [("N", 1.36, 1.55, 19.2, 20.3), ("N", 2.75, 3.03, 19.2, 20.3)],
    "relief": [("N", 1.9, 2.9, 24.0, 25.4), ("N", 4.3, 5.7, 22.5, 23.9)],
    "leaded": [("N", 1.8, 2.4, 19.2, 20.5), ("N", 6.0, 6.6, 19.2, 20.5)],
    "roof_tile_ns": [("ROOF", 1.5, 3.8, 4.0, 9.0), ("ROOF", 5.3, 7.8, 4.0, 9.0)],
}

# --- levels (lidar) ---------------------------------------------------------------------------------------
GROUND = 11.98                    # square in front of the tower (lidar class 2)
G = GROUND - 0.3
AW, AE = 0.55, 8.6                # tower: west and east faces (lidar: merlon tops a 0.6-8.65)
A0 = 0.0                          # west end of the cadastral plot (strip in front of the next building)
BS = 13.75                        # south face
STRIP_TOP = 24.6                  # the next building's merlon base, top of the strip a 0-0.55
COR0, COR1, COR_D = 26.95, 27.15, 0.22   # tower cornice
CREN, MER, NOTCH = 28.6, 30.05, 29.5     # crenel bottom, merlon horn tops, swallowtail notch (lidar 28.6-30.2)
PAR_B = 1.1                       # back of the merlon parapet (lidar: merlon tops b 0.1-1.2)
SIDE_B, SIDE_A = 2.9, 8.0         # east side parapet (lidar: flat top 28.55 at a 8.0-8.65, b 0.6-2.9)
EAVE, RIDGE, OVH = 26.3, 27.95, 0.25      # roof: eave line at the overhang, ridge, overhang
WALL_TOP = 26.30

# --- square front, s = 8.6 - a (N sheet and the grid crops) --------------------------------------------------
sa = lambda a: AE - a
# merlons (s0, s1) and crenels between them; the east corner merlon, bell gable and the next merlon are one piece
MERLONS = [(3.43, 4.39), (4.73, 5.68), (6.01, 6.8), (7.14, AE - AW)]
CRENELS = [(3.05, 3.43), (4.39, 4.73), (5.68, 6.01), (6.8, 7.14)]
CORNER_E, M3 = 0.64, 3.05         # east corner merlon s 0-0.64; the merlon west of the gable ends at s 3.05
GABLE = (0.64, 2.1, 31.15)        # bell gable s0, s1, apex (sheet apex s 1.37; lidar apex 31.2 at a 7.0-7.5)
BELL_HOLE = (1.07, 1.7, 29.5)     # bell opening s0, s1, springing (round head, sill on the crenel level)
# quadrifora (zoomed N sheet): four pointed windows, leaded glass from the sill to the springing, pointed heads
QF_SILL, QF_SPRING, QF_APEX = 18.93, 20.88, 21.47
QF_CAP = (20.45, 20.7)            # capitals of the colonnettes
QF_FINIAL = (21.62, 22.26)
QF_JAMB = (1.33, 1.58)
QF_WINDOWS = [(1.58, 2.68), (3.1, 4.17), (4.46, 5.5), (5.77, 6.82)]
QF_JAMB_R = (6.82, 7.0)
# coat-of-arms panels (s0, s1, z0, z1, cap top or None), zoomed N sheet
PANELS = [(1.73, 3.06, 23.65, 25.8, None),         # tall shield
          (4.0, 6.1, 24.63, 25.88, 26.1),          # three shields under a cap
          (4.03, 5.98, 22.15, 24.2, 24.36)]        # framed panel with a small cornice
BARRED = (1.67, 2.5, 15.3, 16.12)                  # small barred window above the landing
LANTERN = (7.47, 16.6, 17.1)                               # a, z0, z1

# --- staircase (lidar heights; photo for the form) ----------------------------------------------------------
LAND_A0, LAND_A1, LAND_B0, LAND_Z = 5.75, 8.15, -3.6, 13.6   # landing (lidar 13.6, rails 14.65)
BF_A0, BF_N = 3.55, 9             # bottom flight: from the square at a 3.55 eastwards up to the landing
MF_A1, MF_TOP, MF_N = 0.75, 17.3, 21  # main flight: from the landing westwards up to the balcony level 17.3
STAIR_B = -2.1                    # front of the stair base and of the main flight's stringer
STR_W = 0.25                      # stringer width
PIER_A = 0.05                     # west end of the stair base (the pier towards the palace's big arch)
ARCH = (1.4, 4.0, 14.2)           # round-arched passage under the main flight: a0, a1, springing
RAIL_H = 0.95


def materials(B: Builder):
    praetorian_palace.materials(B, wall="stone", trim="stone_trim")
    S = lambda *k: dict(sem=k)
    B.material("leaded", (60, 70, 56), rough=0.25, metal=0.2, texture=leaded_glass(), tile=(0.4, 0.4), **S("glass", "object", "glass"))
    B.material("frame", (58, 44, 36), rough=0.7, **S("other", "object", "wood"))
    B.material("grille", (40, 42, 44), rough=0.5, metal=0.4, texture=grille(), uv="fit", **S("metal", "object", "metal"))
    B.material("bronze", (92, 76, 52), rough=0.45, metal=0.8, **S("metal", "object", "metal"))
    tile = (170, 112, 94)
    B.material("roof_tile_ns", tile, texture=roof_tiles(tile, along="y"), tile=(1.2, 1.2), **S("roof", "base", "stone"))
    B.material("roof_tile_ew", tile, texture=roof_tiles(tile, along="x"), tile=(1.2, 1.2), **S("roof", "base", "stone"))


# --- generated textures (no photo pixels) -------------------------------------------------------------------

def leaded_glass(n=128, panes=4, seed=64):
    """Small leaded panes (bottle green, a little uneven) in a grey lead grid, 10 cm panes."""
    rng = np.random.default_rng(seed)
    step = n // panes
    tone = np.kron(1 + 0.12 * rng.normal(size=(panes, panes)), np.ones((step, step)))
    v = tone * (1 + 0.06 * tx._periodic_noise(n, 1.5, seed))
    a = np.array([60, 70, 56], float)[None, None, :] * v[..., None]
    lead = np.zeros((n, n), bool)
    for k in range(0, n, step):
        lead[k:k + 2, :] = True
        lead[:, k:k + 2] = True
    a[lead] = (70, 72, 74)
    return tx._img(a, relief=0.004, height=np.where(lead, 1.0, 0.0))


def grille(n=128):
    """Iron bars (vertical, with two cross bars) over a dark opening."""
    a = np.full((n, n, 3), 22.0)
    for k in range(8, n, n // 6):
        a[:, k:k + 5] = (64, 64, 64)
    for r in (n // 3, 2 * n // 3):
        a[r:r + 4, :] = (64, 64, 64)
    return tx._img(a)


def roof_tiles(base, n=256, rows=6, seed=65, along="y"):
    """Roman clay tiles (coppi): channels running down the slope, tone changes per tile, course overlaps."""
    rng = np.random.default_rng(seed)
    x = np.arange(n) / n
    ch = 0.5 + 0.5 * np.cos(2 * np.pi * x * rows)
    tone = np.kron(1 + 0.06 * rng.normal(size=(8, rows)), np.ones((n // 8, n // rows + 1)))[:, :n]
    v = (0.86 + 0.18 * ch[None, :]) * tone * (1 + 0.03 * tx._periodic_noise(n, 1.6, seed))
    courses = (np.arange(n) % (n // 8)) < 3
    v[courses, :] *= 0.85
    h = np.broadcast_to(ch[None, :], (n, n)).copy()
    h[courses, :] *= 0.6
    if along == "x":
        v, h = v.T, h.T
    return tx._img(np.asarray(base, float)[None, None, :] * v[..., None], relief=0.03, height=h)


# --- geometry helpers ---------------------------------------------------------------------------------------
ZUP = np.array([0, 0, 1.0])


def dirs(B: Builder):
    u = np.r_[B.frame.u, 0.0]
    v = np.r_[B.frame.v, 0.0]
    return {"e": u, "w": -u, "s": v, "n": -v, "t": ZUP, "u": -ZUP}


def poly(B, mat, pts, out):
    """Planar polygon (world points, convex or not) with its front looking along `out`: triangulated here in
    the polygon's own plane (Newell normal), every triangle wound to face `out`."""
    P = np.asarray(pts, float)
    n = sum(np.cross(P[i], P[(i + 1) % len(P)]) for i in range(len(P)))
    if np.linalg.norm(n) < 1e-12:
        return
    n = n / np.linalg.norm(n)
    if np.dot(n, out) < 0:
        n = -n
    keep = [i for i in range(len(P)) if np.linalg.norm(np.cross(P[i] - P[i - 1], P[(i + 1) % len(P)] - P[i])) > 1e-9]
    P = P[keep]
    if len(P) < 3:
        return
    e1 = P[1] - P[0]
    e1 = e1 - np.dot(e1, n) * n
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(n, e1)
    tris = [(0, 1, 2)] if len(P) == 3 else triangulate(np.c_[P @ e1, P @ e2])
    for t in tris:
        T = P[list(t)]
        if np.dot(np.cross(T[1] - T[0], T[2] - T[0]), n) < 0:
            T = T[::-1]
        B.poly3(mat, T)


def quad(B, mat, pts_abz, out):
    poly(B, mat, B.W(pts_abz), dirs(B)[out] if isinstance(out, str) else out)


def box(B, mat, a0, a1, b0, b1, z0, z1, faces="nsewtu"):
    """Box in the building frame; faces: n (b0 side), s (b1), w (a0), e (a1), t top, u underside."""
    if "n" in faces:
        quad(B, mat, [[a0, b0, z0], [a1, b0, z0], [a1, b0, z1], [a0, b0, z1]], "n")
    if "s" in faces:
        quad(B, mat, [[a0, b1, z0], [a1, b1, z0], [a1, b1, z1], [a0, b1, z1]], "s")
    if "w" in faces:
        quad(B, mat, [[a0, b0, z0], [a0, b1, z0], [a0, b1, z1], [a0, b0, z1]], "w")
    if "e" in faces:
        quad(B, mat, [[a1, b0, z0], [a1, b1, z0], [a1, b1, z1], [a1, b0, z1]], "e")
    if "t" in faces:
        quad(B, mat, [[a0, b0, z1], [a1, b0, z1], [a1, b1, z1], [a0, b1, z1]], "t")
    if "u" in faces:
        quad(B, mat, [[a0, b0, z0], [a1, b0, z0], [a1, b1, z0], [a0, b1, z0]], "u")


def sloped_bar(B, mat, a0, a1, b0, b1, z0, z1, h, faces="nstuwe"):
    """Bar along a whose underside runs from z0 at a0 to z1 at a1, h thick (rails, stringer tops)."""
    lo = lambda a: z0 + (z1 - z0) * (a - a0) / (a1 - a0)
    P = lambda a, b, dz: [a, b, lo(a) + dz]
    up = np.cross(B.W([a1, b0, z1]) - B.W([a0, b0, z0]), B.W([a0, b1, z0]) - B.W([a0, b0, z0]))
    up = up if up[2] > 0 else -up
    if "n" in faces:
        quad(B, mat, [P(a0, b0, 0), P(a1, b0, 0), P(a1, b0, h), P(a0, b0, h)], "n")
    if "s" in faces:
        quad(B, mat, [P(a0, b1, 0), P(a1, b1, 0), P(a1, b1, h), P(a0, b1, h)], "s")
    if "t" in faces:
        poly(B, mat, B.W([P(a0, b0, h), P(a1, b0, h), P(a1, b1, h), P(a0, b1, h)]), up)
    if "u" in faces:
        poly(B, mat, B.W([P(a0, b0, 0), P(a1, b0, 0), P(a1, b1, 0), P(a0, b1, 0)]), -up)
    if "w" in faces:
        quad(B, mat, [P(a0, b0, 0), P(a0, b1, 0), P(a0, b1, h), P(a0, b0, h)], "w")
    if "e" in faces:
        quad(B, mat, [P(a1, b0, 0), P(a1, b1, 0), P(a1, b1, h), P(a1, b0, h)], "e")


def balustrade(B, a0, a1, b0, b1, z0, z1, along="a", step=0.2, t=0.09, clear=0.22):
    """Balusters standing on a line from z0 (at the a0 end) to z1, and a rail on top, RAIL_H high; the
    balusters keep `clear` from both ends (newels stand there)."""
    if along == "a":
        n = max(1, int((a1 - a0 - 2 * clear) / step))
        bc = 0.5 * (b0 + b1)
        for i in range(n):
            a = a0 + clear + (i + 0.5) * (a1 - a0 - 2 * clear) / n
            zb = z0 + (z1 - z0) * (a - a0) / (a1 - a0)
            baluster(B, a, bc, zb - 0.02, RAIL_H - 0.11)
        sloped_bar(B, "stone_trim", a0, a1, b0, b1, z0 + RAIL_H - 0.13, z1 + RAIL_H - 0.13, 0.13)
    else:  # level rail along b
        n = max(1, int((b1 - b0 - 2 * clear) / step))
        ac = 0.5 * (a0 + a1)
        for i in range(n):
            b = b0 + clear + (i + 0.5) * (b1 - b0 - 2 * clear) / n
            baluster(B, ac, b, z0 - 0.02, RAIL_H - 0.11)
        box(B, "stone_trim", a0, a1, b0, b1, z0 + RAIL_H - 0.13, z0 + RAIL_H)


def lathe(B, mat, a, b, profile, n=8, top=False):
    """Turned piece (baluster, knob): profile [(z, r), ...] bottom to top, n sides, around (a, b)."""
    c = B.W([a, b, 0.0])
    D = dirs(B)
    th = np.linspace(0, 2 * np.pi, n + 1)[:-1]
    ring = lambda z, r: [c + r * (np.cos(t) * D["e"] + np.sin(t) * D["s"]) + z * ZUP for t in th]
    for (za, ra), (zb, rb) in zip(profile[:-1], profile[1:]):
        A_, Bb = ring(za, ra), ring(zb, rb)
        for i in range(n):
            j = (i + 1) % n
            q = [A_[i], A_[j], Bb[j], Bb[i]]
            poly(B, mat, q, np.mean(q, 0) - (c + 0.5 * (za + zb) * ZUP))
    if top:
        poly(B, mat, ring(*profile[-1]), ZUP)


def baluster(B, a, b, z0, h):
    """Vase-shaped turned baluster (the photos show turned stone balusters), standing at z0, h tall."""
    f = [(0.0, 0.05), (0.08, 0.05), (0.12, 0.035), (0.35, 0.065), (0.55, 0.055), (0.78, 0.028), (0.9, 0.04), (1.0, 0.045)]
    lathe(B, "stone_trim", a, b, [(z0 + h * k, r) for k, r in f], n=8)


def newel(B, a, b, z, r=0.17, h=RAIL_H + 0.12):
    box(B, "stone_trim", a - r, a + r, b - r, b + r, z - 0.02, z + h, "nsewt")


def extrude(w: Wall, mat, shape, d0, d1, skip=()):
    """Piece of the wall (polygon in s, z) from depth d0 (front, looks out) to d1 (back, looks in); side faces on
    every edge not in skip, looking out of the polygon."""
    B = w.b
    P = np.asarray(shape, float)
    poly(B, mat, [w.pt(s, z, d0) for s, z in P], w.n)
    poly(B, mat, [w.pt(s, z, d1) for s, z in P], -w.n)
    area = 0.5 * np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1])
    for i in range(len(P)):
        if i in skip:
            continue
        p, q = P[i], P[(i + 1) % len(P)]
        ds, dz = q - p
        ns, nz = (dz, -ds) if area > 0 else (-dz, ds)
        poly(B, mat, [w.pt(*p, d0), w.pt(*q, d0), w.pt(*q, d1), w.pt(*p, d1)], ns * w.d + nz * ZUP)


def round_curve(s0, s1, zs, n=10):
    r = 0.5 * (s1 - s0)
    return [(0.5 * (s0 + s1) + r * np.cos(x), zs + r * np.sin(x)) for x in np.linspace(np.pi, 0, n + 1)]


def ogee_curve(s0, s1, zs, rise, n=8):
    """Venetian ogee head: rises convex to 70 % of the rise, then curves concave up to a sharp point."""
    h = 0.5 * (s1 - s0)
    f = lambda x: 0.7 * np.sin(np.pi * x / 1.2) if x <= 0.6 else 0.7 + 0.3 * ((x - 0.6) / 0.4) ** 2
    xs = np.linspace(0, 1, n + 1)
    left = [(s0 + h * x, zs + rise * f(x)) for x in xs]
    right = [(2 * s0 + 2 * h - s, z) for s, z in reversed(left[:-1])]
    return left + right


def pointed_curve(s0, s1, zs, rise, n=6):
    """Pointed (lancet) arch from (s0, zs) over the apex (middle, zs + rise) to (s1, zs)."""
    h = 0.5 * (s1 - s0)
    R = (h * h + rise * rise) / (2 * h)
    th = np.arcsin(rise / R)
    left = [(s0 + R - R * np.cos(x), zs + R * np.sin(x)) for x in np.linspace(0, th, n + 1)]
    right = [(2 * s0 + 2 * h - s, z) for s, z in reversed(left[:-1])]
    return left + right


def arched_opening(w: Wall, curve, z0, depth, back=None, sill=None, kind="window", trim=None, spandrels=True):
    """Opening with a curved head (curve from the left springing to the right one). The rectangular hole is
    registered for panel(); drawn here: the spandrels up to the hole's top, the reveal (jambs and intrados), the
    back (glass or wall), optionally a sill and a stone archivolt (trim = (width, proud))."""
    B = w.b
    C = np.asarray(curve, float)
    s0, s1, zs = C[0, 0], C[-1, 0], C[0, 1]
    zt = C[:, 1].max()
    k = int(np.argmax(C[:, 1]))
    w.holes.append((s0, s1, z0, zt))
    w._opening(kind, s0, s1, z0, zt, 0.0)
    if spandrels:
        poly(B, w.mat, [w.pt(s, z) for s, z in [*C[:k + 1], (s0, zt)]], w.n)
        poly(B, w.mat, [w.pt(s, z) for s, z in [*C[k:], (s1, zt)]], w.n)
    w.side(w.mat, s0, 0.0, depth, z0, zs, face=1)
    w.side(w.mat, s1, 0.0, depth, z0, zs, face=-1)
    mid = np.array([0.5 * (s0 + s1), zs])
    for p, q in zip(C[:-1], C[1:]):
        c = 0.5 * (p + q)
        poly(B, w.mat, [w.pt(*p, 0.0), w.pt(*q, 0.0), w.pt(*q, depth), w.pt(*p, depth)],
                    (mid[0] - c[0]) * w.d + (mid[1] - c[1]) * ZUP)
    if back:
        poly(B, back, [w.pt(s, z, depth) for s, z in [(s0, z0), (s1, z0), *C[::-1][:-1]]], w.n)
    if sill:
        w.hquad(sill, s0, s1, 0.0, depth, z0, face=1)
    if trim:
        tw, pr = trim
        O = []
        for i, p in enumerate(C):
            t = C[min(i + 1, len(C) - 1)] - C[max(i - 1, 0)]
            nrm = np.array([-t[1], t[0]]) / (np.linalg.norm(t) + 1e-9)
            if np.dot(nrm, p - mid) < 0:
                nrm = -nrm
            O.append(p + tw * nrm)
        for i in range(len(C) - 1):
            poly(B, "stone_trim", [w.pt(*C[i], -pr), w.pt(*C[i + 1], -pr), w.pt(*O[i + 1], -pr), w.pt(*O[i], -pr)], w.n)
            c = 0.5 * (O[i] + O[i + 1])
            poly(B, "stone_trim", [w.pt(*O[i], 0.0), w.pt(*O[i + 1], 0.0), w.pt(*O[i + 1], -pr), w.pt(*O[i], -pr)],
                        (c[0] - mid[0]) * w.d + (c[1] - mid[1]) * ZUP)
            c = 0.5 * (C[i] + C[i + 1])
            poly(B, "stone_trim", [w.pt(*C[i], -pr), w.pt(*C[i + 1], -pr), w.pt(*C[i + 1], 0.0), w.pt(*C[i], 0.0)],
                        (mid[0] - c[0]) * w.d + (mid[1] - c[1]) * ZUP)


# --- parts --------------------------------------------------------------------------------------------------

def square_front(B: Builder):
    w = Wall(B, (AE, 0.0), (A0, 0.0), "N", mat="stone")
    w.check_outward((4.0, 6.0))
    # quadrifora: pointed windows with leaded glass, wooden mullion and transom, colonnettes, capitals, finials
    for s0, s1 in QF_WINDOWS:
        arched_opening(w, ogee_curve(s0, s1, QF_SPRING, QF_APEX - QF_SPRING), QF_SILL, 0.22, back="leaded",
                       sill="stone_trim", trim=(0.11, 0.05))
        sm, d = 0.5 * (s0 + s1), 0.205
        w.rect("frame", sm - 0.03, sm + 0.03, QF_SILL, QF_APEX - 0.06, d)
        w.rect("frame", s0, sm - 0.03, QF_SPRING - 0.03, QF_SPRING + 0.03, d)
        w.rect("frame", sm + 0.03, s1, QF_SPRING - 0.03, QF_SPRING + 0.03, d)
        w.box("stone_trim", sm - 0.07, sm + 0.07, *QF_FINIAL, -0.12, 0.0, faces="fLRt")  # finial
    piers = [QF_JAMB] + [(p[1], q[0]) for p, q in zip(QF_WINDOWS[:-1], QF_WINDOWS[1:])] + [QF_JAMB_R]
    for p0, p1 in piers:
        w.box("stone_trim", p0, p1, QF_SILL, QF_CAP[0], -0.06, 0.0, faces="fLR")                         # colonnette
        w.box("stone_trim", p0 - 0.04, p1 + 0.04, *QF_CAP, -0.1, 0.0, faces="fLRtu")                     # capital
    w.box("stone_trim", QF_JAMB[0] - 0.1, QF_JAMB_R[1] + 0.1, QF_SILL - 0.17, QF_SILL - 0.02, -0.13, 0.0, faces="fLRtu")
    # coat-of-arms panels
    for s0, s1, z0, z1, capz in PANELS:
        w.box("relief", s0, s1, z0, z1, -0.09, 0.0, faces="fLRu" + ("" if capz else "t"))
        if capz:
            w.box("stone_trim", s0 - 0.06, s1 + 0.06, z1, capz, -0.16, 0.0, faces="fLRtu")
    # small barred window above the landing and the lantern beside it
    s0, s1, z0, z1 = BARRED
    w.window(s0, s1, z0, z1, kind="grille", panes=1, reveal=0.2)
    w.box("stone_trim", s0 - 0.1, s1 + 0.1, z0 - 0.1, z0, -0.08, 0.0, faces="fLRtu")
    a, z0, z1 = LANTERN
    w.box("dark", sa(a) - 0.11, sa(a) + 0.11, z0, z1, -0.36, -0.14, faces="fbLRtu")
    w.box("dark", sa(a) - 0.02, sa(a) + 0.02, z1 - 0.06, z1, -0.14, 0.0, faces="fLRtu")
    # back of the passage under the main flight: a dark arched opening (INFERRED, glimpsed through the arch)
    arched_opening(w, round_curve(sa(ARCH[1]) + 0.6, sa(ARCH[0]) - 0.6, 13.9), GROUND, 0.3, back="dark", kind="door")
    # wall: tower face up to the crenel level, the strip in front of the next building up to its merlon base
    w.panel("stone", 0.0, sa(AW), G, CREN)
    w.panel("stone", sa(AW), sa(A0), G, STRIP_TOP)
    return w


def cornice(B: Builder):
    ring = [(AW - COR_D, PAR_B), (AW - COR_D, -COR_D), (AE + COR_D, -COR_D), (AE + COR_D, SIDE_B), (AE, SIDE_B),
            (AE, 0.0), (AW, 0.0), (AW, PAR_B)]
    B.prism("stone_trim", ring, COR0, COR1, skip_edges=(4, 5, 6))
    poly(B, "stone_trim", B.W([[a, b, COR0] for a, b in ring]), -ZUP)


def parapet(B: Builder, w: Wall):
    """Merlons, the bell gable with its bell, and the dentils on the cornice."""
    d1 = PAR_B
    horns = lambda s0, s1: [(s1, MER), (s1 - 0.2 * (s1 - s0), MER), (0.5 * (s0 + s1), NOTCH), (s0 + 0.2 * (s1 - s0), MER),
                            (s0, MER)]
    for s0, s1 in MERLONS:
        extrude(w, "stone", [(s0, CREN), (s1, CREN), *horns(s0, s1)], 0.0, d1, skip=(0,))
    for s0, s1 in CRENELS:
        w.hquad("stone", s0, s1, 0.0, d1, CREN, face=1)
        p = w.pt(0.5 * (s0 + s1), 0.0, 0.2)                     # small stone knob on each crenel (photo)
        ab = B.frame.to_frame(p)
        lathe(B, "stone_trim", ab[0], ab[1], [(CREN - 0.01, 0.06), (CREN + 0.06, 0.09), (CREN + 0.14, 0.07), (CREN + 0.18, 0.02)],
              n=6, top=True)
    # east corner merlon + bell gable + the merlon west of it, in three pieces around the bell opening
    g0, g1, apex = GABLE
    gm = 0.5 * (g0 + g1)
    zl = lambda s: MER + (s - g0) * (apex - MER) / (gm - g0)
    zr = lambda s: MER + (g1 - s) * (apex - MER) / (g1 - gm)
    h0, h1, hs = BELL_HOLE
    left = [(0.0, CREN), (h0, CREN), (h0, hs), (h0, zl(h0)), (g0, MER), *horns(0.0, CORNER_E)[1:]]
    extrude(w, "stone", left, 0.0, d1, skip=(0, 2))
    C = round_curve(h0, h1, hs, n=8)
    middle = [*C, (h1, zr(h1)), (gm, apex), (h0, zl(h0))]
    extrude(w, "stone", middle, 0.0, d1, skip=(len(C) - 1, len(middle) - 1))
    right = [(h1, CREN), (M3, CREN), *horns(g1, M3), (h1, zr(h1)), (h1, hs)]
    extrude(w, "stone", right, 0.0, d1, skip=(0, len(right) - 2))
    w.hquad("stone", h0, h1, 0.0, d1, CREN, face=1)  # sill of the bell opening
    # the bell: an eight-sided bronze cup hanging in the opening from a yoke
    c = w.pt(0.5 * (h0 + h1), 0.0, 0.5 * d1)
    rings = [(28.85, 0.24), (28.95, 0.21), (29.25, 0.13), (29.33, 0.08)]
    th = np.linspace(0, 2 * np.pi, 9)[:-1]
    ring = lambda z, r: [c + r * (np.cos(t) * w.d + np.sin(t) * w.n) + z * ZUP for t in th]
    for (za, ra), (zb, rb) in zip(rings[:-1], rings[1:]):
        A_, Bb = ring(za, ra), ring(zb, rb)
        for i in range(8):
            j = (i + 1) % 8
            q = [A_[i], A_[j], Bb[j], Bb[i]]
            poly(B, "bronze", q, np.mean(q, 0) - (c + 0.5 * (za + zb) * ZUP))
    poly(B, "bronze", ring(*rings[-1]), ZUP)
    poly(B, "bronze", ring(*rings[0]), -ZUP)
    w.box("dark", h0 + 0.02, h1 - 0.02, hs + 0.0, hs + 0.06, 0.5 * d1 - 0.05, 0.5 * d1 + 0.05, faces="fbtu")  # yoke
    # dentils on the cornice
    for k in range(16):
        s = 0.2 + k * (sa(AW) - 0.4) / 15
        w.box("stone_trim", s - 0.09, s + 0.09, COR1, COR1 + 0.18, -0.08, 0.0, faces="fLRt")


def sides_and_roof(B: Builder):
    # east face: up to the side parapet at the front, to the eaves behind (above the neighbour INFERRED)
    quad(B, "stone", [[AE, 0.0, G], [AE, SIDE_B, G], [AE, SIDE_B, CREN], [AE, 0.0, CREN]], "e")
    quad(B, "stone", [[AE, SIDE_B, G], [AE, BS, G], [AE, BS, WALL_TOP], [AE, SIDE_B, WALL_TOP]], "e")
    # east side parapet: inner face, south end, top
    quad(B, "stone", [[SIDE_A, PAR_B, WALL_TOP], [SIDE_A, SIDE_B, WALL_TOP], [SIDE_A, SIDE_B, CREN], [SIDE_A, PAR_B, CREN]], "w")
    quad(B, "stone", [[SIDE_A, SIDE_B, WALL_TOP], [AE, SIDE_B, WALL_TOP], [AE, SIDE_B, CREN], [SIDE_A, SIDE_B, CREN]], "s")
    quad(B, "stone", [[SIDE_A, PAR_B, CREN], [AE, PAR_B, CREN], [AE, SIDE_B, CREN], [SIDE_A, SIDE_B, CREN]], "t")
    # back of the merlon parapet
    quad(B, "stone", [[AW, PAR_B, WALL_TOP], [SIDE_A, PAR_B, WALL_TOP], [SIDE_A, PAR_B, CREN], [AW, PAR_B, CREN]], "s")
    # west face of the tower above the strip, and the strip (party wall, INFERRED)
    quad(B, "stone", [[AW, 0.0, STRIP_TOP], [AW, PAR_B, STRIP_TOP], [AW, PAR_B, CREN], [AW, 0.0, CREN]], "w")
    quad(B, "stone", [[AW, PAR_B, STRIP_TOP], [AW, BS, STRIP_TOP], [AW, BS, WALL_TOP], [AW, PAR_B, WALL_TOP]], "w")
    quad(B, "stone", [[A0, 0.0, G], [A0, BS, G], [A0, BS, STRIP_TOP], [A0, 0.0, STRIP_TOP]], "w")
    quad(B, "roof_tile_ns", [[A0, 0.0, STRIP_TOP], [AW, 0.0, STRIP_TOP], [AW, BS, STRIP_TOP], [A0, BS, STRIP_TOP]], "t")
    # south face (INFERRED)
    quad(B, "stone", [[A0, BS, G], [AW, BS, G], [AW, BS, STRIP_TOP], [A0, BS, STRIP_TOP]], "s")
    quad(B, "stone", [[AW, BS, G], [AE, BS, G], [AE, BS, WALL_TOP], [AW, BS, WALL_TOP]], "s")

    # hipped roof behind the parapet: ridge along b, hip at the south end (lidar; overhang INFERRED)
    aw, ae, bs = AW - OVH, AE + OVH, BS + OVH
    ar = 0.5 * (aw + ae)
    k = (RIDGE - EAVE) / (ar - aw)
    br = bs - (ar - aw)
    zw = lambda a, b: EAVE + (a - aw) * k
    ze = lambda a, b: EAVE + (ae - a) * k
    zs = lambda a, b: EAVE + (bs - b) * k
    P = lambda pts, f, dz=0.0: B.W([[a, b, f(a, b) + dz] for a, b in pts])
    poly(B, "roof_tile_ns", P([(aw, PAR_B), (ar, PAR_B), (ar, br), (aw, bs)], zw), ZUP)
    poly(B, "roof_tile_ns", P([(ar, PAR_B), (AE, PAR_B), (AE, SIDE_B), (ae, SIDE_B), (ae, bs), (ar, br)], ze), ZUP)
    poly(B, "roof_tile_ew", P([(aw, bs), (ar, br), (ae, bs)], zs), ZUP)
    # soffits (0.1 under the tiles) and fascias of the overhang
    poly(B, "stone", P([(aw, PAR_B), (AW, PAR_B), (AW, BS), (aw, bs)], zw, -0.1), -ZUP)
    poly(B, "stone", P([(AE, SIDE_B), (ae, SIDE_B), (ae, bs), (AE, BS)], ze, -0.1), -ZUP)
    poly(B, "stone", P([(aw, bs), (AW, BS), (AE, BS), (ae, bs)], zs, -0.1), -ZUP)
    quad(B, "stone", [[aw, PAR_B, EAVE - 0.1], [aw, bs, EAVE - 0.1], [aw, bs, EAVE], [aw, PAR_B, EAVE]], "w")
    quad(B, "stone", [[ae, SIDE_B, EAVE - 0.1], [ae, bs, EAVE - 0.1], [ae, bs, EAVE], [ae, SIDE_B, EAVE]], "e")
    quad(B, "stone", [[aw, bs, EAVE - 0.1], [ae, bs, EAVE - 0.1], [ae, bs, EAVE], [aw, bs, EAVE]], "s")
    quad(B, "stone", [[AE, SIDE_B, ze(AE, 0) - 0.1], [ae, SIDE_B, EAVE - 0.1], [ae, SIDE_B, EAVE], [AE, SIDE_B, ze(AE, 0)]], "n")
    quad(B, "stone", [[aw, PAR_B, EAVE - 0.1], [AW, PAR_B, zw(AW, 0) - 0.1], [AW, PAR_B, zw(AW, 0)], [aw, PAR_B, EAVE]], "n")


def staircase(B: Builder):
    """Landing, bottom flight and main flight with the arched passage (heights lidar, form photo)."""
    sf = Wall(B, (LAND_A0, STAIR_B), (PIER_A, STAIR_B), "stair", mat="stone")
    sf.check_outward((3.0, -1.0))
    ss = lambda a: LAND_A0 - a          # s on the stair front
    # main flight: MF_N risers from the landing westwards, the last onto the level top at MF_A1..PIER_A
    rise, run = (MF_TOP - LAND_Z) / MF_N, (LAND_A0 - MF_A1) / (MF_N - 1)
    zstr = lambda a: min(LAND_Z + rise + (LAND_A0 - a) / run * rise, MF_TOP) + 0.06   # stringer top: nosings + 6 cm
    bi = STAIR_B + STR_W
    for k in range(1, MF_N + 1):
        a_hi = LAND_A0 - (k - 1) * run
        a_lo = a_hi - run if k < MF_N else PIER_A
        zk = LAND_Z + k * rise
        box(B, "stone_trim", a_lo, a_hi, bi, 0.0, zk - rise, zk, "et")   # tread and riser
        quad(B, "stone", [[a_lo, bi, zk], [a_hi, bi, zk], [a_hi, bi, zstr(a_hi)], [a_lo, bi, zstr(a_lo)]], "s")
    sloped_bar(B, "stone_trim", MF_A1, LAND_A0, STAIR_B, bi, zstr(MF_A1) - 0.01, zstr(LAND_A0) - 0.01, 0.01, faces="t")
    box(B, "stone_trim", PIER_A, MF_A1, STAIR_B, bi, MF_TOP, zstr(MF_A1), "t")
    quad(B, "stone", [[LAND_A0, STAIR_B, LAND_Z], [LAND_A0, bi, LAND_Z], [LAND_A0, bi, zstr(LAND_A0)],
                      [LAND_A0, STAIR_B, zstr(LAND_A0)]], "e")
    # front of the stair base with the round-arched passage (archivolt in white stone)
    a0, a1, spring = ARCH
    C = round_curve(ss(a1), ss(a0), spring, n=10)
    arched_opening(sf, C, G, -STAIR_B, trim=(0.18, 0.05), kind="door", spandrels=False)
    S = lambda a, z: sf.pt(ss(a), z)
    poly(B, "stone", [S(LAND_A0, G), S(a1, G), S(a1, zstr(a1)), S(LAND_A0, zstr(LAND_A0))], sf.n)
    for p, q in zip(C[:-1], C[1:]):
        poly(B, "stone", [sf.pt(*p), sf.pt(*q), S(LAND_A0 - q[0], zstr(LAND_A0 - q[0])),
                              S(LAND_A0 - p[0], zstr(LAND_A0 - p[0]))], sf.n)
    poly(B, "stone", [S(a0, G), S(PIER_A, G), S(PIER_A, MF_TOP + 0.06), S(MF_A1, MF_TOP + 0.06), S(a0, zstr(a0))], sf.n)
    # pilaster with a capital on the pier towards the big arch (photo); west end of the base
    box(B, "stone_trim", 0.5, 1.3, STAIR_B - 0.14, STAIR_B, G, spring + 0.1, "nwe")
    box(B, "stone_trim", 0.44, 1.36, STAIR_B - 0.2, STAIR_B, spring + 0.1, spring + 0.32, "nwetu")
    quad(B, "stone", [[PIER_A, STAIR_B, G], [PIER_A, 0.0, G], [PIER_A, 0.0, MF_TOP], [PIER_A, STAIR_B, MF_TOP]], "w")
    quad(B, "stone", [[PIER_A, STAIR_B, MF_TOP], [PIER_A, bi, MF_TOP], [PIER_A, bi, MF_TOP + 0.06],
                      [PIER_A, STAIR_B, MF_TOP + 0.06]], "w")
    bc = STAIR_B + STR_W / 2
    balustrade(B, MF_A1, LAND_A0 - 0.06, STAIR_B, bi, zstr(MF_A1), zstr(LAND_A0 - 0.06), clear=0.36)
    balustrade(B, PIER_A, MF_A1 - 0.05, STAIR_B, bi, zstr(MF_A1), zstr(MF_A1), clear=0.1)
    newel(B, LAND_A0 - 0.19, bc, zstr(LAND_A0 - 0.19))
    newel(B, MF_A1 - 0.03, bc, MF_TOP + 0.06)

    # landing: solid base, rails on the north and east sides
    box(B, "stone", LAND_A0, LAND_A1, LAND_B0, 0.0, G, LAND_Z, "net")
    nb, na = LAND_B0 + 0.125, LAND_A1 - 0.125
    balustrade(B, LAND_A0 + 0.2, na - 0.13, LAND_B0, LAND_B0 + 0.25, LAND_Z, LAND_Z)
    balustrade(B, LAND_A1 - 0.25, LAND_A1, nb + 0.13, -0.25, LAND_Z, LAND_Z, along="b")
    newel(B, LAND_A0 + 0.2, nb, LAND_Z)
    newel(B, na, nb, LAND_Z)
    newel(B, na, -0.25, LAND_Z)

    # bottom flight: BF_N risers from the square eastwards up to the landing; stringer and rail on the north side
    rise_b, run_b = (LAND_Z - GROUND) / BF_N, (LAND_A0 - BF_A0) / BF_N
    bo, bin_ = LAND_B0, LAND_B0 + STR_W
    zsb = lambda a: GROUND + rise_b + (a - BF_A0) / run_b * rise_b + 0.06
    for j in range(1, BF_N + 1):
        a_lo, a_hi = BF_A0 + (j - 1) * run_b, BF_A0 + j * run_b
        zj = GROUND + j * rise_b
        box(B, "stone_trim", a_lo, a_hi, bin_, STAIR_B, G if j == 1 else zj - rise_b, zj, "wt")
        quad(B, "stone", [[a_lo, bin_, zj], [a_hi, bin_, zj], [a_hi, bin_, min(zsb(a_hi), LAND_Z + 0.24)],
                          [a_lo, bin_, zsb(a_lo)]], "s")
    quad(B, "stone", [[BF_A0, bo, G], [LAND_A0, bo, G], [LAND_A0, bo, zsb(LAND_A0)], [BF_A0, bo, zsb(BF_A0)]], "n")
    quad(B, "stone", [[BF_A0, bo, G], [BF_A0, bin_, G], [BF_A0, bin_, zsb(BF_A0)], [BF_A0, bo, zsb(BF_A0)]], "w")
    sloped_bar(B, "stone_trim", BF_A0, LAND_A0, bo, bin_, zsb(BF_A0) - 0.01, zsb(LAND_A0) - 0.01, 0.01, faces="t")
    balustrade(B, BF_A0 + 0.2, LAND_A0, bo, bin_, zsb(BF_A0 + 0.2), zsb(LAND_A0))
    newel(B, BF_A0 + 0.2, bo + STR_W / 2, zsb(BF_A0 + 0.2))


def build() -> Builder:
    B = Builder(FRAME)
    materials(B)
    w = square_front(B)
    cornice(B)
    parapet(B, w)
    sides_and_roof(B)
    staircase(B)
    praetorian_palace.align_east_front(B)
    return B


if __name__ == "__main__":
    from tools.build import main

    main(["b100200000322523917"])
