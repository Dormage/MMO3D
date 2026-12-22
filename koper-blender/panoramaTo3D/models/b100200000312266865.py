"""Building 100200000312266865 (Koper, shops and flats south-west of the office block 100200000319077596).

Two parallel five-storey slabs (west W and east E, 46 m long, 11.5 m deep) joined at the ground and first floor
by a low link with a sunken courtyard in the middle. Per slab:
  - ground floor (shops, Sparkasse at the north-west corner) and a first floor with wide window bands, flush
    in the street plane,
  - second and third floors: a continuous recessed loggia band (back wall 1.5 m behind the street plane) with
    grey slab edges and two-storey red panels on the piers, glass railings in the loggias,
  - a roof terrace at 14.45 with a grey upstand and glass railing, a top floor set back behind it, under a
    monopitch roof (falls to the courtyard) with a deep brown wooden fascia and soffit,
  - lower white end boxes on the top floor (both south ends, north end of W), a stair/lift core and AC plant
    on each roof.

Coordinates: building frame (a, b, z); a along the west street facade (from the south end northwards), b into
the building (eastwards), z absolute height as the lidar. Numbers were read off out/<name>/sheets/*_grid*.jpg
(W sheet, the visible part of N) and perspective crops of the panoramas, or measured with tools.probe; the
massing, roof levels and roof plant are lidar and orthophoto (ROOF sheet).

Only 24 of the job's 42 panoramas were available (Street View quota); all of them stand west and north-west of
the building, so only the west facade (largely behind stone pines above the first floor) and the west end of
the north face are seen. Everything marked INFERRED is extrapolated from the west facade's style; the south
half of the west facade above the first floor is mirrored from its north half about the roof core (the roof
plant and cores are symmetric about a = 29.2 in the orthophoto and lidar).

Build:  uv run python -m tools.build b100200000312266865   (see .claude/skills/build-building/SKILL.md)
"""
from __future__ import annotations

from p3d import textures as tx
from p3d.frame import Frame
from p3d.kit import Builder, Wall
from p3d.palette import standard_materials

JOB = "100200000312266865"
ID = "100200000312266865"
INFERRED = [
    "east facade (b = 31.3): loggias, piers, windows and ground floor mirrored from the west facade",
    "south facade (a = 6.15) and the south end boxes' faces: no panorama south of the building yet",
    "north facade except its west end (b 0-7): hidden behind the office block 100200000319077596",
    "courtyard faces of both slabs, the link and the sunken courtyard",
    "west facade, south half above the first floor (a 6-29): mirrored from the north half (F2/F3 behind pines)",
    "top-floor wall depth behind the terraces (b 2.6 / 28.65) and the soffit depth",
    "end-terrace decks drawn at the main terrace level (lidar 14.7 vs 14.45)",
]
FRAME = Frame([-8.51, -32.24], [-0.4193600079678403, 0.9078200172485805])

# --- plan (lidar wall lines, tools.probe hist/grid) ---------------------------------------------------------
AS, AN = 6.15, 52.2              # south and north faces
BW, BWL, BWR, BWT, BWI = -0.05, 1.45, 1.3, 2.6, 11.45    # west slab: street plane, loggia back, roof edge, top-floor wall, courtyard wall
BE, BEL, BER, BET, BEI = 31.3, 29.8, 29.95, 28.65, 19.8  # east slab, mirrored
A_TS = 10.9                      # top floor / main roofs start (south end boxes south of it)
A_TNW, A_TNE = 46.6, 47.3        # main roofs end (west: north box beyond; east: terrace beyond)
LINK_S, LINK_N = 11.8, 45.8      # the link is higher (11.5) south / north of these
COURT_A0, COURT_A1, COURT_B0, COURT_B1 = 27.0, 37.0, 12.6, 18.2

# wall name -> left and right end as seen from outside, in (a, b)
SHEETS = {
    "W": {"left": (AN, BW), "right": (AS, BW), "z1": 20.0},
    "N": {"left": (AN, 12.0), "right": (AN, BW), "z1": 20.0},   # only its west end is visible (office in front)
}

SHOTS = [
    {"name": "close_nw", "eye": (70, -22, 6), "target": (46, 4, 11), "fov_deg": 55},
    {"name": "close_w", "eye": (30, -30, 5), "target": (30, 0, 11), "fov_deg": 65},
]

# Materials pass: photo patches each material should resemble (tools/swatches.py). (WALL, S0, S1, Z0, Z1)
SWATCHES = {
    "plaster": [("W", 27.0, 29.2, 2.5, 4.5), ("W", 39.3, 41.2, 2.5, 4.5), ("W", 44.0, 45.5, 2.5, 4.5)],
    "red": [("W", 4.7, 6.3, 13.1, 14.3), ("W", 0.1, 1.2, 9.6, 11.3)],
    "slab": [("W", 2.0, 4.0, 14.55, 14.85), ("W", 6.6, 9.0, 11.65, 11.85)],
    "wood": [("W", 6.0, 12.0, 17.2, 17.6), ("W", 13.0, 18.0, 17.2, 17.6)],
    "shop_glass": [("W", 12.1, 13.6, 2.4, 4.8), ("W", 35.2, 36.8, 2.4, 4.8)],
    "roof": [("ROOF", 14.0, 24.0, 6.5, 9.5), ("ROOF", 34.0, 44.0, 22.0, 25.0)],
    "roof_light": [("ROOF", 7.0, 10.0, 5.0, 10.0), ("ROOF", 47.5, 51.0, 5.5, 9.5)],
    "terrace_light": [("ROOF", 16.0, 26.0, 15.0, 18.0), ("ROOF", 40.0, 45.0, 15.0, 18.0)],
}

# --- levels (lidar; window rows from the W sheet) -----------------------------------------------------------
GROUND = 1.9                     # ground next to the walls (lidar class 2, same all round)
G = GROUND - 0.3
GF_SILL, GF_HEAD, GF_DOOR = 2.5, 5.3, 4.95   # shop floor on a plinth (W check)
F1, F2, F3, T = 5.9, 9.1, 11.85, 14.45   # first, second, third floor, roof terrace / top floor
B2, B3, TS = F2 - 0.3, F3 - 0.3, 14.15   # slab undersides (loggia ceilings)
UP, RAIL = 15.0, 15.45           # terrace upstand top, glass railing top
TOPW, SOFF = 16.95, 17.25        # top-floor window heads, soffit of the roof overhang
ROOF_OUT, ROOF_IN, FASCIA = 17.95, 17.3, 18.35   # monopitch roof at the street edge / courtyard edge, fascia top
ROOF_IN_E = 17.45
BOX_S, BOX_N = 17.05, 17.3       # top-floor end boxes, south and north
LINK_END, LINK, COURT = 11.5, 8.87, 6.1
CORE_TOP, PLANT_TOP = 18.5, 18.3

# --- west facade rhythm, s = AN - a (W sheet; the south half mirrored about s 22.95, INFERRED) ----------------
MIRROR = 45.9
_N_PIERS = [(0.0, 1.35), (4.55, 6.5), (9.05, 10.95), (15.6, 17.5)]
PIERS = _N_PIERS + [(MIRROR - s1, min(MIRROR - s0, AN - AS)) for s0, s1 in reversed(_N_PIERS)]
CORE = (21.7, 24.2)              # stair core between the halves: plain plaster pier, core box on the roof
_N_F1 = [(2.8, 5.9), (6.8, 11.0), (11.9, 16.3), (17.6, 20.6)]   # the last one INFERRED
F1_WINDOWS = _N_F1 + [(MIRROR - s1, MIRROR - s0) for s0, s1 in reversed(_N_F1)]
_N_TOP = [(6.6, 9.1), (9.2, 9.9), (11.0, 14.3), (17.0, 17.9)]   # top floor (seen above the pines)
TOP_WINDOWS = _N_TOP + [(MIRROR - s1, MIRROR - s0) for s0, s1 in reversed(_N_TOP)]
# ground floor, W sheet: shopfronts (s0, s1) and doors / narrow windows
GF_SHOPS = [(5.9, 10.9), (11.9, 16.25), (29.5, 32.7), (35.0, 38.2)]
GF_DOORS = [(3.2, 3.8, "glass"), (18.2, 18.9, "glass"), (20.9, 21.6, "glass"), (23.7, 24.5, "glass"),
            (26.0, 26.75, "glass"), (32.8, 33.6, "dark"), (38.3, 38.95, "dark"), (41.5, 42.4, "glass")]


def materials(B: Builder):
    standard_materials(B, {"plaster": (226, 225, 220)}, blind=(150, 152, 150), floor_pitch=2.8)
    red, slab, wood = (132, 60, 58), (186, 188, 186), (98, 58, 42)
    B.material("red", red, texture=tx.ribbed_panel(base=red, ribs=0.01), uv="tile_u", tile=(0.6, 1))
    B.material("slab", slab, texture=tx.grain(slab, low=0.03, fine=0.02, seed=51), tile=(3, 3))
    B.material("wood", wood, rough=0.7, texture=tx.planks(wood, boards=8, seed=52), tile=(2.0, 2.0))
    B.material("roof", (116, 118, 120), texture=tx.grain((116, 118, 120), low=0.02, fine=0.08, seed=53), tile=(3, 3))
    B.material("roof_light", (206, 206, 200), texture=tx.grain((206, 206, 200), low=0.02, fine=0.05, seed=54), tile=(3, 3))
    B.material("terrace_light", (214, 208, 194), texture=tx.paving((214, 208, 194)), tile=(2, 2))
    B.material("terrace", (166, 164, 158), texture=tx.paving((166, 164, 158)), tile=(2, 2))
    B.material("turf", (92, 116, 74), texture=tx.turf((92, 116, 74)), tile=(2, 2))
    B.material("plant", (188, 190, 190), rough=0.5, metal=0.3)
    B.material("dark", (34, 36, 40), rough=0.6)
    B.material("shop_glass", (66, 78, 84), rough=0.1, metal=0.4, texture=tx.shop_glass(sky=(120, 136, 146), room=(40, 46, 50)),
               uv="tile_u", tile=(2.6, 1))


# --- helpers ------------------------------------------------------------------------------------------------

def cap(w: Wall, s0, s1, z_floor, z_top, t=0.2, rail=True):
    """Terrace upstand on a wall: top cap and inner face, glass railing on top."""
    w.hquad("slab", s0, s1, 0.0, t, z_top)
    w.rect("plaster", s0, s1, z_floor, z_top, t)
    if rail:
        w.rect("glass_rail", s0, s1, z_top, RAIL, t / 2)


def long_facade(B: Builder, name, left, right, to_s, inside):
    """A street facade of one slab (W measured, E mirrored). to_s maps a W-sheet s to this wall's s."""
    L = AN - AS
    sp = lambda r: tuple(sorted((to_s(r[0]), to_s(r[1]))))
    # ground and first floor, flush in the street plane
    lo = Wall(B, left, right, name)
    lo.check_outward(inside)
    for s0, s1 in map(sp, GF_SHOPS):
        lo.glazing(s0, s1, GF_SILL, GF_HEAD, depth=0.2, module=1.3, transom=4.5)
    for d in GF_DOORS:
        s0, s1 = sp(d[:2])
        lo.window(s0, s1, GF_SILL, GF_DOOR, kind=d[2], panes=1, reveal=0.15)
    for s0, s1 in map(sp, F1_WINDOWS):
        lo.window(s0, s1, 6.2, 8.3, kind="blind_half" if (s1 - s0) > 3.5 else "glass_curtain",
                  panes=max(2, round((s1 - s0) / 0.9)), reveal=0.15)
    lo.panel("plaster", 0, L, G, B2)

    # second and third floor: loggias between the piers, slab edges across the whole length
    up = Wall(B, left, right, name)
    piers = sorted([sp(p) for p in PIERS] + [sp(CORE)])
    gaps = [(p[1], q[0]) for p, q in zip(piers[:-1], piers[1:]) if q[0] - p[1] > 0.5]
    for s0, s1 in gaps:
        for f, top in ((F2, B3), (F3, TS)):
            up.loggia(s0, s1, f, top, depth=BWL - BW, floor=f, rail=("glass_rail", f + 0.05, f + 1.0))
    for z0, z1 in ((B2, F2), (B3, F3)):
        up.panel("slab", 0, L, z0, z1)
    core = sp(CORE)
    for s0, s1 in piers:
        for z0, z1 in ((F2, B3), (F3, TS)):
            up.panel("plaster" if (s0, s1) == core else "red", s0, s1, z0, z1, holes=[])
    # terrace edge: slab front with upstand, glass railing
    up.rect("slab", 0, L, TS, UP, 0.0)
    cap(up, 0.2, L - 0.2, T, UP)
    up.hquad("slab", 0, 0.2, 0.0, 0.2, UP)
    up.hquad("slab", L - 0.2, L, 0.0, 0.2, UP)


def top_floor(B, name, left, right, to_s, inside):
    w = Wall(B, left, right, name)
    w.check_outward(inside)
    for s0, s1 in TOP_WINDOWS:
        a0, a1 = sorted((to_s(s0), to_s(s1)))
        if a0 < 0.3 or a1 > w.length - 0.3:
            continue
        w.window(a0, a1, T + 0.05, TOPW, kind="glass" if a1 - a0 > 1.0 else "blind",
                 panes=max(1, round((a1 - a0) / 1.1)), reveal=0.12)
    w.panel("plaster", 0, w.length, T, SOFF)
    return w


def roof_slab(B, a0, a1, b_edge, b_wall, b_in, z_out, z_in):
    """Monopitch roof: brown fascia (upstand above the roof) on the street edge, soffit over the terrace,
    membrane falling to the courtyard edge, brown end faces."""
    sgn = 1.0 if b_in > b_edge else -1.0
    b_f = b_edge + 0.2 * sgn
    B.poly3("wood", B.W([[a0, b_edge, SOFF], [a1, b_edge, SOFF], [a1, b_edge, FASCIA], [a0, b_edge, FASCIA]]))
    B.poly3("wood", B.W([[a0, b_edge, FASCIA], [a1, b_edge, FASCIA], [a1, b_f, FASCIA], [a0, b_f, FASCIA]]))
    B.poly3("wood", B.W([[a0, b_f, z_out], [a1, b_f, z_out], [a1, b_f, FASCIA], [a0, b_f, FASCIA]]))
    B.poly3("wood", B.W([[a0, b_edge, SOFF], [a1, b_edge, SOFF], [a1, b_wall, SOFF], [a0, b_wall, SOFF]]))  # soffit
    B.poly3("roof", B.W([[a0, b_f, z_out], [a1, b_f, z_out], [a1, b_in, z_in], [a0, b_in, z_in]]))
    for a in (a0, a1):
        B.poly3("wood", B.W([[a, b_edge, SOFF], [a, b_in, SOFF], [a, b_in, z_in], [a, b_f, z_out], [a, b_f, FASCIA],
                              [a, b_edge, FASCIA]]))


def windows_rows(w: Wall, s0, s1, rows, width=1.3, pitch=3.2, kind="glass_curtain"):
    """INFERRED: a regular grid of windows between s0 and s1 on the given (sill, head) rows."""
    if s1 - s0 < width + 0.4:
        return
    n = max(1, int((s1 - s0) // pitch))
    m = (s1 - s0 - n * pitch) / 2
    for k, (z0, z1) in enumerate(rows):
        for i in range(n):
            c = s0 + m + (i + 0.5) * pitch
            w.window(c - width / 2, c + width / 2, z0, z1, kind=kind if (i + k) % 3 else "blind", panes=2, reveal=0.14)


UPPER_ROWS = [(F2 + 0.9, F2 + 2.3), (F3 + 0.9, F3 + 2.2)]


def build() -> Builder:
    B = Builder(FRAME)
    materials(B)

    # ======================================================================================================
    # Street facades of the two slabs
    # ======================================================================================================
    long_facade(B, "W", (AN, BW), (AS, BW), lambda s: s, (30, 6))
    long_facade(B, "E", (AS, BE), (AN, BE), lambda s: (AN - AS) - s, (30, 25))   # INFERRED (mirrored)

    # top floors behind the terraces
    top_floor(B, "W top", (A_TNW, BWT), (A_TS, BWT), lambda s: s - (AN - A_TNW), (30, 6))
    top_floor(B, "E top", (A_TS, BET), (A_TNE, BET), lambda s: (AN - A_TS) - s, (30, 25))  # INFERRED
    roof_slab(B, A_TS, A_TNW, BWR, BWT, BWI, ROOF_OUT, ROOF_IN)
    roof_slab(B, A_TS, A_TNE, BER, BET, BEI, ROOF_OUT, ROOF_IN_E)
    # ends of the top floors where no end box covers them (b0 < b1 quads facing -a at A_TS, +a at the north)
    for a, b0, b1, z0, z1, south in ((A_TS, BWT, 3.6, T, SOFF, True), (A_TS, 3.6, BWI, BOX_S, SOFF, True),
                                     (A_TS, BEI, BER, BOX_S, SOFF, True),
                                     (A_TNW, BWT, 4.6, T, SOFF, False), (A_TNW, 4.6, 10.9, BOX_N, SOFF, False),
                                     (A_TNW, 10.9, BWI, T, SOFF, False), (A_TNE, BEI, BET, T, SOFF, False)):
        if z1 - z0 > 0.01:
            q = [[a, b0, z0], [a, b1, z0], [a, b1, z1], [a, b0, z1]]
            B.poly3("plaster", B.W(q if south else q[::-1]))

    # top-floor end boxes (white, flat light roofs): fronts facing the terraces (openings INFERRED)
    wsb = Wall(B, (A_TS, 3.6), (AS, 3.6), "W south box")
    wsb.window(1.0, 3.6, T + 0.05, TOPW - 0.2, kind="glass", panes=3, reveal=0.12)
    wsb.panel("plaster", 0, wsb.length, T, BOX_S)
    B.flat("roof_light", [(AS, 3.6), (A_TS, 3.6), (A_TS, BWI), (AS, BWI)], BOX_S)
    wnb = Wall(B, (AN, 4.6), (A_TNW, 4.6), "W north box")
    wnb.window(1.2, 4.4, T + 0.05, TOPW, kind="glass", panes=3, reveal=0.12)
    wnb.panel("plaster", 0, wnb.length, T, BOX_N)
    wnb2 = Wall(B, (A_TNW, 10.9), (AN, 10.9), "W north box back")
    wnb2.panel("plaster", 0, wnb2.length, T, BOX_N)
    B.flat("roof_light", [(A_TNW, 4.6), (AN, 4.6), (AN, 10.9), (A_TNW, 10.9)], BOX_N)
    B.flat("roof_light", [(AS, BEI), (A_TS, BEI), (A_TS, BER), (AS, BER)], BOX_S)
    esb = Wall(B, (AS, BER), (A_TS, BER), "E south box")
    esb.window(1.0, 3.6, T + 0.05, TOPW - 0.2, kind="glass", panes=3, reveal=0.12)
    esb.panel("plaster", 0, esb.length, T, BOX_S)

    # terraces at T (west: front strip and around the end boxes; east likewise)
    for poly in ([(AS, BW + 0.2), (AN, BW + 0.2), (AN, BWT), (AS, BWT)],
                 [(AS, BWT), (A_TS, BWT), (A_TS, 3.6), (AS, 3.6)],
                 [(A_TNW, BWT), (AN, BWT), (AN, 4.6), (A_TNW, 4.6)],
                 [(A_TNW, 10.9), (AN, 10.9), (AN, BWI), (A_TNW, BWI)],
                 [(AS, BER), (AN, BER), (AN, BE - 0.2), (AS, BE - 0.2)],
                 [(A_TS, BET), (A_TNE, BET), (A_TNE, BER), (A_TS, BER)],
                 [(A_TNE, BEI), (AN, BEI), (AN, BET), (A_TNE, BET)]):
        B.flat("terrace", poly, T)

    # ======================================================================================================
    # North face (a = 52.2). s = 31.3 - b. Only the west end (b 0-7) is seen; the rest INFERRED.
    # ======================================================================================================
    n = Wall(B, (AN, BE), (AN, BW), "N")
    n.check_outward((30, 15))
    sb = lambda b: BE - b
    # west slab end: the column of windows seen at b 5.0-6.5 (N sheet), more INFERRED
    n.window(sb(6.1), sb(5.1), 6.9, 8.9, kind="glass_curtain", panes=1, reveal=0.14)
    n.window(sb(6.5), sb(5.0), 11.1, 12.0, kind="glass", panes=2, reveal=0.14)
    n.window(sb(6.5), sb(5.0), 13.9, 14.75, kind="glass", panes=2, reveal=0.14)
    n.window(sb(6.8), sb(4.8), 15.9, 17.1, kind="glass", panes=2, reveal=0.12)
    windows_rows(n, sb(11.0), sb(7.4), UPPER_ROWS, pitch=3.4)
    n.glazing(sb(11.2), sb(7.6), GF_SILL, GF_HEAD, depth=0.2, module=1.2)
    # link (b 11.45-19.8): glazed entrance on the ground floor, windows above (INFERRED)
    n.glazing(sb(19.2), sb(12.2), GF_SILL, GF_HEAD, depth=0.25, module=1.4, transom=4.3)
    windows_rows(n, sb(19.4), sb(11.9), [(F1 + 0.4, F1 + 2.4), (F2 + 0.6, F2 + 2.0)], width=1.4, pitch=2.5)
    # east slab end (INFERRED)
    n.glazing(sb(30.4), sb(20.6), GF_SILL, GF_HEAD, depth=0.2, module=1.3)
    windows_rows(n, sb(30.8), sb(20.3), [(6.2, 8.3)] + UPPER_ROWS, pitch=3.5)
    n.panel("plaster", 0, sb(BEI), G, UP)
    n.panel("plaster", sb(BEI), sb(BWI), G, LINK_END)
    n.panel("plaster", sb(BWI), sb(10.9), G, UP)
    n.panel("plaster", sb(10.9), sb(4.6), G, BOX_N)
    n.panel("plaster", sb(4.6), n.length, G, UP)
    for s0, s1 in ((0.2, sb(BEI)), (sb(BWI), sb(10.9)), (sb(4.6), n.length - 0.2)):
        cap(n, s0, s1, T, UP)

    # ======================================================================================================
    # South face (a = 6.15). s = b + 0.05. INFERRED (no panorama south of the building yet).
    # ======================================================================================================
    s = Wall(B, (AS, BW), (AS, BE), "S")
    s.check_outward((30, 15))
    sb = lambda b: b - BW
    for b0, b1 in ((0.5, 11.0), (20.3, 30.8)):
        s.glazing(sb(b0), sb(b1), GF_SILL, GF_HEAD, depth=0.2, module=1.3, transom=4.2)
        windows_rows(s, sb(b0), sb(b1), [(6.2, 8.3)] + UPPER_ROWS, pitch=3.5)
    for b0, b1 in ((4.5, 10.5), (20.5, 29.0)):
        windows_rows(s, sb(b0), sb(b1), [(T + 0.9, TOPW - 0.2)], pitch=3.0)
    s.glazing(sb(12.2), sb(19.2), GF_SILL, GF_HEAD, depth=0.25, module=1.4, transom=4.3)
    windows_rows(s, sb(11.9), sb(19.4), [(F1 + 0.4, F1 + 2.4), (F2 + 0.6, F2 + 2.0)], width=1.4, pitch=2.5)
    s.panel("plaster", 0, sb(3.6), G, UP)
    s.panel("plaster", sb(3.6), sb(BWI), G, BOX_S)
    s.panel("plaster", sb(BWI), sb(BEI), G, LINK_END)
    s.panel("plaster", sb(BEI), sb(BER), G, BOX_S)
    s.panel("plaster", sb(BER), s.length, G, UP)
    for s0, s1 in ((0.2, sb(3.6)), (sb(BER), s.length - 0.2)):
        cap(s, s0, s1, T, UP)

    # ======================================================================================================
    # Courtyard side: inner walls of the slabs, the link and the sunken courtyard (INFERRED)
    # ======================================================================================================
    bottom = [(AS, LINK_S, LINK_END), (LINK_S, COURT_A0, LINK), (COURT_A0, COURT_A1, COURT), (COURT_A1, LINK_N, LINK),
              (LINK_N, AN, LINK_END)]
    for name, left, right, west, a_top, roof_in in (("W court", (AS, BWI), (AN, BWI), True, A_TNW, ROOF_IN),
                                                   ("E court", (AN, BEI), (AS, BEI), False, A_TNE, ROOF_IN_E)):
        w = Wall(B, left, right, name)
        w.check_outward((30, 5) if west else (30, 26))
        to_s = (lambda a: a - AS) if west else (lambda a: AN - a)
        tops = [(AS, A_TS, BOX_S), (A_TS, a_top, roof_in), (a_top, AN, UP)]
        for a0, a1, zb in bottom:
            s0, s1 = sorted((to_s(a0), to_s(a1)))
            rows = [r for r in [(F1 + 0.6, F1 + 2.3)] + UPPER_ROWS + [(T + 0.5, TOPW)] if r[0] > zb + 0.5]
            zt = min(t[2] for t in tops if t[0] < a1 and t[1] > a0)
            windows_rows(w, s0 + 0.3, s1 - 0.3, [r for r in rows if r[1] < zt - 0.2], pitch=3.3)
        for a0, a1, zb in bottom:
            for t0, t1, zt in tops:
                lo_a, hi_a = max(a0, t0), min(a1, t1)
                if hi_a - lo_a > 1e-6:
                    s0, s1 = sorted((to_s(lo_a), to_s(hi_a)))
                    w.panel("plaster", s0, s1, zb, zt)
        s0, s1 = sorted((to_s(a_top), to_s(AN)))
        cap(w, s0 + 0.2 if west else s0 + 0.2, s1 - 0.2, T, UP, rail=False)
    # link steps and the courtyard end walls
    for a, z0, z1, fwd in ((LINK_S, LINK, LINK_END, 1), (LINK_N, LINK, LINK_END, -1), (COURT_A0, COURT, LINK, 1),
                           (COURT_A1, COURT, LINK, -1)):
        b0, b1 = (BWI, BEI) if a in (LINK_S, LINK_N) else (COURT_B0, COURT_B1)
        q = [[a, b0, z0], [a, b1, z0], [a, b1, z1], [a, b0, z1]]
        B.poly3("plaster", B.W(q[::-1] if fwd > 0 else q))
    # courtyard long walls (south one with a glazed front onto the courtyard garden)
    cw = Wall(B, (COURT_A1, COURT_B0), (COURT_A0, COURT_B0), "court glazing")
    cw.glazing(1.0, 9.0, COURT + 0.05, LINK - 0.4, depth=0.15, module=1.5)
    cw.panel("plaster", 0, cw.length, COURT, LINK)
    cn = Wall(B, (COURT_A0, COURT_B1), (COURT_A1, COURT_B1), "court north")
    cn.panel("plaster", 0, cn.length, COURT, LINK)
    # link roofs (orthophoto: light paving with a dark strip along the west slab, garden in the courtyard)
    B.flat("roof_light", [(AS, BWI), (LINK_S, BWI), (LINK_S, BEI), (AS, BEI)], LINK_END)
    B.flat("roof_light", [(LINK_N, BWI), (AN, BWI), (AN, BEI), (LINK_N, BEI)], LINK_END)
    for a0, a1 in ((LINK_S, COURT_A0), (COURT_A1, LINK_N)):
        B.flat("roof", [(a0, BWI), (a1, BWI), (a1, 14.3), (a0, 14.3)], LINK)
        B.flat("terrace_light", [(a0, 14.3), (a1, 14.3), (a1, BEI), (a0, BEI)], LINK)
    B.flat("roof", [(COURT_A0, BWI), (COURT_A1, BWI), (COURT_A1, COURT_B0), (COURT_A0, COURT_B0)], LINK)
    B.flat("roof", [(COURT_A0, COURT_B1), (COURT_A1, COURT_B1), (COURT_A1, BEI), (COURT_A0, BEI)], LINK)
    B.flat("turf", [(COURT_A0, COURT_B0), (COURT_A1, COURT_B0), (COURT_A1, COURT_B1), (COURT_A0, COURT_B1)], COURT)

    # ======================================================================================================
    # Roof plant (lidar 18.5, orthophoto): stair/lift cores and rows of AC units, symmetric on both slabs
    # ======================================================================================================
    B.box_ab("plaster", 28.0, 30.5, 2.5, 6.0, 17.5, CORE_TOP, top="roof_light")
    B.box_ab("plaster", 28.0, 30.5, 25.5, 28.5, 17.5, CORE_TOP, top="roof_light")
    for b0, b1 in ((6.5, 10.0), (21.5, 24.5)):
        for a0, a1 in ((26.5, 28.4), (30.1, 32.0)):
            B.box_ab("plant", a0, a1, b0, b1, 17.2, PLANT_TOP)
        for a0 in (14.0, 17.0, 20.0, 37.0, 40.0, 43.0):  # small AC units along the roof (orthophoto)
            B.box_ab("plant", a0, a0 + 1.6, b0 + 0.8, b0 + 1.6, 17.2, 17.95)
    return B


if __name__ == "__main__":
    from tools.build import main

    main(["b100200000312266865"])
