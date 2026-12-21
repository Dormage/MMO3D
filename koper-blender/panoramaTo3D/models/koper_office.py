"""Building 100200000319077596 (Koper), described by hand from the rectified facade sheets and the lidar.

This file is the "AI-authored" part: every number below was read off a facade sheet
(out/koper_office/sheets/*_grid*.jpg) or measured in the lidar. Coordinates are in the building frame: a along the north-west street facade,
b into the building, z in metres above the datum. Parts marked INFERRED are not visible in any panorama.

Build:  uv run python -m tools.build koper_office   (see .claude/skills/build-building/SKILL.md)
"""
from __future__ import annotations

import numpy as np

from p3d import architecture, facade_materials as fm
from p3d import textures as tx
from p3d.frame import Frame
from p3d.kit import Builder, Wall

JOB = "100200000319077596"
ID = "100200000319077596"   # cadastre building ID, used by 3dkp to replace its own model of this building
MATERIAL_TAGS = {
    "plaster": dict(key="plaster.painted", component="facade", finish="matte", evidence="observed"),
    "plaster_warm": dict(key="plaster.painted", component="facade", variant="warm", evidence="observed"),
    "rail_grey": dict(key="metal.perforated", component="balcony_rail"),
    "screen": dict(key="metal.perforated", component="screen"),
    "frame": dict(key="metal.painted", component="window_frame", finish="satin"),
    "mesh": dict(key="metal.perforated", component="balcony_rail"),
}
INFERRED = ["courtyard walls and balconies", "south face of the west wing", "penthouse glazing",
            "faces of the courtyard deck and the ramp roof", "west end of the NW ground-floor arcade"]
# a along the north-west street facade (from its west end towards the north corner), b into the building
FRAME = Frame([-43.86, -3.9], [44.33, 44.98])

# Facade sheets: wall name -> left and right end as seen from outside, in (a, b). Used by tools/sheets.py.
SHEETS = {
    "NW": {"left": (62.0, 0.8), "right": (1.37, 0.8)},
    "NE": {"left": (63.8, 47.2), "right": (63.8, 5.6)},
    "SE": {"left": (32.8, 47.2), "right": (63.8, 47.2)},
    "WN": {"left": (1.37, 0.8), "right": (-20.34, 11.62)},
    "WT": {"left": (-20.34, 11.62), "right": (-20.34, 15.45)},
    "NEend": {"left": (62.0, 5.6), "right": (62.0, 0.8), "margin": 1.0},
}

# Extra close-up renders, in the building frame (tools/render.py adds aerial and street views itself).
SHOTS = [
    {"name": "close_nw", "eye": (27, -15, 8), "target": (36, 0.8, 12.5), "fov_deg": 55},
    {"name": "close_ne", "eye": (80, 34, 7), "target": (63.8, 24, 12), "fov_deg": 60},
    {"name": "arcade_nw", "eye": (71.9, -3.7, 4.3), "target": (50, 3, 3.5), "fov_deg": 40},  # from panorama 8Cp5NT
    {"name": "close_se", "eye": (60, 72, 9), "target": (46, 47.2, 13), "fov_deg": 60},
]

# Materials pass: photo patches each material should resemble (tools/swatches.py). (WALL, S0, S1, Z0, Z1)
SWATCHES = {
    "roof": [("ROOF", 10.0, 30.0, 6.0, 9.5), ("ROOF", 40.0, 46.0, 26.0, 34.0)],
    "membrane": [("ROOF", 10.0, 40.0, 11.0, 12.8)],
    "green_roof": [("ROOF", 21.0, 47.0, 51.0, 57.0)],
    "decking": [("ROOF", -9.0, -2.0, 6.0, 18.0)],
    "plaster_warm": [("SE", 3.0, 6.0, 15.0, 17.0), ("SE", 16.9, 18.1, 9.0, 11.0), ("WN", 8.5, 9.4, 9.0, 11.0)],
    "plaster": [("WN", 16.0, 17.8, 9.0, 11.0), ("NE", 5.0, 5.5, 9.0, 11.0), ("WN", 20.0, 21.4, 12.0, 14.0),
                ("NW", 8.1, 9.6, 12.0, 14.0), ("SE", 26.0, 29.0, 9.0, 11.0)],
    "mesh": [("NE", 14.6, 17.0, 17.2, 18.2), ("NE", 30.6, 33.0, 14.4, 15.4)],
    "screen": [("NE", 13.4, 14.2, 8.0, 12.0), ("NE", 29.3, 30.1, 12.0, 16.0)],
    "rail_grey": [("NW", 32.2, 33.9, 17.2, 18.2), ("NW", 37.6, 39.4, 14.4, 15.4)],
    "blind": [("NW", 34.8, 36.8, 18.3, 19.4), ("NW", 52.2, 54.3, 12.7, 13.8)],
    "panel_grey": [("SE", 12.3, 14.3, 16.9, 17.9), ("SE", 12.3, 14.3, 11.3, 12.3)],
    "shop_glass": [("NE", 26.0, 29.0, 2.9, 4.6), ("NE", 31.0, 33.0, 2.9, 4.6)],
}

# --- levels (lidar) -------------------------------------------------------------------------------------
GROUND = 1.90                  # ground next to the walls (lidar)
G = GROUND - 0.3               # walls start 0.3 m below it so the model sits into any terrain
GF_SILL, GF_HEAD = 2.65, 5.30  # shopfront glass
PITCH = 2.79
F = [5.98 + PITCH * i for i in range(6)]  # floor levels 1..5, F[5] is the roof terrace (lidar 19.92)
T = F[5]
SOFF = F[0] - 0.22             # underside of the first-floor slab
ARC_D, ARC_FLOOR, ARC_HEAD = 2.0, 2.45, 5.38  # NW arcade: recess behind the facade, walkway level, glass head
PAR = 20.40                    # parapet top above the terrace
RAIL = 21.25                   # top of the glass railing on the parapet
PH, PHP = 22.70, 22.95         # penthouse roof, its parapet
LOW_T, LOW_PAR = 17.10, 18.20  # roof terrace of the four-storey west tip, its parapet

# --- wall lines (lidar wall points) ---------------------------------------------------------------------
N_CORNER = (62.0, 0.8)
W_CORNER = (1.37, 0.8)
TIP_N, TIP_S = (-20.34, 11.62), (-20.34, 15.45)
WS_END = (2.7, 23.9)
COURT_B = 22.0     # INFERRED wall line behind the courtyard balconies (balcony fronts at 23.9 are measured)
WING_W1, WING_W2, WING_STEP_B = 38.3, 32.8, 36.0
SE_B = 47.2
NE_BACK, NE_FRONT = 62.0, 63.8


def blind_or_glass(s0, k):
    """Which state a window is in. The photos show mostly closed blinds, some half lowered, some bare glass."""
    return ("blind", "blind", "blind_half", "blind", "glass_curtain", "blind", "glass")[(int(s0 * 7) + k * 5) % 7]


def materials(B: Builder):
    # Colours are daylight colours from patches on the facade sheets (tools.swatches; shaded patches corrected
    # with SHADE_TO_SUN) and checked against the presentation render (tools.beauty) next to the photo.
    # Textures are generated (p3d/textures.py, p3d/facade_materials.py); no photo pixels are used.
    # The "white" render is a light warm grey, the corner blocks a sand beige; in shade the photos show them as
    # (134, 150, 167) and (145, 145, 147): warm/white = (1.08, 0.97, 0.88) per channel.
    white, warm = (202, 200, 192), (220, 199, 179)
    B.material("plaster", white, texture=fm.render_plaster(white, seed=11), tile=(6, 6))          # NW street facade, wing ends, west tip, balcony frame
    B.material("plaster_warm", warm, texture=fm.render_plaster(warm, seed=12), tile=(6, 6))       # SE block and the west wing's corner block only
    inner = (138, 134, 128)  # sides and ceilings of loggias: the same render, darker where little light reaches
    B.material("plaster_in", inner, texture=fm.render_plaster(inner, mottle=0.05, seed=18), tile=(4, 4))
    B.material("plaster_dark", (128, 130, 132), texture=tx.grain((128, 130, 132), seed=13), tile=(4, 4))
    B.material("concrete", (176, 174, 168), texture=tx.grain((176, 174, 168), low=0.05, fine=0.03, seed=14), tile=(3, 3))
    B.material("soffit", (150, 146, 139), texture=tx.grain((150, 146, 139), low=0.05, fine=0.02, seed=19), tile=(3, 3))
    B.material("terrace", (150, 148, 143), texture=tx.paving((150, 148, 143)), tile=(2, 2))
    B.material("ground", (126, 128, 122), texture=tx.grain((126, 128, 122), low=0.015, fine=0.06, seed=16), tile=(5, 5))
    B.material("glass", (46, 56, 70), rough=0.08, metal=0.15, texture=fm.window_glass(), uv="fit")
    B.material("glass_curtain", (90, 100, 115), rough=0.2, metal=0.1, texture=tx.glass_curtain(), uv="fit")
    B.material("loggia_glass", (30, 34, 38), rough=0.1, metal=0.1, texture=fm.loggia_glazing(seed=3), uv="tile_u", tile=(2.4, 1))
    B.material("shop_glass", (60, 66, 66), rough=0.08, metal=0.1, texture=fm.shopfront(), uv="tile_u", tile=(5.2, 1))
    blind = (46, 54, 74)  # dark grey-blue external blinds
    B.material("blind", blind, rough=0.7, texture=fm.blind_rolled(blind), uv="tile_u", tile=(1.0, 1))
    B.material("blind_half", blind, rough=0.5, texture=fm.blind_part(blind), uv="tile_u", tile=(1.0, 1))
    B.material("blind_brown", (112, 84, 72), rough=0.8, texture=fm.blind_rolled((112, 84, 72), seed=7), uv="tile_u", tile=(1.0, 1))
    B.material("frame", (44, 47, 52), rough=0.6)
    B.material("glass_rail", (124, 138, 152), rough=0.15, texture=tx.glass_rail(base=(130, 146, 162)), uv="tile_u", tile=(1.2, 1))  # roof parapet
    B.material("rail_grey", (164, 167, 168), rough=0.55, metal=0.2, texture=fm.rail_panel(base=(164, 167, 168), alpha=0.74), uv="tile_u", tile=(1.4, 1))  # balcony panels
    B.material("streaks", (88, 84, 78), rough=0.9, texture=fm.streak_decal(), uv="fit")
    B.material("mesh", (123, 126, 127), rough=0.6, metal=0.3, texture=tx.mesh(base=(123, 126, 127)), uv="tile_u", tile=(1.0, 1))
    B.material("screen", (127, 132, 131), rough=0.6, metal=0.3, texture=tx.mesh(base=(127, 132, 131)), tile=(1.0, PITCH / 2))
    B.material("panel_grey", (188, 186, 175), rough=0.7, texture=tx.ribbed_panel(base=(188, 186, 175)), uv="tile_u", tile=(0.9, 1))
    B.material("steel", (58, 62, 68), rough=0.5, metal=0.6, texture=fm.pergola_steel((58, 62, 68)), tile=(1, 1))
    B.material("dark", (22, 24, 28))
    # roof finishes, read on the roof sheet (orthophoto, tools/roof.py); its colours have a blue haze, corrected by eye
    B.material("roof", (160, 160, 156), texture=tx.grain((160, 160, 156), low=0.02, fine=0.09, seed=15), tile=(3, 3))
    B.material("membrane", (214, 217, 217), texture=tx.grain((214, 217, 217), low=0.02, fine=0.02, seed=17), tile=(4, 4))
    B.material("turf", (88, 112, 76), texture=tx.turf(), tile=(2, 2))
    B.material("decking", (160, 136, 118), texture=tx.planks(), tile=(1.6, 1.6))
    B.material("green_roof", (118, 142, 104), texture=tx.turf((118, 142, 104), seed=23), tile=(3, 3))
    B.material("planter", (128, 118, 106), texture=tx.grain((128, 118, 106), low=0.03, fine=0.03, seed=24), tile=(2, 2))
    B.material("awning", (236, 238, 236), rough=0.8)


def slab(w: Wall, s0, s1, z0, z1, d0, d1, faces="fbLRtu"):
    """Concrete slab whose underside is the darker soffit material."""
    w.box("concrete", s0, s1, z0, z1, d0, d1, faces=faces.replace("u", ""))
    if "u" in faces:
        w.hquad("soffit", s0, s1, d0, d1, z0, face=-1)  # looks down


def panes_for(kind, n=2):
    """Closed blinds hang outside the window frame: no mullions show."""
    return 1 if kind in ("blind", "blind_brown") else n


def add_streaks(B: Builder, drop=0.8):
    """Faint run-off below every sill (decal quads 1 cm in front of the wall, uv fit over the quad)."""
    for o in list(B.openings):
        p0, p1 = np.asarray(o["p0"]), np.asarray(o["p1"])
        if o["kind"] != "window" or p1[2] - p0[2] > 1.6:
            continue  # doors and full-height glazing have no sill
        d = (p1 - p0) * [1, 1, 0]
        d /= np.linalg.norm(d)
        n = np.array([d[1], -d[0], 0.0]) * 0.01
        z0 = p0[2]
        lo = z0 - drop
        b0, b1 = p0 + n, np.array([p1[0], p1[1], z0]) + n
        u0 = (np.sin(p0[0] * 12.9898 + p0[1] * 78.233 + z0 * 37.719) * 43758.5453) % 1.0  # a different slice per sill
        u1 = u0 + np.linalg.norm((p1 - p0)[:2]) / 6.0  # the decal texture spans 6 m of wall
        B.poly3("streaks", [b0 + [0, 0, lo - z0], b1 + [0, 0, lo - z0], b1, b0], [[u0, 0], [u1, 0], [u1, 1], [u0, 1]])


def build() -> Builder:
    B = Builder(FRAME)
    materials(B)

    # ======================================================================================================
    # North-west street facade (measured). s = 0 at the north corner.
    # ======================================================================================================
    nw = Wall(B, N_CORNER, W_CORNER, "NW", mat="plaster")
    nw.check_outward((30, 12))
    L = nw.length
    win_cols = [(1.6, 3.95), (5.68, 7.95), (9.73, 11.4), (12.7, 15.0), (18.2, 20.5), (23.68, 26.0), (29.13, 31.48),
                (34.63, 36.95), (40.13, 42.45), (45.85, 48.2), (52.08, 54.4)]
    log_cols = [(15.55, 17.68), (21.05, 23.15), (26.5, 28.63), (32.0, 34.1), (37.5, 39.6), (42.95, 45.03), (49.0, 51.55)]
    corner0 = 54.93  # the corner balcony zone runs from here to the west corner
    for k in range(5):
        f = F[k]
        for s0, s1 in win_cols:
            nw.window(s0, s1, f + 0.95, f + 2.32, kind=blind_or_glass(s0, k), panes=panes_for(blind_or_glass(s0, k), 2 if s1 - s0 < 2 else 3))
        for s0, s1 in log_cols:
            nw.loggia(s0, s1, f - 0.05, f + 2.5, depth=1.5, floor=f, rail=("rail_grey", f - 0.2, f + 1.15), wall_mat="plaster_in", back="loggia_glass", door=False)
        nw.loggia(corner0, L, f - 0.05, f + 2.5, depth=1.6, floor=f, wall_mat="plaster_in", back="loggia_glass", door=False)
        slab(nw, corner0 + 0.02, L + 0.9, f - 0.22, f, -0.78, 0.0, faces="fLRtu")  # railing glass is fixed to the slab edge
        nw.rect("rail_grey", corner0, L + 0.9, f - 0.2, f + 1.15, -0.8)
        nw.side("rail_grey", corner0, -0.8, 0.0, f - 0.2, f + 1.15)
    nw.box("plaster", 57.0, 57.25, F[0] - 0.22, T, -0.05, 0.2, faces="fLR")
    piers = [(0.0, 0.7), (2.45, 4.3), (11.4, 11.9), (16.9, 17.4), (22.4, 22.9), (28.2, 28.7), (33.8, 34.3), (39.7, 40.15),
             (44.75, 45.2), (50.1, 52.0), (56.6, 57.1), (60.2, L)]
    # Ground floor: an arcade. The shopfronts and piers stand ARC_D behind the upper facade under the first-floor
    # slab, on a plinth walkway at ARC_FLOOR, and the arcade runs round the north corner to the NE end wall
    # (tools.depth from 8Cp5NT; piers at s 2.45-4.3 and 11.4-11.9 triangulated in 8Cp5NT and afY70W: b = 2.8;
    # floor points under the slab in 8Cp5NT put the NE end wall's inner corner at a = 62 for a walkway at 2.5,
    # with the back wall at b = 2.9). The entrance niche at the north corner is left out. The aerial lidar cannot see under the slab and the sheet
    # flattens the recess onto the wall plane, so neither shows it. Sheet heights corrected for the recess.
    nwgf = Wall(B, N_CORNER, W_CORNER, "NW", mat="plaster")
    for (_, p1), (q0, _) in zip(piers[:-1], piers[1:]):
        nwgf.glazing(p1, q0, ARC_FLOOR + 0.05, ARC_HEAD, depth=0.12, transom=4.8, at=ARC_D)
    nwgf.panel("plaster", 0, L, ARC_FLOOR, SOFF, depth=ARC_D)
    nw.hquad("plaster_in", 0, L, ARC_D, 0.0, SOFF)                      # soffit of the first-floor slab
    nw.side("plaster", L, 0.0, ARC_D, ARC_FLOOR, SOFF)               # INFERRED: closed at the west corner
    nw.hquad("concrete", 0, L, 0.0, ARC_D, ARC_FLOOR)                     # walkway on the plinth
    nw.rect("concrete", 0, L, G, ARC_FLOOR, 0.0)                          # plinth face
    nw.side("concrete", 0, 0.0, ARC_D, G, ARC_FLOOR)                     # plinth end at the north corner
    nw.panel("plaster", 0, L, SOFF, PAR)
    nw.hquad("plaster", 0, L, 0.0, 0.3, PAR)
    nw.rect("plaster", 0, L, T, PAR, 0.3)
    nw.rect("glass_rail", 0.3, L, PAR, RAIL, 0.15)

    # ======================================================================================================
    # North-east street facade (measured): a 1.8 m deep balcony frame in front of the wall.
    # s = 0 at the south-east end (b = 47.2) for both the front plane and the back wall.
    # ======================================================================================================
    ne = Wall(B, (NE_FRONT, SE_B), (NE_FRONT, 5.6), "NE front")
    neb = Wall(B, (NE_BACK, SE_B), (NE_BACK, 0.8), "NE back")
    ne.check_outward((50, 30))
    D = NE_FRONT - NE_BACK
    S0, S1 = 0.3, ne.length          # extent of the balcony frame
    bay0, bay1 = 4.95, 9.88          # solid projecting bay with the wide windows
    screens = [13.3 + 3.98 * k for k in range(7)]
    bays = [(9.93, 13.3)] + [(s + 1.0, s + 3.98) for s in screens[:-1]] + [(screens[-1] + 1.0, S1)]
    for k in range(5):
        f = F[k]
        slab(ne, S0 + 0.02, bay0, f - 0.22, f, 0.0, D, faces="fLtu")  # no end faces against the bay sides
        slab(ne, bay1, S1 - 0.02, f - 0.22, f, 0.0, D, faces="fRtu")
        ne.rect("mesh", S0, bay0, f - 0.2, f + 1.2, 0.03)
        ne.rect("mesh", bay1, S1, f - 0.2, f + 1.2, 0.03)
        ne.side("mesh", S0, 0.03, D, f - 0.2, f + 1.2)
        ne.side("mesh", S1, 0.03, D, f - 0.2, f + 1.2)
        neb.window(0.9, 4.3, f, f + 2.3, kind="glass", reveal=0.1, panes=3)
        for s0, s1 in bays:
            neb.window(s0 + 0.45, s1 - 0.45, f, f + 2.3, kind="glass", reveal=0.1, panes=2)
    for s in screens:
        if B.lod <= 1:
            for edge in (s, s+0.97):
                architecture.profiled(ne, "steel", edge, edge+0.03, F[0]-0.2, T-0.25, -0.058, -0.03)
        ne.rect("screen", s, s + 1.0, F[0] - 0.2, T - 0.25, -0.02)
    slab(ne, S0 + 0.02, S1 - 0.02, T - 0.25, T, 0.25, D, faces="LRtu")
    ne.box("plaster", S0, S1, T - 0.25, 20.5, 0.0, 0.25)
    ne.rect("mesh", S0, S1, 20.5, 20.9, 0.1)
    # the solid bay
    nebay = Wall(B, (NE_FRONT, SE_B), (NE_FRONT, 5.6), "NE bay")
    for k in range(5):
        nebay.window(5.55, 9.18, F[k] + 1.0, F[k] + 2.35, kind=blind_or_glass(5.55, k), panes=panes_for(blind_or_glass(5.55, k), 4))
    nebay.panel("plaster", bay0, bay1, F[0] - 0.22, T - 0.25)
    ne.side("plaster", bay0, 0.0, D, F[0] - 0.22, T - 0.25)
    ne.side("plaster", bay1, 0.0, D, F[0] - 0.22, T - 0.25)
    # ground floor in the front plane, slightly set back under the first-floor slab
    negf = Wall(B, (NE_FRONT, SE_B), (NE_FRONT, 5.6), "NE ground floor")
    gf_at = 0.25
    negf.window(1.0, 1.9, 2.4, 5.2, kind="panel_grey", reveal=0.1, panes=1, at=gf_at)
    for s0, s1 in [(2.55, 4.2), (4.8, 9.83), (10.3, 13.2), (13.8, 18.0), (23.05, 24.9), (25.45, 29.7), (30.3, 33.15),
                   (33.7, 37.95), (38.55, 41.3)]:
        negf.glazing(s0, s1, GF_SILL, GF_HEAD, depth=0.2, transom=4.75, at=gf_at)
    negf.loggia(18.7, 21.4, 2.3, 5.4, depth=7.0, door=False, at=gf_at, back="dark")  # passage through the block
    negf.panel("plaster", S0, S1, G, F[0] - 0.22, depth=gf_at)
    ne.side("plaster", S0, gf_at, D, G, F[0] - 0.22)
    ne.side("plaster", S1, gf_at, D, G, F[0] - 0.22)
    neb.holes.append((18.7, 21.4, 2.3, 5.4))  # the passage runs through the back wall too
    neb.holes.append((neb.length - ARC_D, neb.length, G, SOFF))  # the NW arcade opens round the north corner
    neb.panel("plaster", 0, neb.length, G, PAR)

    # ======================================================================================================
    # South-east end wall of the wing (measured). s = 0 at a = 32.8. Six storeys, flush with the penthouse.
    # ======================================================================================================
    se = Wall(B, (WING_W2, SE_B), (NE_BACK, SE_B), "SE", mat="plaster_warm")
    se.check_outward((50, 30))
    pent_e = 58.0 - WING_W2  # the penthouse ends here; lower wall to the right
    for k in range(6):
        f = F[k]
        last = k == 5
        se.loggia(1.1, 2.45, f - 0.05, f + 2.5 if not last else f + 2.4, depth=1.2, floor=f, rail=("panel_grey", f - 0.45, f + 1.0), wall_mat="plaster_in", back="loggia_glass", door=False)
        se.window(6.65, 7.6, f + 0.92, f + 2.12, kind=blind_or_glass(6.65, k), panes=panes_for(blind_or_glass(6.65, k), 1))
        se.window(8.83, 10.68, f + 0.92, f + 2.12, kind=blind_or_glass(8.83, k), panes=panes_for(blind_or_glass(8.83, k), 2))
        se.loggia(12.18, 14.45, f - 0.05, f + 2.5 if not last else f + 2.4, depth=1.5, floor=f, rail=("panel_grey", f - 0.45, f + 1.0), wall_mat="plaster_in", back="loggia_glass", door=False)
        se.window(15.0, 16.88, f + 0.92, f + 2.12, kind=blind_or_glass(15.0, k), panes=panes_for(blind_or_glass(15.0, k), 2))
        if last:
            se.window(18.18, 20.3, f + 0.92, f + 2.12, kind="blind", panes=1)
        else:
            se.window(18.18, 20.3, f + 1.30, f + 2.04, kind="glass", panes=3)
            se.window(23.68, 24.63, f + 0.92, f + 2.12, kind="blind", panes=1)
        se.window(21.38, 23.2, f + 0.92, f + 2.12, kind=blind_or_glass(21.38, k), panes=panes_for(blind_or_glass(21.38, k), 2))
    se.glazing(14.5, 17.5, 3.0, 5.4, depth=0.2)
    se.window(18.18, 20.3, 4.7, 5.4, kind="glass", panes=3)
    se.window(21.05, 22.3, 2.4, 5.4, kind="glass", panes=1)
    se.glazing(22.6, 24.6, 2.4, 5.4, depth=0.2)
    se.panel("plaster_warm", 0, pent_e, G, PHP)
    se.panel("plaster", pent_e, se.length, G, PAR)

    # ======================================================================================================
    # West wing, north face (measured). s = 0 at the corner with the NW facade.
    # ======================================================================================================
    wn = Wall(B, W_CORNER, TIP_N, "WN", mat="plaster_warm")
    wn.check_outward((-8, 14))
    step_s = (W_CORNER[0] + 11.4) / (W_CORNER[0] - TIP_N[0]) * wn.length  # where the five-storey part ends (a = -11.4)
    for k in range(5):
        f = F[k]
        wn.loggia(0.0, 4.55, f - 0.04, f + 2.49, depth=1.6, floor=f, wall_mat="plaster_in", back="loggia_glass", door=False)  # 1 cm off the NW corner loggia it meets
        slab(wn, -0.95, 4.53, f - 0.23, f - 0.01, -1.28, 0.0, faces="fLRtu")  # 1 cm below the NW slab it meets at the corner
        wn.rect("rail_grey", -0.95, 4.55, f - 0.2, f + 1.15, -1.3)
        wn.side("rail_grey", 4.55, -1.3, 0.0, f - 0.2, f + 1.15)
        wn.window(6.53, 8.4, f + 0.95, f + 2.3, kind=blind_or_glass(6.53, k), panes=panes_for(blind_or_glass(6.53, k), 2))
        if k == 4:
            wn.window(10.83, 12.75, f + 0.95, f + 2.3, kind="blind", panes=1)
        else:
            wn.loggia(9.43, 13.43, f - 0.05, f + 2.5, depth=1.5, floor=f, rail=("rail_grey", f - 0.2, f + 1.15), wall_mat="plaster_in", back="loggia_glass", door=False)
            wn.window(14.83, 15.68, f + 0.95, f + 2.3, kind="blind_brown", panes=1, wall_mat="plaster")
            wn.window(17.95, 19.83, f + 0.95, f + 2.3, kind="blind_brown" if k % 2 else "glass", wall_mat="plaster")
            wn.loggia(21.55, wn.length, f - 0.05, f + 2.5, depth=1.5, floor=f, rail=("rail_grey", f - 0.2, f + 1.15), wall_mat="plaster_in", back="loggia_glass", door=False)
    for s0, s1 in [(0.3, 1.95), (3.13, 8.5), (8.9, 14.2), (14.6, 19.8)]:
        wn.glazing(s0, s1, GF_SILL, GF_HEAD, depth=0.3, transom=4.75)
    wn.window(21.9, 22.9, 2.4, 5.3, kind="glass", panes=1)
    wn.panel("plaster", 0, 4.55, G, PAR)             # the corner balcony stack is white like the NW facade
    wn.panel("plaster", 4.55, step_s, G, F[0] - 0.22)            # ground floor: white piers between the shopfronts
    wn.panel("plaster_warm", 4.55, step_s, F[0] - 0.22, PAR)    # only the upper floors of the corner block are warm
    wn.panel("plaster", step_s, wn.length, G, LOW_PAR)
    wn.rect("glass_rail", 4.55, step_s, PAR, RAIL, 0.15)

    # West tip (measured): four floors of balconies projecting to the cadastral outline.
    wt = Wall(B, TIP_N, TIP_S, "W tip")
    wt.check_outward((-8, 14))
    for k in range(4):
        f = F[k]
        wt.window(0.45, 3.4, f, f + 2.3, kind="glass", reveal=0.1, panes=3)
        slab(wt, -0.28, wt.length + 0.28, f - 0.22, f, -1.93, 0.0, faces="fLRtu")
        wt.rect("rail_grey", -0.3, wt.length + 0.3, f - 0.2, f + 1.15, -1.95)
        wt.side("rail_grey", -0.3, -1.95, 0.0, f - 0.2, f + 1.15)
        wt.side("rail_grey", wt.length + 0.3, -1.95, 0.0, f - 0.2, f + 1.15)
    wt.glazing(0.4, 3.4, 2.4, 5.3, depth=0.25)
    wt.panel("plaster", 0, wt.length, G, LOW_PAR)
    wt.box("plaster_dark", -0.3, wt.length + 0.3, F[4] - 0.25, LOW_PAR, -1.95, 0.0, faces="fLRtu")

    # West wing, south face (INFERRED: hidden behind pines and the neighbouring building in every panorama).
    ws = Wall(B, TIP_S, WS_END, "WS")
    ws.check_outward((-8, 14))
    ws_step = (-15.3 - TIP_S[0]) / (WS_END[0] - TIP_S[0]) * ws.length
    for k in range(5):
        f = F[k]
        if k < 4:
            ws.window(1.5, 3.4, f + 0.95, f + 2.3, kind=blind_or_glass(1.5, k), panes=panes_for(blind_or_glass(1.5, k), 2))
        for s0 in (6.8, 11.0, 15.2, 19.4):
            ws.window(s0, s0 + 1.9, f + 0.95, f + 2.3, kind=blind_or_glass(s0, k), panes=panes_for(blind_or_glass(s0, k), 2))
    for s0 in (2.0, 6.8, 11.0, 15.2, 19.4):
        ws.window(s0, s0 + 1.9, 3.2, 4.8, kind="glass")
    ws.panel("plaster", 0, ws_step, G, LOW_PAR)
    ws.panel("plaster", ws_step, ws.length, G, PAR)

    # ======================================================================================================
    # Courtyard side (INFERRED except for a glimpse of continuous balconies with grey panels).
    # ======================================================================================================
    ret = Wall(B, WS_END, (WS_END[0], COURT_B), "return")
    ret.panel("plaster", 0, ret.length, G, PAR)
    ct = Wall(B, (WS_END[0], COURT_B), (WING_W1, COURT_B), "court back")
    ctf = Wall(B, (WS_END[0], WS_END[1]), (WING_W1, WS_END[1]), "court balcony front")
    ct.check_outward((20, 12))
    CD = WS_END[1] - COURT_B
    n_bays = 8
    bw = ct.length / n_bays
    for k in range(5):
        f = F[k]
        slab(ctf, 0, ct.length, f - 0.22, f, 0.0, CD, faces="ftu")  # its end lies on the wing wall
        ctf.rect("panel_grey", 0, ct.length, f - 0.45, f + 1.0, 0.03)
        for i in range(n_bays):
            ct.window(i * bw + 0.6, (i + 1) * bw - 0.6, f, f + 2.3, kind="glass", reveal=0.1, panes=3)
    for i in range(1, n_bays):
        ctf.box("plaster", i * bw - 0.1, i * bw + 0.1, F[0] - 0.22, T - 0.25, 0.01, CD, faces="fLR")  # 1 cm behind the slab edges
    slab(ctf, 0, ct.length, T - 0.25, T, 0.0, CD, faces="ftu")
    for i in range(n_bays):
        ct.window(i * bw + 1.2, (i + 1) * bw - 1.2, 3.0, 4.8, kind="glass")
    ct.panel("plaster", 0, ct.length, G, T)

    w1 = Wall(B, (WING_W1, COURT_B), (WING_W1, WING_STEP_B), "wing W1")
    w1.check_outward((50, 30))
    stp = Wall(B, (WING_W1, WING_STEP_B), (WING_W2, WING_STEP_B), "wing step")
    w2 = Wall(B, (WING_W2, WING_STEP_B), (WING_W2, SE_B), "wing W2")
    for k in range(6):
        f = F[k]
        if k < 5:
            for s0 in (1.5, 5.5, 9.5):
                w1.window(s0, s0 + 1.9, f + 0.95, f + 2.3, kind=blind_or_glass(s0, k), panes=panes_for(blind_or_glass(s0, k), 2))
        stp.window(1.8, 3.7, f + 0.95, f + 2.3, kind=blind_or_glass(1.8, k), panes=panes_for(blind_or_glass(1.8, k), 2))
        w2.window(1.5, 3.4, f + 0.95, f + 2.3, kind=blind_or_glass(1.5, k), panes=panes_for(blind_or_glass(1.5, k), 2))
        # balcony stack at the south end (its outer edge is measured in the lidar at a = 30.9)
        w2.window(6.9, 10.4, f + 0.02, f + 2.3, kind="glass", reveal=0.1, panes=3)
        e = w2.length - 0.03  # the end panel stays 3 cm off the plane of the deck wall below
        slab(w2, 6.02, e - 0.02, f - 0.22, f, -1.88, 0.0, faces="fLRtu")
        w2.rect("panel_grey", 6.0, e, f - 0.45, f + 1.0, -1.9)
        w2.side("panel_grey", 6.0, -1.9, 0.0, f - 0.45, f + 1.0)
        w2.side("panel_grey", e, -1.9, 0.0, f - 0.45, f + 1.0)
    # The courtyard deck abuts the wing up to 6 m. Only the northern
    # portion of W1 continues down to street grade.
    deck_start, deck_top = 29.4, 6.0
    w1.panel("plaster", 0, deck_start - COURT_B, G, deck_top)
    w1.panel("plaster", 0, w1.length, deck_top, PAR)
    stp.panel("plaster", 0, stp.length, deck_top, PHP)
    w2.panel("plaster", 0, w2.length, deck_top, PHP)

    # ======================================================================================================
    # Roofs and terraces (lidar)
    # ======================================================================================================
    wn_at = lambda a: W_CORNER[1] + (W_CORNER[0] - a) * (TIP_N[1] - W_CORNER[1]) / (W_CORNER[0] - TIP_N[0])
    ws_at = lambda a: TIP_S[1] + (a - TIP_S[0]) * (WS_END[1] - TIP_S[1]) / (WS_END[0] - TIP_S[0])
    A1, A2, BS = -11.4, -15.3, 11.5  # the fifth floor steps back here over the tip
    high = [N_CORNER, W_CORNER, (A1, wn_at(A1)), (A1, BS), (A2, BS), (A2, ws_at(A2)), WS_END, (WS_END[0], COURT_B),
            (WING_W1, COURT_B), (WING_W1, WING_STEP_B), (WING_W2, WING_STEP_B), (WING_W2, SE_B), (NE_BACK, SE_B)]
    B.flat("terrace", high, T)
    low = [(A1, wn_at(A1)), TIP_N, TIP_S, (A2, ws_at(A2)), (A2, BS), (A1, BS)]
    B.flat("terrace", low, LOW_T)
    for p, q in [((A1, wn_at(A1)), (A1, BS)), ((A1, BS), (A2, BS)), ((A2, BS), (A2, ws_at(A2)))]:
        B.poly3("plaster", B.W([[*p, LOW_T], [*q, LOW_T], [*q, PAR], [*p, PAR]]))

    # Penthouse (sixth floor): footprint from the lidar, glazing INFERRED.
    pent = [(52.5, 5.0), (-1.2, 5.0), (-1.2, 11.5), (-4.3, 11.5), (-4.3, ws_at(-4.3) - 0.05), (-2.6, 21.95), (41.3, 21.95),
            (41.3, 29.4), (WING_W1, 29.4), (WING_W1, WING_STEP_B), (WING_W2, WING_STEP_B), (WING_W2, SE_B), (58.0, SE_B),
            (58.0, 20.5), (52.5, 20.5)]
    covered = {9, 10, 11}  # edges drawn as full-height street walls above
    for i in range(len(pent)):
        if i in covered:
            continue
        p, q = pent[i], pent[(i + 1) % len(pent)]
        pw = Wall(B, p, q, f"penthouse {i}")
        if pw.length > 6:
            n = int(pw.length // 5.4)
            pitch = pw.length / n
            for j in range(n):
                pw.window(j * pitch + 1.2, (j + 1) * pitch - 1.2, T + 0.05, T + 2.35, kind="glass", reveal=0.12, panes=2)
        pw.panel("plaster", 0, pw.length, PAR if i == 8 else T, PHP)  # edge 8 continues the wing wall, which reaches PAR
    B.flat("roof", pent, PH)
    B.prism("roof", [(-1.0, 11.2), (52.3, 11.2), (52.3, 36.0), (49.0, 36.0), (49.0, 13.7), (-1.0, 13.7)], PH, 23.67, top="membrane")
    B.box_ab("roof", 44.0, 48.98, 15.0, 20.0, PH, 24.0)
    B.box_ab("plaster", -4.28, -1.0, 18.0, 21.3, PH, 24.0, top="roof")
    # pergolas on the street-side terrace (measured in the NW sheet; depth from the lidar)
    B.pergola("steel", 39.0, 44.4, 1.3, 4.9, T, 22.45)
    B.pergola("steel", 21.9, 33.75, 1.3, 4.9, T, 22.45, posts_a=(24.9, 27.85, 30.8))
    B.pergola("steel", 4.75, 16.7, 1.3, 4.9, T, 22.45, posts_a=(8.7, 12.7))
    B.pergola("steel", 54.0, 57.5, 6.5, 18.5, T, 22.40)

    # --- roof details from the roof sheet (orthophoto) ---------------------------------------------------
    for a0, a1 in ((17.3, 21.8), (35.3, 38.8), (46.3, 52.0)):  # private terraces with lawn on the street side
        B.flat("turf", [(a0, 1.3), (a1, 1.3), (a1, 4.9), (a0, 4.9)], T + 0.02)
    B.flat("awning", [(39.14, 1.44), (44.26, 1.44), (44.26, 4.76), (39.14, 4.76)], 22.38)  # white canopy in the pergola
    B.box_ab("planter", 0.5, 37.8, 22.4, 23.6, T, T + 0.55)  # planter boxes along the courtyard edge of the terrace
    B.flat("decking", [(-10.0, 6.9), (-1.4, 2.6), (-1.4, 11.3), (-4.5, 11.3), (-4.5, 20.7), (-10.0, 18.7)], T + 0.03)
    for a0, a1, b0, b1 in ((2.5, 4.3, 15.0, 16.5), (-2.75, -1.25, 15.0, 16.5),
                           (51.7, 53.0, 43.0, 44.7), (38.0, 39.0, 45.5, 47.0)):  # skylights on the penthouse roof
        B.box_ab("concrete", a0, a1, b0, b1, PH, PH + 0.45, top="glass")
    for a0, a1 in ((20.5, 21.9), (26.5, 27.8), (29.5, 31.7)):  # vents on the courtyard deck
        B.box_ab("concrete", a0, a1, 36.5, 37.8, 6.0, 6.5)

    # ======================================================================================================
    # Courtyard deck and the roof over the garage ramp (lidar; faces INFERRED)
    # ======================================================================================================
    deck = [(13.5, deck_start), (WING_W1, deck_start), (WING_W1, WING_STEP_B), (WING_W2, WING_STEP_B), (WING_W2, SE_B), (13.5, SE_B)]
    B.prism("plaster", deck, G, deck_top, top="terrace", skip_edges={1, 2, 3, 5})  # edges 1-3 lie on the wing walls
    dk = Wall(B, (13.5, 29.4), (13.5, SE_B), "deck west")
    for s0, s1 in [(1.0, 5.0), (6.0, 10.0), (11.5, 16.5)]:
        dk.glazing(s0, s1, 2.4, 4.8, depth=0.2)
    dk.panel("plaster", 0, dk.length, G, 6.0)
    r0, r1, rb0, rb1 = 19.0, 49.5, 49.5, 58.0
    z0, z1 = 2.0, 5.3
    for b in (rb0, rb1):
        B.poly3("plaster", B.W([[r0, b, G], [r1, b, G], [r1, b, z1], [r0, b, z0]]))
    B.poly3("green_roof", B.W([[r0, rb0, z0], [r1, rb0, z1], [r1, rb1, z1], [r0, rb1, z0]]))  # green in the orthophoto
    B.finish("dark", "recess.shadow", "garage_ramp", evidence="inferred")
    B.poly3("dark", B.W([[r1, rb0, G], [r1, rb1, G], [r1, rb1, z1 - 0.3], [r1, rb0, z1 - 0.3]]))
    B.poly3("plaster", B.W([[r1, rb0, z1 - 0.3], [r1, rb1, z1 - 0.3], [r1, rb1, z1], [r1, rb0, z1]]))

    add_streaks(B)
    return B


if __name__ == "__main__":
    from tools.build import main

    main(["koper_office"])
