"""Building 100200000309443550 (Koper, office block from 1987), described from the facade sheets and the lidar.

A two-storey white podium (roof 10.5, parapet 11.05) carries three office volumes with the same facade system:
weathered white pilasters ("fins", a narrow 0.4 m one and a wide 2 m one in every 6 m module, standing 0.45 m
proud) with rust-brown spandrel panels and window bands between them:
  - the main block MT (roof 22.0, three storeys over the podium), south face to the street,
  - the west block WT (roof 18.8, two storeys), west face to the side street,
  - the short east block ET (roof 18.8, two storeys, mostly blank walls),
  - two stair/lift cores between WT and MT rising to 24.5 and 25.4, and plant on the MT roof.
Each volume sits on a dark recessed band (podium roof 10.5 to 11.85) so it seems to float over the podium.
The podium has ribbon windows on the first floor (7.25-9.35) and the ground floor (3.35-5.1), round windows
(portholes) at the corners, and projecting bays on the south side (b 40.45/41.2) in front of the towers.

Coordinates: building frame (a, b, z); a along the south street facade (west to east), b into the building
(northwards), z absolute height as the lidar. Every number was read off out/<name>/sheets/*_grid*.jpg or
measured with tools.probe; parts marked INFERRED are not visible in any usable panorama (16 of the job's 58
panoramas are blank downloads, among them all those east and north of the building).

Build:  uv run python -m tools.build b100200000309443550   (see .claude/skills/build-building/SKILL.md)
"""
from __future__ import annotations

import numpy as np

from p3d import textures as tx
from p3d.frame import Frame
from p3d.kit import Builder, Wall
from p3d.palette import standard_materials

JOB = "100200000309443550"
ID = "100200000309443550"
INFERRED = [
    "north faces of the podium and of the north wing (behind trees / no usable panorama)",
    "east face of the north wing (a = 25.7)",
    "north and east faces of the west block WT, north faces of the main block MT and the east block ET",
    "east face of the podium: openings only roughly read from one blurred, oblique panorama",
    "canopy slabs along the podium's north side (lidar only)",
    "ground-floor windows of the podium behind the trees and bushes on the south side (a 38-55)",
    "roof finishes and plant faces (orthophoto and lidar only)",
]
FRAME = Frame([-38.95, -10.38], [0.6745391537237087, 0.7382390738058391])

# wall name -> left and right end as seen from outside, in (a, b)
SHEETS = {
    "S": {"left": (6.95, 38.05), "right": (56.45, 38.05)},     # main block + east block, south face
    "SP": {"left": (25.0, 40.45), "right": (72.15, 40.45)},    # projecting podium bays, south
    "SW": {"left": (-1.0, 37.2), "right": (25.0, 37.2)},       # podium south-west corner
    "W": {"left": (2.0, 0.0), "right": (2.0, 37.2)},           # podium west face
    "WT": {"left": (2.55, 5.85), "right": (2.55, 29.7)},       # west block, west face
    "WM": {"left": (6.95, 29.7), "right": (6.95, 38.05)},      # main block, west face above the podium
    "E": {"left": (72.15, 40.45), "right": (72.15, 17.0)},     # podium east face (one oblique panorama)
    "ETE": {"left": (56.45, 37.5), "right": (56.45, 24.5)},    # east block, east face
}

SHOTS = [
    {"name": "close_sw", "eye": (-12, 52, 6), "target": (10, 34, 13), "fov_deg": 60},
    {"name": "close_s", "eye": (30, 58, 5), "target": (30, 38, 13), "fov_deg": 65},
]

# Materials pass: photo patches each material should resemble (tools/swatches.py). (WALL, S0, S1, Z0, Z1)
SWATCHES = {
    "plaster": [("SP", 3.0, 6.0, 5.6, 6.8), ("W", 6.0, 9.0, 10.0, 10.9), ("SW", 4.0, 6.5, 10.0, 10.9)],
    "fin": [("S", 8.6, 10.3, 18.5, 19.8), ("S", 26.6, 28.2, 14.0, 16.5), ("WT", 2.4, 4.1, 15.0, 16.4)],
    "spandrel": [("S", 16.5, 18.1, 18.4, 19.8), ("S", 28.6, 30.1, 15.2, 16.6), ("WT", 0.6, 2.1, 15.0, 16.4)],
    "shadow": [("S", 13.0, 14.0, 11.15, 11.5), ("WT", 3.0, 4.0, 11.45, 11.7)],
    "blind": [("SP", 6.0, 7.5, 7.4, 9.0), ("S", 21.8, 23.3, 13.7, 14.8), ("W", 10.0, 11.6, 7.6, 9.4)],
    "roof": [("ROOF", 35.0, 45.0, 33.0, 37.0), ("ROOF", 4.0, 13.0, 8.0, 14.0), ("ROOF", 60.0, 70.0, 36.0, 40.0)],
    "spandrel_roof": [("ROOF", 26.0, 31.0, 31.9, 32.5)],
    "shop_glass": [("S", 0.6, 4.5, 2.3, 4.8), ("S", 12.7, 13.6, 2.2, 4.6)],
}

# --- levels (lidar; window rows from the sheets) ------------------------------------------------------------
GROUND = 1.65                  # ground next to the walls (lidar class 2, same on all sides)
G = GROUND - 0.3
PR, PP = 10.5, 11.05           # podium roof, podium parapet top
F1_SILL, F1_HEAD = 7.25, 9.35  # podium first-floor ribbon windows
GF_SILL, GF_HEAD = 3.35, 5.1   # podium ground-floor windows
TB = 11.85                     # underside of the office volumes; the recessed band runs PR..TB
ROWS = [13.6, 16.8, 20.0]      # sills of the office floors (pitch 3.2, sill to sill on S, WT and WM)
WIN_H = 1.25
MT_R, MT_P, MT_F = 22.0, 22.55, 23.0   # main block: roof, parapet, top of the fins
WT_R, WT_P, WT_F = 18.8, 19.1, 19.4    # west block
ET_R, ET_P = 18.8, 19.4                # east block
FIN_D = 0.45                   # fins stand this far in front of the spandrel plane (lidar: 2.25 vs 2.70 on WT)

# --- wall lines (tools.probe wall) ----------------------------------------------------------------------------
MT_S, MT_W, MT_E, MT_N = 38.0, 6.95, 49.7, 24.3
WT_W, WT_N, WT_E, WT_S = 2.7, 5.85, 15.6, 29.9
ET_E, ET_N = 56.45, 24.6
CORE_W, CORE_M, CORE_E, CORE_N = 10.0, 15.6, 18.8, 23.6
C1_TOP, C2_TOP = 25.4, 24.5

STATES = ("glass_curtain", "blind", "glass_curtain", "blind_half", "blind", "glass", "glass_curtain", "blind")
POD_STATES = ("blind", "blind", "glass_curtain", "blind", "blind_half", "blind")


def state(s0, k, states=STATES):
    return states[(int(s0 * 3.7) + k * 3) % len(states)]


def materials(B: Builder):
    standard_materials(B, {"plaster": (226, 225, 219)}, blind=(168, 171, 170), floor_pitch=3.2)
    fin, rust, shadow = (206, 204, 196), (156, 112, 84), (80, 79, 77)
    B.material("fin", fin, texture=tx.grain(fin, low=0.035, fine=0.02, seed=41), tile=(3, 3))
    B.material("spandrel", rust, texture=tx.streaks(rust, seed=42), tile=(1.8, 2.4))
    B.material("spandrel_roof", (176, 146, 118), texture=tx.grain((176, 146, 118), low=0.04, seed=43), tile=(3, 3))
    B.material("shadow", shadow, texture=tx.grain(shadow, low=0.02, seed=44), tile=(3, 3))
    B.material("roof", (198, 198, 192), texture=tx.grain((198, 198, 192), low=0.03, fine=0.08, seed=45), tile=(3, 3))
    B.material("door", (58, 52, 46), rough=0.6)
    B.material("door_brown", (112, 74, 52), rough=0.7, texture=tx.planks((112, 74, 52), boards=8), tile=(1.2, 1.2))
    B.material("shop_glass", (78, 94, 96), rough=0.1, metal=0.4,
               texture=tx.shop_glass(sky=(140, 156, 158), room=(56, 66, 66), lawn=(86, 98, 80)), uv="tile_u", tile=(2.6, 1))


# --- helpers ------------------------------------------------------------------------------------------------

def offset_ring(ring, offs):
    """Polygon (a, b) with edge i moved inwards by offs[i] (mitred corners)."""
    P = np.asarray(ring, float)
    n = len(P)
    x, y = P[:, 0], P[:, 1]
    sign = 1.0 if 0.5 * np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y) > 0 else -1.0
    lines = []
    for i in range(n):
        p, q = P[i], P[(i + 1) % n]
        d = (q - p) / np.linalg.norm(q - p)
        nin = sign * np.array([-d[1], d[0]])
        lines.append((p + offs[i] * nin, d))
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


def _out_of_ring(B, ring, i):
    """World direction out of a (a, b) ring across its edge i (whatever the ring's winding and the mirrored frame)."""
    W = B.W(np.c_[np.asarray(ring, float), np.zeros(len(ring))])
    x, y = W[:, 0], W[:, 1]
    ccw = np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y) > 0
    d = W[(i + 1) % len(W)] - W[i]
    right = np.array([d[1], -d[0], 0.0])
    return right if ccw else -right


def roof_with_parapet(B, ring, z_roof, z_top, t=0.25, skip=(), mat="plaster", roof="roof"):
    """Flat roof inside a parapet: inner faces and caps on every edge not in `skip` (edges against taller parts)."""
    n = len(ring)
    inner = offset_ring(ring, [0.0 if i in skip else t for i in range(n)])
    for i in range(n):
        if i in skip:
            continue
        p, q, pi, qi = ring[i], ring[(i + 1) % n], inner[i], inner[(i + 1) % n]
        # the inner face looks across the roof (into the ring), the cap looks up
        quad = B.W([[*pi, z_roof], [*qi, z_roof], [*qi, z_top], [*pi, z_top]])
        B.poly3_out(mat, quad, -_out_of_ring(B, inner, i))
        B.poly3_out(mat, B.W([[*p, z_top], [*q, z_top], [*qi, z_top], [*pi, z_top]]), [0, 0, 1])
    B.flat(roof, inner, z_roof, up=True)


def fin_facade(B, left, right, name, fins, rows, z_bot, z_par, z_fin, d=FIN_D, glazed=True):
    """Spandrel plane on the wall line with windows in every bay between the fins; fins as boxes in front."""
    w = Wall(B, left, right, name, mat="spandrel")
    fins = sorted(fins)
    cuts = [0.0] + [x for f in fins for x in f] + [w.length]
    for s0, s1 in zip(cuts[::2], cuts[1::2]):
        if s1 - s0 < 0.02:
            continue
        if glazed and s1 - s0 > 1.0:
            for k, z0 in enumerate(rows):
                w.window(s0 + 0.05, s1 - 0.05, z0, z0 + WIN_H, kind=state(s0, k), panes=2, reveal=0.12)
        w.panel("spandrel", s0, s1, z_bot, z_par)
    for s0, s1 in fins:
        w.box("fin", s0, s1, z_bot, z_fin, -d, 0.0, faces="fbLRtu")
    return w


def module_fins(length, narrow0=0.35, wide0=2.3, pitch=6.0):
    """INFERRED faces: the visible facades' rhythm (narrow fin, bay, wide fin, bay every 6 m)."""
    fins, k = [], 0
    while narrow0 + pitch * k < length - 0.4:
        s = narrow0 + pitch * k
        fins.append((s, s + 0.4))
        if wide0 + pitch * k + 2.05 < length - 0.5:
            fins.append((wide0 + pitch * k, wide0 + pitch * k + 2.05))
        k += 1
    if fins[-1][1] < length - 0.3:
        fins.append((length - 0.4, length))
    return fins


def porthole(w: Wall, sc, zc, r, depth=0.2, n=16, mat="glass"):
    """Round window: wall surround from the square hole to the circle, a cylindrical reveal, glass and a mullion."""
    w.holes.append((sc - r, sc + r, zc - r, zc + r))
    w._opening("window", sc - r, sc + r, zc - r, zc + r, 0.0)
    th = 2 * np.pi * np.arange(n) / n
    c = np.c_[sc + r * np.cos(th), zc + r * np.sin(th)]
    m = np.maximum(np.abs(np.cos(th)), np.abs(np.sin(th)))
    q = np.c_[sc + r * np.cos(th) / m, zc + r * np.sin(th) / m]
    B = w.b
    for k in range(n):
        j = (k + 1) % n
        pts = [c[k], c[j], q[j], q[k]]
        if np.allclose(q[k], c[k]):
            pts = [c[k], c[j], q[j]]
        elif np.allclose(q[j], c[j]):
            pts = [c[k], c[j], q[k]]
        B.poly3_out(w.mat, [w.pt(s, z, 0.0) for s, z in pts], w.n)  # wall around the round opening: looks out
        rv = [w.pt(*c[k], 0.0), w.pt(*c[j], 0.0), w.pt(*c[j], depth), w.pt(*c[k], depth)]  # reveal: looks into the opening
        B.poly3_out(w.mat, rv, w.pt(sc, zc, depth / 2) - np.mean(rv, 0))
    B.poly3_out(mat, [w.pt(s, z, depth) for s, z in c], w.n)
    w.rect("frame", sc - 0.03, sc + 0.03, zc - r + 0.02, zc + r - 0.02, depth - 0.015)


def ribbon(w: Wall, s0, s1, n, z0, z1, gap=0.12, states=POD_STATES, k=0, kind=None):
    """n windows side by side between s0 and s1 with `gap` wide mullion piers between them."""
    wd = (s1 - s0 - gap * (n - 1)) / n
    for i in range(n):
        a = s0 + i * (wd + gap)
        w.window(a, a + wd, z0, z1, kind=kind or state(a, k, states), panes=2 if wd > 1.4 else 1, reveal=0.14)


# --- the podium outline, left to right as seen from outside (lidar edges; cadastre where the lidar agrees) ---
POD = [
    (1.96, 37.2), (6.95, 37.2), (6.95, 37.75), (19.2, 37.75), (19.2, 38.3), (25.15, 38.3), (25.15, 40.45),
    (37.6, 40.45), (37.6, 38.3), (43.25, 38.3), (43.25, 40.45), (49.5, 40.45), (49.5, 38.3), (55.3, 38.3),
    (55.3, 40.45), (64.0, 40.45), (64.0, 41.2), (72.15, 41.2), (72.15, 17.05), (25.7, 17.05), (25.7, 0.05),
    (1.92, 0.05), (1.92, 5.95), (0.26, 5.95), (0.26, 12.05), (1.94, 12.05), (1.94, 18.3), (0.27, 18.3),
    (0.27, 24.05), (1.96, 24.05),
]
POD_NAMES = {0: "SW", 2: "S", 4: "S entrance", 6: "SP", 8: "S recess", 10: "SP", 12: "S under ET", 14: "SP", 16: "SP east",
             17: "E", 18: "N", 19: "NE wing", 20: "NW", 21: "W", 23: "W bump 1", 25: "W", 27: "W bump 2", 29: "W"}


def podium(B: Builder):
    W = [Wall(B, POD[i], POD[(i + 1) % len(POD)], POD_NAMES.get(i, f"podium {i}"), mat="plaster") for i in range(len(POD))]
    W[6].check_outward((40, 30))
    F1, GF = (F1_SILL, F1_HEAD), (GF_SILL, GF_HEAD)

    # south-west corner (SW sheet): porthole, blank ground floor with AC units
    porthole(W[0], 4.5 - 1.96, 8.65, 1.05)
    # under the main block (S/SW sheets): two first-floor windows with vertical blinds, a third behind the tree
    for a0, a1 in ((7.45, 10.2), (10.45, 13.35), (13.6, 16.5)):
        W[2].window(a0 - 6.95, a1 - 6.95, F1_SILL, F1_HEAD + 0.05, kind="glass_curtain", panes=2, reveal=0.14)
    W[2].glazing(7.5 - 6.95, 13.3 - 6.95, 2.05, 5.0, depth=0.2, module=1.45)
    W[2].glazing(13.6 - 6.95, 18.8 - 6.95, 2.05, 5.0, depth=0.2, module=1.3)
    # entrance block (S sheet s 12.2-18.4): porthole over a canopy and the glazed entrance
    ent = W[4]
    porthole(ent, 22.4 - 19.2, 8.85, 1.0)
    ent.glazing(0.4, 5.55, GROUND, 5.25, depth=0.3, module=1.3, transom=4.3)
    ent.box("concrete", 0.2, 4.9, 5.55, 6.0, -1.75, 0.0, faces="fLRtu")
    # projecting bay A (SP s 0-12.6): ribbon windows on both floors
    ribbon(W[6], 0.45, 12.15, 5, *F1)
    ribbon(W[6], 0.25, 12.15, 5, *GF, k=1)
    # recess between the bays: porthole (S sheet a 39.2-41.2); its ground floor is behind a bush (INFERRED)
    porthole(W[8], 40.2 - 37.6, 8.8, 1.0)
    ribbon(W[8], 0.8, 4.9, 2, *GF, k=2)
    # projecting bay B (SP s 18.3-24.5), mostly behind a tree
    ribbon(W[10], 0.35, 5.9, 3, *F1)
    ribbon(W[10], 0.35, 5.9, 3, *GF, k=1)
    # under the east block (INFERRED, behind trees)
    ribbon(W[12], 0.5, 5.3, 2, *F1)
    ribbon(W[12], 0.5, 5.3, 2, *GF, k=2)
    # projecting bay C (SP s 30-47): first-floor ribbon on the west half, barred ground-floor windows
    ribbon(W[14], 0.3, 5.9, 3, F1_SILL + 0.05, F1_HEAD)
    for a0 in (55.7, 58.0, 60.3):
        W[14].window(a0 - 55.3, a0 - 55.3 + 1.8, 3.3, 4.9, kind="blind", panes=2, reveal=0.14)
    W[16].window(67.3 - 64.0, 68.6 - 64.0, 3.3, 4.9, kind="blind", panes=1, reveal=0.14)
    # east face (E sheet, oblique and blurred): ribbon upstairs, barred windows and two doors below
    e = W[17]
    ribbon(e, 1.75, 14.75, 5, 7.4, 9.4, k=1)
    ribbon(e, 17.5, 23.6, 2, 7.4, 9.4, k=2)  # INFERRED
    for s0, s1 in ((4.05, 5.75), (9.75, 11.35), (12.35, 14.25)):
        e.window(s0, s1, 3.3, 4.9, kind="blind", panes=1, reveal=0.14)
    e.window(6.35, 7.75, GROUND, 4.4, kind="door", panes=1, reveal=0.12)
    e.window(14.75, 17.25, GROUND, 4.4, kind="door_brown", panes=2, reveal=0.12)
    # north side (INFERRED): ribbons in the 6 m bays between the pilasters of the cadastral outline
    nf = W[18]
    for a0 in (31.3, 37.6, 43.3, 49.6, 55.4, 61.2, 67.0):
        s0 = 72.15 - (a0 + 5.0)
        ribbon(nf, s0, s0 + 4.6, 2, *F1, k=1)
        ribbon(nf, s0, s0 + 4.6, 2, *GF, k=2)
    for w, segs in ((W[19], [(1.0, 7.0), (9.5, 15.5)]), (W[20], [(1.0, 7.0), (9.0, 15.0), (17.0, 22.5)])):
        for s0, s1 in segs:  # INFERRED
            ribbon(w, s0, s1, 2, *F1, k=1)
            ribbon(w, s0, s1, 2, *GF, k=2)
    # west face (W sheet): north wing door and windows, two bumps with ribbons, porthole between them
    W[21].window(1.95, 4.15, 7.75, 9.55, kind="blind", panes=2, reveal=0.14)
    W[21].window(1.8, 2.8, GROUND, 4.6, kind="door", panes=1, reveal=0.12)
    W[21].window(3.15, 4.45, 3.4, 4.55, kind="blind", panes=1, reveal=0.14)
    for w in (W[23], W[27]):
        ribbon(w, 0.5, 5.6, 2, *F1)
        ribbon(w, 0.5, 5.6, 2, *GF, k=1)
    porthole(W[25], 15.0 - 12.05, 8.75, 1.0)
    ribbon(W[29], 0.45, 6.95, 3, *F1)
    ribbon(W[29], 8.7, 12.55, 2, *F1, k=1)
    ribbon(W[29], 0.95, 6.95, 3, *GF, k=2)
    ribbon(W[29], 7.95, 12.45, 2, *GF)
    for w in W:
        w.panel("plaster", 0, w.length, G, PP)
    roof_with_parapet(B, POD, PR, PP, t=0.25, mat="plaster")

    # east porch (lidar 4.7 m) and canopies along the north side (lidar ~6.8 m, INFERRED faces)
    B.prism("plaster", [(72.15, 30.1), (73.05, 30.1), (73.05, 33.1), (72.15, 33.1)], G, 4.7, skip_edges={3})
    for a0, a1 in ((30.6, 37.4), (42.0, 49.4), (55.1, 71.8)):
        B.prism("concrete", [(a0, 16.0), (a1, 16.0), (a1, 17.05), (a0, 17.05)], 6.55, 6.85, skip_edges={2})
        B.flat("concrete", [(a0, 16.0), (a1, 16.0), (a1, 17.05), (a0, 17.05)], 6.55)
    # roof lights on the podium roof (orthophoto): a row of small domes north of the main block, bigger ones east
    for k in range(9):
        a = 29.0 + 3.05 * k
        B.box_ab("plaster", a, a + 0.9, 22.2, 23.1, PR, PR + 0.35, top="glass")
    for a0 in (58.2, 62.1):
        for b0 in (22.8, 25.1, 31.2, 33.8):
            B.box_ab("plaster", a0, a0 + 1.4, b0, b0 + 1.3, PR, PR + 0.45, top="glass")
    for b0 in (2.4, 8.4, 14.1):  # north wing
        B.box_ab("plaster", 16.9, 18.3, b0, b0 + 1.4, PR, PR + 0.4, top="glass")


def towers(B: Builder):
    # union footprint of the office volumes (spandrel planes): dark band below, underside at TB
    union = [(WT_W, WT_N), (WT_E, WT_N), (WT_E, CORE_N), (CORE_E, CORE_N), (CORE_E, MT_N), (MT_E, MT_N), (MT_E, ET_N),
             (ET_E, ET_N), (ET_E, MT_S), (MT_W, MT_S), (MT_W, WT_S), (WT_W, WT_S)]
    band = offset_ring(union, [0.6] * len(union))
    for i in range(len(band)):
        p, q = band[i], band[(i + 1) % len(band)]
        quad = B.W([[*p, PR], [*q, PR], [*q, TB], [*p, TB]])
        B.poly3_out("shadow", quad, _out_of_ring(B, band, i))  # the band looks out
    B.flat("fin", union, TB, up=False)  # the underside of the office volumes

    # --- main block, south face (S sheet, measured): fins every 6 m, windows in every bay on three floors
    narrow = [(0.35, 0.75), (6.2, 6.6), (12.1, 12.5), (18.2, 18.65), (24.17, 24.6), (30.3, 30.7), (36.2, 36.6), (42.3, 42.75)]
    wide = [(2.3, 4.4), (8.45, 10.5), (14.35, 16.4), (20.45, 22.4), (26.4, 28.4), (32.5, 34.4), (38.4, 40.5)]
    s = fin_facade(B, (MT_W, MT_S), (MT_E, MT_S), "S", narrow + wide, ROWS, TB, MT_P, MT_F)
    s.check_outward((30, 30))
    # west face above the podium (WM sheet): two bays, a wide fin between and a wide corner fin
    fin_facade(B, (MT_W, WT_S), (MT_W, MT_S), "WM", [(0.01, 0.4), (2.2, 3.9), (5.7, MT_S - WT_S)], ROWS, TB, MT_P, MT_F)
    # north face (INFERRED: same rhythm as the south face)
    fin_facade(B, (MT_E, MT_N), (CORE_E, MT_N), "MT north", module_fins(MT_E - CORE_E), ROWS, TB, MT_P, MT_F)
    # short north face above the west block and the east face above the east block: blank
    Wall(B, (CORE_W, WT_S), (MT_W, WT_S), "MT north end").panel("fin", 0, CORE_W - MT_W, WT_R, MT_P)
    Wall(B, (MT_E, MT_S), (MT_E, MT_N), "MT east").panel("fin", 0, MT_S - MT_N, TB, MT_P)
    roof_with_parapet(B, [(MT_W, MT_S), (MT_E, MT_S), (MT_E, MT_N), (CORE_E, MT_N), (CORE_E, WT_S), (CORE_W, WT_S), (MT_W, WT_S)],
                      MT_R, MT_P, skip={3, 4}, mat="fin")

    # --- west block, west face (WT sheet, measured; the narrow fin at s 12 is behind a cypress)
    wt_fins = [(0.05, 0.45), (5.95, 6.45), (12.0, 12.45), (17.95, 18.4), (23.65, 24.05),
               (2.2, 4.3), (8.2, 10.2), (14.2, 16.25), (20.2, 22.25)]
    wt = fin_facade(B, (WT_W, WT_N), (WT_W, WT_S), "WT", wt_fins, ROWS[:2], TB, WT_P, WT_F)
    wt.check_outward((8, 15))
    # north and east faces (INFERRED, same rhythm); south face blank (SW sheet)
    fin_facade(B, (WT_E, WT_N), (WT_W, WT_N), "WT north", module_fins(WT_E - WT_W), ROWS[:2], TB, WT_P, WT_F)
    fin_facade(B, (WT_E, CORE_N), (WT_E, WT_N), "WT east", module_fins(CORE_N - WT_N), ROWS[:2], TB, WT_P, WT_F)
    Wall(B, (WT_W, WT_S), (MT_W, WT_S), "WT south").panel("fin", 0, MT_W - WT_W, TB, WT_P)
    roof_with_parapet(B, [(WT_W, WT_N), (WT_E, WT_N), (WT_E, CORE_N), (CORE_W, CORE_N), (CORE_W, WT_S), (MT_W, WT_S), (WT_W, WT_S)],
                      WT_R, WT_P, skip={2, 3, 4}, mat="fin")

    # --- east block (S sheet s 43-49.5, ETE sheet): one window bay at the west end of the south face, the rest
    # a blank wall standing as far forward as the fins; one bay of windows on the east face
    fin_facade(B, (MT_E, MT_S), (ET_E, MT_S), "S east", [(1.55, ET_E - MT_E)], [13.85, 17.1], TB, ET_P, ET_P, d=0.4)
    for name, left, right, bay in (("ETE", (ET_E, MT_S), (ET_E, ET_N), (3.75, 5.5)),
                                   ("ET north", (ET_E, ET_N), (MT_E, ET_N), (2.6, 4.2))):  # north: INFERRED
        w = Wall(B, left, right, name, mat="spandrel")
        for k, z0 in enumerate((13.85, 17.1)):
            w.window(bay[0] + 0.05, bay[1] - 0.05, z0, z0 + 1.1, kind=state(bay[0], k), panes=2, reveal=0.12)
        w.panel("spandrel", bay[0], bay[1], TB, ET_P)
        w.panel("fin", 0, bay[0], TB, ET_P, holes=[])
        w.panel("fin", bay[1], w.length, TB, ET_P, holes=[])
    roof_with_parapet(B, [(MT_E, MT_S), (ET_E, MT_S), (ET_E, ET_N), (MT_E, ET_N)], ET_R, ET_P, skip={3}, mat="fin")

    # --- stair and lift cores (lidar 25.4 and 24.5; small windows on the west face from the W sheet)
    c1 = Wall(B, (CORE_W, CORE_N), (CORE_W, WT_S), "core west")
    for b0 in (25.0, 27.3):
        c1.window(b0 - CORE_N, b0 - CORE_N + 0.5, 21.9, 22.5, kind="glass", panes=1, reveal=0.1)
    c1.panel("fin", 0, c1.length, WT_R, C1_TOP)
    B.poly3("fin", B.W([[CORE_W, CORE_N, WT_R], [CORE_M, CORE_N, WT_R], [CORE_M, CORE_N, C1_TOP], [CORE_W, CORE_N, C1_TOP]]))
    B.poly3("fin", B.W([[CORE_W, WT_S, MT_R], [CORE_M, WT_S, MT_R], [CORE_M, WT_S, C1_TOP], [CORE_W, WT_S, C1_TOP]]))
    B.poly3("fin", B.W([[CORE_M, CORE_N, C2_TOP], [CORE_M, WT_S, C2_TOP], [CORE_M, WT_S, C1_TOP], [CORE_M, CORE_N, C1_TOP]]))
    B.flat("roof", [(CORE_W, CORE_N), (CORE_M, CORE_N), (CORE_M, WT_S), (CORE_W, WT_S)], C1_TOP)
    B.prism("fin", [(CORE_M, CORE_N), (CORE_E, CORE_N), (CORE_E, WT_S), (CORE_M, WT_S)], TB, C2_TOP, top="roof", skip_edges={3})

    # --- plant on the main roof (orthophoto: rust-brown enclosure with a small box in it; lidar 24.8 / 26.2)
    B.box_ab("spandrel_roof", 25.3, 31.3, 26.6, 32.6, MT_R, 24.8, top="roof")
    B.box_ab("fin", 28.3, 29.6, 29.4, 30.6, 24.8, 26.2)


def build() -> Builder:
    B = Builder(FRAME)
    materials(B)
    podium(B)
    towers(B)
    return B


if __name__ == "__main__":
    from tools.build import main

    main(["b100200000309443550"])
