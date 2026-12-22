"""Building 100200000315444915 (Koper, Titov trg: the white palazzo on the west side of the square), described from
the facade sheets and the lidar.

An L-shaped, three-storey rendered palazzo under a hipped roof of terracotta tiles (coppi):
  - the main block along the square (east facade E, 37.9 m, b = 19.95) and the north wing (a 23.8-37.55) running
    west to a lane; a courtyard (cafe, trees, a modern building) lies west of the main block, south of the wing;
  - E facade: white render, Istrian-stone window surrounds; ground floor with carved stone frames, iron grilles and
    three doors, a pedimented portal at the south end and a round-arched main portal (a 29.4-33) in a stone block
    under a cornice with a balconette; piano nobile with hooded windows on moulded sills; second floor with small
    square windows (south part) and four round-arched windows (north part); a moulded cornice under the eaves;
  - north face N: five window columns, stone plaques on the ground floor (one oblique panorama);
  - west face of the wing WW: mostly blank, with a Venetian Gothic two-light window (bifora, ogee heads) on the
    piano nobile, a blocked window frame below it, a small stone-framed square and a small top window;
  - roof: one pitch (0.31, about 17 degrees) everywhere, the main ridge (26.8) dying into the wing's hipped roof
    (ridge 27.5); a gable at the south end against the lower neighbour; two skylights on the wing's west slope.

Coordinates: building frame (a, b, z); a northwards along the square facade, b eastwards (towards the square),
z absolute height as in the lidar. Wall lines, eaves, ridges and the gable are lidar (tools.probe and the roof sheet);
every opening on E was read off per-panorama sheets (suZr, 5NYQ, hs3z, xsbF agree to ~0.1 m; the merged sheet
out/<name>/sheets/E_grid*.jpg), N off one oblique panorama (GWrQ), WW off VvJZ (scaled to the lidar corners), C off
VvJZ above the trees. Where the 2013-14 and 2024 photos differ, the 2024 one (NkO0) wins: the piano nobile window at
a 2.2 is shown closed (shutters open in 2014), the roof tiles have the 2024 orange.

Poses: the job's COLMAP poses (photo points 0.58 m median from the lidar) doubled storeys and pasted other buildings
into the first sheets. Every job panorama was refitted to the roof edges of the buildings around the square
(models/b100200000315444915_posefit.py, a copy of the Loggia's fit); u_Po8 and qusY were dropped after the
per-panorama sheets showed them stretched (POSE_BAD).

Build:  uv run python -m tools.build b100200000315444915   (see .claude/skills/build-building/SKILL.md)
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from PIL import Image
import shapely
from shapely.geometry import Polygon

from p3d import facade_materials as fm
from p3d import textures as tx
from p3d.frame import Frame
from p3d.kit import Builder, Wall

JOB = "100200000315444915"
ID = "100200000315444915"
INFERRED = [
    "courtyard face of the main block (C): only three top-floor windows are seen above the trees; the lower floors, "
    "the door and the other windows follow that row",
    "south face of the wing towards the courtyard (WS, a 23.8): openings follow the facade rhythm",
    "south gable above the neighbour's roof: plain render (no panorama sees it)",
    "north face N: window columns and plaques from one oblique panorama, levels taken from the E facade",
    "west face WW: positions scaled from one panorama to the lidar corners",
    "eave overhang on the north face (the lidar shows almost none; drawn like the others)",
    "roof: hip and ridge caps, gutters, skylights and vents from the orthophoto and lidar only (no panorama sees the roof)",
]

# Poses fitted to the lidar building edges around the square (models/b100200000315444915_posefit.py); panoramas
# whose fit was checked and found wrong, or that see too few edges, are left out.
POSE_BAD: set[str] = {"u_Po8QHliMimgzue5dIaKQ", "qusY_eET84WclVtxw6l9Cw",  # E sheets stretched / doubled
                       "0ba-RuPJm-7mpZncQlfTjw", "Wv5FHfe-X2voLdepcUiheg"}  # E sheets 0.3-0.5 m high against the lidar eave
_POSE_FILE = Path(__file__).parent / "data" / "building_poses" / "b100200000315444915.json"
POSES = {pid: ({"skip": True} if v["fit"].get("kept") != "fit" or pid in POSE_BAD else v)
         for pid, v in json.loads(_POSE_FILE.read_text()).items()}

# a northwards along the square facade, b eastwards (towards the square)
FRAME = Frame([-15.59, -21.39], [0.062479764048740595, 0.9980462309354282])

# --- plan (lidar wall points between 14 and 24 m, roof edges) -----------------------------------------------
BE = 19.95                       # square facade (E)
AN = 37.55                       # north face
AWS = 23.8                       # wing south face (courtyard)
WW_N, WW_S = (AN, 0.45), (AWS, -0.1)     # west face of the wing (slightly skewed)
C_N, C_S = (AWS, 10.8), (0.5, 9.97)      # courtyard face of the main block
GAB_E = (-0.35, BE)                      # south gable from C_S to here (roof edge)
E0 = GAB_E[0]                            # south end of the E wall; E-sheet s = a

RING = [GAB_E, (AN, BE), WW_N, WW_S, C_N, C_S]   # outline; edges: E, N, WW, WS, C, gable

SHEETS = {
    "E": {"left": (0.0, BE), "right": (AN, BE), "z1": 27.0},
    "N": {"left": (AN, BE), "right": WW_N, "z1": 27.0},
    "WW": {"left": WW_N, "right": WW_S, "z1": 27.0},
    "C": {"left": C_N, "right": C_S, "z1": 27.0},
}

SWATCHES = {
    "plaster": [("E", 8.0, 9.5, 21.5, 22.5), ("E", 14.5, 16.0, 17.0, 18.0), ("E", 24.5, 25.8, 21.5, 22.5)],
    "stone": [("E", 0.2, 1.0, 13.0, 15.5), ("E", 29.5, 30.0, 13.5, 16.0), ("E", 3.6, 4.3, 13.0, 15.5)],
    "door_brown": [("E", 1.4, 3.2, 13.2, 15.6), ("E", 30.3, 31.7, 13.2, 16.0)],
    "roof_ns": [("ROOF", 26.0, 35.0, 3.0, 6.0), ("ROOF", 5.0, 20.0, 16.0, 19.0)],
}

SHOTS = [   # absolute heights (ground 12.3)
    {"name": "close_e", "eye": (18, 42, 17), "target": (18, BE, 19), "fov_deg": 62},
    {"name": "close_ne", "eye": (52, 36, 19), "target": (34, 14, 19), "fov_deg": 60},
    {"name": "close_ww", "eye": (30, -12, 16), "target": (30, 0, 19), "fov_deg": 60},
    {"name": "top", "eye": (24, 10.5, 70), "target": (24, 10.6, 25), "fov_deg": 45},
    {"name": "valley", "eye": (12, 2, 36), "target": (25, 12, 25), "fov_deg": 50},
    {"name": "portal", "eye": (31, 30, 14.5), "target": (31, BE, 16.5), "fov_deg": 50},
    {"name": "south", "eye": (4, 30, 15.5), "target": (2, BE, 16), "fov_deg": 50},
]

# --- levels (lidar; window rows from the E sheets) ----------------------------------------------------------
GROUND = 12.34                   # square in front of E (lidar class 2); N 12.55, lane west 12.8, courtyard 12.85
G = 12.0                         # walls start 0.3 m below the lowest adjacent ground
PLINTH = 13.1                    # stone plinth band top
Z0, K, OVH = 25.25, 0.31, 0.3    # roof plane at the wall line, pitch (rise per metre), eave overhang
EDGE = Z0 - K * OVH              # roof edge height
SOFF = EDGE - 0.12               # soffit of the eaves, top of the walls
CORN = SOFF - 0.24               # bottom of the moulded cornice
CD = 0.18                        # cornice projection
GF = (13.95, 15.6)               # ground-floor windows: grille (stone frame 13.75-15.8)
P1 = (18.95, 20.75)              # piano nobile glass (frame 18.85-20.9, hood to 21.1, sill 18.6-18.85)
P2 = (23.1, 24.4)                # second-floor square windows (frame 22.95-24.55)
FW = 0.12                        # width of the stone window surrounds

# --- E facade (s = a; from the sheets) ------------------------------------------------------------------------
E_P2 = [2.23, 7.02, 10.72, 13.53, 17.1, 19.85, 23.45]      # centres of the square top windows
E_P2_ARCH = [26.83, 29.83, 32.78, 35.7]                     # round-arched top windows
E_P1 = [2.23, 7.04, 10.72, 13.53, 17.1, 19.9, 23.5, 27.3, 31.3, 35.5]
E_GF_WIN = [7.03, 10.7, 13.58, 17.2, 19.8, 23.4]
E_GF_DOOR = [(8.35, 9.5), (14.8, 15.9), (21.1, 22.2)]       # door leaves; carved frames 0.25 wide
E_GF_ARCH = [27.25, 35.33]                                   # arched ground-floor windows
PORTAL = (29.4, 32.95, 30.05, 31.9)                           # stone block and arch opening
PED = (0.0, 4.45, 1.12, 3.45)                                 # pedimented portal: surround and door
PIPES_E = [5.2, 18.5, 37.1]

N_P1 = [1.95, 5.9, 9.8, 13.6, 17.4]                           # N: s from the east end
N_P2 = [5.9, 9.8, 13.6]
N_GF = [1.95, 5.9, 9.7, 17.0]
N_PLAQUES = [(3.5, 4.5, 14.6, 16.6), (7.1, 8.1, 14.6, 16.4), (11.9, 13.0, 14.5, 16.5)]


# ============================================================================================================
# materials
# ============================================================================================================

def coppi(base=(178, 96, 66), n=256, channels=8, courses=4, seed=61, along_u=True) -> Image.Image:
    """Mediterranean barrel tiles: cover tiles and channels running down the slope, course laps across, a tone
    difference per tile. along_u: the channels run along u (the image's rows), else along v."""
    rng = np.random.default_rng(seed)
    X, Y = np.meshgrid(np.arange(n) / n * courses, np.arange(n) / n * channels)  # X down the slope, Y across
    prof = 0.5 + 0.5 * np.cos(2 * np.pi * Y)                  # 1 on the cover tiles, 0 in the channels
    col = np.floor(Y + 0.5).astype(int)
    lap = (X + 0.5 * (col % 2)) % 1.0
    step = np.clip(1.0 - lap * 3.0, 0, 1) * 0.35               # each tile's lower end stands up over the next
    h = 0.75 * prof + 0.25 * step
    tone = 1 + 0.07 * rng.normal(size=(channels + 1, courses + 1))
    T = tone[col % channels, np.floor(X + 0.5 * (col % 2)).astype(int) % courses]
    v = T * (0.78 + 0.3 * h) * (1 + 0.03 * tx._periodic_noise(n, 1.6, seed)) * (1 + 0.02 * rng.normal(size=(n, n)))
    a = np.asarray(base, float)[None, None, :] * v[..., None]
    if not along_u:
        a, h = a.transpose(1, 0, 2).copy(), h.T.copy()
    return tx._img(a, relief=0.03, height=h)


def grille_glass(w=128, h=192, cells=(5, 8), seed=62) -> Image.Image:
    """Ground-floor window behind a diagonal iron grille: dark glass and a black lattice."""
    g = np.asarray(fm.window_glass(h=h, w=w, seed=seed).convert("RGB"), float).copy()
    yy, xx = np.mgrid[0:h, 0:w]
    u, v = xx / w * cells[0], yy / h * cells[1]
    d1, d2 = np.abs(((u + v) % 1.0) - 0.5), np.abs(((u - v) % 1.0) - 0.5)
    bars = np.minimum(0.5 - d1, 0.5 - d2) < 0.07
    g[bars] = (32, 32, 32)
    return tx._img(g, relief=0.02, height=1.0 - bars)


def stone_carved(base=(208, 204, 192), n=128, seed=63) -> Image.Image:
    """Istrian stone with a carved lozenge pattern (the ground-floor surrounds)."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:n, 0:n] / n * 4
    d = np.abs((xx % 1) - 0.5) + np.abs((yy % 1) - 0.5)
    h = 1 - np.clip(np.abs(d - 0.32) * 6, 0, 1) * 0.6
    v = (0.9 + 0.1 * h) * (1 + 0.03 * tx._periodic_noise(n, 1.7, seed)) * (1 + 0.012 * rng.normal(size=(n, n)))
    return tx._img(np.asarray(base, float)[None, None, :] * v[..., None], relief=0.012, height=h)


def materials(B: Builder):
    white, stone = (216, 213, 204), (212, 207, 192)   # tools.swatches; the render is a warm white
    B.material("plaster", white, texture=fm.render_plaster(white, mottle=0.03, seed=71), tile=(6, 6))
    B.material("stone", stone, texture=tx.grain(stone, low=0.04, fine=0.02, seed=72), tile=(1.5, 1.5),
               sem=("plaster", "object", "stone"))
    B.material("stone_carved", stone, texture=stone_carved(stone), tile=(0.5, 0.5), sem=("plaster", "object", "stone"))
    tile = (180, 98, 68)
    B.material("roof_ns", tile, texture=coppi(tile, along_u=False), tile=(1.6, 1.6), sem=("roof", "base", "stone"))
    B.material("roof_ew", tile, texture=coppi(tile, along_u=True), tile=(1.6, 1.6), sem=("roof", "base", "stone"))
    B.material("soffit", (204, 199, 188), texture=tx.grain((204, 199, 188), low=0.03, seed=74), tile=(2, 2))
    B.material("glass", (46, 56, 70), rough=0.08, metal=0.15, texture=fm.window_glass(), uv="fit")
    B.material("grille", (52, 56, 60), rough=0.3, metal=0.3, texture=grille_glass(), uv="fit", sem=("glass", "object", "glass"))
    B.material("frame", (226, 224, 216), rough=0.6, sem=("furniture", "object", "wood"))  # white casements
    door = (66, 47, 39)
    B.material("door_brown", door, rough=0.7, texture=tx.planks(door, boards=8, seed=75).transpose(Image.Transpose.ROTATE_90),
               uv="fit")
    B.material("iron", (40, 40, 42), rough=0.5, metal=0.6, texture=tx.mesh(base=(60, 60, 62), rails=True), uv="tile_u",
               tile=(0.8, 1), sem=("ironwork", "object", "metal"))
    B.material("pipe", (88, 84, 80), rough=0.5, metal=0.5, sem=("metal", "object", "metal"))
    B.material("dark", (40, 38, 36), rough=0.9, sem=("other", "object", "stone"))
    B.material("roof_cap", (172, 94, 66), texture=tx.grain((172, 94, 66), low=0.06, fine=0.03, seed=76), tile=(1, 1),
               sem=("roof", "object", "stone"))
    B.material("skylight", (60, 72, 86), rough=0.1, metal=0.3, sem=("glass", "object", "glass"))


# ============================================================================================================
# openings and stone parts
# ============================================================================================================

def surround(w: Wall, s0, s1, z0, z1, fw=FW, d=0.05, mat="stone", top=True, bottom=True):
    """Stone band around an opening s0..s1, z0..z1, standing d proud of the wall. Head and sill pieces run full
    width; the jambs have no end faces where they meet them."""
    if top:
        w.box(mat, s0 - fw, s1 + fw, z1, z1 + fw, -d, 0.0, faces="fLRtu")
    if bottom:
        w.box(mat, s0 - fw, s1 + fw, z0 - fw, z0, -d, 0.0, faces="fLRtu")
    for a, b in ((s0 - fw, s0), (s1, s1 + fw)):
        w.box(mat, a, b, z0, z1, -d, 0.0, faces="fLR")


def stone_window(w: Wall, sc, width, z0, z1, kind="glass", hood=False, sill=True, fw=FW, mat="stone", panes=2):
    """Rectangular window (glass width `width` centred on sc) with a stone surround, optional hood and sill."""
    s0, s1 = sc - width / 2, sc + width / 2
    w.window(s0, s1, z0, z1, kind=kind, panes=panes, reveal=0.18, frame=0.07)
    surround(w, s0, s1, z0, z1, fw=fw, mat=mat, top=not hood, bottom=not sill)
    if hood:  # cornice over the window: frieze and a projecting cap
        w.box(mat, s0 - fw, s1 + fw, z1, z1 + 0.12, -0.05, 0.0, faces="fLR")
        w.box(mat, s0 - fw - 0.08, s1 + fw + 0.08, z1 + 0.12, z1 + 0.26, -0.13, 0.0, faces="fLRtu")
    if sill:
        w.box(mat, s0 - fw - 0.05, s1 + fw + 0.05, z0 - fw - 0.1, z0, -0.09, 0.0, faces="fLRtu")


def head_curve(sc, zs, r, kind="round", n=10):
    """Points of an arch head from the left springing to the right one: round, or ogee (Venetian Gothic)."""
    if kind == "round":
        th = np.linspace(np.pi, 0, n + 1)
        return np.c_[sc + r * np.cos(th), zs + r * np.sin(th)]
    t = np.linspace(-1, 1, n + 1)
    y = 1.25 * r * (0.62 * np.sqrt(np.clip(1 - t ** 2, 0, 1)) + 0.38 * (1 - np.abs(t)) ** 1.6)
    return np.c_[sc + r * t, zs + y]


def _slice(B, mat, w, a0, b0, a1, b1, top, depth):
    """Wall piece between an arch curve segment and the level `top` above it (no repeated corners)."""
    pts = [(a0, b0), (a1, b1), (a1, top), (a0, top)]
    keep = [p for i, p in enumerate(pts) if abs(p[1] - pts[i - 1][1]) > 1e-9 or abs(p[0] - pts[i - 1][0]) > 1e-9]
    if len(keep) >= 3:
        B.poly3_out(mat, [w.pt(x, z, depth) for x, z in keep], w.n)


def arch_opening(w: Wall, s0, s1, z0, zs, fill, depth=0.2, kind="round", front=0.0, band=0.0, band_d=0.05,
                 band_mat="stone", reveal_mat=None, n=10, keystone=False):
    """Arched opening s0..s1 from z0, springing at zs: reveal to `depth`, `fill` (glass / door) at the back.
    front < 0: the opening starts in a proud block whose front is at depth `front` (the caller draws the block and
    cuts the wall). band > 0: a stone band of that width around the opening, band_d proud of the wall plane."""
    rm = reveal_mat or w.mat
    r, sc = (s1 - s0) / 2, (s0 + s1) / 2
    P = head_curve(sc, zs, r, kind, n)
    apex = float(P[:, 1].max())
    B = w.b
    f0 = front
    if band > 0:
        Q = head_curve(sc, zs, r + band, kind, n)
        apq = float(Q[:, 1].max())
        w.holes.append((s0 - band, s1 + band, z0, apq))
    elif front == 0.0:
        w.holes.append((s0, s1, z0, apex))
    w._opening("window", s0, s1, z0, apex, 0.0)
    ctr = w.pt(sc, zs, (f0 + depth) / 2)
    d_in = -band_d if band > 0 else f0      # the reveal starts at the band's front
    w.side(rm, s0, d_in, depth, z0, zs, face=1)
    w.side(rm, s1, d_in, depth, z0, zs, face=-1)
    w.hquad(rm, s0, s1, f0, depth, z0, face=1)
    for i in range(n):
        q = [w.pt(*P[i], d_in), w.pt(*P[i + 1], d_in), w.pt(*P[i + 1], depth), w.pt(*P[i], depth)]
        B.poly3_out(rm, q, ctr - np.mean(q, 0))
    # fill as a fan from the springing centre (the kit's ear clipping winds some facing directions inwards)
    c = w.pt(sc, zs, depth)
    B.poly3_out(fill, [w.pt(s0, z0, depth), w.pt(s1, z0, depth), w.pt(s1, zs, depth), w.pt(s0, zs, depth)], w.n)
    for i in range(n):
        B.poly3_out(fill, [c, w.pt(*P[i], depth), w.pt(*P[i + 1], depth)], w.n)
    if band > 0:
        fb = -band_d
        w.rect(band_mat, s0 - band, s0, z0, zs, fb, face=1)
        w.rect(band_mat, s1, s1 + band, z0, zs, fb, face=1)
        for i in range(n):
            B.poly3_out(band_mat, [w.pt(*P[i], fb), w.pt(*P[i + 1], fb), w.pt(*Q[i + 1], fb), w.pt(*Q[i], fb)], w.n)
        w.side(band_mat, s0 - band, fb, 0.0, z0, zs, face=-1)
        w.side(band_mat, s1 + band, fb, 0.0, z0, zs, face=1)
        oc = w.pt(sc, zs, 0.0)
        for i in range(n):
            q = [w.pt(*Q[i], fb), w.pt(*Q[i + 1], fb), w.pt(*Q[i + 1], 0.0), w.pt(*Q[i], 0.0)]
            B.poly3_out(band_mat, q, np.mean(q, 0) - oc)
        for i in range(n):  # wall surface between the outer curve and the rectangle cut out of the wall
            (a0, b0), (a1, b1) = Q[i], Q[i + 1]
            _slice(B, w.mat, w, a0, b0, a1, b1, apq, 0.0)
        if keystone:
            w.box(band_mat, sc - 0.1, sc + 0.1, apex + 0.02, apq + 0.08, -band_d - 0.04, -band_d, faces="fLRtu")
    elif front == 0.0:
        for i in range(n):
            (a0, b0), (a1, b1) = P[i], P[i + 1]
            _slice(B, w.mat, w, a0, b0, a1, b1, apex, 0.0)
    return P, apex


def proud_block_with_arch(w: Wall, S0, S1, Z0b, Z1, s0, s1, zs, d, mat="stone", fill="door_brown", n=12, depth=0.25):
    """A stone block S0..S1 x Z0b..Z1 standing d proud (no top: something sits on it), with an arched doorway."""
    P, apex = arch_opening(w, s0, s1, Z0b, zs, fill, depth=depth, front=-d, reveal_mat=mat, n=n)
    w.holes.append((s0, s1, Z0b, apex))
    B = w.b
    w.rect(mat, S0, s0, Z0b, Z1, -d, face=1)
    w.rect(mat, s1, S1, Z0b, Z1, -d, face=1)
    w.rect(mat, s0, s1, apex, Z1, -d, face=1)
    for i in range(n):
        (a0, b0), (a1, b1) = P[i], P[i + 1]
        _slice(B, mat, w, a0, b0, a1, b1, apex, -d)
    w.side(mat, S0, -d, 0.0, Z0b, Z1, face=-1)
    w.side(mat, S1, -d, 0.0, Z0b, Z1, face=1)


def door(w: Wall, s0, s1, z0, z1, frame_w=0.25, mat="stone_carved", step=True):
    """Wooden door in a carved stone frame, a stone step in front."""
    w.holes.append((s0, s1, z0, z1))
    w._opening("window", s0, s1, z0, z1, 0.0)
    w.reveal(w.mat, s0, s1, z0, z1, 0.0, 0.2)
    w.rect("door_brown", s0, s1, z0, z1, 0.2)
    surround(w, s0, s1, z0, z1, fw=frame_w, mat=mat, bottom=False)
    if step:
        w.box("stone", s0 - frame_w, s1 + frame_w, G, z0, -0.35, -0.07, faces="fLRt")


def gf_window(w: Wall, sc, width=1.0, z=GF):
    stone_window(w, sc, width, *z, kind="grille", fw=0.2, mat="stone_carved", panes=1)


def pipe(w: Wall, s, z0, z1):
    w.box("pipe", s - 0.05, s + 0.05, z0, z1, -0.13, -0.03, faces="fLR")


def eaves_cornice(w: Wall, s0, s1, end0=True, end1=True):
    """Moulded cornice under the eaves (two steps). Extend the run by CD at outside corners where this wall
    covers the corner; end0 / end1 False drops the end face (it would lie on the neighbouring cornice)."""
    f = "fu" + ("L" if end0 else "") + ("R" if end1 else "")
    w.box("soffit", s0, s1, CORN, CORN + 0.1, -0.08, 0.0, faces=f)
    w.box("soffit", s0, s1, CORN + 0.1, SOFF, -CD, 0.0, faces=f)


def plinth(w: Wall, s0, s1):
    w.box("stone", s0, s1, G, PLINTH, -0.06, 0.0, faces="ftLR")


# ============================================================================================================
# facades
# ============================================================================================================

def facade_e(B):
    w = Wall(B, GAB_E, (AN, BE), "E")
    w.check_outward((20, 10))
    S = lambda a: a - E0
    # ground floor
    for c in E_GF_WIN:
        gf_window(w, S(c), 1.0)
    for a0, a1 in E_GF_DOOR:
        door(w, S(a0), S(a1), PLINTH, 15.2)
    for c in E_GF_ARCH:  # tall arched windows with grilles in a stone band, a keystone, a sill
        arch_opening(w, S(c) - 0.6, S(c) + 0.6, 14.15, 16.05, "grille", depth=0.2, band=0.18, keystone=True)
        w.box("stone", S(c) - 0.85, S(c) + 0.85, 13.9, 14.15, -0.1, 0.0, faces="fLRtu")
    # pedimented portal (south end): jambs, pilasters, entablature, cornice and a triangular pediment
    s0, s1, d0, d1 = (S(x) for x in PED)
    w.holes.append((d0, d1, G, 16.1))
    w._opening("window", d0, d1, G, 16.1, 0.0)
    w.reveal("stone", d0, d1, G, 16.1, -0.12, 0.3)
    w.rect("door_brown", d0, d1, G, 16.1, 0.3)
    w.box("stone", s0, d0, G, 16.1, -0.12, 0.0, faces="fL")
    w.box("stone", d1, s1, G, 16.1, -0.12, 0.0, faces="fR")
    w.box("stone", s0 + 0.4, s0 + 0.85, G, 16.1, -0.24, -0.12, faces="fLR")    # pilasters
    w.box("stone", s1 - 0.85, s1 - 0.4, G, 16.1, -0.24, -0.12, faces="fLR")
    w.box("stone", s0, s1, 16.1, 16.9, -0.26, 0.0, faces="fLR")               # entablature
    w.hquad("stone", s0, s1, -0.26, -0.12, 16.1, face=-1)
    w.box("stone", s0 - 0.08, s1 + 0.08, 16.9, 17.0, -0.34, 0.0, faces="fLRtu")
    apx = ((s0 + s1) / 2, 17.95)
    tri = [w.pt(s0 + 0.1, 17.0, -0.3), w.pt(s1 - 0.1, 17.0, -0.3), w.pt(*apx, -0.3)]
    B.poly3_out("stone", tri, w.n)
    for p, q in ((tri[1], tri[2]), (tri[2], tri[0])):
        quad = [p, q, q - 0.3 * w.n, p - 0.3 * w.n]
        out = np.cross(q - p, w.n)
        B.poly3_out("stone", quad, out if out[2] > 0 else -out)
    # main portal: stone block with a round-arched doorway, cartouche, cornice and balconette above
    S0, S1, a0, a1 = (S(x) for x in PORTAL)
    proud_block_with_arch(w, S0, S1, G, 18.2, a0, a1, 16.5, 0.14)
    w.box("stone", S0 - 0.22, S1 + 0.22, 18.2, 18.55, -0.4, 0.0, faces="fLRtu")
    sm = (a0 + a1) / 2
    w.box("stone", sm - 0.3, sm + 0.3, 17.5, 18.2, -0.22, -0.14, faces="fLRu")   # cartouche over the arch
    w.rect("iron", S(30.4), S(32.2), 18.55, 19.4, -0.38)                       # balconette railing
    # bust niche and plaques
    w.box("stone", S(21.1), S(22.25), 16.5, 17.75, -0.1, 0.0, faces="fLRtu")
    w.box("dark", S(21.3), S(22.05), 16.75, 17.5, -0.12, -0.1, faces="f")
    for a, b, z0, z1 in ((27.55, 29.2, 22.0, 22.7), (33.4, 35.0, 22.0, 22.7), (16.6, 17.5, 17.1, 17.5)):
        w.box("stone", S(a), S(b), z0, z1, -0.03, 0.0, faces="fLRtu")
    # piano nobile: hooded windows on sills
    for c in E_P1:
        stone_window(w, S(c), 1.0, *P1, kind="glass", hood=True)
    # second floor: square windows (south part), round-arched windows (north part)
    for c in E_P2:
        stone_window(w, S(c), 0.92, *P2, kind="glass")
    for c in E_P2_ARCH:
        arch_opening(w, S(c) - 0.45, S(c) + 0.45, 22.9, 23.95, "glass", depth=0.18, band=0.12)
        w.box("stone", S(c) - 0.62, S(c) + 0.62, 22.72, 22.9, -0.08, 0.0, faces="fLRtu")
    for a in PIPES_E:
        pipe(w, S(a), G, CORN)
    plinth(w, 0.0, S(PED[0]) - 0.01)
    plinth(w, S(PED[1]) + 0.01, S(PORTAL[0]) - 0.01)
    plinth(w, S(PORTAL[1]) + 0.01, w.length)
    eaves_cornice(w, 0.0, w.length + CD)
    w.panel("plaster", 0, w.length, PLINTH, SOFF)
    return w


def facade_n(B):
    w = Wall(B, (AN, BE), WW_N, "N")
    w.check_outward((30, 10))
    for c in N_GF:
        gf_window(w, c, 1.0)
    for c in N_P1:
        stone_window(w, c, 1.0, *P1, kind="glass", hood=True)
    for c in N_P2:
        stone_window(w, c, 0.92, *P2, kind="glass")
    for s0, s1, z0, z1 in N_PLAQUES:
        w.box("stone", s0, s1, z0, z1, -0.04, 0.0, faces="fLRtu")
    pipe(w, 3.2, G, CORN)
    pipe(w, 16.0, G, CORN)
    plinth(w, 0.0, w.length)
    eaves_cornice(w, 0.0, w.length + CD, end0=False)
    w.panel("plaster", 0, w.length, PLINTH, SOFF)


def facade_ww(B):
    w = Wall(B, WW_N, WW_S, "WW")
    w.check_outward((30, 8))
    # Venetian Gothic bifora: two ogee-headed lights in stone bands, a sill under both
    for s0, s1 in ((9.08, 10.1), (10.39, 11.52)):
        arch_opening(w, s0, s1, 19.1, 20.55, "glass", depth=0.2, kind="ogee", band=0.12, n=12)
    w.box("stone", 8.86, 11.74, 18.85, 19.1, -0.1, 0.0, faces="fLRtu")
    # blocked window frame under it and a small stone-framed square near the ground (render inside)
    surround(w, 9.4, 10.46, 17.12, 18.73, fw=0.1, d=0.03)
    surround(w, 9.63, 10.51, 14.6, 15.4, fw=0.1, d=0.03)
    stone_window(w, 2.13, 0.85, 22.5, 23.6, kind="glass", fw=0.1, sill=False)
    pipe(w, 12.4, G, CORN)
    plinth(w, 0.0, w.length)
    eaves_cornice(w, 0.0, w.length + CD, end0=False)
    w.panel("plaster", 0, w.length, PLINTH, SOFF)


def facade_court(B):
    """INFERRED except three top-row windows: courtyard faces of the main block (C) and of the wing (WS)."""
    w = Wall(B, C_N, C_S, "C")
    w.check_outward((12, 15))
    L = w.length
    top = [3.92, 6.82, 9.5, 12.4, 15.3, 18.2, 21.0]   # first three seen (VvJZ), the rest INFERRED at the same pitch
    for k, c in enumerate(top):
        stone_window(w, c, 0.85, *P2, kind="glass", fw=0.1)
        stone_window(w, c, 0.95, *P1, kind="glass", fw=0.1)
        if k % 2:
            gf_window(w, c, 0.9)
    w.window(1.2, 1.6, 22.7, 23.3, kind="glass", panes=1, reveal=0.15)
    door(w, 0.8, 1.9, PLINTH, 15.2)
    plinth(w, 0.07, L)
    eaves_cornice(w, 0.0, L, end0=False)
    w.panel("plaster", 0, L, PLINTH, SOFF)

    ws = Wall(B, WW_S, C_N, "WS")
    ws.check_outward((30, 5))
    for c in (2.6, 6.2):
        stone_window(ws, c, 0.85, *P2, kind="glass", fw=0.1)
        stone_window(ws, c, 0.95, *P1, kind="glass", fw=0.1)
    gf_window(ws, 2.6, 0.9)
    ws.window(5.6, 6.8, PLINTH, 15.4, kind="glass", panes=2, reveal=0.2)   # courtyard door (cafe side)
    plinth(ws, 0.0, ws.length)
    eaves_cornice(ws, 0.0, ws.length - CD, end0=False, end1=False)
    ws.panel("plaster", 0, ws.length, PLINTH, SOFF)


# ============================================================================================================
# roof
# ============================================================================================================

def _halfplane(c, d, big=500.0):
    """Polygon {x: c . x <= d} clipped to a big square."""
    sq = [(-big, -big), (big, -big), (big, big), (-big, big)]
    out = []
    for i in range(4):
        p, q = np.array(sq[i]), np.array(sq[(i + 1) % 4])
        fp, fq = np.dot(c, p) - d, np.dot(c, q) - d
        if fp <= 0:
            out.append(tuple(p))
        if fp * fq < 0:
            out.append(tuple(p + (q - p) * fp / (fp - fq)))
    return Polygon(out)


def _plane(p, q, inside):
    """Roof plane rising from the wall line p-q towards `inside`: (n_in, offset); z = Z0 + K (n . x - offset)."""
    p, q = np.asarray(p, float), np.asarray(q, float)
    d = (q - p) / np.linalg.norm(q - p)
    n = np.array([-d[1], d[0]])
    if np.dot(np.asarray(inside, float) - p, n) < 0:
        n = -n
    return n, float(np.dot(n, p))


def offset_ring(ring, offs):
    """Polygon (a, b) with edge i moved inwards by offs[i] (negative: outwards), mitred corners."""
    P = np.asarray(ring, float)
    n = len(P)
    x, y = P[:, 0], P[:, 1]
    sign = 1.0 if 0.5 * np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y) > 0 else -1.0
    lines = []
    for i in range(n):
        p, q = P[i], P[(i + 1) % n]
        d = (q - p) / np.linalg.norm(q - p)
        lines.append((p + offs[i] * sign * np.array([-d[1], d[0]]), d))
    out = []
    for i in range(n):
        (p1, d1), (p2, d2) = lines[i - 1], lines[i]
        den = d1[0] * d2[1] - d1[1] * d2[0]
        if abs(den) < 1e-9:
            out.append(p2)
        else:
            t = ((p2[0] - p1[0]) * d2[1] - (p2[1] - p1[1]) * d2[0]) / den
            out.append(p1 + t * d1)
    return [tuple(v) for v in out]


PLANES = {}


def zroof(k, ab):
    n, off = PLANES[k]
    return Z0 + K * (float(np.dot(n, ab)) - off)


def roof(B):
    ctr_main, ctr_wing = (12, 15), (30, 10)
    PLANES.update(E=_plane(GAB_E, (AN, BE), ctr_main), C=_plane(C_N, C_S, ctr_main), N=_plane((AN, BE), WW_N, ctr_wing),
                  W=_plane(WW_N, WW_S, ctr_wing), S=_plane(WW_S, C_N, ctr_wing))
    mat = {"E": "roof_ew", "C": "roof_ew", "N": "roof_ns", "W": "roof_ew", "S": "roof_ns"}

    n_edges = len(RING)
    outer = offset_ring(RING, [-OVH] * (n_edges - 1) + [0.0])   # eaves out by the overhang, the gable not
    O = Polygon(outer)

    def above_edge(k):  # z_k >= roof edge height
        n, off = PLANES[k]
        return _halfplane(-n, -(off - OVH - 1e-6))

    def le(p, q, eps=0.0):  # region where plane p <= plane q - eps
        (n1, o1), (n2, o2) = PLANES[p], PLANES[q]
        return _halfplane(n1 - n2, o1 - o2 - eps / K)

    sec = {"main": (O.intersection(above_edge("C")).intersection(_halfplane(np.array([1.0, 0.0]), 30.6)), ["E", "C"]),
           "wing": (O.intersection(above_edge("S")), ["E", "N", "W", "S"])}
    faces = {}
    for name, (poly, ks) in sec.items():
        opoly, oks = [v for k2, v in sec.items() if k2 != name][0]
        for p in ks:
            R = poly
            for q in ks:
                if q != p:
                    R = R.intersection(le(p, q))
            # beat the other section: outside it, or above its roof there (ties and shared planes go to the wing)
            if not (name == "wing" and p in oks):
                beat = None
                for q in oks:
                    if q == p:
                        continue
                    h = le(q, p, eps=1e-4 if name == "main" else 0.0)
                    beat = h if beat is None else beat.union(h)
                R = R.difference(opoly if beat is None else opoly.difference(beat))
            for g in getattr(R, "geoms", [R]):
                if g.geom_type != "Polygon" or g.area < 1e-4:
                    continue
                for tri in shapely.constrained_delaunay_triangles(g).geoms:   # concave regions: no ear clipping
                    ring = list(tri.exterior.coords)[:-1]
                    B.flat(mat[p], ring, [zroof(p, np.array(v)) for v in ring], up=True)
                faces.setdefault(name, []).append((p, g))

    # ridge and hip caps (rounded tiles) where two planes of one section meet; valleys between sections stay open
    segs = []
    for name, lst in faces.items():
        for i in range(len(lst)):
            for j in range(i + 1, len(lst)):
                (p, g1), (q, g2) = lst[i], lst[j]
                if p == q:
                    continue
                line = g1.boundary.intersection(g2.boundary)
                for seg in getattr(line, "geoms", [line]):
                    if seg.geom_type != "LineString" or seg.length < 0.3:
                        continue
                    c = list(seg.coords)
                    for u, v in zip(c[:-1], c[1:]):
                        segs.append((np.array([*u, zroof(p, np.array(u))]), np.array([*v, zroof(p, np.array(v))])))
    ends = [e for sg in segs for e in sg]
    for u, v in segs:
        shared = [sum(np.linalg.norm(e - x) < 0.05 for e in ends) > 1 for x in (u, v)]
        d = (v - u) / np.linalg.norm(v - u)
        if u[2] < EDGE + 0.05:   # stop short of the eaves (gutter)
            u = u + 0.25 * d
        if v[2] < EDGE + 0.05:
            v = v - 0.25 * d
        ridge_cap(B, u, v, caps=(not shared[0], not shared[1]))

    # gutters along the eaves (the downpipes on the facades need them)
    outer2 = offset_ring(RING, [-(OVH + 0.13)] * (n_edges - 1) + [0.0])
    for i in range(n_edges - 1):
        po, qo, pg, qg = outer[i], outer[i + 1], outer2[i], outer2[i + 1]
        B.flat("pipe", [po, qo, qg, pg], SOFF, up=False)
        B.flat("pipe", [po, qo, qg, pg], EDGE - 0.04, up=True)
        quad = B.W([[*pg, SOFF], [*qg, SOFF], [*qg, EDGE - 0.04], [*pg, EDGE - 0.04]])
        B.poly3_out("pipe", quad, np.mean(quad, 0) - B.W([*((np.asarray(po) + np.asarray(qo)) / 2), SOFF]))

    # eaves: soffit and fascia on every eave edge (mitred)
    for i in range(n_edges - 1):
        p, q, po, qo = RING[i], RING[i + 1], outer[i], outer[i + 1]
        B.flat("soffit", [p, q, qo, po], SOFF, up=False)
        quad = B.W([[*po, SOFF], [*qo, SOFF], [*qo, EDGE], [*po, EDGE]])
        inner = B.W([*((np.asarray(p) + np.asarray(q)) / 2), SOFF])
        B.poly3_out("soffit", quad, np.mean(quad, 0) - inner)
    # gable wall up to the roof line, and caps on the two eaves' ends
    gw, ge = np.asarray(C_S), np.asarray(GAB_E)
    t = ((C_S[1] + BE) / 2 - gw[1]) / (ge[1] - gw[1])
    rp = gw + t * (ge - gw)
    zr = min(zroof("E", rp), zroof("C", rp))
    d = B.W([*ge, 0]) - B.W([*gw, 0])
    out = np.array([d[1], -d[0], 0.0])
    if np.dot(out, B.W([5.0, 15.0, 0]) - B.W([*rp, 0])) > 0:
        out = -out
    B.poly3_out("plaster", B.W([[*gw, G], [*ge, G], [*ge, Z0], [*rp, zr], [*gw, Z0]]), out)
    for wall_pt, edge_pt in ((ge, np.asarray(outer[0])), (gw, np.asarray(outer[-1]))):
        B.poly3_out("soffit", B.W([[*wall_pt, SOFF], [*edge_pt, SOFF], [*edge_pt, EDGE], [*wall_pt, Z0]]), out)

    # skylights on the wing's west slope and two small vents (orthophoto)
    for a0, a1 in ((26.6, 30.6), (31.4, 35.4)):
        ring = [(a0, 0.9), (a1, 0.9), (a1, 1.9), (a0, 1.9)]
        B.flat("skylight", ring, [zroof("W", np.array(v)) + 0.06 for v in ring], up=True)
    for a, b in ((31.3, 3.6), (26.3, 6.0)):
        zz = min(zroof(k, np.array([a, b])) for k in ("N", "W", "S", "E"))
        B.box_ab("stone", a - 0.25, a + 0.25, b - 0.25, b + 0.25, zz - 0.3, zz + 0.5, top="dark")


def ridge_cap(B, p_ab, q_ab, r=0.12, n=6, caps=(True, True)):
    """Half-round cap tiles along a ridge or hip from p to q (building frame, absolute z), with end caps."""
    P, Q = B.W(p_ab), B.W(q_ab)
    ax = (Q - P) / np.linalg.norm(Q - P)
    u = np.cross(ax, [0, 0, 1.0])
    u /= np.linalg.norm(u)
    v = np.cross(u, ax)
    if v[2] < 0:
        v = -v
    lift = 0.03 * v
    th = np.linspace(0, np.pi, n + 1)
    ring = [r * (np.cos(t) * u + 0.6 * np.sin(t) * v) for t in th]
    for k in range(n):
        quad = [P + lift + ring[k], Q + lift + ring[k], Q + lift + ring[k + 1], P + lift + ring[k + 1]]
        B.poly3_out("roof_cap", quad, (ring[k] + ring[k + 1]) / 2)
    for E_, d, cap in ((P, -ax, caps[0]), (Q, ax, caps[1])):
        if cap:
            B.poly3_out("roof_cap", [E_ + lift + x for x in ring], d)
    B.poly3_out("roof_cap", [P + lift + ring[0], Q + lift + ring[0], Q + lift + ring[-1], P + lift + ring[-1]], -v)


def build() -> Builder:
    B = Builder(FRAME)
    materials(B)
    facade_e(B)
    facade_n(B)
    facade_ww(B)
    facade_court(B)
    roof(B)
    return B


if __name__ == "__main__":
    from tools.build import main

    main(["b100200000315444915"])
