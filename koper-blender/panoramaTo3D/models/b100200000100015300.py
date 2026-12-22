"""Building 100200000100015300 (Koper, Titov trg: the Loggia, Venetian Gothic, 1462-64, with its lower annex).

The building on the north side of the square, from the lidar and the 2013-14 pedestrian panoramas of the square
(no newer panorama sees these facades: the 2024 car panoramas are south of the cathedral or in the streets east of
it, the 2018 ones are blocked by the Praetorian Palace):
  - main block (a 0.25-17.95, b -0.9-10.5): two tall storeys under a tiled roof (eaves 24.0, ridge 26.5) with a
    cross gable at the west end (north-south ridge at a 6.35, gable over the neighbour on the north side), a hip
    at the east end and a hip at the south-west corner; a deep cornice with a red frieze and white modillions;
  - ground floor: an arcade of seven pointed Gothic arches on slender columns along the square (S) and two round
    the corner on the west side (W), on a stylobate 1.15 m above the square with balustrades between the columns,
    stone benches in front and four steps up in the middle; the arcade is closed by a glass screen (cafe) 1 m
    behind the arch faces; the Madonna on the south-west corner;
  - first floor: six rectangular windows in stone surrounds on S (coats of arms and the lion of St Mark in the
    middle and between the arches), three on W, and a Gothic two-light window (bifora) under them on W;
  - the annex (a 17.95-22.54, b 0-9.05), set back 1.45 m: three lower storeys with two window axes on its south
    front, a plain east wall onto the lane with one door, a hipped roof falling east, south and north (eaves 22.9).

Coordinates: building frame (a, b, z); a along the square facade from its west end eastwards, b from the north
side SOUTHWARDS (the square facade is b = 10.5), z absolute height as the lidar. Plan and roof are lidar; openings
were read off single-panorama sheets (S from xsbF, W from GWrQ, SE from xsbF, E from -k5h) and the mosaic sheets.

Poses: the job's COLMAP poses are weak and the area's ground-fitted poses put the 2013-14 trekker panoramas up to
5 m off, so every job panorama was refitted to the building edges around the square (area lidar, chamfer matching:
models/b100200000100015300_posefit.py, poses in models/data/building_poses/). The fitted poses agree on the facades
to ~0.3 m in plan, but the heights on the sheets still scatter by up to ~0.5 m (S sheets are ~7 % stretched
vertically, E ~0.8 m too high): all levels were therefore tied to the lidar (ground 12.4, eaves 24.0 / 22.9) and
the sheets used for the layout and the proportions between them; the courses that wrap the corner (balustrade,
arch springing and apex, window sills and heads, frieze) are the same on S and W.

Build:  uv run python -m tools.build b100200000100015300   (see .claude/skills/build-building/SKILL.md)
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from p3d import textures as tx
from p3d.frame import Frame
from p3d.kit import Builder, Wall
from p3d.palette import standard_materials

JOB = "100200000100015300"
ID = "100200000100015300"
INFERRED = [
    "north wall and gable of the main block (behind the neighbouring houses; plain, no openings)",
    "north wall of the annex (b = 0, against the neighbour)",
    "east wall of the main block above the annex roof (plain)",
    "arcade interior: glass screen depth (1 m) and ceiling; the inner row of columns is left out",
    "roof: tiled planes fitted to the lidar, ridge caps and gutters left out; annex roof simplified to three planes",
    "annex ground floor right of the door (a poster covers it in the 2014 photos: plain wall)",
]

# Poses fitted to the lidar building edges around the square (models/b100200000100015300_posefit.py); panoramas
# whose fit was checked and found wrong, or that see too few edges, are left out.
POSE_BAD: set[str] = {"u_Po8QHliMimgzue5dIaKQ"}   # fit converged 2-3 m off (overlay of the facade corners)
_POSE_FILE = Path(__file__).parent / "data" / "building_poses" / "b100200000100015300.json"
POSES = {pid: ({"skip": True} if v["fit"].get("kept") != "fit" or pid in POSE_BAD else v)
         for pid, v in json.loads(_POSE_FILE.read_text()).items()}

FRAME = Frame([-10.05, 2.68], [0.9967360327493009, -0.08072967867633592])

# --- plan (lidar roof edges, cadastre, sheets) ---------------------------------------------------------------
AW, AE, AX = 0.25, 17.95, 22.54          # west wall, main block / annex junction, annex east wall
BN, BS, BX, BXN = -0.9, 10.5, 9.05, 0.0  # main north wall, square facade, annex front, annex north wall
EAVE_W, EAVE_S, EAVE_N, EAVE_E = -0.15, 11.25, -1.25, 18.3   # main roof edges (lidar)
XEAVE_E, XEAVE_S, XEAVE_N = 23.0, 9.5, -0.45                  # annex roof edges

SHEETS = {
    "S": {"left": (AW, BS), "right": (AE, BS), "z1": 27.0},
    "SE": {"left": (AE, BX), "right": (AX, BX), "z1": 27.0},
    "E": {"left": (AX, BX), "right": (AX, BXN), "z1": 27.0},
    "W": {"left": (AW, BN), "right": (AW, BS), "z1": 27.0},
}

SHOTS = [
    {"name": "close_sw", "eye": (-10, 26, 15.5), "target": (6, 7, 19), "fov_deg": 60},
    {"name": "arcade", "eye": (9, 20, 14.2), "target": (9, 10, 16.5), "fov_deg": 55},
    {"name": "close_se", "eye": (30, 24, 15.5), "target": (15, 6, 19), "fov_deg": 60},
]

# Materials pass: photo patches each material should resemble (tools/swatches.py). (WALL, S0, S1, Z0, Z1) in
# sheet coordinates (the sheet heights are those of the sheets, not the corrected levels).
SWATCHES = {
    "plaster": [("S", 10.5, 12.5, 22.7, 23.3), ("S", 6.0, 7.5, 19.3, 20.3), ("S", 14.0, 15.3, 22.7, 23.3)],
    "stone": [("S", 15.5, 17.5, 13.1, 13.4), ("S", 2.0, 4.0, 13.15, 13.45)],
    "frieze": [("S", 11.0, 13.0, 24.22, 24.4), ("S", 5.5, 7.5, 24.12, 24.3)],
    "roof": [("ROOF", 2.0, 5.0, 6.0, 9.0), ("ROOF", 13.0, 16.0, 1.0, 3.0)],
}

# --- levels (lidar for ground and eaves; the rest from the sheets, tied to them, see the docstring) ----------
GROUND = 12.4
G = GROUND - 0.3
FLOOR = 13.55                 # arcade floor on the stylobate (four steps of 0.29)
BAL_LO, BAL_HI = 13.68, 14.35  # balustrade plinth top, handrail top
SPRING = 16.43                # arch springing (capital tops)
APEX_IN = 17.79               # intrados apex (archivolt 0.18 m outside it)
BAND = 18.3                   # top of the arcade band (wall above is one plane)
CEIL = 18.15                  # arcade ceiling behind the arches
W1_SILL, W1_HEAD = 20.09, 21.85
FRIEZE0, SOFF, EAVE = 23.5, 23.85, 24.0
RIDGE, RIDGE_B, RIDGE_A0, RIDGE_A1 = 26.5, 4.65, 6.35, 12.5   # main ridge along a; cross ridge at a = RIDGE_A0
VALLEY_A = 11.07              # where the valley of the cross gable meets the north edge
# annex
X_DOOR = (13.68, 15.98)
X_F1, X_F2 = (16.52, 17.84), (19.8, 21.5)
X_CORN, X_SOFF, X_EAVE, X_TOP = 22.5, 22.75, 22.9, 24.0

# arcade columns (a on S, b on W), from the S (xsbF) and W (GWrQ) sheets
S_COLS = [3.28, 5.62, 8.0, 10.38, 12.8, 15.2]
S_PIER_W, S_PIER_E = 1.12, 17.5      # corner pier east face, east end pier west face
W_COLS = [7.85]
W_RESP, W_PIER_N = 5.54, 9.8          # north end of the west arcade, corner pier north face
COL_R, CAP_W, CAP_H = 0.17, 0.27, 0.28
T_ARCH = 0.45                         # wall thickness at the arches
SCREEN = 1.0                          # glass screen behind the arch faces


def materials(B: Builder):
    standard_materials(B, {"plaster": (216, 210, 196)}, floor_pitch=4.0)
    stone = (210, 205, 194)
    B.material("stone", stone, texture=tx.grain(stone, low=0.03, fine=0.02, seed=61), tile=(2, 2),
               sem=("plaster", "object", "stone"))
    B.material("frieze", (150, 80, 60), texture=tx.grain((150, 80, 60), low=0.04, fine=0.02, seed=62), tile=(2, 2),
               sem=("plaster", "base", "stone"))
    tile = (150, 116, 100)
    B.material("roof", tile, texture=roof_tiles(tile), tile=(1.2, 1.2), sem=("roof", "base", "stone"))
    B.material("roof_ew", tile, texture=roof_tiles(tile, transpose=True), tile=(1.2, 1.2), sem=("roof", "base", "stone"))
    B.material("frame", (92, 86, 74), rough=0.6, sem=("metal", "object", "wood"))
    B.material("door", (88, 98, 96), rough=0.6, texture=tx.planks((88, 98, 96), boards=4, seed=63), tile=(1.0, 1.0))
    B.material("soffit", (214, 208, 196), texture=tx.grain((214, 208, 196), low=0.02, seed=64), tile=(2, 2))


def roof_tiles(base, n=256, channels=6, courses=3, seed=65, transpose=False):
    """Clay 'coppi' (barrel tiles) seen from above: rounded channels running down the slope, course joints across,
    a little tone variation per tile. Channels run along the image's vertical (texture v = world y); transpose for
    slopes falling east or west."""
    rng = np.random.default_rng(seed)
    x = (np.arange(n) + 0.5) / n * channels
    prof = np.abs(np.sin(np.pi * (x % 1.0)))            # 0 in the gutters between rows, 1 on the crowns
    h = np.tile(prof[None, :], (n, 1))
    y = (np.arange(n) + 0.5) / n * courses
    step = (y % 1.0)[:, None]
    h = h * (0.85 + 0.15 * step)                         # each tile rises a little towards its upper end
    tone = np.kron(1 + 0.07 * rng.normal(size=(courses, channels)), np.ones((n // courses + 1, n // channels + 1)))[:n, :n]
    shade = (0.62 + 0.38 * h) * tone * (1 + 0.025 * tx._periodic_noise(n, 1.6, seed))
    a = np.asarray(base, float)[None, None, :] * shade[..., None]
    if transpose:
        a, h = a.transpose(1, 0, 2), h.T
    return tx._img(a, relief=0.04, height=h)


# --- helpers ------------------------------------------------------------------------------------------------

def arch_curve(sl, sr, zs, z_apex, n=8, grow=0.0):
    """Pointed arch from spring sl to sr (springing at zs, apex z_apex), as (s, z) points left to right.
    grow > 0 gives the concentric curve that much further out (an archivolt), meeting in a point over the apex."""
    w = (sr - sl) / 2
    h = z_apex - zs
    r = (h * h + w * w) / (2 * w)
    cl, cr = sl + r, sr - r                               # centres of the left and right arcs
    th = np.arccos(np.clip((sl + w - cl) / r, -1, 1))    # angle of the apex seen from the left centre
    R = r + grow
    sm = sl + w
    if grow:
        tg = np.arccos(np.clip((sm - cl) / R, -1, 1))
        left = [(cl + R * np.cos(t), zs + R * np.sin(t)) for t in np.linspace(np.pi, tg, n)]
        right = [(cr - R * np.cos(t), zs + R * np.sin(t)) for t in np.linspace(tg, np.pi, n)]
    else:
        left = [(cl + R * np.cos(t), zs + R * np.sin(t)) for t in np.linspace(np.pi, th, n)]
        right = [(cr - R * np.cos(t), zs + R * np.sin(t)) for t in np.linspace(th, np.pi, n)]
    return left + right[1:]


def _dedupe(pts, eps=1e-6):
    out = []
    for p in pts:
        if not out or abs(p[0] - out[-1][0]) > eps or abs(p[1] - out[-1][1]) > eps:
            out.append(p)
    if len(out) > 2 and abs(out[0][0] - out[-1][0]) < eps and abs(out[0][1] - out[-1][1]) < eps:
        out.pop()
    return out


def wall_poly(w: Wall, mat, sz, depth=0.0, face=1):
    """Planar polygon in the wall plane from (s, z) points, front along the wall's outward normal (face=1)."""
    P = np.array([w.pt(s, z, depth) for s, z in _dedupe(sz)])
    w.b.poly3_out(mat, P, face * w.n)


def arcade(w: Wall, bays, s_end0, s_end1):
    """Arcade band of wall w between SPRING and BAND: pointed arches over the bays [(sl, sr), ...] (spring
    points), solid wall from s_end0 to the first and from the last to s_end1. Spandrels at depth 0, intrados to
    T_ARCH, a stone archivolt 4 cm proud."""
    curves = [arch_curve(sl, sr, SPRING, APEX_IN) for sl, sr in bays]
    mids = [(sl + sr) / 2 for sl, sr in bays]
    for i in range(len(bays) + 1):  # spandrels: one per gap between arches, and the two ends
        pts = []
        if i == 0:
            pts += [(s_end0, BAND), (s_end0, SPRING)]
        else:
            pts += [p for p in curves[i - 1] if p[0] >= mids[i - 1] - 1e-9]
        if i == len(bays):
            pts += [(s_end1, SPRING), (s_end1, BAND)]
        else:
            pts += [p for p in curves[i] if p[0] <= mids[i] + 1e-9]
        pts += [(pts[-1][0], BAND), (pts[0][0], BAND)]
        wall_poly(w, "plaster", pts)
    for (sl, sr), c, sm in zip(bays, curves, mids):
        w._opening("loggia", sl, sr, FLOOR, APEX_IN, 0.0)
        for (s0, z0), (s1, z1) in zip(c[:-1], c[1:]):  # intrados, facing into the opening
            P = [w.pt(s0, z0, 0), w.pt(s1, z1, 0), w.pt(s1, z1, T_ARCH), w.pt(s0, z0, T_ARCH)]
            w.b.poly3_out("stone", P, w.pt(sm, SPRING) - w.pt((s0 + s1) / 2, (z0 + z1) / 2))
        # archivolt: band between the intrados and a curve 0.18 m further out, 4 cm proud
        o = arch_curve(sl, sr, SPRING, APEX_IN, grow=0.18)
        wall_poly(w, "stone", o + c[::-1], depth=-0.04)
        for (s0, z0), (s1, z1) in zip(o[:-1], o[1:]):  # its outer edge
            P = [w.pt(s0, z0, -0.04), w.pt(s1, z1, -0.04), w.pt(s1, z1, 0), w.pt(s0, z0, 0)]
            w.b.poly3_out("stone", P, w.pt((s0 + s1) / 2, (z0 + z1) / 2) - w.pt(sm, SPRING))


def column(B: Builder, a, b):
    """Slender column: square base, 12-sided shaft, square capital (top 1 cm under the springing)."""
    B.box_ab("stone", a - 0.21, a + 0.21, b - 0.21, b + 0.21, FLOOR + 0.01, FLOOR + 0.15)
    ring = [(a + COL_R * np.cos(t), b + COL_R * np.sin(t)) for t in np.linspace(0, 2 * np.pi, 13)[:-1]]
    B.prism("stone", ring, FLOOR + 0.14, SPRING - CAP_H + 0.01)
    B.box_ab("stone", a - CAP_W, a + CAP_W, b - CAP_W, b + CAP_W, SPRING - CAP_H, SPRING - 0.01)


def balustrade(B: Builder, along_a: bool, s0, s1, c):
    """Balustrade on the column line c (b for an S run, a for a W run) from s0 to s1."""
    def box(u0, u1, v0, v1, z0, z1):
        if along_a:
            B.box_ab("stone", u0, u1, v0, v1, z0, z1)
        else:
            B.box_ab("stone", v0, v1, u0, u1, z0, z1)
    s0, s1 = s0 + 0.01, s1 - 0.01
    box(s0, s1, c - 0.13, c + 0.13, FLOOR + 0.002, BAL_LO)
    box(s0, s1, c - 0.11, c + 0.11, BAL_HI - 0.12, BAL_HI)
    n = max(2, int((s1 - s0) / 0.22))
    for k in range(n):
        m = s0 + (k + 0.5) * (s1 - s0) / n
        box(m - 0.05, m + 0.05, c - 0.05, c + 0.05, BAL_LO - 0.01, BAL_HI - 0.11)


def window(w: Wall, s0, s1, z0, z1, panes=2, surround=0.11):
    """Rectangular window with a stone surround 4 cm proud of the wall."""
    w.window(s0, s1, z0, z1, kind="glass", panes=panes, reveal=0.2)
    w.box("stone", s0 - surround, s1 + surround, z1, z1 + surround, -0.04, 0.0, faces="fLRtu")
    w.box("stone", s0 - surround, s1 + surround, z0 - surround, z0, -0.04, 0.0, faces="fLRtu")
    w.box("stone", s0 - surround, s0, z0, z1, -0.04, 0.0, faces="fL")
    w.box("stone", s1, s1 + surround, z0, z1, -0.04, 0.0, faces="fR")


def lancet(w: Wall, s0, s1, z0, zs, za, depth=0.18):
    """Pointed window light: rectangular hole up to the apex, stone fill in the head corners, glass recessed."""
    w.holes.append((s0, s1, z0, za))
    w._opening("window", s0, s1, z0, za, 0.0)
    c = arch_curve(s0, s1, zs, za, n=6)
    sm = (s0 + s1) / 2
    wall_poly(w, "stone", [(s0, za), (s0, zs)] + [p for p in c if p[0] <= sm + 1e-9])
    wall_poly(w, "stone", [p for p in c if p[0] >= sm - 1e-9] + [(s1, zs), (s1, za)])
    wall_poly(w, "glass", [(s0, z0), (s1, z0)] + c[::-1], depth=depth)
    w.side("stone", s0, 0, depth, z0, zs, face=1)
    w.side("stone", s1, 0, depth, z0, zs, face=-1)
    w.hquad("stone", s0, s1, 0, depth, z0, face=1)
    for (a0, b0), (a1, b1) in zip(c[:-1], c[1:]):
        P = [w.pt(a0, b0, 0), w.pt(a1, b1, 0), w.pt(a1, b1, depth), w.pt(a0, b0, depth)]
        w.b.poly3_out("stone", P, w.pt(sm, zs) - w.pt((a0 + a1) / 2, (b0 + b1) / 2))


def plaque(w: Wall, s0, s1, z0, z1, d=0.1):
    """Relief (coat of arms, lion of St Mark, inscription stone): a stone block standing proud of the wall."""
    w.box("stone", s0, s1, z0, z1, -d, 0.0, faces="fLRtu")


def downpipe(w: Wall, s, z0, z1):
    w.box("steel", s - 0.05, s + 0.05, z0, z1, -0.14, -0.04, faces="fbLR")


def cornice(w: Wall, s0, s1, overhang, mods=True, end_l=True, end_r=True):
    """Main cornice: red frieze (2 cm proud) with white modillions under the soffit (soffit and fascia are drawn
    with the roof edges)."""
    w.box("frieze", s0, s1, FRIEZE0, SOFF, -0.02, 0.0, faces="fu" + ("L" if end_l else "") + ("R" if end_r else ""))
    if mods:
        n = int((s1 - s0) / 0.62)
        for k in range(n):
            m = s0 + (k + 0.5) * (s1 - s0) / n
            w.box("stone", m - 0.07, m + 0.07, FRIEZE0 + 0.06, SOFF - 0.01, -min(0.32, overhang - 0.05), -0.02, faces="fLRu")


def roof_face(B: Builder, mat, abz):
    B.poly3_out(mat, B.W(abz), [0, 0, 1])


def roof_z_north(a, b=BN):
    """Height of the main roof over the line b (north part), for the gable wall."""
    if a <= RIDGE_A0:
        return EAVE + (RIDGE - EAVE) * (a - EAVE_W) / (RIDGE_A0 - EAVE_W)
    east = RIDGE - (RIDGE - EAVE) * (a - RIDGE_A0) / (VALLEY_A - RIDGE_A0)
    north = RIDGE - (RIDGE - EAVE) * (RIDGE_B - b) / (RIDGE_B - EAVE_N)
    return max(east, north)


def build() -> Builder:
    B = Builder(FRAME)
    materials(B)
    rise = (FLOOR - GROUND) / 4

    # ======================================================================================================
    # Square facade S (b = 10.5), s = a - AW
    # ======================================================================================================
    S = Wall(B, (AW, BS), (AE, BS), "S")
    S.check_outward((9, 5))
    sa = lambda a: a - AW
    bays = [(S_PIER_W, S_COLS[0] - CAP_W)] + [(p + CAP_W, q - CAP_W) for p, q in zip(S_COLS[:-1], S_COLS[1:])] + \
           [(S_COLS[-1] + CAP_W, S_PIER_E)]
    arcade(S, [(sa(x), sa(y)) for x, y in bays], 0.0, S.length)
    for a in S_COLS:
        column(B, a, BS - 0.22)
    # piers below the springing: corner pier (a 0.25-0.95) and east end pier (17.27-17.95)
    S.rect("plaster", 0.0, sa(S_PIER_W), FLOOR, SPRING, 0.0)
    S.rect("plaster", sa(S_PIER_E), S.length, FLOOR, SPRING, 0.0)
    S.side("plaster", sa(S_PIER_E), 0.0, SCREEN, FLOOR, SPRING, face=-1)
    S.side("plaster", sa(S_PIER_E), T_ARCH, SCREEN, SPRING, CEIL, face=-1)
    S.side("plaster", sa(S_PIER_W), 0.0, SCREEN - 0.0, FLOOR, SPRING, face=1)
    # first floor and cornice
    for a0, a1 in ((1.32, 2.36), (3.66, 4.7), (6.1, 7.14), (10.98, 12.02), (13.46, 14.54), (15.98, 17.02)):
        window(S, sa(a0), sa(a1), W1_SILL, W1_HEAD, panes=2)
    S.panel("plaster", 0.0, S.length, BAND, FRIEZE0)
    cornice(S, -0.02, S.length + 0.02, EAVE_S - BS)
    # reliefs: arms over the lion of St Mark over arms in the middle, arms between the arches
    plaque(S, sa(8.6), sa(9.4), 21.25, 22.36, 0.12)
    plaque(S, sa(8.54), sa(9.62), 20.15, 20.86, 0.06)
    plaque(S, sa(8.72), sa(9.4), 18.68, 19.68, 0.12)
    plaque(S, sa(3.8), sa(4.48), 18.7, 19.62, 0.12)
    plaque(S, sa(13.68), sa(14.36), 18.7, 19.62, 0.12)
    # gallery behind the arches: glass screen (cafe), dark above it, ceiling, underside of the arcade band
    S.rect("shop_glass", sa(S_PIER_W), sa(S_PIER_E), FLOOR, SPRING, SCREEN, face=1)
    S.rect("dark", sa(S_PIER_W), sa(S_PIER_E), SPRING, CEIL, SCREEN, face=1)
    S.hquad("plaster", sa(S_PIER_W), sa(S_PIER_E), T_ARCH, SCREEN, CEIL, face=-1)
    S.hquad("plaster", sa(S_PIER_W), sa(S_PIER_E), 0.0, T_ARCH, SPRING, face=-1)
    cb = BS - 0.22
    for a0, a1 in ((S_PIER_W, S_COLS[0] - COL_R), (S_COLS[0] + COL_R, S_COLS[1] - COL_R),
                   (S_COLS[4] + COL_R, S_COLS[5] - COL_R), (S_COLS[5] + COL_R, S_PIER_E)):
        balustrade(B, True, a0, a1, cb)

    # ======================================================================================================
    # West facade W (a = 0.25), s = b - BN (north end at s 0)
    # ======================================================================================================
    W = Wall(B, (AW, BN), (AW, BS), "W")
    W.check_outward((9, 5))
    sb = lambda b: b - BN
    wbays = [(W_RESP, W_COLS[0] - CAP_W), (W_COLS[0] + CAP_W, W_PIER_N)]
    arcade(W, [(sb(x), sb(y)) for x, y in wbays], sb(W_RESP), W.length - T_ARCH)
    for b in W_COLS:
        column(B, AW + 0.22, b)
    W.rect("plaster", sb(W_PIER_N), W.length, FLOOR, SPRING, 0.0)       # corner pier, west face
    W.side("plaster", sb(W_PIER_N), 0.0, SCREEN, FLOOR, SPRING, face=-1)
    W.side("plaster", sb(W_RESP), 0.0, SCREEN, FLOOR, SPRING, face=1)
    W.side("plaster", sb(W_RESP), T_ARCH, SCREEN, SPRING, CEIL, face=1)
    W.hquad("plaster", sb(W_RESP), sb(W_PIER_N), 0.0, T_ARCH, SPRING, face=-1)
    W.rect("shop_glass", sb(W_RESP), sb(W_PIER_N), FLOOR, SPRING, SCREEN, face=1)
    W.rect("dark", sb(W_RESP), sb(BS - SCREEN), SPRING, CEIL, SCREEN, face=1)
    W.hquad("plaster", sb(W_RESP), sb(BS - SCREEN), T_ARCH, SCREEN, CEIL, face=-1)
    balustrade(B, False, W_RESP, W_COLS[0] - COL_R, AW + 0.22)
    balustrade(B, False, W_COLS[0] + COL_R, W_PIER_N, AW + 0.22)
    # north part: plain wall with the bifora (two pointed lights, central colonnette) and a small relief
    lancet(W, sb(1.58), sb(2.36), 16.92, 17.94, 18.54)
    lancet(W, sb(2.56), sb(3.34), 16.92, 17.94, 18.54)
    W.box("stone", sb(2.38), sb(2.54), 16.92, 17.94, -0.03, 0.0, faces="fLR")   # colonnette between the lights
    W.box("stone", sb(1.44), sb(3.48), 16.82, 16.92, -0.06, 0.0, faces="fLRtu")  # sill
    plaque(W, sb(4.76), sb(5.21), 18.15, 18.86, 0.06)
    for b0, b1 in ((2.44, 3.4), (6.18, 7.16), (8.38, 9.36)):
        window(W, sb(b0), sb(b1), W1_SILL, W1_HEAD, panes=2)
    W.panel("plaster", 0.0, sb(W_RESP), G, BAND)  # north part below the band (bifora); above it one panel
    W.panel("plaster", 0.0, W.length, BAND, FRIEZE0)
    W.box("stone", 0.0, sb(W_RESP), G, 12.95, -0.04, 0.0, faces="ftL")         # plinth
    downpipe(W, sb(4.2), 12.97, SOFF)
    cornice(W, 0.0, W.length, AW - EAVE_W, end_r=False)
    # the Madonna on the corner, on a bracket over the corner pier (stands proud of both faces)
    B.box_ab("stone", AW - 0.12, AW + 0.55, BS - 0.55, BS + 0.12, 16.95, 17.2)
    B.box_ab("stone", AW - 0.06, AW + 0.45, BS - 0.45, BS + 0.06, 17.2, 18.85)

    # stylobate (arcade floor), benches along its front, steps up in the middle
    B.prism("stone", [(AW - 0.1, W_RESP), (AW + SCREEN, W_RESP), (AW + SCREEN, BS - SCREEN), (AE, BS - SCREEN),
                      (AE, BS + 0.1), (AW - 0.1, BS + 0.1)], G, FLOOR, skip_edges=(0, 1, 2, 3))
    for a0, a1, b0, b1 in ((AW, 5.0, BS + 0.11, BS + 0.65), (12.95, AE, BS + 0.11, BS + 0.65),
                           (AW - 0.65, AW - 0.11, W_RESP, BS + 0.65)):
        B.box_ab("stone", a0, a1, b0, b1, 12.85, 13.0)                              # bench seat
        along = (a1 - a0) > (b1 - b0)
        n = max(2, int(max(a1 - a0, b1 - b0) / 0.9))
        for k in range(n + 1):
            t = k / n
            if along:
                m = a0 + 0.1 + t * (a1 - a0 - 0.2)
                B.box_ab("stone", m - 0.08, m + 0.08, b0 + 0.08, b1 - 0.08, G, 12.84)
            else:
                m = b0 + 0.1 + t * (b1 - b0 - 0.2)
                B.box_ab("stone", a0 + 0.08, a1 - 0.08, m - 0.08, m + 0.08, G, 12.84)
    for k in range(4):  # k = 0 lowest; stacked slabs, no back faces (they sit against the stylobate)
        a0, a1, b0, b1 = 5.0 + 0.01 * k, 12.95 - 0.01 * k, BS + 0.1, BS + 0.1 + (4 - k) * 0.33
        B.prism("stone", [(a0, b0), (a1, b0), (a1, b1), (a0, b1)], G if k == 0 else GROUND + k * rise,
                GROUND + (k + 1) * rise - (0.005 if k == 3 else 0.0), skip_edges=(0,))

    # ======================================================================================================
    # Annex front SE (b = 9.05), s = a - AE
    # ======================================================================================================
    X = Wall(B, (AE, BX), (AX, BX), "SE")
    X.check_outward((20, 5))
    sx = lambda a: a - AE
    X.window(sx(18.61), sx(19.64), *X_DOOR, kind="door", panes=2, reveal=0.15)
    for a0, a1 in ((18.61, 19.58), (20.57, 21.53)):
        window(X, sx(a0), sx(a1), *X_F1, panes=2, surround=0.09)
        window(X, sx(a0), sx(a1), *X_F2, panes=2, surround=0.09)
    X.panel("plaster", 0.0, X.length, G, X_CORN)
    X.box("stone", 0.0, X.length + 0.06, X_CORN, X_SOFF, -0.06, 0.0, faces="fRu")
    for k in range(4):  # steps up to the door and the arcade floor
        X.box("stone", 0.0, 2.35 - 0.01 * k, G, GROUND + (k + 1) * rise - 0.004 * k, -(BS - BX + 0.1) + k * 0.36, 0.0,
              faces="fRt")
    # main block's east end between the annex front and the square facade (a = 17.95, b 9.05-10.5)
    P = Wall(B, (AE, BS), (AE, BX), "E pier")
    P.check_outward((9, 5))
    P.panel("plaster", 0.0, P.length, FLOOR, FRIEZE0)
    P.panel("stone", 0.0, P.length, G, FLOOR, depth=-0.0)
    cornice(P, 0.0, P.length, EAVE_E - AE, mods=False, end_l=False, end_r=False)

    # ======================================================================================================
    # Annex east wall E (a = 22.54), s = 9.05 - b: plain, one door with a barred side light, downpipes
    # ======================================================================================================
    E = Wall(B, (AX, BX), (AX, BXN), "E")
    E.check_outward((20, 5))
    E.window(5.9, 6.7, GROUND + 0.05, 14.95, kind="door", panes=1, reveal=0.12)
    E.window(5.06, 5.85, GROUND + 0.6, 14.95, kind="dark", panes=4, reveal=0.12)
    E.panel("plaster", 0.0, E.length, G, X_CORN)
    E.box("stone", 0.0, E.length, X_CORN, X_SOFF, -0.06, 0.0, faces="fu")
    downpipe(E, 0.12, 12.4, X_SOFF)
    downpipe(E, 8.5, 12.4, X_SOFF)

    # ======================================================================================================
    # Hidden walls (INFERRED): annex north, main block north (gable), main block east above the annex
    # ======================================================================================================
    XN = Wall(B, (AX, BXN), (AE, BXN), "annex N")
    XN.check_outward((20, 5))
    XN.panel("plaster", 0.0, XN.length, G, X_SOFF)
    N = Wall(B, (AE, BN), (AW, BN), "N")
    N.check_outward((9, 5))
    a_v = RIDGE_A0 + (VALLEY_A - RIDGE_A0) * (RIDGE_B - BN) / (RIDGE_B - EAVE_N)
    top = [(AE, roof_z_north(AE) - 0.15), (a_v, roof_z_north(a_v) - 0.15), (RIDGE_A0, RIDGE - 0.15),
           (AW, roof_z_north(AW) - 0.15)]
    wall_poly(N, "plaster", [(0.0, G), (N.length, G)] + [(AE - a, z) for a, z in reversed(top)])
    EM = Wall(B, (AE, BX), (AE, BN), "main E")
    EM.check_outward((9, 5))
    EM.panel("plaster", 0.0, EM.length, X_EAVE - 0.2, SOFF)

    # ======================================================================================================
    # Roofs
    # ======================================================================================================
    roof_face(B, "roof", [(EAVE_W, EAVE_S, EAVE), (EAVE_E, EAVE_S, EAVE), (RIDGE_A1, RIDGE_B, RIDGE), (RIDGE_A0, RIDGE_B, RIDGE)])
    roof_face(B, "roof_ew", [(EAVE_W, EAVE_S, EAVE), (RIDGE_A0, RIDGE_B, RIDGE), (RIDGE_A0, EAVE_N, RIDGE), (EAVE_W, EAVE_N, EAVE)])
    roof_face(B, "roof_ew", [(RIDGE_A0, RIDGE_B, RIDGE), (VALLEY_A, EAVE_N, EAVE), (RIDGE_A0, EAVE_N, RIDGE)])
    roof_face(B, "roof", [(RIDGE_A0, RIDGE_B, RIDGE), (RIDGE_A1, RIDGE_B, RIDGE), (EAVE_E, EAVE_N, EAVE), (VALLEY_A, EAVE_N, EAVE)])
    roof_face(B, "roof_ew", [(RIDGE_A1, RIDGE_B, RIDGE), (EAVE_E, EAVE_S, EAVE), (EAVE_E, EAVE_N, EAVE)])
    # eaves: soffits and fascias (S, W, E; north slope east of the valley); verge under the north gable
    B.flat("soffit", [(EAVE_W, BS), (EAVE_E, BS), (EAVE_E, EAVE_S), (EAVE_W, EAVE_S)], SOFF, up=False)
    B.flat("soffit", [(EAVE_W, EAVE_N), (AW, EAVE_N), (AW, BS), (EAVE_W, BS)], SOFF, up=False)
    B.flat("soffit", [(AE, BN), (EAVE_E, BN), (EAVE_E, BS), (AE, BS)], SOFF, up=False)
    B.flat("soffit", [(VALLEY_A, EAVE_N), (EAVE_E, EAVE_N), (EAVE_E, BN), (VALLEY_A, BN)], SOFF, up=False)
    centre = B.W([9.0, 5.0, 0])
    for p, q in (((EAVE_W, EAVE_S), (EAVE_E, EAVE_S)), ((EAVE_W, EAVE_N), (EAVE_W, EAVE_S)),
                 ((EAVE_E, EAVE_S), (EAVE_E, EAVE_N)), ((EAVE_E, EAVE_N), (VALLEY_A, EAVE_N))):
        quad = B.W([[*p, SOFF], [*q, SOFF], [*q, EAVE], [*p, EAVE]])
        mid = (np.asarray(p) + np.asarray(q)) / 2
        B.poly3_out("soffit", quad, B.W([*mid, 0]) - centre)
    for a0, a1 in ((EAVE_W, RIDGE_A0), (RIDGE_A0, VALLEY_A)):
        z0, z1 = roof_z_north(a0, EAVE_N), roof_z_north(a1, EAVE_N)
        q = [(a0, EAVE_N, z0 - 0.15), (a1, EAVE_N, z1 - 0.15), (a1, BN, z1 - 0.15), (a0, BN, z0 - 0.15)]
        B.poly3_out("soffit", B.W(q), [0, 0, -1])
        B.poly3_out("soffit", B.W([q[0], q[1], (a1, EAVE_N, z1), (a0, EAVE_N, z0)]), B.W([0, -1, 0]) - B.W([0, 0, 0]))

    # annex roof: east plane from the main block's wall (24.0) to the east eave (22.9), hips south and north
    k_s = 0.43
    bs_top = XEAVE_S - (X_TOP - X_EAVE) / k_s
    bn_top = XEAVE_N + (X_TOP - X_EAVE) / k_s
    roof_face(B, "roof_ew", [(XEAVE_E, XEAVE_S, X_EAVE), (XEAVE_E, XEAVE_N, X_EAVE), (AE, bn_top, X_TOP), (AE, bs_top, X_TOP)])
    roof_face(B, "roof", [(AE, XEAVE_S, X_EAVE), (XEAVE_E, XEAVE_S, X_EAVE), (AE, bs_top, X_TOP)])
    roof_face(B, "roof", [(XEAVE_E, XEAVE_N, X_EAVE), (AE, XEAVE_N, X_EAVE), (AE, bn_top, X_TOP)])
    B.flat("soffit", [(AE, BX), (XEAVE_E, BX), (XEAVE_E, XEAVE_S), (AE, XEAVE_S)], X_SOFF, up=False)
    B.flat("soffit", [(AX, BXN), (XEAVE_E, BXN), (XEAVE_E, BX), (AX, BX)], X_SOFF, up=False)
    B.flat("soffit", [(AE, XEAVE_N), (XEAVE_E, XEAVE_N), (XEAVE_E, BXN), (AE, BXN)], X_SOFF, up=False)
    xc = B.W([20.2, 4.5, 0])
    for p, q in (((AE, XEAVE_S), (XEAVE_E, XEAVE_S)), ((XEAVE_E, XEAVE_S), (XEAVE_E, XEAVE_N)),
                 ((XEAVE_E, XEAVE_N), (AE, XEAVE_N))):
        quad = B.W([[*p, X_SOFF], [*q, X_SOFF], [*q, X_EAVE], [*p, X_EAVE]])
        mid = (np.asarray(p) + np.asarray(q)) / 2
        B.poly3_out("soffit", quad, B.W([*mid, 0]) - xc)
    return B


if __name__ == "__main__":
    from tools.build import main

    main(["b100200000100015300"])
