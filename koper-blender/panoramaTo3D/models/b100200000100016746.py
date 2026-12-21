"""Building 100200000100016746 (Koper, Titov trg): the cathedral of the Assumption (stolnica Marijinega vnebovzetja).

Described from the lidar, the facade sheets and perspective crops of the panoramas. The campanile next to its
west front is a separate building (100200000100013834) and is not part of this model.

  - Nave: one long hall, 48.4 x 25.6 m, walls to 27.5 under a dentil cornice, gable roof of curved clay tiles
    (ridge 33.3, lidar) along the building, hipped at the west end behind the facade, gable wall at the east end.
  - West front on Titov trg (W sheet, the best-seen face): the Venetian Gothic lower storey of white Istrian
    limestone (to 21.6), about 1 m proud of the upper wall (lidar), with the portal (door, decorated frame,
    painted lunette under pointed archivolts), a blind pointed arch either side, three columns with foliate
    capitals, statue tabernacles above the capitals and a corbel cornice; the Renaissance upper storey with three
    fluted pilasters, the rose window and a full entablature (top 30.4, lidar 30.7 with the tiles); a lower
    plain bay at the north end with a Gothic niche (bust), a plaque and a ledge.
  - South side (S sheet, behind a row of cypresses): whitewashed rubble below 20.4, smooth plaster above, two
    round-arched windows, a three-light window, four narrow round-headed slits, two doors with stone frames.
  - North side (N sheet): three-light window, a door and a niche at the east end, a door at the west end.
  - East end: the chancel (a 4.8-19, b 9.8-21.7, ridge 30.3, lidar) with a semi-elliptic apse (eave 27.5,
    lidar) with barred windows below and an arched window above; a two-storey sacristy wing south of it
    (lean-to roof hipped at the east end, eave 21.5 rising to 25.2, lidar; shuttered and barred windows); a round
    chapel north of the chancel (body to 20.1, drum with small arched windows under a lead dome to 25.8, a round
    window facing north); a small bell-cote at the nave's east gable (top 35.6, lidar).

Coordinates: building frame (a, b, z); a runs west along the south side (a = 0 at the east end of the apse),
b north, z absolute height as the lidar. Wall lines and every roof height are lidar (tools.probe); openings were
read off out/<name>/sheets/*_grid*.jpg. The S and N sheets read about 0.6 / 0.5 m high against the lidar
(ground and cornice): their heights are corrected by ZS / ZN. The apse uses zap() for the stretched east views.
On H5 the sacristy walls follow class 6 vertical returns at z 13–20.85. The south and east windows
were checked on 1659vK, OmHWlb and pTJUsr with H5 ground alignment. Keep the roof overhang separate.

Panoramas: the neighbouring Titov trg builders' pose fits against the lidar building edges around the square
(41 panoramas, see POSES) plus the area's ground-fitted poses for 8 more (the east and south-east views). The
west front is seen in 2013-2014 pedestrian captures; the south, east and north-east sides mainly in 2018-2024
views. Where old and new photos see the same face (south side, north-west door) they agree; nothing was found
where they disagree.

Build:  uv run python -m tools.build b100200000100016746   (see .claude/skills/build-building/SKILL.md)
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from p3d import textures as tx
from p3d.frame import Frame
from p3d.kit import Builder, Wall
from p3d.palette import standard_materials

JOB = "100200000100016746"
ID = "100200000100016746"
INFERRED = [
    "H5 sacristy moulding depths, door sill and window margins estimated from rectified street views.",
    "north side, middle part (a 35-59): hidden by the houses across the narrow street; two round-arched windows "
    "repeated from the south side",
    "west front south of the campanile joint (b 2.3-8.3) and the nave's south-west corner: hidden by the campanile",
    "south side west of a 61 (behind the campanile)",
    "nave east gable above the chancel roof, the bell-cote's north and west faces",
    "chancel north wall behind the round chapel, the round chapel's east side and two of its drum windows",
    "south side: the second round-headed light of the four-light window (behind a cypress)",
    "roofs: tile pattern and the hip at the west end behind the facade (shape from lidar and orthophoto)",
]

# Poses: the neighbouring Titov trg builders' fits of every panorama to the lidar building edges around the square
# (models/b1002000001000{14667,15300,22108}_posefit.py), snapshotted and moved into this job's frame in
# models/data/building_poses/b100200000100016746.json (where they disagree, the pose most of them share), plus the
# area's ground-fitted poses (models/data/poses/a400700_46050_200x200.json) for the east-side panoramas they lack.
POSE_BAD: set[str] = set()
_POSE_FILE = Path(__file__).parent / "data" / "building_poses" / "b100200000100016746.json"
POSES = {pid: ({"skip": True} if pid in POSE_BAD else v) for pid, v in json.loads(_POSE_FILE.read_text()).items()}

# a westwards along the south side (a = 0 at the east end), b northwards, z absolute height
FRAME = Frame([32.61, -18.2], [-0.9999810885300064, -0.006150006694593432])

# H5 sacristy. Class 6 planes b = 1.146 - .0305a and a = 6.628 + .03165b.
SB_W, SB_E0, SB_E1 = (19.0, .567), (6.66, .943), (6.94, 9.8)
# Remove the street-side strip from both enclosed floor plates.
SB_CUT = [SB_W, SB_E0, SB_E1, (4.3, 9.8), (4.3, -.5), (19.15, -.5), (19.15, .562)]
FLOOR_SETBACKS = {0: SB_CUT, 1: SB_CUT}
FACADE_STATUS = {"SB west": "blank"}

SHEETS = {
    "W": {"left": (68.3, 27.9), "right": (68.3, 7.2), "z0": 10.5, "z1": 36.0},
    "N": {"left": (19.0, 27.9), "right": (68.3, 27.9), "z0": 10.5, "z1": 36.0},
    "S": {"left": (68.0, 2.3), "right": (19.0, 2.3), "z0": 10.5, "z1": 36.0},
    "SE": {"left": SB_W, "right": SB_E0, "only": ["1659vKQViMfy90hzPSyv0Q"], "z0": 10.5, "z1": 32.0},
    "AP1": {"left": (4.8, 9.8), "right": (1.41, 11.54), "z0": 10.5, "z1": 31.0},
    "AP2": {"left": (1.41, 11.54), "right": (0.0, 15.75), "z0": 10.5, "z1": 31.0},
    "AP3": {"left": (0.0, 15.75), "right": (1.41, 19.96), "z0": 10.5, "z1": 31.0},
    "AP4": {"left": (1.41, 19.96), "right": (4.8, 21.7), "z0": 10.5, "z1": 31.0},
    "SBE": {"left": SB_E0, "right": SB_E1, "only": ["pTJUsrtqZ9OiTWegr3LzgQ"], "z0": 10.5, "z1": 27.0},
    "CN": {"left": (4.8, 21.7), "right": (19.0, 21.7), "z0": 10.5, "z1": 31.0},
    "RC": {"left": (12.0, 27.3), "right": (19.0, 27.3), "z0": 10.5, "z1": 28.0},
    "NE": {"left": (0.0, 28.5), "right": (19.0, 28.5), "z0": 10.5, "z1": 32.0},
}

SWATCHES = {
    "plaster": [("N", 1.0, 3.0, 18.0, 21.0), ("SE", 5.5, 8.0, 17.0, 19.0), ("N", 8.5, 11.5, 19.0, 22.0)],
    "plaster_rough": [("S", 10.0, 15.0, 13.0, 17.0), ("S", 29.0, 33.0, 13.0, 17.0)],
    "stone": [("W", 5.5, 8.0, 14.0, 17.0), ("W", 16.5, 18.5, 13.5, 16.0)],
    "stone_up": [("W", 4.0, 8.5, 22.5, 26.5), ("W", 16.0, 18.5, 22.5, 26.0)],
    "trim": [("W", 3.1, 3.6, 22.5, 26.0), ("W", 10.5, 11.1, 13.5, 16.5)],
    "tiles": [("ROOF", 30.0, 40.0, 4.0, 10.0), ("ROOF", 40.0, 55.0, 20.0, 26.0)],
    "door_wood": [("W", 11.6, 13.2, 13.5, 16.0), ("N", 13.1, 14.2, 13.2, 15.4)],
    "stained": [("S", 10.6, 12.0, 23.5, 25.5), ("W", 11.6, 13.0, 23.0, 24.6)],
    "shutter": [("SE", 2.2, 2.9, 18.7, 19.8), ("SE", 9.6, 10.2, 18.7, 19.8)],
}

SHOTS = [
    {"name": "west_front", "eye": (95.0, 16.0, 16.0), "target": (68.0, 16.0, 21.0), "fov_deg": 60},
    {"name": "portal", "eye": (80.0, 15.5, 14.5), "target": (68.3, 15.5, 17.0), "fov_deg": 50},
    {"name": "east_end", "eye": (-22.0, -12.0, 22.0), "target": (8.0, 12.0, 22.0), "fov_deg": 60},
    {"name": "north_east", "eye": (8.0, 45.0, 20.0), "target": (15.0, 22.0, 21.0), "fov_deg": 60},
]

# --- levels and wall lines (lidar) --------------------------------------------------------------------------
GW, GN, GS, GE = 12.0, 11.7, 11.35, 11.15    # wall foot per side: 0.3 m below the lowest ground next to it
A_E, A_W, A_WL, A_WN = 19.0, 67.35, 68.3, 67.9   # nave east gable, west upper wall, Gothic front, north bay front
B_S, B_N = 2.3, 27.9                         # nave south and north walls
B_GS, B_GN = 8.3, 24.9                       # Gothic front from the campanile joint to the north bay
EAVE_EDGE, RIDGE, B_RIDGE = 27.3, 33.3, 15.1   # roof at the eave edge (0.5 m out), ridge
SLOPE = (RIDGE - EAVE_EDGE) / (B_RIDGE - (B_S - 0.5))
A_HIP = 63.0                                 # ridge end of the west hip (orthophoto hip lines)
WALL_TOP = EAVE_EDGE + 0.5 * SLOPE           # walls meet the roof surface
CORNICE = (26.95, WALL_TOP - 0.02)           # dentil cornice under the eaves
LOW_TOP = 21.6                               # top of the Gothic storey (corbel cornice)
ENT = 27.65                                  # architrave bottom, pilaster capitals below
FAC_TOP = 30.4                               # facade cornice top (tiles on it to 30.7, lidar)
BAY_TOP = 28.5                               # plain bays either side
SB_D = 0.15                                  # south bay set back (clear of the campanile)
ZS, ZN = -0.6, -0.5                          # sheet height corrections (S, N sheets)

# chancel, apse, sacristy, round chapel, bell-cote (lidar)
CH_A0, CH_S, CH_N, CH_EAVE, CH_RIDGE = 4.8, 9.8, 21.7, 27.45, 30.3
CH_B = (CH_S + CH_N) / 2
AP_RA, AP_RB = 3.8, (CH_N - CH_S) / 2        # apse wall: semi-ellipse, east tip at a = 1.0 (lidar)
SB_EAVE, SB_SLOPE = 21.76, .375  # tile surface at wall and measured roof pitch
RC_C, RC_R, RC_TOP = (15.7, 22.9), 4.4, 20.1  # round chapel body (outline arc)
DR_C, DR_R, DR_TOP, DOME = (15.9, 24.3), 2.45, 24.2, 25.8
BC = (17.4, 18.95, 7.6, 10.2, 24.0, 34.5, 35.7)  # bell-cote a0 a1 b0 b1 z0 eave tip


# =============================================================================================================
# generated textures
# =============================================================================================================
def _blur(h, r):
    return np.asarray(Image.fromarray((np.clip(h, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r)), float) / 255


def ashlar(base, n=512, tile_m=3.0, course=(0.28, 0.5), length=(0.45, 1.3), joint=0.008, seed=3, var=0.12):
    """Coursed limestone ashlar: courses of varying height, blocks of varying length and tone, fine joints."""
    rng = np.random.default_rng(seed)
    px = n / tile_m
    img = np.zeros((n, n, 3))
    h = np.zeros((n, n))
    y, rows = 0, []
    while y < n:
        ch = int(rng.uniform(*course) * px)
        rows.append((y, min(n, y + ch)))
        y += ch
    if len(rows) > 1 and rows[-1][1] - rows[-1][0] < course[0] * px * 0.6:
        rows[-2] = (rows[-2][0], n)
        rows.pop()
    jp = max(1, int(joint * px))
    for y0, y1 in rows:
        x = int(rng.uniform(0, n))
        x_end = x + n
        while x < x_end:
            L = min(int(rng.uniform(*length) * px), x_end - x)
            tone = np.asarray(base, float) * (1 - var / 2 + var * rng.random()) * (1 + 0.01 * rng.normal(size=3))
            ys, xs = np.arange(y0 + jp, y1), np.arange(x + jp, x + L) % n
            if len(ys) and len(xs):
                yy, xx = np.meshgrid(ys, xs, indexing="ij")
                img[yy, xx] = tone
                h[yy, xx] = 0.85 + 0.15 * rng.random()
            x += L
    img[h == 0] = np.asarray(base, float) * 0.86
    noise = tx._periodic_noise(n, 1.6, seed + 1)
    fine = tx._periodic_noise(n, 0.6, seed + 2)
    img *= (1 + 0.035 * noise + 0.025 * fine)[..., None]
    return tx._img(img, relief=0.006, height=_blur(h + 0.03 * fine, 0.8))


def rubble_plaster(base, n=512, seed=12):
    """Whitewash over rubble masonry: soft bumps of stones under the paint, faint shadows in the hollows."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:n, 0:n]
    h = np.zeros((n, n))
    for _ in range(260):
        cx, cy = rng.uniform(0, n, 2)
        rx, ry = rng.uniform(14, 40), rng.uniform(9, 22)
        dx = (xx - cx + n / 2) % n - n / 2
        dy = (yy - cy + n / 2) % n - n / 2
        h = np.maximum(h, np.clip(1 - (dx / rx) ** 2 - (dy / ry) ** 2, 0, 1) ** 0.5)
    h = _blur(h, 2.0)
    v = 0.965 + 0.035 * h + 0.01 * tx._periodic_noise(n, 1.8, seed + 1)
    return tx._img(np.asarray(base, float)[None, None] * v[..., None], relief=0.03, height=h)


def coppi(base, n=512, seed=21):
    """Curved clay tiles (coppi), 1 x 1 m tile: channels run along v (down the slope), 4 rows across, courses
    overlapping every 0.4 m, each tile its own tone, some darker weathering."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:n, 0:n]
    cols = 8                                  # 8 half-rows: cap / pan alternating, 0.125 m each
    w = n / cols
    k = (xx // w).astype(int)
    f = (xx % w) / w                          # 0..1 across one half-row
    cap = k % 2 == 0
    prof = np.where(cap, np.sin(np.pi * f) ** 0.6, 0.35 * (1 - np.sin(np.pi * f) ** 0.8))
    course = n * 0.4
    off = (k % 2) * course / 2
    ci = ((yy + off) // course).astype(int)
    g = ((yy + off) % course) / course
    lip = np.clip((g - 0.86) / 0.14, 0, 1)    # the lower end of each tile sits on the next one
    h = prof * (1 - 0.25 * lip) + 0.15 * cap * (1 - g)
    tone = rng.uniform(0.9, 1.08, size=(cols, int(n / course) + 3))
    t = tone[k, ci % tone.shape[1]]
    shade = 0.88 + 0.16 * prof + 0.06 * np.where(cap, np.cos(np.pi * (f - 0.5)) - 0.6, 0)
    img = np.asarray(base, float)[None, None] * (t * shade)[..., None]
    moss = np.clip(tx._periodic_noise(n, 1.9, seed + 3) - 0.9, 0, 1)
    img = img * (1 - 0.35 * moss[..., None]) + np.array([70, 64, 52]) * 0.35 * moss[..., None]
    img *= (1 + 0.04 * tx._periodic_noise(n, 1.0, seed + 4))[..., None]
    return tx._img(img, relief=0.05, height=_blur(h, 1.0))


def dentils(base, w=96, h=96, teeth=2):
    """Cornice band: a row of dentils under a moulding (tile_u 0.3 m)."""
    a = np.ones((h, w, 3)) * np.asarray(base, float)
    hh = np.ones((h, w)) * 0.8
    yy, xx = np.mgrid[0:h, 0:w]
    tw = w / teeth
    gap = ((xx % tw) > tw * 0.62) & (yy > h * 0.42) & (yy < h * 0.8)
    a[gap] *= 0.55
    hh[gap] = 0.1
    a[yy < h * 0.12] *= 1.06
    band = (yy > h * 0.3) & (yy < h * 0.36)
    a[band] *= 0.8
    hh[band] = 0.4
    a[yy > h * 0.86] *= 0.86
    return tx._img(a, relief=0.06, height=_blur(hh, 0.8))


def corbels(base, w=128, h=96):
    """Gothic corbel table: small pointed arches on corbels (tile_u 0.45 m)."""
    a = np.ones((h, w, 3)) * np.asarray(base, float)
    hh = np.ones((h, w)) * 0.8
    yy, xx = np.mgrid[0:h, 0:w]
    cx = w / 2
    inside = (np.abs(xx - cx) < w * 0.36 * np.clip((yy - h * 0.15) / (h * 0.35), 0, 1) ** 0.5) & (yy > h * 0.18) & (yy < h * 0.72)
    a[inside] *= 0.62
    hh[inside] = 0.15
    a[yy > h * 0.8] *= 0.9
    a[yy < h * 0.12] *= 1.05
    return tx._img(a, relief=0.06, height=_blur(hh, 1.0))


def stained(h=256, w=128, lead=(40, 38, 36), seed=7, frame=(104, 58, 40)):
    """Leaded glass of the church windows: small quarries, dark with a little colour, a red-brown frame grid
    (as on the south windows)."""
    rng = np.random.default_rng(seed)
    a = np.zeros((h, w, 3))
    q = 10
    for y in range(0, h, q):
        for x in range(0, w, q):
            c = np.array([90, 90, 106]) * rng.uniform(0.7, 1.25) + rng.normal(0, 6, 3)
            if rng.random() < 0.12:
                c = c + np.array([40, 10, -10]) * rng.random()
            a[y:y + q, x:x + q] = c
    a[::q, :] = lead
    a[:, ::q] = lead
    for x in np.linspace(0, w - 1, 4).astype(int):
        a[:, max(0, x - 2):x + 3] = frame
    for y in np.linspace(0, h - 1, 6).astype(int):
        a[max(0, y - 2):y + 3, :] = frame
    return tx._img(a)


def grille(h=256, w=128, iron=(34, 34, 34), seed=8):
    """Barred window: dark glass behind a diamond iron grille."""
    base = np.dstack([np.full((h, w), 50.0), np.full((h, w), 56.0), np.full((h, w), 64.0)])
    base += np.random.default_rng(seed).normal(0, 4, (h, w, 1))
    im = Image.fromarray(np.uint8(np.clip(base, 0, 255)))
    d = ImageDraw.Draw(im)
    step = w / 3
    for k in range(-6, 12):
        x0 = k * step
        d.line([x0, 0, x0 + h, h], fill=iron, width=4)
        d.line([x0 + h, 0, x0, h], fill=iron, width=4)
    d.rectangle([0, 0, w - 1, h - 1], outline=(120, 116, 108), width=6)
    return tx._img(np.asarray(im, float))


def shutters(base=(110, 90, 78), h=256, w=128):
    """Closed wooden shutters, two leaves of vertical boards."""
    a = np.ones((h, w, 3)) * np.asarray(base, float)
    rng = np.random.default_rng(9)
    for x in range(0, w, 16):
        a[:, x:x + 16] *= rng.uniform(0.92, 1.06)
        a[:, x] *= 0.75
    a[:, w // 2 - 1:w // 2 + 2] *= 0.5
    for y in (int(h * 0.2), int(h * 0.8)):
        a[y - 3:y + 3, 8:w - 8] = (50, 48, 46)
    return tx._img(a, relief=0.01)


def door_panels(base=(52, 40, 32), h=256, w=128):
    """Panelled wooden door, two leaves."""
    a = np.ones((h, w, 3)) * np.asarray(base, float)
    hh = np.ones((h, w)) * 0.7
    for x0 in (8, w // 2 + 4):
        for y0 in range(10, h - 20, h // 5):
            a[y0:y0 + h // 5 - 10, x0:x0 + w // 2 - 16] *= 0.86
            hh[y0:y0 + h // 5 - 10, x0:x0 + w // 2 - 16] = 0.4
    a[:, w // 2 - 2:w // 2 + 2] *= 0.5
    a *= (1 + 0.04 * tx._periodic_noise(h, 1.0, 3)[:, :w])[..., None]
    return tx._img(a, relief=0.03, height=_blur(hh, 1.0))


def fluted(base, w=64, h=64, flutes=5):
    """Fluted pilaster shaft (tile_u = pilaster width)."""
    a = np.ones((h, w, 3)) * np.asarray(base, float)
    xx = np.arange(w)[None, :].repeat(h, 0)
    f = (xx % (w / flutes)) / (w / flutes)
    hh = 1 - np.sin(np.pi * f) * 0.8
    a *= (0.82 + 0.18 * hh)[..., None]
    return tx._img(a, relief=0.03, height=hh)


def fresco(h=128, w=128, seed=11):
    """Faded painting in the portal lunette (generated: soft ochre, blue and red patches, no figures)."""
    rng = np.random.default_rng(seed)
    a = np.ones((h, w, 3)) * np.array([170, 150, 118.0])
    for _ in range(14):
        c = np.array([[120, 120, 132], [160, 112, 92], [190, 170, 130], [110, 96, 80]][rng.integers(4)], float)
        x0, y0 = rng.integers(0, w - 30), rng.integers(10, h - 30)
        a[y0:y0 + rng.integers(20, 50), x0:x0 + rng.integers(14, 36)] = c
    return tx._img(np.asarray(Image.fromarray(np.uint8(a)).filter(ImageFilter.GaussianBlur(5)), float))


def capital(base, w=64, h=64):
    """Foliate capital: leaves in relief (tile_u = capital width)."""
    a = np.ones((h, w, 3)) * np.asarray(base, float)
    rng = np.random.default_rng(13)
    hh = np.ones((h, w)) * 0.5
    yy, xx = np.mgrid[0:h, 0:w]
    for _ in range(18):
        cx, cy, r = rng.uniform(0, w), rng.uniform(h * 0.15, h * 0.85), rng.uniform(5, 10)
        m = (xx - cx) ** 2 + (yy - cy) ** 2 < r * r
        hh[m] = np.maximum(hh[m], 1 - ((xx[m] - cx) ** 2 + (yy[m] - cy) ** 2) / (r * r))
    a *= (0.7 + 0.35 * hh)[..., None]
    return tx._img(a, relief=0.08, height=_blur(hh, 1.0))


def materials(B: Builder):
    standard_materials(B, {"plaster": (218, 212, 200)})
    stone, trim = (200, 199, 192), (214, 212, 204)
    S = ("plaster", "base", "stone")
    B.material("stone", stone, texture=ashlar(stone), tile=(3.0, 3.0), sem=S)
    B.material("stone_up", (206, 204, 196), texture=ashlar((206, 204, 196), seed=5, course=(0.3, 0.6)), tile=(3.0, 3.0), sem=S)
    B.material("trim", trim, texture=tx.grain(trim, low=0.03, fine=0.02, seed=41), tile=(2, 2), sem=S)
    B.material("dentil", trim, texture=dentils(trim), uv="tile_u", tile=(0.3, 1), sem=S)
    B.material("dentil_w", (218, 216, 208), texture=dentils((218, 216, 208)), uv="tile_u", tile=(0.3, 1), sem=S)
    B.material("corbel", trim, texture=corbels(trim), uv="tile_u", tile=(0.45, 1), sem=S)
    B.material("flute", trim, texture=fluted(trim), uv="tile_u", tile=(0.75, 1), sem=S)
    B.material("capital", trim, texture=capital(trim), uv="tile_u", tile=(0.5, 1), sem=S)
    rough = (224, 223, 218)
    B.material("plaster_rough", rough, texture=rubble_plaster(rough), tile=(4, 4), sem=S)
    B.material("plaster_cream", (226, 214, 190), texture=tx.grain((226, 214, 190), low=0.025, seed=14), tile=(4, 4), sem=S)
    tile = (170, 116, 94)
    B.material("tiles", tile, rough=0.8, texture=coppi(tile), tile=(1.0, 1.0), sem=("roof", "base", "stone"))
    B.material("lead", (98, 102, 106), rough=0.6, metal=0.3, texture=tx.grain((98, 102, 106), low=0.03, fine=0.03, seed=15),
               tile=(2, 2), sem=("roof", "base", "metal"))
    B.material("stained", (84, 84, 98), rough=0.15, metal=0.2, texture=stained(), uv="fit", sem=("glass", "object", "glass"))
    B.material("grille", (52, 56, 62), rough=0.3, metal=0.3, texture=grille(), uv="fit", sem=("glass", "object", "glass"))
    B.material("shutter", (110, 90, 78), rough=0.7, texture=shutters(), uv="fit", sem=("door", "object", "wood"))
    B.material("door_wood", (52, 40, 32), rough=0.7, texture=door_panels(), uv="fit", sem=("door", "object", "wood"))
    B.material("fresco", (170, 150, 118), texture=fresco(), uv="fit", sem=S)
    B.material("niche", (150, 146, 138), texture=tx.grain((150, 146, 138), low=0.04, seed=16), tile=(1, 1), sem=S)
    B.material("iron", (44, 44, 46), rough=0.5, metal=0.6, sem=("metal", "object", "metal"))


# =============================================================================================================
# helpers: arched and round openings, archivolts, columns
# =============================================================================================================
UP = np.array([0.0, 0.0, 1.0])


def arc_pts(s0, s1, zs, zt=None, pointed=False, n=6):
    """Points of an arch from the left springing (s0, zs) over the apex to (s1, zs): round (zt ignored) or
    two-centred pointed with its apex at zt."""
    sc, w = (s0 + s1) / 2, s1 - s0
    if not pointed:
        r = w / 2
        return [(sc + r * math.cos(t), zs + r * math.sin(t)) for t in np.linspace(math.pi, 0, 2 * n + 1)]
    h = zt - zs
    R = (w * w / 4 + h * h) / w
    ta = math.atan2(h, sc - (s0 + R))
    left = [(s0 + R + R * math.cos(t), zs + R * math.sin(t)) for t in np.linspace(math.pi, ta, n + 1)]
    right = [(2 * sc - s, z) for s, z in reversed(left[:-1])]
    return left + right


def _outdir(w: Wall, ds, dz):
    return ds * w.d + dz * UP


def arched_opening(w: Wall, s0, s1, z0, zs, depth, back, reveal_mat=None, fill=None, zt=None, pointed=False,
                   register=True, kind="window", n=6):
    """Opening with a round or pointed head: s0..s1, sill z0, springing zs, `depth` deep, `back` material on its
    back (glass, door). The rectangle s0..s1 x z0..apex is registered as a hole; the spandrels are filled."""
    B = w.b
    fill = fill or w.mat
    reveal_mat = reveal_mat or w.mat
    pts = arc_pts(s0, s1, zs, zt, pointed, n)
    top = max(z for _, z in pts)
    w.holes.append((s0, s1, z0, top))
    if register:
        w._opening(kind, s0, s1, z0, top, 0.0)
    half = len(pts) // 2
    for corner, part in (((s0, top), pts[: half + 1]), ((s1, top), pts[half:])):
        for (sa, za), (sb, zb) in zip(part[:-1], part[1:]):
            if abs((sa - corner[0]) * (zb - corner[1]) - (sb - corner[0]) * (za - corner[1])) > 1e-6:
                B.poly3_out(fill, [w.pt(*corner), w.pt(sa, za), w.pt(sb, zb)], w.n)
    if zs - z0 > 1e-6:
        w.side(reveal_mat, s0, 0.0, depth, z0, zs, face=1)
        w.side(reveal_mat, s1, 0.0, depth, z0, zs, face=-1)
    w.hquad(reveal_mat, s0, s1, 0.0, depth, z0, face=1)
    for (sa, za), (sb, zb) in zip(pts[:-1], pts[1:]):
        B.poly3_out(reveal_mat, [w.pt(sa, za, 0), w.pt(sb, zb, 0), w.pt(sb, zb, depth), w.pt(sa, za, depth)],
                    _outdir(w, zb - za, -(sb - sa)))
    uv = lambda s, z: [(s - s0) / (s1 - s0), (z - z0) / (top - z0)]
    if zs - z0 > 1e-6:
        B.poly3(back, np.array([w.pt(s0, z0, depth), w.pt(s1, z0, depth), w.pt(s1, zs, depth), w.pt(s0, zs, depth)]),
                [uv(s0, z0), uv(s1, z0), uv(s1, zs), uv(s0, zs)])
    sc = (s0 + s1) / 2
    for (sa, za), (sb, zb) in zip(pts[:-1], pts[1:]):
        B.poly3_out(back, [w.pt(sc, zs, depth), w.pt(sa, za, depth), w.pt(sb, zb, depth)], w.n,
                    [uv(sc, zs), uv(sa, za), uv(sb, zb)])


def arch_band(w: Wall, s0, s1, zs, zt, width, proud, mat, pointed=True, n=8, at=0.0, feet=True):
    """Archivolt: a moulded band following a (pointed) arch, `width` wide outside the opening line s0..s1,
    standing `proud` in front of the wall plane at depth `at`."""
    B = w.b
    sc, wd = (s0 + s1) / 2, s1 - s0
    if pointed:
        h = zt - zs
        R = (wd * wd / 4 + h * h) / wd
        cl = s0 + R

        def ring(r):
            ta = math.acos(max(-1.0, min(1.0, (sc - cl) / r)))
            left = [(cl + r * math.cos(t), zs + r * math.sin(t)) for t in np.linspace(math.pi, ta, n + 1)]
            return left + [(2 * sc - s, z) for s, z in reversed(left[:-1])]
        inner, outer = ring(R), ring(R + width)
    else:
        r = wd / 2
        ts = np.linspace(math.pi, 0, 2 * n + 1)
        inner = [(sc + r * math.cos(t), zs + r * math.sin(t)) for t in ts]
        outer = [(sc + (r + width) * math.cos(t), zs + (r + width) * math.sin(t)) for t in ts]
    d0, d1 = at - proud, at
    for (ia, oa), (ib, ob) in zip(zip(inner[:-1], outer[:-1]), zip(inner[1:], outer[1:])):
        B.poly3_out(mat, [w.pt(*ia, d0), w.pt(*ib, d0), w.pt(*ob, d0), w.pt(*oa, d0)], w.n)
        B.poly3_out(mat, [w.pt(*oa, d0), w.pt(*ob, d0), w.pt(*ob, d1), w.pt(*oa, d1)], _outdir(w, -(ob[1] - oa[1]), ob[0] - oa[0]))
        B.poly3_out(mat, [w.pt(*ia, d0), w.pt(*ib, d0), w.pt(*ib, d1), w.pt(*ia, d1)], _outdir(w, ib[1] - ia[1], -(ib[0] - ia[0])))
    if feet:
        for i, o in ((inner[0], outer[0]), (inner[-1], outer[-1])):
            B.poly3_out(mat, [w.pt(*i, d0), w.pt(*o, d0), w.pt(*o, d1), w.pt(*i, d1)], -UP)


def round_window(w: Wall, sc, zc, r_glass, r_out, glass="stained", ring_mat="trim", fill=None, proud=0.1, depth=0.4, n=24):
    """Round window (rose / oculus): square hole filled around the circle, a stone ring standing proud, a
    reveal and the glass disc behind it."""
    B = w.b
    fill = fill or w.mat
    w.holes.append((sc - r_out, sc + r_out, zc - r_out, zc + r_out))
    w._opening("window", sc - r_glass, sc + r_glass, zc - r_glass, zc + r_glass, 0.0)
    ts = np.linspace(0, 2 * math.pi, n + 1)
    P = lambda r, t, d=0.0: w.pt(sc + r * math.cos(t), zc + r * math.sin(t), d)
    q = n // 4
    for k, (cs, cz) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        corner = w.pt(sc + cs * r_out, zc + cz * r_out)
        for i in range(k * q, (k + 1) * q):
            B.poly3_out(fill, [corner, P(r_out, ts[i]), P(r_out, ts[i + 1])], w.n)
    for i in range(n):
        t0, t1, tm = ts[i], ts[i + 1], (ts[i] + ts[i + 1]) / 2
        B.poly3_out(ring_mat, [P(r_glass, t0, -proud), P(r_out, t0, -proud), P(r_out, t1, -proud), P(r_glass, t1, -proud)], w.n)
        B.poly3_out(ring_mat, [P(r_out, t0, -proud), P(r_out, t1, -proud), P(r_out, t1, 0), P(r_out, t0, 0)],
                    _outdir(w, math.cos(tm), math.sin(tm)))
        B.poly3_out(ring_mat, [P(r_glass, t0, -proud), P(r_glass, t1, -proud), P(r_glass, t1, depth), P(r_glass, t0, depth)],
                    _outdir(w, -math.cos(tm), -math.sin(tm)))
    pts = [P(r_glass, t, depth) for t in ts[:-1]]
    uvs = [[0.5 + 0.5 * math.cos(t), 0.5 + 0.5 * math.sin(t)] for t in ts[:-1]]
    centre = w.pt(sc, zc, depth)
    for i in range(n):
        j = (i + 1) % n
        B.poly3_out(glass, [centre, pts[i], pts[j]], w.n, [[0.5, 0.5], uvs[i], uvs[j]])


def column(w: Wall, s, d, r, z0, z1, mat="trim", n=8):
    """Free-standing column (n-gon) centred at s, depth d (negative = in front of the wall)."""
    B = w.b
    ts = np.linspace(0, 2 * math.pi, n + 1)
    p = lambda t, z: w.pt(s + r * math.cos(t), z, d + r * math.sin(t))
    for t0, t1 in zip(ts[:-1], ts[1:]):
        tm = (t0 + t1) / 2
        B.poly3_out(mat, [p(t0, z0), p(t1, z0), p(t1, z1), p(t0, z1)], math.cos(tm) * w.d - math.sin(tm) * w.n)


def opening(w: Wall, s0, s1, z0, z1, back, depth=0.25, reveal_mat=None, kind="window"):
    """Rectangular opening with a reveal and one material on its back (barred glass, shutters, door)."""
    w.holes.append((s0, s1, z0, z1))
    w._opening(kind, s0, s1, z0, z1, 0.0)
    w.reveal(reveal_mat or w.mat, s0, s1, z0, z1, 0.0, depth)
    w.rect(back, s0, s1, z0, z1, depth)


def stone_frame(w: Wall, s0, s1, z0, z1, t=0.2, proud=0.06, mat="trim", head=0.0):
    """Stone surround around an opening s0..s1 x z0..z1 (sides and lintel, `head` extra on the lintel)."""
    w.box(mat, s0 - t, s0, z0, z1, -proud, 0.0, faces="fLR")
    w.box(mat, s1, s1 + t, z0, z1, -proud, 0.0, faces="fLR")
    w.box(mat, s0 - t, s1 + t, z1, z1 + t + head, -proud, 0.0, faces="fLRtu")


def ell(t, grow=0.0):
    """Point of the apse ellipse at angle t (-90 = south end, 0 = east tip, +90 = north end)."""
    r = math.radians(t)
    return (CH_A0 - (AP_RA + grow) * math.cos(r), CH_B + (AP_RB + grow) * math.sin(r))


def apse_angles(n=12):
    """n + 1 angles splitting the apse wall into facets of equal length."""
    t = np.linspace(-90, 90, 721)
    p = np.array([ell(x) for x in t])
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    return np.interp(np.linspace(0, s[-1], n + 1), s, t)


def circle(c, r, t):
    return (c[0] + r * math.cos(math.radians(t)), c[1] + r * math.sin(math.radians(t)))


def zap(z_sheet):
    """Apse sheet height -> true height (sheet ground 12.5 and eave 25.3 = lidar 11.45 and 27.45)."""
    return 11.45 + (z_sheet - 12.5) * (CH_EAVE - 11.45) / (25.3 - 12.5)


def oriented_wall(B, p, q, inside, name):
    """Wall p-q or q-p, whichever has its front away from `inside`."""
    w = Wall(B, p, q, name)
    try:
        w.check_outward(inside)
    except ValueError:
        w = Wall(B, q, p, name)
        w.check_outward(inside)
    return w


# =============================================================================================================
# the building
# =============================================================================================================
def roof_z(b):
    """Nave roof surface height at b (both slopes)."""
    return RIDGE - SLOPE * abs(b - B_RIDGE)


def nave_roof(B: Builder):
    bs, bn, t = B_S - 0.5, B_N + 0.5, 0.18
    a_e = A_E - 0.3
    zr = RIDGE
    S = [(a_e, bs, EAVE_EDGE), (A_W, bs, EAVE_EDGE), (A_HIP, B_RIDGE, zr), (a_e, B_RIDGE, zr)]
    N = [(a_e, B_RIDGE, zr), (A_HIP, B_RIDGE, zr), (A_W, bn, EAVE_EDGE), (a_e, bn, EAVE_EDGE)]
    Hp = [(A_W, bs, EAVE_EDGE), (A_W, bn, EAVE_EDGE), (A_HIP, B_RIDGE, zr)]
    for poly in (S, N, Hp):
        B.poly3_out("tiles", B.W(poly), [0, 0, 1])
    # eave fascia and soffit (south, north)
    for b_e, b_w, sgn in ((bs, B_S, -1), (bn, B_N, 1)):
        q = [(a_e, b_e, EAVE_EDGE - t), (A_W, b_e, EAVE_EDGE - t), (A_W, b_e, EAVE_EDGE), (a_e, b_e, EAVE_EDGE)]
        B.poly3_out("trim", B.W(q), B.W([0, sgn, 0]) - B.W([0, 0, 0]))
        q = [(a_e, b_e, EAVE_EDGE - t), (A_W, b_e, EAVE_EDGE - t), (A_W, b_w, EAVE_EDGE - t), (a_e, b_w, EAVE_EDGE - t)]
        B.poly3_out("trim", B.W(q), [0, 0, -1])
    # verge at the east gable: fascia and underside
    east = B.W([-1, 0, 0]) - B.W([0, 0, 0])
    for b0, b1 in ((bs, B_RIDGE), (B_RIDGE, bn)):
        q = [(a_e, b0, roof_z(b0) - t), (a_e, b1, roof_z(b1) - t), (a_e, b1, roof_z(b1)), (a_e, b0, roof_z(b0))]
        B.poly3_out("trim", B.W(q), east)
        q = [(a_e, b0, roof_z(b0) - t), (a_e, b1, roof_z(b1) - t), (A_E, b1, roof_z(b1) - t), (A_E, b0, roof_z(b0) - t)]
        B.poly3_out("trim", B.W(q), [0, 0, -1])
    # ridge tiles
    B.poly3_out("tiles", B.W([(a_e, B_RIDGE - 0.15, zr + 0.06), (A_HIP, B_RIDGE - 0.15, zr + 0.06),
                             (A_HIP, B_RIDGE + 0.15, zr + 0.06), (a_e, B_RIDGE + 0.15, zr + 0.06)]), [0, 0, 1])
    for bb, sgn in ((B_RIDGE - 0.15, -1), (B_RIDGE + 0.15, 1)):
        B.poly3_out("tiles", B.W([(a_e, bb, zr - 0.05), (A_HIP, bb, zr - 0.05), (A_HIP, bb, zr + 0.06), (a_e, bb, zr + 0.06)]),
                    B.W([0, sgn, 0]) - B.W([0, 0, 0]))


def east_gable(B: Builder):
    """Nave east wall at a = 19 up to the roof line (mostly hidden below by the chancel, sacristy and chapel)."""
    east = B.W([-1, 0, 0]) - B.W([0, 0, 0])
    poly = [(A_E, B_S, GE), (A_E, B_N, GE), (A_E, B_N, WALL_TOP), (A_E, B_RIDGE, roof_z(B_RIDGE) - 0.18),
            (A_E, B_S, WALL_TOP)]
    B.poly3_out("plaster", B.W(poly), east)


def west_front(B: Builder):
    # ---------------- upper wall (a = 67.35), the whole width ------------------------------------------------
    up = Wall(B, (A_W, B_N), (A_W, B_S), "W up", mat="stone_up")
    up.check_outward((40, 15))
    sN, sG0, sG1, sS = 0.0, B_N - B_GN, B_N - B_GS, B_N - B_S   # 0, 3.0, 19.6, 25.6 (W sheet s)
    # rose window (W sheet: centre s 12.3, z 23.9; glass r 1.75, moulded ring to r 2.1)
    round_window(up, 12.3, 23.9, 1.75, 2.12, ring_mat="trim", fill="stone_up", proud=0.12)
    # pilasters with bases and capitals (s 3.0-3.75, 9.05-9.75, 15.1-15.85, 18.85-19.6 against the campanile)
    for p0, p1 in ((3.0, 3.75), (9.05, 9.75), (15.1, 15.85), (18.85, 19.6)):
        up.box("flute", p0, p1, LOW_TOP + 0.35, ENT - 0.7, -0.14, 0.0, faces="fLR")
        up.box("trim", p0 - 0.05, p1 + 0.05, LOW_TOP, LOW_TOP + 0.35, -0.2, 0.0, faces="fLRt")
        up.box("capital", p0 - 0.12, p1 + 0.12, ENT - 0.7, ENT - 0.01, -0.26, 0.0, faces="fLRtu")
    # entablature over the main front: architrave, (frieze = wall), dentil course, cornice, blocking course, tiles
    up.box("trim", sG0 - 0.1, sG1, ENT, ENT + 0.6, -0.12, 0.0, faces="fLRu")
    up.box("dentil_w", sG0 - 0.25, sG1, 28.9, 29.35, -0.32, 0.0, faces="fLRu")
    up.box("trim", sG0 - 0.35, sG1, 29.35, 29.75, -0.5, 0.0, faces="fLRtu")
    up.box("trim", sG0, sG1, 29.75, FAC_TOP, -0.12, 0.5, faces="fLRtb")
    up.box("tiles", sG0, sG1, FAC_TOP, FAC_TOP + 0.3, 0.0, 0.5, faces="fbLRt")
    # plain bays: north (seen): cornice and tiled coping; south (behind the campanile, INFERRED): plain, set back
    # SB_D behind the front so it stays clear of the campanile's east face (lidar a 67.4-67.7 there)
    up.box("dentil_w", sN, sG0, BAY_TOP - 0.55, BAY_TOP - 0.15, -0.3, 0.0, faces="ftuL")
    up.box("tiles", sN, sG0, BAY_TOP, BAY_TOP + 0.2, -0.1, 0.5, faces="fbtL")
    up.box("tiles", sG1, sS, BAY_TOP, BAY_TOP + 0.2, SB_D, 0.5, faces="fbtR")
    # wall surfaces: lower part only where the Gothic front is not in front of it
    up.panel("stone_up", sN, sG0, LOW_TOP, BAY_TOP)
    up.panel("stone_up", sG0, sG1, LOW_TOP, FAC_TOP)
    up.panel("stone_up", sG1, sS, GW, BAY_TOP, depth=SB_D)
    up.side("stone_up", sG1, 0.0, SB_D, LOW_TOP, BAY_TOP, face=1)
    # the parapet seen from the roof: back faces, bay tops, the main front's sides above the bays
    for b0, b1, top in ((sN, sG0, BAY_TOP), (sG0, sG1, 29.75), (sG1, sS, BAY_TOP)):
        up.rect("stone_up", b0, b1, EAVE_EDGE - 0.5, top, 0.5, face=-1)
        if top == BAY_TOP:
            up.hquad("stone_up", b0, b1, SB_D if b0 == sG1 else 0.0, 0.5, top, face=1)
    up.side("stone_up", sG0, 0.0, 0.5, BAY_TOP, 29.75, face=-1)
    up.side("stone_up", sG1, 0.0, 0.5, BAY_TOP, 29.75, face=1)

    # ---------------- north bay front (a = 67.9, s 0-3.0): Gothic niche with a bust, plaque, ledge -------------
    nb = Wall(B, (A_WN, B_N), (A_WN, B_GN), "W north bay", mat="stone")
    arched_opening(nb, 1.25, 2.55, 17.85, 18.95, 0.25, "niche", reveal_mat="trim", zt=19.65, pointed=True, register=False)
    arch_band(nb, 1.25, 2.55, 18.95, 19.65, 0.12, 0.08, "trim")
    nb.box("trim", 1.5, 2.3, 16.3, 17.2, -0.05, 0.0, faces="fLRtu")      # plaque
    nb.box("trim", 0.0, 1.25, 18.55, 18.7, -0.12, 0.0, faces="fLRtu")      # ledge either side of the niche
    nb.box("trim", 2.55, 3.0, 18.55, 18.7, -0.12, 0.0, faces="fLtu")
    nb.box("corbel", 0.0, 3.0, 21.0, LOW_TOP, -0.35, 0.0, faces="fLtu")
    nb.box("trim", 0.0, 3.0, GW, 12.9, -0.2, 0.0, faces="fLt")            # plinth
    nb.panel("stone", 0.0, 3.0, GW, LOW_TOP)
    nb.hquad("trim", 0.0, 3.0, 0.0, A_WN - A_W, LOW_TOP, face=1)
    nb.side("stone", 0.0, 0.0, A_WN - A_W, GW, LOW_TOP, face=-1)

    # ---------------- Gothic front (a = 68.3, s 3.0-19.6) ------------------------------------------------------
    w = Wall(B, SHEETS["W"]["left"], SHEETS["W"]["right"], "W", mat="stone")
    w.check_outward((40, 15))
    D = A_WL - A_W                       # 0.95: depth of the Gothic storey in front of the upper wall
    # portal: door, decorated frame, lintel cornice, painted lunette, two archivolts
    opening(w, 11.2, 13.6, 12.95, 16.8, "door_wood", depth=0.45, reveal_mat="trim", kind="door")
    w.box("trim", 10.4, 11.2, 12.95, 17.3, -0.12, 0.0, faces="fLR")
    w.box("trim", 13.6, 14.4, 12.95, 17.3, -0.12, 0.0, faces="fLR")
    w.box("trim", 11.2, 13.6, 16.8, 17.3, -0.12, 0.0, faces="fu")
    w.box("trim", 10.3, 14.5, 17.3, 17.42, -0.2, 0.0, faces="fLRtu")
    arched_opening(w, 11.2, 13.6, 17.42, 17.42, 0.3, "fresco", reveal_mat="trim", zt=19.45, pointed=True, register=False)
    arch_band(w, 11.2, 13.6, 17.42, 19.45, 0.35, 0.1, "trim", feet=False)
    arch_band(w, 10.3, 14.5, 17.42, 20.0, 0.35, 0.18, "trim", feet=False)
    # blind arches either side and their emblems
    arch_band(w, 4.9, 8.95, 18.2, 20.65, 0.25, 0.12, "trim")
    arch_band(w, 16.05, 19.6, 17.6, 20.55, 0.25, 0.12, "trim")
    for s in (6.3, 17.9):
        w.box("niche", s - 0.18, s + 0.18, 19.15, 19.6, -0.04, 0.0, faces="fLRtu")
    # columns with foliate capitals, statue tabernacles above
    for s, cap_lo, cap_hi, tab_lo, tab_hi in ((4.25, 17.6, 18.55, 18.6, 20.55), (9.25, 16.7, 17.6, 17.65, 19.9),
                                             (15.7, 16.6, 17.45, 17.5, 19.9)):
        w.box("trim", s - 0.38, s + 0.38, 12.95, 13.55, -0.66, -0.35, faces="fLRt")     # base (in front of the bench)
        w.box("trim", s - 0.38, s + 0.38, 12.95, 13.55, -0.35, 0.0, faces="LRt")
        column(w, s, -0.33, 0.22, 13.55, cap_lo)
        w.box("capital", s - 0.42, s + 0.42, cap_lo, cap_hi, -0.72, 0.0, faces="fLRtu")
        arched_opening(w, s - 0.32, s + 0.32, tab_lo, tab_hi - 0.55, 0.22, "niche", reveal_mat="trim",
                       zt=tab_hi - 0.15, pointed=True, register=False)
        w.box("trim", s - 0.08, s + 0.08, tab_hi - 0.15, tab_hi + 0.35, -0.12, 0.0, faces="fLRt")   # pinnacle
    # corbel cornice on top, plinth bench at the foot, steps at the portal
    w.box("corbel", 3.0, 19.6, 21.0, LOW_TOP - 0.15, -0.4, 0.0, faces="fLRu")
    w.box("trim", 3.0, 19.6, LOW_TOP - 0.15, LOW_TOP, -0.48, 0.0, faces="fLRtu")
    for s0, s1 in ((3.0, 3.87), (4.63, 8.87), (9.63, 10.4), (14.4, 15.32), (16.08, 19.6)):
        w.box("trim", s0, s1, GW, 12.95, -0.35, 0.0, faces="ft" + ("L" if s0 == 3.0 else "") + ("R" if s1 == 19.6 else ""))
    for s in (4.25, 9.25, 15.7):
        w.box("trim", s - 0.38, s + 0.38, GW, 12.95, -0.66, 0.0, faces="fLR")
    w.box("trim", 10.4, 14.4, GW, 12.95, -0.6, 0.0, faces="fLRt")
    w.panel("stone", 3.0, 19.6, GW, LOW_TOP)
    # top of the Gothic storey, its ends (north against the north bay, south at the campanile joint)
    w.hquad("stone", 3.0, 19.6, 0.0, D, LOW_TOP, face=1)
    w.side("stone", 19.6, 0.0, D, GW, LOW_TOP, face=1)
    w.side("stone", 3.0, 0.0, A_WL - A_WN, GW, LOW_TOP, face=-1)


def north_side(B: Builder):
    w = Wall(B, SHEETS["N"]["left"], (A_W, B_N), "N")
    w.check_outward((40, 15))
    z = lambda v: v + ZN
    # east end: three-light window (round-headed centre light) on a sill, door with frame and niche
    for s0, s1 in ((3.6, 4.6), (6.6, 7.6)):
        opening(w, s0, s1, z(23.3), z(25.4), "stained", depth=0.3)
        stone_frame(w, s0, s1, z(23.3), z(25.4), t=0.12)
    arched_opening(w, 5.0, 6.2, z(23.3), z(25.7), 0.3, "stained")
    arch_band(w, 5.0, 6.2, z(25.7), None, 0.12, 0.06, "trim", pointed=False)
    w.box("trim", 3.35, 7.85, z(23.05), z(23.3), -0.1, 0.0, faces="fLRtu")
    opening(w, 12.9, 14.4, z(12.8), z(15.9), "door_wood", depth=0.3, kind="door")
    stone_frame(w, 12.9, 14.4, z(12.8), z(15.9), t=0.18, head=0.1)
    arched_opening(w, 13.45, 14.25, z(16.6), z(17.4), 0.2, "niche", register=False)
    # INFERRED: round-arched windows opposite those of the south side (a 38.1-40.2, 55.6-57.8)
    for a0, a1 in ((38.1, 40.2), (55.6, 57.8)):
        s0, s1 = a0 - A_E, a1 - A_E
        arched_opening(w, s0, s1, 22.4, 24.9, 0.35, "stained", register=False)
        arch_band(w, s0, s1, 24.9, None, 0.14, 0.06, "trim", pointed=False)
        w.box("trim", s0 - 0.12, s1 + 0.12, 22.25, 22.4, -0.1, 0.0, faces="fLRtu")
    # west end door
    opening(w, 44.1, 45.3, z(12.8), z(16.3), "door_wood", depth=0.3, kind="door")
    stone_frame(w, 44.1, 45.3, z(12.8), z(16.3), t=0.25, head=0.1)
    w.box("dentil", 0.0, w.length, CORNICE[0], CORNICE[1], -0.4, 0.0, faces="fLRu")
    w.panel("plaster", 0.0, w.length, GN, CORNICE[0])
    w.rect("plaster", 0.0, w.length, CORNICE[1], WALL_TOP, 0.0)


def south_side(B: Builder):
    """S sheet readings. The sheet is stretched along the wall towards its east end: the nave / sacristy corner
    (a = 19, lidar) shows at s 50.6 instead of 49.0, while the west window sits where it should; sx() maps sheet s
    linearly onto the wall. Heights: ZS."""
    w = Wall(B, SHEETS["S"]["left"], SHEETS["S"]["right"], "S")
    w.check_outward((40, 15))
    z = lambda v: v + ZS
    sx = lambda v: v - 1.6 * (v - 10.0) / 40.6
    s_w = 68.0 - A_W                     # 0.65: the wall starts at the west wall
    for s0, s1, zs in ((10.05, 12.45, 25.55), (27.9, 30.4, 25.4)):   # round-arched windows on sills
        s0, s1 = sx(s0), sx(s1)
        arched_opening(w, s0, s1, z(22.95), z(zs), 0.35, "stained")
        arch_band(w, s0, s1, z(zs), None, 0.14, 0.06, "trim", pointed=False)
        w.box("trim", s0 - 0.12, s1 + 0.12, z(22.95) - 0.15, z(22.95), -0.1, 0.0, faces="fLRtu")
    # four-light window under a hood moulding: rectangular outer lights, round-headed inner ones (the second inner
    # light is behind a cypress: INFERRED from the symmetry of the hood and the outer lights)
    for s0, s1 in ((41.1, 42.25), (47.1, 48.2)):
        s0, s1 = sx(s0), sx(s1)
        opening(w, s0, s1, z(23.4), z(25.5), "stained", depth=0.3)
        stone_frame(w, s0, s1, z(23.4), z(25.5), t=0.1)
    for s0, s1 in ((42.4, 43.6), (45.7, 46.9)):
        s0, s1 = sx(s0), sx(s1)
        arched_opening(w, s0, s1, z(23.4), z(25.8), 0.3, "stained")
        arch_band(w, s0, s1, z(25.8), None, 0.1, 0.06, "trim", pointed=False)
    w.box("trim", sx(41.0), sx(48.3), z(23.4) - 0.15, z(23.4), -0.1, 0.0, faces="fLRtu")       # sill
    w.box("trim", sx(41.0), sx(48.3), z(26.75), z(26.95), -0.12, 0.0, faces="fLRtu")          # hood
    # narrow round-headed openings low in the wall: the two western ones glazed slits, the others blind niches
    for c, back in ((13.4, "stained"), (16.6, "stained"), (23.9, "plaster_rough"), (28.4, "plaster_rough"),
                    (31.9, "plaster_rough")):
        c = sx(c)
        arched_opening(w, c - 0.3, c + 0.3, z(16.9), z(18.7), 0.2, back, reveal_mat="plaster_rough",
                       fill="plaster_rough")
    for s0, s1, frame_top in ((4.0, 5.0, 16.7), (34.7, 36.0, 16.6)):   # doors with stone frames
        s0, s1 = sx(s0), sx(s1)
        opening(w, s0, s1, GS + 0.35, z(16.1), "door_wood", depth=0.3, kind="door")
        stone_frame(w, s0, s1, GS + 0.35, z(16.1), t=0.18, head=z(frame_top) - z(16.1) - 0.18)
    w.box("trim", sx(34.75), sx(35.95), z(16.8), z(18.2), -0.08, 0.0, faces="fLRtu")   # relief panel above the east door
    w.box("dentil", s_w, w.length, CORNICE[0], CORNICE[1], -0.4, 0.0, faces="fLRu")
    w.panel("plaster_rough", s_w, w.length, GS, z(21.0))
    w.panel("plaster", s_w, w.length, z(21.0), CORNICE[0])
    w.rect("plaster", s_w, w.length, CORNICE[1], WALL_TOP, 0.0)


def chancel(B: Builder):
    tz = CH_EAVE
    s = Wall(B, (A_E, CH_S), (CH_A0, CH_S), "chancel S")
    s.check_outward((10, 15))
    s.box("dentil", 0.0, s.length, tz - 0.42, tz, -0.35, 0.0, faces="fRu")
    s.panel("plaster", 0.0, s.length, GE, tz - 0.42)
    n = Wall(B, SHEETS["CN"]["left"], SHEETS["CN"]["right"], "CN")
    n.check_outward((10, 15))
    for a0, a1 in ((5.8, 7.1), (11.0, 12.2)):
        arched_opening(n, a0 - CH_A0, a1 - CH_A0, 22.1, 24.6, 0.35, "stained")
        arch_band(n, a0 - CH_A0, a1 - CH_A0, 24.6, None, 0.12, 0.06, "trim", pointed=False)
    n.box("dentil", 0.0, n.length, tz - 0.42, tz, -0.35, 0.0, faces="fLu")
    n.panel("plaster", 0.0, n.length, GE, tz - 0.42)
    # apse: semi-ellipse in 12 facets of equal length; windows read off the AP sheets (heights via zap)
    ts = apse_angles(12)
    mids = (ts[:-1] + ts[1:]) / 2
    pick = lambda t: int(np.argmin(np.abs(mids - t)))
    lower = {pick(-80): 0.95, pick(-50): 0.95, pick(50): 0.95}
    upper = {pick(-80): 0.9}
    for i, (t0, t1) in enumerate(zip(ts[:-1], ts[1:])):
        w = Wall(B, ell(t0), ell(t1), f"apse {i}")
        w.check_outward((CH_A0 + 1, CH_B))
        L = w.length
        if i in lower:
            ww = lower[i]
            opening(w, L / 2 - ww / 2, L / 2 + ww / 2, zap(16.0), zap(17.9), "grille", depth=0.45)
            w.box("trim", L / 2 - ww / 2 - 0.08, L / 2 + ww / 2 + 0.08, zap(16.0) - 0.12, zap(16.0), -0.08, 0.0, faces="fLRtu")
        if i in upper:
            ww = upper[i]
            arched_opening(w, L / 2 - ww / 2, L / 2 + ww / 2, zap(22.1), zap(23.5), 0.45, "stained")
        w.box("dentil", 0.0, L, tz - 0.42, tz, -0.35, 0.0, faces="fu")
        w.panel("plaster", 0.0, L, GE, tz - 0.42)
    # roofs: chancel gable roof, half-cone over the apse
    ov, t = 0.4, 0.15
    bs, bn = CH_S - ov, CH_N + ov
    slope = (CH_RIDGE - tz) / (CH_B - CH_S)
    ze = tz - ov * slope
    ridge0 = (CH_A0, CH_B, CH_RIDGE)
    for b_e in (bs, bn):
        B.poly3_out("tiles", B.W([(A_E, b_e, ze), (CH_A0, b_e, ze), ridge0, (A_E, CH_B, CH_RIDGE)]), [0, 0, 1])
    ring = [ell(x, grow=ov) for x in ts]
    soff = [ell(x) for x in ts]
    for p, q in zip(ring[:-1], ring[1:]):
        B.poly3_out("tiles", B.W([ridge0, (*p, ze), (*q, ze)]), [0, 0, 1])
    for (p, q), (pi, qi) in zip(zip(ring[:-1], ring[1:]), zip(soff[:-1], soff[1:])):
        out = B.W([(p[0] + q[0]) / 2 - CH_A0, (p[1] + q[1]) / 2 - CH_B, 0]) - B.W([0, 0, 0])
        B.poly3_out("trim", B.W([(*p, ze - t), (*q, ze - t), (*q, ze), (*p, ze)]), out)
        B.poly3_out("trim", B.W([(*p, ze - t), (*q, ze - t), (*qi, ze - t), (*pi, ze - t)]), [0, 0, -1])
    for b_e, b_w, sgn in ((bs, CH_S, -1), (bn, CH_N, 1)):
        B.poly3_out("trim", B.W([(A_E, b_e, ze - t), (CH_A0, b_e, ze - t), (CH_A0, b_e, ze), (A_E, b_e, ze)]),
                    B.W([0, sgn, 0]) - B.W([0, 0, 0]))
        B.poly3_out("trim", B.W([(A_E, b_e, ze - t), (CH_A0, b_e, ze - t), (CH_A0, b_w, ze - t), (A_E, b_w, ze - t)]), [0, 0, -1])
    B.poly3_out("tiles", B.W([(A_E, CH_B - 0.12, CH_RIDGE + 0.05), (CH_A0, CH_B - 0.12, CH_RIDGE + 0.05),
                             (CH_A0, CH_B + 0.12, CH_RIDGE + 0.05), (A_E, CH_B + 0.12, CH_RIDGE + 0.05)]), [0, 0, 1])


def sacristy(B: Builder):
    """Two skew wall planes fitted separately from the hip and eaves."""
    sw, se, ne = map(np.array, (SB_W, SB_E0, SB_E1))
    s = Wall(B, sw, se, "SE")
    e = Wall(B, se, ne, "SBE")
    w = Wall(B, (A_E, B_S), sw, "SB west")
    for wall in (s, e, w):
        wall.check_outward((10, 1.5))

    # H5 street views show three shutter pairs above two grilles on the south.
    def framed(wall, centre, width, lo, hi, mat):
        x, y = centre - width / 2, centre + width / 2
        opening(wall, x, y, lo, hi, mat, depth=.2)
        stone_frame(wall, x, y, lo, hi, t=.09, proud=.04)

    for x in (2.55, 6.21, 9.92):
        framed(s, x, 1.0, 18.52, 19.96, "shutter")
    for x in (2.63, 6.25):
        framed(s, x, .88, 14.15, 16.08, "grille")
    for x in (3.53, 7.07):
        framed(e, x, 1., 18.65, 20.15, "shutter")
        framed(e, x, .88, 15.65, 16.83, "grille")
    framed(e, 3.53, .96, 13.38, 14.42, "grille")
    framed(e, 7.07, .96, 13.98, 14.44, "grille")
    opening(e, 6.68, 7.46, 11.88, 13.95, "door_wood", depth=.2, kind="door")
    for a, b, d, z in ((6.29, 7.85, .62, 11.72), (6.43, 7.71, .31, 11.88)):
        e.box("trim", a, b, GE if d > .5 else 11.72, z, -d, 0., faces="fLRt")

    ov, thickness = .66, .14
    for wall in (s, e, w):
        wall.panel("plaster", 0., wall.length, GE, SB_EAVE - thickness)
        wall.box("trim", 0., wall.length, 21.08, 21.36, -.31, 0., faces="fRtu" if wall is w else "fLRtu")

    # The hip is the angle bisector of the two measured planes. Both roof
    # edges project 0.66 m beyond their wall. Intersect the slopes explicitly.
    def inward(p, q):
        d = q - p
        return np.array([d[1], -d[0]]) / np.linalg.norm(d)

    ns, neast = inward(sw, se), inward(se, ne)
    corner = se + np.linalg.solve([ns, neast], [-ov, -ov])
    def at_chancel(axis, distance):
        return np.array([se[0] + (distance - (CH_S-se[1])*axis[1])/axis[0], CH_S])

    hip = at_chancel(ns - neast, 0.)
    end = at_chancel(neast, -ov)
    start = sw - np.array([0., ov/ns[1]])
    back = np.array([A_E, CH_S])
    def top(p, normal=ns):
        return SB_EAVE + SB_SLOPE * ((p - se) @ normal)

    for normal, ring in ((ns, [start, corner, hip, back]), (neast, [corner, end, hip])):
        B.poly3_out("tiles", B.W([(*p, top(p, normal)) for p in ring]), [0, 0, 1])
    ze = SB_EAVE - ov * SB_SLOPE
    for wall, p, q, i, j in ((s, start, corner, se, sw), (e, corner, end, ne, se)):
        B.poly3_out("trim", B.W([(*p, ze-thickness), (*q, ze-thickness), (*q, ze), (*p, ze)]), wall.n)
        B.poly3_out("trim", B.W([(*p, ze-thickness), (*q, ze-thickness),
                                (*i, SB_EAVE-thickness), (*j, SB_EAVE-thickness)]), [0, 0, -1])
    west = (A_E, B_S)
    B.poly3_out("trim", B.W([(*start, ze-thickness), (*west, top(west)-thickness),
                            (*west, top(west)), (*start, ze)]), w.n)
    B.poly3_out("plaster", B.W([(*sw, SB_EAVE-thickness), (*west, SB_EAVE-thickness), (*west, top(west)-thickness)]), w.n)


def round_chapel(B: Builder):
    """Round chapel north of the chancel: body (arc of the outline) to 20.1, drum with small arched windows,
    lead dome; a round window facing north (RC sheet)."""
    t_lo = math.degrees(math.asin((CH_N - RC_C[1]) / RC_R))       # where the circle meets the chancel wall
    t_w = math.degrees(math.acos((A_E - 0.01 - RC_C[0]) / RC_R))  # ... and the nave gable (a = 19)
    ts = np.linspace(t_w, 180 - t_lo, 8)
    pts = [circle(RC_C, RC_R, x) for x in ts]
    mids = (ts[:-1] + ts[1:]) / 2
    ocu = int(np.argmin(np.abs(mids - 83.5)))
    for i, (p, q) in enumerate(zip(pts[:-1], pts[1:])):
        w = oriented_wall(B, p, q, RC_C, f"chapel {i}")
        L = w.length
        if i == ocu:
            round_window(w, L / 2, 17.7, 0.6, 0.8, glass="stained", fill="plaster", proud=0.08, depth=0.3, n=16)
        w.box("lead", 0.0, L, RC_TOP - 0.3, RC_TOP, -0.25, 0.0, faces="fu")
        w.panel("plaster", 0.0, L, GN, RC_TOP - 0.3)
    B.flat("lead", [(A_E - 0.01, CH_N)] + pts, RC_TOP, up=True)
    # drum and dome
    n = 16
    ts = np.linspace(0, 360, n + 1)
    dp = [circle(DR_C, DR_R, x) for x in ts]
    for i, (p, q) in enumerate(zip(dp[:-1], dp[1:])):
        tm = (ts[i] + ts[i + 1]) / 2
        w = oriented_wall(B, p, q, DR_C, f"drum {i}")
        L = w.length
        if min(abs(tm - x) for x in (33.75, 78.75, 101.25, 146.25)) < 1:
            arched_opening(w, L / 2 - 0.3, L / 2 + 0.3, 21.1, 22.0, 0.3, "stained", n=4)
        w.box("lead", 0.0, L, DR_TOP - 0.2, DR_TOP, -0.15, 0.0, faces="fu")
        w.panel("plaster", 0.0, L, RC_TOP, DR_TOP - 0.2)
    rings = [(DR_R + 0.15, DR_TOP), (DR_R * 0.92, DR_TOP + 0.55), (DR_R * 0.72, DR_TOP + 1.0), (DR_R * 0.42, DR_TOP + 1.4),
             (0.0, DOME)]
    for (r0, z0), (r1, z1) in zip(rings[:-1], rings[1:]):
        for t0, t1 in zip(ts[:-1], ts[1:]):
            P = [(*circle(DR_C, r0, t0), z0), (*circle(DR_C, r0, t1), z0), (*circle(DR_C, r1, t1), z1)]
            if r1 > 0:
                P.append((*circle(DR_C, r1, t0), z1))
            B.poly3_out("lead", B.W(P), [0, 0, 1])
    for t0, t1 in zip(ts[:-1], ts[1:]):     # underside of the dome's rim
        B.poly3_out("lead", B.W([(*circle(DR_C, DR_R + 0.15, t0), DR_TOP), (*circle(DR_C, DR_R + 0.15, t1), DR_TOP),
                                 (*circle(DR_C, DR_R, t1), DR_TOP), (*circle(DR_C, DR_R, t0), DR_TOP)]), [0, 0, -1])


def bell_cote(B: Builder):
    a0, a1, b0, b1, z0, ze, zt = BC
    inside = ((a0 + a1) / 2, (b0 + b1) / 2)
    for name, l, r in (("BC S", (a1, b0), (a0, b0)), ("BC E", (a0, b0), (a0, b1)),
                       ("BC N", (a0, b1), (a1, b1)), ("BC W", (a1, b1), (a1, b0))):
        w = Wall(B, l, r, name)
        w.check_outward(inside)
        L = w.length
        arched_opening(w, L / 2 - 0.35, L / 2 + 0.35, 31.7, 33.0, 0.5, "niche", register=name in ("BC S", "BC E"), n=4)
        w.box("trim", 0.0, L, ze - 0.35, ze, -0.15, 0.0, faces="fLRu")
        w.panel("plaster_cream", 0.0, L, z0, ze - 0.35)
    ac, bc = inside
    o = 0.15
    c = [(a0 - o, b0 - o), (a1 + o, b0 - o), (a1 + o, b1 + o), (a0 - o, b1 + o)]
    for p, q in zip(c, c[1:] + c[:1]):
        B.poly3_out("tiles", B.W([(*p, ze), (*q, ze), (ac, bc, zt)]), [0, 0, 1])
    B.flat("trim", c, ze, up=False)
    B.box_ab("iron", ac - 0.03, ac + 0.03, bc - 0.03, bc + 0.03, zt - 0.1, zt + 0.9)


def build() -> Builder:
    B = Builder(FRAME)
    materials(B)
    west_front(B)
    north_side(B)
    south_side(B)
    nave_roof(B)
    east_gable(B)
    chancel(B)
    sacristy(B)
    round_chapel(B)
    bell_cote(B)
    return B


if __name__ == "__main__":
    from tools.build import main

    main(["b100200000100016746"])
