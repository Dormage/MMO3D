"""Building 100200000203172115 (Koper, Hotel Vodisek and the office/shop complex behind it), from the lidar and
the 20 panoramas that were available (all on the east street, in front of the east end).

A large white rendered complex, about 6,800 m2, made of flat-roofed blocks of different heights:
  - the east end on the street (the only side photographed): a row of front blocks on the wall line b 160.6
    (one-storey shop canopy a 0.6-29.3, a two-storey restaurant block LB to 9.5, a three-storey block MB to
    12.5, and the corner block CB to 15.5 standing on columns over a recessed ground floor with a curved glazed
    cafe, crowned by a glazed rotunda (drum) to 20.0);
  - behind them, set back to b 153.6, the four-storey hotel body HB (15.5) and the five-storey block SB2 (18.6);
  - the west wing WW (12.5) with ribbon windows, ending in a chamfered corner on the street, and its low
    north wing WWN (9.5);
  - the long main office block MAIN (12.6) running north with two light wells, a single-storey strip along its
    west side (6.4), a north wing NS (9.7) and low east annexes (6.4-9.5), all INFERRED in detail.

Coordinates: building frame (a, b, z); a runs NNW along the long axis, b ENE towards the street, z absolute
height as in the lidar. Levels and wall lines are from tools.probe; openings on the east end from the sheets
E (b 160.6), EH and EU (b 153.6), WWC and N. The western panoramas of this job (a 10-50) sit about 1 m too high
against the lidar (cornices read 1.0-1.3 m above the lidar roof edges on EH, EU and WWC), so heights on those
sheets were corrected to the lidar; floor levels are the ones read on the front blocks, where sheet and lidar
agree (MB cornice 12.6 vs 12.5, CB 15.45 vs 15.5).

The orthophoto of this job is mis-registered by about 16.6 m (photo shifted west); tools.roof's automatic
search (+-10 m) cannot find that, so the roof sheet was made with `tools.roof <model> --shift -16.6 0.8`.

Build:  uv run python -m tools.build b100200000203172115   (see .claude/skills/build-building/SKILL.md)
"""
from __future__ import annotations

import numpy as np
from shapely.geometry import Point, Polygon, box as sbox
from shapely.geometry.polygon import orient

from p3d import textures as tx
from p3d.frame import Frame
from p3d.kit import Builder, Wall
from p3d.palette import standard_materials

JOB = "100200000203172115"
ID = "100200000203172115"
INFERRED = [
    "only 20 of the job's 76 panoramas were available (all on the east street); every face off the east end is inferred:",
    "west faces of the west wing (a -0.2) and of the main block and its single-storey strip (a 34.9 / 41.3)",
    "north face of the west wing (WWN, b 122.8-124), the courtyard faces (a 22-46, b 108-137) and the courtyard pavilion",
    "north wing NS (b 0.3-18.3) and the north faces of the main block, the 9.5 strip and the curved low annex",
    "north-east faces (a 71.7) north of b 135: steps of the annexes (6.4 / 9.5 / 12.5), notches at b 48-54 and 90-95",
    "faces of SB1 / SB2 / MAIN towards the courtyard and the light wells, and the light wells themselves",
    "upper floors of HB and SB2 behind the front blocks only partly seen; LB ground floor behind an olive tree",
    "roof finishes and roof plant (orthophoto and lidar only); roofs simplified to flat (MAIN and NS are very low hips/gables)",
    "window rows on inferred faces: the visible floor levels with a regular 2.6 m window pitch",
]
FRAME = Frame([-62.81, -85.11], [-0.41685, 0.90897])

# wall name -> left and right end as seen from outside, in (a, b); optional z0, z1, margin, texel
SHEETS = {
    "E": {"left": (0.0, 160.6), "right": (72.5, 160.6), "z1": 22.0},
    "EH": {"left": (4.4, 153.6), "right": (43.5, 153.6), "z1": 17.5},
    "EU": {"left": (43.5, 153.6), "right": (65.5, 153.6), "z0": 11.0, "z1": 21.0},
    "WWC": {"left": (0.6, 158.6), "right": (4.4, 154.8), "z1": 14.5},
    "N": {"left": (71.7, 160.6), "right": (71.7, 110.0), "z1": 21.0},
}

# Materials pass: photo patches each material should look like, (WALL, S0, S1, Z0, Z1). tools/swatches.py
SWATCHES = {
    "plaster": [("E", 49.0, 50.0, 9.0, 10.0), ("E", 60.0, 61.0, 12.0, 12.8), ("E", 64.5, 66.0, 11.8, 12.8)],
    "plaster_warm": [("EH", 6.0, 8.0, 12.2, 13.2), ("EH", 23.0, 25.0, 13.8, 14.6)],
    "blind": [("E", 48.45, 48.85, 10.5, 11.3), ("E", 51.65, 52.05, 10.5, 11.3), ("E", 60.75, 61.15, 13.25, 14.2)],
    "shop_glass": [("E", 44.0, 47.0, 3.4, 5.4), ("E", 64.5, 66.0, 3.5, 7.5)],
    "awning": [("E", 8.5, 11.5, 6.03, 6.18), ("E", 18.5, 20.5, 6.03, 6.18)],
    "roof": [("ROOF", 47.0, 55.0, 70.0, 90.0), ("ROOF", 48.0, 56.0, 112.0, 125.0)],
    "roof_light": [("ROOF", 36.0, 40.5, 20.0, 34.0), ("ROOF", 3.0, 20.0, 124.5, 128.5)],
}

SHOTS = [
    {"name": "close_corner", "eye": (82, 178, 6), "target": (66, 156, 11), "fov_deg": 60},
    {"name": "close_hotel", "eye": (18, 180, 5), "target": (18, 155, 9), "fov_deg": 65},
]

# --- levels (lidar; window rows from the front blocks of sheet E) -------------------------------------------
GROUND = 2.1                   # street and terrace east of the building; the west parking lies at 0.6-0.8
G = 0.3                        # walls start 0.3 m below the lowest adjacent ground (west side)
SILLS = [7.5, 10.3, 13.1, 15.9]   # sills of floors 1-4 (pitch 2.8; MB / CB on sheet E, HB / SB2 corrected)
WIN_H = 1.25
GF_GLASS = (3.0, 5.75)         # shopfronts on the east terrace
SOFFIT = 8.75                  # underside of the corner block over its recessed ground floor
CAN_U, CAN_T = 6.0, 6.5        # shop canopy: underside, top (lidar 6.35-6.45)

# --- blocks: (name, ring (a, b), roof height) — wall lines from tools.probe wall, levels from probe levels ----
BLOCKS = [
    ("NS", [(45.2, 0.3), (57.6, 0.3), (57.6, 18.3), (45.2, 18.3)], 9.7),
    ("LOW6", [(34.9, 18.3), (41.3, 18.3), (41.3, 108.5), (44.0, 108.5), (44.0, 117.1), (34.9, 117.1)], 6.4),
    ("MAIN", [(41.3, 18.3), (58.0, 18.3), (58.0, 46.3), (63.7, 46.3), (63.7, 53.5), (71.7, 53.5), (71.7, 89.8),
              (63.8, 89.8), (63.8, 93.5), (65.5, 93.5), (65.5, 108.5), (41.3, 108.5)], 12.6),
    ("STRIP95", [(58.0, 17.9), (62.5, 17.9), (62.5, 46.3), (58.0, 46.3)], 9.5),
    ("CURVE", [(62.5, 17.9), (77.4, 17.97), (79.83, 22.47), (80.39, 27.13), (79.41, 30.9), (77.88, 33.37),
               (76.19, 35.37), (72.91, 40.82), (71.75, 44.04), (71.24, 46.07), (71.14, 48.3), (63.7, 48.3),
               (63.7, 46.3), (62.5, 46.3)], 7.0),
    ("LOW64E", [(65.5, 93.5), (71.7, 93.5), (71.7, 116.5), (65.5, 116.5)], 6.4),
    ("E95", [(65.5, 116.5), (71.7, 116.5), (71.7, 130.0), (65.5, 130.0)], 9.5),
    ("E125", [(65.5, 130.0), (71.7, 130.0), (71.7, 144.5), (65.5, 144.5)], 12.5),
    ("SB1", [(46.0, 108.5), (65.5, 108.5), (65.5, 130.0), (46.0, 130.0)], 15.6),
    ("SB2", [(43.5, 137.5), (46.0, 137.5), (46.0, 130.0), (65.5, 130.0), (65.5, 153.6), (43.5, 153.6)], 18.6),
    ("HB", [(12.0, 139.5), (21.0, 139.5), (21.0, 137.5), (43.5, 137.5), (43.5, 153.6), (4.4, 153.6), (12.0, 146.0)], 15.5),
    ("WW", [(-0.2, 129.5), (22.0, 129.5), (22.0, 137.5), (21.0, 137.5), (21.0, 139.5), (12.0, 139.5), (12.0, 146.0),
            (4.4, 153.6), (4.4, 154.8), (0.6, 158.6), (-0.2, 158.6)], 12.5),
    ("WWN", [(-0.2, 122.8), (4.5, 122.8), (4.5, 124.0), (26.8, 124.0), (25.5, 129.5), (-0.2, 129.5)], 9.5),
    ("GF", [(4.4, 153.6), (29.3, 153.6), (29.3, 154.8), (4.4, 154.8)], CAN_T),
    ("LB", [(29.3, 153.6), (43.2, 153.6), (43.2, 160.6), (29.3, 160.6)], 9.5),
    ("MB", [(43.2, 153.6), (57.0, 153.6), (57.0, 160.6), (43.2, 160.6)], 12.5),
    ("CB", [(57.0, 153.6), (65.5, 153.6), (65.5, 144.5), (71.7, 144.5), (71.7, 160.6), (57.0, 160.6)], 15.5),
]
BASE = {"CB": SOFFIT}          # blocks standing on columns: walls and a soffit start here
LIGHTWELLS = [(54.5, 60.0, 61.5, 68.0), (54.5, 60.0, 75.5, 81.5)]   # MAIN roof openings (a0, a1, b0, b1)
WELL_FLOOR = 6.6
POLYS = {name: Polygon(ring) for name, ring, h in BLOCKS}

# arc of the cafe glazing under the corner block (centre, radius; N sheet s 0.5-7, E sheet a 64.5-71)
CAFE_C, CAFE_R = (64.5, 153.6), 6.5
CAFE_ARC = [(CAFE_C[0] + CAFE_R * np.sin(t), CAFE_C[1] + CAFE_R * np.cos(t)) for t in np.linspace(0, np.pi / 2, 7)]

STATES = ("blind", "glass_curtain", "blind_half", "blind", "glass", "blind", "glass_curtain")


# --- helpers ------------------------------------------------------------------------------------------------

def world_ccw(B: Builder, ring):
    """Ring in (a, b) ordered counter-clockwise in the world, so Wall(p, q) faces outwards on every edge."""
    w = B.W(np.c_[np.asarray(ring, float), np.zeros(len(ring))])[:, :2]
    area = 0.5 * np.sum(w[:, 0] * np.roll(w[:, 1], -1) - np.roll(w[:, 0], -1) * w[:, 1])
    return list(ring) if area > 0 else list(ring)[::-1]


def flat_holes(B: Builder, mat, ring, holes, z):
    """Horizontal polygon with rectangular holes, cut into hole-free strips."""
    if not holes:
        B.flat(mat, ring, z)
        return
    poly = Polygon(ring)
    for h in holes:
        poly = poly.difference(sbox(h[0], h[2], h[1], h[3]))
    cuts = sorted({c for h in holes for c in (h[2], h[3])})
    x0, y0, x1, y1 = poly.bounds
    edges = [y0 - 1, *cuts, y1 + 1]
    for b0, b1 in zip(edges[:-1], edges[1:]):
        piece = poly.intersection(sbox(x0 - 1, b0, x1 + 1, b1))
        for g in getattr(piece, "geoms", [piece]):
            if g.geom_type == "Polygon" and g.area > 1e-4:
                B.flat(mat, list(orient(g.simplify(1e-6)).exterior.coords)[:-1], z)


def height_at(a, b, exclude):
    """Roof height of the tallest other block covering (a, b), or None."""
    best = None
    for name, ring, h in BLOCKS:
        if name != exclude and POLYS[name].contains(Point(a, b)):
            best = h if best is None else max(best, h)
    return best


def st(s, k):
    return STATES[(int(s * 3.3) + 2 * k) % len(STATES)]


def windows(w: Wall, s_pairs, sills, h=WIN_H, k0=0):
    for k, z in enumerate(sills):
        for s0, s1 in s_pairs:
            w.window(s0, s1, z, z + h, kind=st(s0, k + k0), panes=2 if s1 - s0 > 1.2 else 1, reveal=0.15)


def generic_windows(w: Wall, s0, s1, z0, z1, k0=0, pitch=2.6, width=1.1):
    """INFERRED faces: the visible floors' windows at a regular pitch, plus ground-floor windows at ground."""
    L = s1 - s0
    n = int((L - 1.2) // pitch)
    if n < 1:
        return
    off = s0 + (L - (n - 1) * pitch) / 2
    for i in range(n):
        c = off + i * pitch
        for k, sill in enumerate(SILLS):
            if sill >= z0 + 0.4 and sill + WIN_H <= z1 - 0.5:
                w.window(c - width / 2, c + width / 2, sill, sill + WIN_H, kind=STATES[(i + 2 * k + k0) % len(STATES)],
                         panes=2, reveal=0.15)
        if z0 <= G + 0.01 and z1 > 6.0:
            w.window(c - 0.8, c + 0.8, 3.6, 5.4, kind="glass", panes=2, reveal=0.15)


# --- photographed faces: s is measured from the wall's left end as seen from outside -----------------------

def hb_front(w, s0, s1, z0, z1):
    """EH sheet (b 153.6, s = a - 4.4): three window rows over the canopy and the restaurant block, pairs of
    windows in 3.7 m bays; heights corrected to the lidar (rows like the front blocks', 1.3 m tall)."""
    cols = [(2.5, 4.2), (5.05, 5.8), (8.4, 9.1), (10.4, 11.2), (12.0, 12.8), (14.1, 14.9), (15.7, 16.5), (17.75, 18.55),
            (19.4, 20.2), (21.4, 21.95), (22.5, 23.25), (24.6, 25.4), (26.2, 26.95), (28.25, 29.0), (29.9, 30.6),
            (31.6, 32.3), (33.1, 33.9), (35.1, 35.9), (36.75, 37.45)]
    for c0, c1 in cols:
        if c0 < s0 + 0.3 or c1 > s1 - 0.3:
            continue
        for k, sill in enumerate(SILLS[:3]):
            if sill >= z0 + 0.3:
                w.window(c0, c1, sill, sill + 1.3, kind=st(c0, k), panes=2 if c1 - c0 > 1.2 else 1, reveal=0.15)


def gf_front(w, s0, s1, z0, z1):
    """Shops under the canopy (EH / E sheets, a 4.4-29.3): glazed fronts between piers, red awnings above."""
    for a0, a1 in ((5.3, 9.6), (10.1, 15.4), (15.9, 20.0), (20.6, 23.7), (24.2, 28.6)):
        w.glazing(a0 - 4.4, a1 - 4.4, GF_GLASS[0], CAN_U - 0.35, depth=0.2, module=1.4, transom=4.9)
    for a0, a1 in ((5.2, 9.7), (10.0, 15.5), (15.8, 21.0)):
        w.box("awning", a0 - 4.4, a1 - 4.4, CAN_U - 0.6, CAN_U - 0.3, -0.7, 0.0, faces="fLRtu")


def lb_front(w, s0, s1, z0, z1):
    """Restaurant block LB (E sheet a 29.3-43.2): first-floor windows (partly behind an olive tree) and the
    glazed restaurant front on the terrace."""
    a = 29.3
    windows(w, [(x0 - a, x1 - a) for x0, x1 in ((30.0, 31.3), (31.8, 32.5), (34.8, 35.5), (36.9, 37.9),
                                                (39.6, 40.4), (42.0, 42.7))], SILLS[:1])
    w.glazing(1.0, 13.0, GF_GLASS[0], 5.6, depth=0.25, module=1.5, transom=5.0)


def mb_front(w, s0, s1, z0, z1):
    """Block MB (E sheet a 43.2-57.0): two window rows, shopfronts on the terrace."""
    a = 43.2
    f1 = [(44.2, 44.9), (46.9, 47.6), (48.3, 49.0), (50.1, 50.9), (51.5, 52.2), (53.3, 54.8)]
    f2 = [(43.6, 45.0), (46.9, 47.6), (48.3, 49.0), (50.1, 50.9), (51.5, 52.2), (53.3, 54.1), (54.75, 55.4)]
    windows(w, [(x0 - a, x1 - a) for x0, x1 in f1], SILLS[:1])
    windows(w, [(x0 - a, x1 - a) for x0, x1 in f2], SILLS[1:2], k0=1)
    for x0, x1 in ((43.5, 49.2), (49.5, 53.0), (53.3, 56.6)):
        w.glazing(x0 - a, x1 - a, GF_GLASS[0], GF_GLASS[1], depth=0.25, module=1.3, transom=5.0)


def cb_east(w, s0, s1, z0, z1):
    """Corner block CB, east face (E sheet a 57-71.7): two rows of windows over the soffit."""
    a = 57.0
    cols = [(57.5, 58.1), (58.4, 59.5), (60.6, 61.3), (62.0, 62.7), (63.9, 64.6), (65.25, 65.95), (67.9, 69.4)]
    windows(w, [(x0 - a, x1 - a) for x0, x1 in cols], SILLS[1:3])


def cb_north(w, s0, s1, z0, z1):
    """Corner block CB, north face (N sheet, s = 160.6 - b): two rows of windows."""
    cols = [(2.55, 4.1), (5.6, 6.4), (7.1, 7.85), (9.1, 9.8), (10.6, 11.3), (12.5, 13.9)]
    windows(w, [c for c in cols if c[1] < s1 - 0.3], SILLS[1:3], k0=2)


def sb2_top(w, s0, s1, z0, z1):
    """SB2 top floor above the front blocks (EU sheet, s = a - 43.5, heights corrected to the lidar)."""
    cols = [(2.9, 3.7), (4.5, 5.3), (6.6, 7.4), (8.15, 8.95), (10.2, 11.0), (11.8, 12.6), (13.9, 14.7), (15.45, 16.25),
            (17.5, 18.3), (19.05, 19.85)]
    for c0, c1 in cols:
        for k, sill in enumerate(SILLS):
            if sill >= z0 + 0.3 and sill + WIN_H <= z1 - 0.5 and s0 + 0.3 < c0 and c1 < s1 - 0.3:
                w.window(c0, c1, sill, sill + WIN_H, kind=st(c0, k + 1), panes=1, reveal=0.15)


def ww_chamfer(w, s0, s1, z0, z1):
    """West wing chamfer on the street (WWC sheet): two ribbon windows, heights corrected to the lidar."""
    for zb, zt in ((6.85, 8.2), (9.95, 11.35)):
        w.window(0.75, w.length - 0.15, zb, zt, kind="glass_curtain", panes=4, reveal=0.12)


CUSTOM = {
    ("HB", frozenset({(4.4, 153.6), (43.5, 153.6)})): hb_front,
    ("GF", frozenset({(4.4, 154.8), (29.3, 154.8)})): gf_front,
    ("LB", frozenset({(29.3, 160.6), (43.2, 160.6)})): lb_front,
    ("MB", frozenset({(43.2, 160.6), (57.0, 160.6)})): mb_front,
    ("CB", frozenset({(57.0, 160.6), (71.7, 160.6)})): cb_east,
    ("CB", frozenset({(71.7, 160.6), (71.7, 144.5)})): cb_north,
    ("SB2", frozenset({(43.5, 153.6), (65.5, 153.6)})): sb2_top,
    ("WW", frozenset({(0.6, 158.6), (4.4, 154.8)})): ww_chamfer,
}


def blocks(B: Builder):
    """Every block: walls on the edges where the neighbour is lower (from the neighbour's roof up), roofs."""
    for name, ring0, top in BLOCKS:
        ring = world_ccw(B, ring0)
        base = BASE.get(name, G)
        others = [v for n2, r2, _ in BLOCKS if n2 != name for v in r2]
        for i in range(len(ring)):
            p, q = np.array(ring[i], float), np.array(ring[(i + 1) % len(ring)], float)
            L = np.linalg.norm(q - p)
            d = (q - p) / L
            cuts = {0.0, L}   # split the edge where other blocks' corners touch it
            for v in others:
                t = np.dot(np.asarray(v) - p, d)
                if 0.05 < t < L - 0.05 and abs(d[0] * (v[1] - p[1]) - d[1] * (v[0] - p[0])) < 0.05:
                    cuts.add(float(t))
            cuts = sorted(cuts)
            w = Wall(B, tuple(p), tuple(q), f"{name}_{i}")
            n_ab = np.array([np.dot(w.n[:2], FRAME.u), np.dot(w.n[:2], FRAME.v)])
            spans = []
            for t0, t1 in zip(cuts[:-1], cuts[1:]):
                o = p + d * (t0 + t1) / 2 + 0.05 * n_ab
                h = height_at(o[0], o[1], name)
                if h is not None and h >= top - 0.01:
                    continue
                spans.append((t0, t1, max(base, h if h is not None else G)))
            fn = CUSTOM.get((name, frozenset({tuple(ring[i]), tuple(ring[(i + 1) % len(ring)])})))
            for t0, t1, z0 in spans:
                if fn is not None:
                    fn(w, t0, t1, z0, top)
                elif L > 2.5 and name != "GF":
                    generic_windows(w, t0, t1, z0, top, k0=i)
            for t0, t1, z0 in spans:
                w.panel(PLASTER.get(name, "plaster"), t0, t1, z0, top)
        flat_holes(B, ROOFMAT.get(name, "roof"), ring, LIGHTWELLS if name == "MAIN" else [], top)
        if name in BASE:
            B.flat("plaster", ring, base)  # soffit


PLASTER = {"HB": "plaster_warm", "SB2": "plaster_warm", "SB1": "plaster_warm"}
ROOFMAT = {"WWN": "roof_light", "LOW6": "roof_light", "GF": "roof_light"}


def lightwells(B: Builder):
    """INFERRED: the light wells in MAIN, walls with windows down to the podium roof."""
    for a0, a1, b0, b1 in LIGHTWELLS:
        for left, right, inside in (((a0, b0), (a1, b0), ((a0 + a1) / 2, b0 - 1)), ((a1, b1), (a0, b1), ((a0 + a1) / 2, b1 + 1)),
                                    ((a0, b1), (a0, b0), (a0 - 1, (b0 + b1) / 2)), ((a1, b0), (a1, b1), (a1 + 1, (b0 + b1) / 2))):
            w = Wall(B, left, right, "light well")
            w.check_outward(inside)
            generic_windows(w, 0.0, w.length, WELL_FLOOR, 12.6)
            w.panel("plaster", 0.0, w.length, WELL_FLOOR, 12.6)
        B.flat("roof_light", [(a0, b0), (a1, b0), (a1, b1), (a0, b1)], WELL_FLOOR)


def cylinder(B: Builder, mat, c, r, z0, z1, n=10, top=True):
    th = np.linspace(0, 2 * np.pi, n + 1)
    pts = [(c[0] + r * np.cos(t), c[1] + r * np.sin(t)) for t in th]
    for p, q in zip(pts[:-1], pts[1:]):
        B.poly3(mat, B.W([[*p, z0], [*q, z0], [*q, z1], [*p, z1]]))
    if top:
        B.flat(mat, pts[:-1], z1)


def street_end(B: Builder):
    # shop canopy over the terrace (lidar 6.35-6.45; front at b 160.0), wrapping round the chamfer
    can = [(0.6, 158.6), (4.4, 154.8), (29.3, 154.8), (29.3, 160.0), (0.6, 160.0)]
    B.flat("plaster", can, CAN_T)
    B.flat("plaster", can, CAN_U)
    for p, q in ((can[3], can[4]), (can[4], can[0])):  # the end at a 29.3 lies on LB's side wall: no face there
        B.poly3("plaster", B.W([[*p, CAN_U], [*q, CAN_U], [*q, CAN_T], [*p, CAN_T]]))
    # round column at the canopy's west end and the tall round pilaster at the chamfer corner (WWC / E sheets)
    cylinder(B, "plaster", (1.3, 159.5), 0.22, G, CAN_U, top=False)
    cylinder(B, "plaster", (0.2, 158.95), 0.3, CAN_T, 12.9)
    # hotel entrance canopy (red, lidar 5.2-5.6 at a 21.5-26) on two posts
    B.box_ab("red", 21.6, 26.2, 160.0, 162.6, 5.0, 5.7)
    for a in (21.7, 26.0):
        B.box_ab("steel", a - 0.06, a + 0.06, 162.4, 162.52, G, 5.0)

    # under the corner block (E and N sheets): recessed first floor with windows, a glazed door and the dark
    # passage on the east; the curved glazed cafe at the corner; the glazed entrance recess on the north
    e = Wall(B, (57.0, 157.6), (64.5, 157.6), "CB recess east")
    for x0, x1 in ((58.3, 58.9), (59.4, 60.0), (60.9, 61.5), (62.0, 62.55)):
        e.window(x0 - 57.0, x1 - 57.0, 7.0, 7.9, kind="blind", panes=1, reveal=0.12)
    e.glazing(0.6, 2.4, GF_GLASS[0], 5.5, depth=0.15, module=0.9)
    e.loggia(3.4, 5.8, GF_GLASS[0], 5.6, depth=4.0, door=False, back="dark")
    e.panel("plaster", 0.0, e.length, G, SOFFIT)
    Wall(B, (64.5, 160.1), (64.5, 157.6), "CB recess end").panel("plaster", 0.0, 2.5, G, SOFFIT)
    for p, q in zip(CAFE_ARC[:-1], CAFE_ARC[1:]):
        c = Wall(B, p, q, "CB cafe")
        c.glazing(0.0, c.length, GF_GLASS[0] - 0.4, SOFFIT - 0.15, depth=0.05, module=c.length, transom=6.0)
        c.panel("plaster", 0.0, c.length, G, SOFFIT)
    Wall(B, (69.5, 153.6), (71.0, 153.6), "CB recess north end").panel("plaster", 0.0, 1.5, G, SOFFIT)
    n = Wall(B, (69.5, 153.6), (69.5, 144.5), "CB recess north")
    n.check_outward((60.0, 150.0))
    n.glazing(1.5, 7.5, GF_GLASS[0], 6.0, depth=0.15, module=1.5, transom=5.2)
    n.panel("plaster", 0.0, n.length, G, SOFFIT)
    # MB's and E125's walls into the recess, below the corner block
    Wall(B, (57.0, 160.6), (57.0, 157.6), "MB end").panel("plaster", 0.0, 3.0, G, SOFFIT)
    Wall(B, (69.5, 144.5), (71.7, 144.5), "E125 end").panel("plaster", 0.0, 2.2, G, SOFFIT)
    for c in ((66.5, 160.1), (71.15, 160.05), (71.3, 152.3), (71.3, 147.0)):
        cylinder(B, "plaster", c, 0.3, G, SOFFIT, top=False)

    # glazed rotunda on the corner block (lidar 19.3-20.0; r 4.4), cornice ring and a shallow cone roof
    c, r, n = (67.3, 155.6), 4.4, 20
    th = np.linspace(0, 2 * np.pi, n + 1)
    pts = [(c[0] + r * np.cos(t), c[1] + r * np.sin(t)) for t in th]
    big = [(c[0] + (r + 0.25) * np.cos(t), c[1] + (r + 0.25) * np.sin(t)) for t in th]
    for k in range(n):
        p, q, P, Q = pts[k], pts[k + 1], big[k], big[k + 1]
        B.poly3("drum_glass", B.W([[*p, 15.52], [*q, 15.52], [*q, 18.9], [*p, 18.9]]), uvs=[[0, 0], [1, 0], [1, 1], [0, 1]])
        B.poly3("plaster", B.W([[*P, 18.9], [*Q, 18.9], [*Q, 19.35], [*P, 19.35]]))
        B.poly3("plaster", B.W([[*p, 18.9], [*q, 18.9], [*Q, 18.9], [*P, 18.9]]))
        B.poly3("roof_light", B.W([[*P, 19.35], [*Q, 19.35], [*c, 20.0]]))
        t = th[k]
        m = (c[0] + (r + 0.03) * np.cos(t), c[1] + (r + 0.03) * np.sin(t))
        e2 = np.array([-np.sin(t), np.cos(t)]) * 0.05
        B.poly3("frame", B.W([[m[0] - e2[0], m[1] - e2[1], 15.52], [m[0] + e2[0], m[1] + e2[1], 15.52],
                              [m[0] + e2[0], m[1] + e2[1], 18.9], [m[0] - e2[0], m[1] - e2[1], 18.9]]))


def roof_details(B: Builder):
    """Roof plant and stair heads from the lidar / orthophoto (faces INFERRED); the courtyard pavilion."""
    B.box_ab("plaster", 46.0, 50.0, 51.5, 53.0, 12.6, 15.6)       # stair head on MAIN (lidar 15.3-15.7)
    B.box_ab("plaster", 57.5, 61.0, 102.5, 108.4, 12.6, 15.6)     # stair head against SB1
    B.box_ab("steel", 61.0, 63.4, 140.0, 143.0, 18.6, 19.5)       # plant on SB2
    B.box_ab("steel", 46.6, 51.0, 96.0, 99.5, 12.6, 12.9, top="glass")  # roof light grid on MAIN (orthophoto)
    # courtyard pavilion (orthophoto: round white radial roof r 3.3; lidar 4.6-5.0)
    c, r, n = (39.3, 125.2), 3.2, 14
    th = np.linspace(0, 2 * np.pi, n + 1)
    pts = [(c[0] + r * np.cos(t), c[1] + r * np.sin(t)) for t in th]
    for p, q in zip(pts[:-1], pts[1:]):
        B.poly3("shop_glass", B.W([[*p, 1.8], [*q, 1.8], [*q, 4.0], [*p, 4.0]]), uvs=[[0, 0], [1, 0], [1, 1], [0, 1]])
        B.poly3("roof_light", B.W([[*p, 4.0], [*q, 4.0], [*c, 4.9]]))


def materials(B: Builder):
    standard_materials(B, {"plaster": (196, 195, 188), "plaster_warm": (192, 190, 183)}, blind=(70, 88, 118), floor_pitch=2.8)
    B.material("roof", (136, 141, 143), texture=tx.ribbed_panel(base=(136, 141, 143)), tile=(0.6, 0.6))  # ortho haze removed
    B.material("roof_light", (208, 208, 204), texture=tx.grain((208, 208, 204), low=0.03, fine=0.08, seed=51), tile=(3, 3))
    B.material("red", (196, 40, 36), rough=0.6)
    B.material("awning", (172, 62, 52), rough=0.8, texture=tx.streaks((172, 62, 52), seed=52), tile=(1.0, 1.0))
    B.material("drum_glass", (96, 128, 128), rough=0.12, metal=0.4, texture=tx.glass_curtain(), uv="fit")


def build() -> Builder:
    B = Builder(FRAME)
    materials(B)
    blocks(B)
    lightwells(B)
    street_end(B)
    roof_details(B)
    return B


if __name__ == "__main__":
    from tools.build import main

    main(["b100200000203172115"])
