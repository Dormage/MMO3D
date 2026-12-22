"""Building 100200000100022132 (Koper old town, Titov trg): a house in the interior of the block south of the square.

The building stands behind the square's frontage, wedged between the arcaded Mercator block (north and east, on
the square), the Praetorian Palace (west) and lower houses to the south. From the square only one narrow face is
visible: its north front (3.75 m wide) at the end of the short passage between the Mercator block and the palace's
east end, a plain three-storey house front with
  - a stone door frame round a wooden double door with a barred transom light,
  - a first-floor window with a stone surround, a moulded hood and a sill on corbels, brown louvred shutters,
  - a second-floor window with a plain stone surround and a thin sill, brown louvred shutters,
  - a plaster cornice under the tiled eaves, two downpipes at the corners and a chimney seen above the eaves.
Everything else is known only from the lidar and the orthophoto:
  - main block (a 0.3-13.5, b 6.85-17.3): a tiled gable roof, ridge along a at b 13.3 (24.35), eaves 22.0 over the
    courtyard and 22.4 over the north front; a small sunken roof terrace (19.3) cut into its south slope; five
    chimneys and a low flat-topped stack; on its east side (a 0.3-2.4) two flat roofs at 22.0 and 23.5,
  - a narrow east wing (a 2.4-3.6) closing the courtyard, flat roof at 20.3,
  - south range (a 9.15-23.65, b -0.4-3.6): a tiled monopitch roof falling south (23.3 to 21.6) with a hipped west
    end and a raised firewall strip at a 13.0-14.4 (23.3),
  - an inner courtyard (a 3.6-13.5, b 3.6-6.85) open to the sky; its floor belongs to the ground model.

Coordinates: building frame (a, b, z); a runs west along the south range, b north, z absolute height as the lidar.
The north front and its openings were read off out/<name>/sheets/N_grid.jpg (panoramas I1QP, hs3z and qusY of
2013-14; NkO0 of 2024 only grazes the passage, so no newer photo of this front exists and the 2013-14 views decide;
they agree with each other: shutters closed, same door). The job's own poses are used (AREA_POSES = False: the area
pose file shifts this front 1.3 m sideways and 2.5 m up against the lidar) with every camera 0.3 m lower (POSE_DZ:
the sheet then puts the foot of the front on the lidar ground and the eaves on the lidar eaves; the palace's merlons
on the same sheet then agree with the lidar within about 0.3 m).
Massing, roof planes, chimneys and the roof terrace are lidar (tools.probe); the orthophoto (ROOF sheet) shows tiles
on the pitched roofs, grey flat roofs and the dark courtyard.

Build:  uv run python -m tools.build b100200000100022132   (see .claude/skills/build-building/SKILL.md)
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from p3d import textures as tx
from p3d.facade_materials import render_plaster
from p3d.frame import Frame
from p3d.kit import Builder, Wall, triangulate
from p3d.textures import _img, _periodic_noise

JOB = "100200000100022132"
ID = "100200000100022132"
INFERRED = [
    "all walls except the north front (a 9.7-13.45): east wall over the neighbour's light well, courtyard walls, "
    "east wing, south range's south, east, west and courtyard walls -- plain plaster, no openings (no photo sees them)",
    "roof finishes from the orthophoto only (tiles on the pitched roofs, grey membrane on the flat roofs)",
    "sunken roof terrace (lidar 19.3): its walls and floor finish",
    "chimney and stack shapes other than the chimney seen above the north eaves (lidar heights and footprints only)",
    "eaves overhangs and soffits other than the north front's (lidar roof edges only)",
    "party walls against the Mercator block (north, a 0.3-9.7) and the Praetorian Palace (west, a 13.47 for b 6.3-14.5, "
    "left out where the palace's east tower covers it; south range b 3.6): plain walls, hidden by the taller neighbours",
]
AREA_POSES = False
POSE_DZ = -0.3   # job poses, every camera 0.3 m lower (see the docstring)


def _poses():
    al = json.loads((Path(__file__).resolve().parents[1] / JOB / "alignment.json").read_text())["refined_poses"]
    return {pid: {"centre": [p["centre"][0], p["centre"][1], p["centre"][2] + POSE_DZ], "cam_from_world": p["cam_from_world"]}
            for pid, p in al.items()}


POSES = _poses()
FRAME = Frame([8.63, -8.23], [-0.9905446616627287, 0.13719064564127623])

# --- plan (lidar: tools.probe hist / grid) --------------------------------------------------------------------
AE, AW = 0.3, 13.5            # main block: east wall, west end (palace firewall)
AF0, AF1 = 9.7, 13.45         # the visible north front between the Mercator block and the palace
AG = 2.4                      # gable end of the main roof; flat roofs east of it
BS, BN, BNE = 6.85, 17.3, 17.7  # main block south wall (courtyard), north wall, north eaves edge
BSE = 6.3                     # south eaves edge
BSTEP = 10.3                  # flat roofs: 22.0 south of it, 23.5 north of it
WA0, WA1, WB0 = 2.4, 3.6, 3.6  # east wing a range and its south end
SA0, SA1, SB0, SB1 = 9.15, 23.65, -0.4, 3.6   # south range walls
SAE, SBE = 23.95, -0.75       # south range eaves edges (west, south)
FW0, FW1 = 13.0, 14.4         # firewall strip on the south range
T_A0, T_A1, T_B0, T_B1 = 10.0, 12.1, 7.3, 10.6  # sunken roof terrace
B_TOWER = 14.5                # the palace's east tower covers the west party wall north of this

SHEETS = {
    "N": {"left": (AF0, BN), "right": (AF1, BN), "z0": 11.0, "z1": 30.0, "margin": 6.0},
}
SHOTS = [
    {"name": "passage_n", "eye": (11.8, 32.0, 14.2), "target": (11.6, 17.3, 18.0), "fov_deg": 55},
    {"name": "roof_ne", "eye": (-12.0, 32.0, 40.0), "target": (9.0, 9.0, 21.0), "fov_deg": 45},
]

# Materials pass: photo patches, (WALL, S0, S1, Z0, Z1) on the N sheet (s = a - 9.7), ("ROOF", A0, A1, B0, B1)
SWATCHES = {
    "plaster": [("N", 0.35, 1.0, 16.8, 19.0), ("N", 2.75, 3.4, 16.5, 19.5), ("N", 2.6, 3.4, 20.3, 21.7)],
    "stone": [("N", 0.95, 1.08, 12.6, 14.3), ("N", 2.76, 2.9, 12.6, 14.3), ("N", 1.03, 1.14, 12.6, 15.0)],
    "shutter": [("N", 1.4, 2.2, 16.8, 18.4), ("N", 1.45, 2.05, 20.4, 21.55)],
    "door_brown": [("N", 1.25, 2.6, 12.9, 14.3)],
    "tiles": [("ROOF", 4.0, 8.0, 11.0, 13.0), ("ROOF", 10.0, 13.0, 14.0, 16.5), ("ROOF", 15.0, 21.0, 0.5, 3.0)],
    "roof_flat": [("ROOF", 0.6, 2.0, 11.0, 16.0)],
}

# --- levels ---------------------------------------------------------------------------------------------------
GROUND = 11.7                  # lowest ground next to the walls (lane west of the south range; square side 12.0)
G = GROUND - 0.3
EAVE_S, RIDGE, EAVE_N = 22.0, 24.35, 22.4      # main roof: south eaves edge, ridge at b 13.3, north eaves edge
B_RIDGE = 13.3
K_S = (RIDGE - EAVE_S) / (B_RIDGE - BSE)
K_N = (RIDGE - EAVE_N) / (BNE - B_RIDGE)
FLAT_S, FLAT_N, WING = 22.0, 23.5, 20.3
SOFF_S = 21.9                  # soffit of the south (courtyard) eaves
TERRACE = 19.3
SR_LOW, SR_HIGH = 21.6, 23.3   # south range monopitch: eaves edge at b -0.75, top at b 3.6
K_SR = (SR_HIGH - SR_LOW) / (SB1 - SBE)
K_HIP = 0.3                    # hipped west end of the south range (lidar)
SOFFIT_N = 22.3                # north front: soffit; cornice 22.0-22.3
CHIMNEYS = [  # a0, a1, b0, b1, top (lidar)
    (3.0, 3.9, 8.1, 9.0, 25.7), (4.9, 5.6, 10.5, 11.1, 25.4), (2.1, 2.9, 13.6, 14.2, 27.3),
    (11.6, 12.4, 11.3, 11.8, 27.0), (2.45, 2.75, 10.9, 11.3, 25.1),
]
STACK = (2.5, 4.9, 15.1, 16.4, 25.7)  # low flat-topped stack (lidar)


def z_main(b):
    return EAVE_S + (b - BSE) * K_S if b <= B_RIDGE else RIDGE - (b - B_RIDGE) * K_N


def z_south(b):
    return SR_LOW + (b - SBE) * K_SR


# --- generated textures (no photo pixels) ---------------------------------------------------------------------
def tiles(base, n=512, chans=12, courses=5, seed=61):
    """Coppi (Roman curved clay tiles) in channels running down the slope: convex caps and concave pans, each course
    overlapping the one below, tile-to-tile tone variation and grey weathering. Tile 2 x 2 m; columns = across the
    slope, rows = down the slope."""
    rng = np.random.default_rng(seed)
    x = np.arange(n) / n * chans
    ch = np.floor(x).astype(int)
    f = x - ch
    cap = (ch % 2 == 1)
    prof = np.where(cap, 0.55 + 0.45 * np.sin(np.pi * f), 0.35 * (1 - np.sin(np.pi * f)))
    phase = rng.uniform(0, 1, chans)
    y = np.arange(n)[:, None] / n * courses + phase[ch][None, :]
    g = y - np.floor(y)
    tile_id = (np.floor(y).astype(int) % courses) * chans + ch[None, :]
    tone = 0.9 + 0.18 * rng.random(chans * courses)
    h = prof[None, :] * (0.85 + 0.15 * g) + 0.12 * g
    shade = np.where(g < 0.06, 0.78, 1.0)  # shadow under the end of the tile above
    light = (0.84 + 0.22 * prof[None, :]) * shade * tone[tile_id]
    a = np.asarray(base, float)[None, None, :] * light[..., None]
    weather = _periodic_noise(n, 2.0, seed + 1)
    grey = a.mean(-1, keepdims=True)
    mix = np.clip(0.35 + 0.25 * weather, 0, 0.7)[..., None]
    a = a * (1 - mix * 0.5) + grey * mix * 0.5
    return _img(a, relief=0.04, height=np.where(g < 0.06, h * 0.5, h))


def shutter(base, h=256, w=128, louvres=30, seed=62):
    """A pair of louvred wooden shutters filling the window opening (uv "fit")."""
    rng = np.random.default_rng(seed)
    b = np.asarray(base, float)
    a = np.zeros((h, w, 3))
    hh = np.zeros((h, w))
    edges = np.linspace(0, h, louvres + 1).round().astype(int)
    for i in range(louvres):
        y0, y1 = edges[i], edges[i + 1]
        t = np.linspace(0, 1, max(1, y1 - y0))[:, None]
        prof = (1.15 - 0.45 * t) * (1 + 0.04 * rng.normal())
        a[y0:y1] = b * prof[..., None]
        hh[y0:y1] = 0.4 + 0.5 * (1 - t)
    stile, rail = int(w * 0.045), int(h * 0.035)
    for x0, x1 in ((0, stile), (w // 2 - stile, w // 2 + stile), (w - stile, w)):
        a[:, x0:x1] = b * 1.02
        hh[:, x0:x1] = 1.0
    for y0, y1 in ((0, rail), (h // 2 - rail // 2, h // 2 + rail // 2), (h - rail, h)):
        a[y0:y1] = b * 1.02
        hh[y0:y1] = 1.0
    a[:, w // 2 - 1:w // 2 + 1] = b * 0.45  # the gap between the leaves
    hh[:, w // 2 - 1:w // 2 + 1] = 0.0
    return _img(a, relief=0.012, height=hh)


def door(base, h=256, w=192, seed=63):
    """Wooden double door: stiles, rails and two sunk panels per leaf (uv "fit")."""
    b = np.asarray(base, float)
    rng = np.random.default_rng(seed)
    a = np.broadcast_to(b, (h, w, 3)).copy() * (1 + 0.03 * rng.normal(size=(h, w, 1)))
    hh = np.ones((h, w))
    half = w // 2
    for x0 in (0, half):
        for y0, y1 in ((0.07, 0.45), (0.53, 0.93)):
            ya, yb = int(h * y0), int(h * y1)
            xa, xb = x0 + int(half * 0.18), x0 + int(half * 0.82)
            a[ya:yb, xa:xb] *= 0.86
            hh[ya:yb, xa:xb] = 0.4
            a[ya:ya + 2, xa:xb] *= 0.7
            a[ya:yb, xb - 2:xb] *= 1.12
    a[:, half - 1:half + 1] *= 0.5
    hh[:, half - 1:half + 1] = 0.0
    return _img(a, relief=0.012, height=hh)


def grille(n=128, w=384, bars=(12, 3)):
    """Barred transom light: dark glass behind a grid of iron bars (uv "fit")."""
    a = np.empty((n, w, 3))
    a[:] = (34, 38, 42)
    a[: n // 2] = (52, 58, 64)
    for k in range(bars[0] + 1):
        x = int(k * (w - 3) / bars[0])
        a[:, x:x + 3] = (88, 88, 86)
    for k in range(bars[1] + 1):
        y = int(k * (n - 3) / bars[1])
        a[y:y + 3] = (88, 88, 86)
    return _img(a)


def materials(B: Builder):
    # daylight colours: the north front lies in permanent shade in a narrow passage; its photo colours were scaled
    # by the factor that brings the palace's white stone on the same sheet (135, 131, 124) to daylight white (~1.63)
    plaster, stone = (206, 192, 174), (198, 195, 186)
    B.material("plaster", plaster, texture=render_plaster(plaster, seed=71), tile=(5, 5))
    B.material("stone", stone, texture=tx.grain(stone, low=0.03, fine=0.03, seed=72), tile=(1.5, 1.5),
               sem=("other", "object", "stone"))
    sh = (122, 92, 68)
    B.material("shutter", sh, rough=0.8, texture=shutter(sh), uv="fit", sem=("blind", "object", "wood"))
    dr = (72, 54, 43)
    B.material("door_brown", dr, rough=0.8, texture=door(dr), uv="fit")
    B.material("grille", (60, 64, 68), rough=0.5, texture=grille(), uv="fit", sem=("glass", "object", "glass"))
    tl = (148, 124, 112)
    B.material("tiles", tl, texture=tiles(tl), uv="fit", sem=("roof", "base", "stone"))
    fl = (124, 122, 118)
    B.material("roof_flat", fl, texture=tx.grain(fl, low=0.03, fine=0.06, seed=73), tile=(3, 3),
               sem=("roof", "base", "plastic"))
    B.material("terrace", (160, 154, 146), texture=tx.paving((160, 154, 146)), tile=(2, 2))
    B.material("pipe", (88, 80, 74), rough=0.5, metal=0.5, sem=("metal", "object", "metal"))
    B.material("cap", (150, 146, 140), texture=tx.grain((150, 146, 140), low=0.04, fine=0.05, seed=74), tile=(1, 1),
               sem=("concrete", "object", "concrete"))


# --- helpers --------------------------------------------------------------------------------------------------
def out_dir(B: Builder, da, db, dz=0.0):
    """A direction given in the building frame -> world direction."""
    return np.array([*(da * B.frame.u + db * B.frame.v), dz])


def vpoly(B: Builder, mat, abz, out):
    """Planar polygon (may be concave) with its front along `out`; orientation from the Newell normal."""
    P = B.W(abz)
    want = out_dir(B, *out)
    if len(P) <= 4:
        n = np.sum(np.cross(P, np.roll(P, -1, axis=0)), axis=0)
        B.poly3(mat, P if np.dot(n, want) >= 0 else P[::-1])
        return
    n = np.sum(np.cross(P, np.roll(P, -1, axis=0)), axis=0)  # kit.poly3 re-winds polygons of 5+ points: own triangles
    keep = [i for i in range(3) if i != int(np.argmax(np.abs(n)))]
    for t in triangulate(P[:, keep]):
        T = P[list(t)]
        tn = np.cross(T[1] - T[0], T[2] - T[0])
        if np.linalg.norm(tn) > 1e-9:
            B.poly3(mat, T if np.dot(tn, want) >= 0 else T[::-1])


def roof(B: Builder, mat, poly_ab, zf, slope_axis="b", tile=2.0):
    """Sloped roof polygon (tile texture): z per vertex from zf(a, b); uv u across the slope, v down the slope (m)."""
    P = np.array([[a, b, zf(a, b)] for a, b in poly_ab])
    run = np.ptp(P[:, 1] if slope_axis == "b" else P[:, 0])
    k = np.hypot(1, np.ptp(P[:, 2]) / max(run, 1e-6))
    uv = [[p[0] / tile, p[1] * k / tile] if slope_axis == "b" else [p[1] / tile, p[0] * k / tile] for p in P]
    B.poly3_out(mat, B.W(P), np.array([0, 0, 1.0]), uvs=uv)


def ring(w: Wall, mat, s0, s1, z0, z1, t, d=0.03, top=True, bottom=True, sill_strip=True):
    """Stone surround round an opening, standing d in front of the wall: front strips, outer and inner edges."""
    zb = z0 - t if sill_strip else z0
    zt = z1 + t
    w.rect(mat, s0 - t, s0, zb, zt, -d, face=1)
    w.rect(mat, s1, s1 + t, zb, zt, -d, face=1)
    w.rect(mat, s0, s1, z1, zt, -d, face=1)
    if sill_strip:
        w.rect(mat, s0, s1, zb, z0, -d, face=1)
        w.hquad(mat, s0, s1, -d, 0.0, z0, face=1)
    w.side(mat, s0 - t, -d, 0.0, zb, zt, face=-1)
    w.side(mat, s1 + t, -d, 0.0, zb, zt, face=1)
    w.side(mat, s0, -d, 0.0, z0, z1, face=1)
    w.side(mat, s1, -d, 0.0, z0, z1, face=-1)
    w.hquad(mat, s0, s1, -d, 0.0, z1, face=-1)
    if top:
        w.hquad(mat, s0 - t, s1 + t, -d, 0.0, zt, face=1)
    if bottom:
        w.hquad(mat, s0 - t, s1 + t, -d, 0.0, zb, face=-1)


def opening(w: Wall, s0, s1, z0, z1, mat, reveal=0.1, kind="window", reveal_mat="stone"):
    """Hole in the wall (registered for tools.check) with stone reveals and a filling (shutters, door, grille)."""
    w.holes.append((s0, s1, z0, z1))
    w._opening(kind, s0, s1, z0, z1, 0.0)
    w.reveal(reveal_mat, s0, s1, z0, z1, 0.0, reveal)
    w.rect(mat, s0, s1, z0, z1, reveal, face=1)


def ledge(w: Wall, mat, s0, s1, z0, z1, proj):
    """Projecting sill, hood or cornice: front, ends, top and underside (no back face against the wall)."""
    w.box(mat, s0, s1, z0, z1, -proj, 0.0, faces="fLRtu")


def plain(B: Builder, left, right, inside, z0, z1, name):
    """A plain plaster wall (INFERRED: no photo)."""
    w = Wall(B, left, right, name)
    w.check_outward(inside)
    w.panel("plaster", 0, w.length, z0, z1)
    return w


# --- the building ---------------------------------------------------------------------------------------------
def north_front(B: Builder):
    """The only face seen in photos (N sheet, s = a - 9.7)."""
    w = Wall(B, (AF0, BN), (AF1, BN), "N")
    w.check_outward((11.5, 12.0))
    L = w.length
    # door: stone frame, wooden double door, stone lintel, barred transom light, stone step
    d0, d1 = 1.12, 2.72
    w.holes.append((d0, d1, 12.3, 15.2))
    w._opening("door", d0, d1, 12.3, 15.2, 0.0)
    w.reveal("stone", d0, d1, 12.3, 15.2, 0.0, 0.14)
    w.rect("door_brown", d0, d1, 12.3, 14.45, 0.14, face=1)
    w.rect("grille", d0, d1, 14.7, 15.2, 0.14, face=1)
    w.box("stone", d0, d1, 14.45, 14.7, 0.0, 0.14, faces="ftu")              # lintel between door and transom
    ring(w, "stone", d0, d1, 12.3, 15.2, 0.2, d=0.04, bottom=False, sill_strip=False)
    w.box("stone", d0 - 0.2, d1 + 0.2, G, 12.3, -0.3, 0.0, faces="fLRt")   # threshold step (wall cut behind it)
    # first floor: shutters in a stone surround, moulded hood above, sill on corbels below
    s0, s1, z0, z1 = 1.27, 2.34, 16.64, 18.5
    opening(w, s0, s1, z0, z1, "shutter", reveal=0.1)
    ring(w, "stone", s0, s1, z0, z1, 0.1, top=False, bottom=False)
    ledge(w, "stone", s0 - 0.24, s1 + 0.24, z1 + 0.1, z1 + 0.3, 0.08)          # hood
    ledge(w, "stone", s0 - 0.19, s1 + 0.19, z0 - 0.24, z0 - 0.1, 0.07)          # sill
    for s in (s0 + 0.05, s1 - 0.17):                                            # corbels under the sill
        w.box("stone", s, s + 0.12, z0 - 0.38, z0 - 0.24, -0.06, 0.0, faces="fLRu")
    # second floor: shutters in a plain stone surround, thin sill
    s0, s1, z0, z1 = 1.34, 2.17, 20.26, 21.7
    opening(w, s0, s1, z0, z1, "shutter", reveal=0.1)
    ring(w, "stone", s0, s1, z0, z1, 0.12, bottom=False)
    ledge(w, "stone", s0 - 0.15, s1 + 0.15, z0 - 0.2, z0 - 0.12, 0.05)
    # wall, cornice, soffit and fascia under the tiled eaves
    w.panel("plaster", 0, L, G, 22.0, holes=w.holes + [(d0 - 0.2, d1 + 0.2, G, 12.3)])
    w.box("plaster", 0, L, 22.0, SOFFIT_N, -0.15, 0.0, faces="fu")
    w.hquad("plaster", 0, L, -(BNE - BN), -0.15, SOFFIT_N, face=-1)
    w.rect("plaster", 0, L, SOFFIT_N, EAVE_N, -(BNE - BN), face=1)
    for a, o in ((AF0, -1),):  # east end of the eaves box (the west end lies inside the palace's east tower wall)
        vpoly(B, "plaster", [[a, BN, SOFFIT_N], [a, BNE, SOFFIT_N], [a, BNE, EAVE_N], [a, BN, z_main(BN)]], (o, 0))
    # downpipes at both corners and the gutter along the eaves
    for p0 in (0.1, 3.55):
        w.box("pipe", p0, p0 + 0.11, G + 0.3, 22.0, -0.15, -0.04, faces="fbLR")
    w.box("pipe", 0, L, 22.26, 22.38, -(BNE - BN) - 0.12, -(BNE - BN), faces="ftuLR")
    return w


def main_block(B: Builder):
    # --- walls (INFERRED: plain) ---
    plain(B, (AE, BS), (AE, BSTEP), (5, 12), G, FLAT_S, "E south")                 # east wall over the light well
    plain(B, (AE, BSTEP), (AE, BN), (5, 12), G, FLAT_N, "E north")
    s = Wall(B, (AW, BS), (AE, BS), "S court")                                      # courtyard (south) wall
    s.check_outward((5, 12))
    sa = lambda a: AW - a
    s.panel("plaster", 0, sa(WA1), G, SOFF_S)                 # a 3.6-13.5 (courtyard)
    s.panel("plaster", sa(WA1), sa(WA0), WING, SOFF_S)        # above the east wing
    s.panel("plaster", sa(WA0), sa(AE), G, FLAT_S)            # a 0.3-2.4 (flat roof edge)
    # flat roofs east of the gable, the step between them and their side above the main roof
    B.flat("roof_flat", [(AE, BS), (AG, BS), (AG, BSTEP), (AE, BSTEP)], FLAT_S, up=True)
    B.flat("roof_flat", [(AE, BSTEP), (AG, BSTEP), (AG, BN), (AE, BN)], FLAT_N, up=True)
    vpoly(B, "plaster", [[AE, BSTEP, FLAT_S], [AG, BSTEP, FLAT_S], [AG, BSTEP, FLAT_N], [AE, BSTEP, FLAT_N]], (0, -1))
    b_s = BSE + (FLAT_N - EAVE_S) / K_S          # where the main roof crosses 23.5
    b_n = B_RIDGE + (RIDGE - FLAT_N) / K_N
    vpoly(B, "plaster", [[AG, BSTEP, z_main(BSTEP)], [AG, b_s, FLAT_N], [AG, BSTEP, FLAT_N]], (1, 0))
    vpoly(B, "plaster", [[AG, b_n, FLAT_N], [AG, BN, z_main(BN)], [AG, BN, FLAT_N]], (1, 0))
    # gable end of the main roof (faces east, above the flat roofs)
    vpoly(B, "plaster", [[AG, BSE, SOFF_S], [AG, BSTEP, SOFF_S], [AG, BSTEP, z_main(BSTEP)], [AG, BSE, EAVE_S]], (-1, 0))
    vpoly(B, "plaster", [[AG, b_s, FLAT_N], [AG, B_RIDGE, RIDGE], [AG, b_n, FLAT_N]], (-1, 0))
    # south eaves: soffit and fascia over the courtyard
    B.flat("plaster", [(AG, BSE), (AW, BSE), (AW, BS), (AG, BS)], SOFF_S, up=False)
    vpoly(B, "plaster", [[AG, BSE, SOFF_S], [AW, BSE, SOFF_S], [AW, BSE, EAVE_S], [AG, BSE, EAVE_S]], (0, -1))
    # --- tiled gable roof around the sunken terrace ---
    zf = lambda a, b: z_main(b)
    for poly in ([(AG, BSE), (AW, BSE), (AW, T_B0), (AG, T_B0)],
                 [(AG, T_B0), (T_A0, T_B0), (T_A0, T_B1), (AG, T_B1)],
                 [(T_A1, T_B0), (AW, T_B0), (AW, T_B1), (T_A1, T_B1)],
                 [(AG, T_B1), (AW, T_B1), (AW, B_RIDGE), (AG, B_RIDGE)],
                 [(AG, B_RIDGE), (AW, B_RIDGE), (AW, BN), (AG, BN)],
                 [(AF0, BN), (AF1, BN), (AF1, BNE), (AF0, BNE)]):
        roof(B, "tiles", poly, zf)
    # sunken roof terrace (lidar 19.3): floor and four walls up to the roof plane (INFERRED finish)
    B.flat("terrace", [(T_A0, T_B0), (T_A1, T_B0), (T_A1, T_B1), (T_A0, T_B1)], TERRACE, up=True)
    for b, o in ((T_B0, 1), (T_B1, -1)):
        vpoly(B, "plaster", [[T_A0, b, TERRACE], [T_A1, b, TERRACE], [T_A1, b, z_main(b)], [T_A0, b, z_main(b)]], (0, o))
    for a, o in ((T_A0, 1), (T_A1, -1)):
        vpoly(B, "plaster", [[a, T_B0, TERRACE], [a, T_B1, TERRACE], [a, T_B1, z_main(T_B1)], [a, T_B0, z_main(T_B0)]], (o, 0))
    # chimneys and the low stack (lidar), rising out of the roof
    for a0, a1, b0, b1, top in CHIMNEYS:
        base = min(z_main(b0), z_main(b1)) - 0.3 if a0 >= AG else FLAT_N - 0.3
        B.prism("plaster", [(a0, b0), (a1, b0), (a1, b1), (a0, b1)], base, top - 0.08, top="cap")
        B.box_ab("cap", a0 - 0.05, a1 + 0.05, b0 - 0.05, b1 + 0.05, top - 0.08, top)
    a0, a1, b0, b1, top = STACK
    B.box_ab("plaster", a0, a1, b0, b1, z_main(b1) - 0.3, top, top="roof_flat")


def east_wing(B: Builder):
    """Narrow wing closing the courtyard on the east (lidar flat roof 20.3), INFERRED walls."""
    B.prism("plaster", [(WA0, WB0), (WA1, WB0), (WA1, BS), (WA0, BS)], G, WING, top="roof_flat", skip_edges={2})


def south_range(B: Builder):
    """Monopitch roof falling south, hipped west end, firewall strip; INFERRED plain walls."""
    soff = SR_LOW - 0.1
    # south wall in three pieces (the firewall strip reaches 23.3)
    plain(B, (SA1, SB0), (FW1, SB0), (15, 2), G, soff, "SR south W")
    plain(B, (FW1, SB0), (FW0, SB0), (15, 2), G, SR_HIGH, "SR south FW")
    plain(B, (FW0, SB0), (SA0, SB0), (15, 2), G, soff, "SR south E")
    plain(B, (SA1, SB1), (SA1, SB0), (15, 2), G, soff, "SR west")
    plain(B, (SA0, SB1), (AW, SB1), (15, 2), G, SR_HIGH, "SR court")     # courtyard face up to the roof top
    # east end: wall up to the roof line, closing the overhang
    vpoly(B, "plaster", [[SA0, SB0, G], [SA0, SB1, G], [SA0, SB1, SR_HIGH], [SA0, SBE, SR_LOW], [SA0, SBE, soff],
                         [SA0, SB0, soff]], (-1, 0))
    # eaves: soffits and fascias (south and west)
    B.flat("plaster", [(SA0, SBE), (SAE, SBE), (SAE, SB0), (SA0, SB0)], soff, up=False)
    B.flat("plaster", [(SA1, SB0), (SAE, SB0), (SAE, SB1), (SA1, SB1)], soff, up=False)
    vpoly(B, "plaster", [[SA0, SBE, soff], [SAE, SBE, soff], [SAE, SBE, SR_LOW], [SA0, SBE, SR_LOW]], (0, -1))
    vpoly(B, "plaster", [[SAE, SBE, soff], [SAE, SB1, soff], [SAE, SB1, SR_LOW], [SAE, SBE, SR_LOW]], (1, 0))
    # roof: main plane and hip
    a_top = SAE - (SR_HIGH - SR_LOW) / K_HIP
    roof(B, "tiles", [(SA0, SBE), (SAE, SBE), (a_top, SB1), (SA0, SB1)], lambda a, b: z_south(b))
    roof(B, "tiles", [(SAE, SBE), (SAE, SB1), (a_top, SB1)], lambda a, b: SR_LOW + (SAE - a) * K_HIP, slope_axis="a")
    # firewall strip (top 23.3), its sides above the roof
    B.prism("plaster", [(FW0, SB0), (FW1, SB0), (FW1, SB1), (FW0, SB1)], z_south(SB0) - 0.3, SR_HIGH, top="cap",
            skip_edges={0, 2})


def party_walls(B: Builder):
    """Walls against the neighbours (Mercator block north, palace west), hidden where the neighbours stand taller;
    drawn so the model is closed on its own (INFERRED, plain)."""
    # north, a 0.3-9.7: up to the roof line, flat roof part to 23.5
    vpoly(B, "plaster", [[AE, BN, G], [AF0, BN, G], [AF0, BN, z_main(BN)], [AE, BN, z_main(BN)]], (0, 1))
    vpoly(B, "plaster", [[AE, BN, z_main(BN)], [AG, BN, z_main(BN)], [AG, BN, FLAT_N], [AE, BN, FLAT_N]], (0, 1))
    # west (palace), main block: up to the roof profile, 3 cm inside the plot; left out north of b 14.5, where the
    # palace's east tower (100200000322523917, east wall at a 13.37-13.62, up to 30 m) covers it -- drawing it there
    # would lie in the tower wall's plane and flicker
    aw = AW - 0.03
    vpoly(B, "plaster", [[aw, BSE, SOFF_S], [aw, BS, SOFF_S], [aw, BS, G], [aw, B_TOWER, G], [aw, B_TOWER, z_main(B_TOWER)],
                         [aw, B_RIDGE, RIDGE], [aw, BSE, EAVE_S]], (1, 0))
    vpoly(B, "plaster", [[AF1, BN, G], [AW, BN, G], [AW, BN, z_main(BN)], [AF1, BN, z_main(BN)]], (0, 1))
    # south range against the palace's back (b 3.6, a 13.5-23.65)
    vpoly(B, "plaster", [[AW, SB1, G], [SA1, SB1, G], [SA1, SB1, SR_LOW - 0.1], [SAE, SB1, SR_LOW - 0.1],
                         [SAE, SB1, SR_LOW], [SAE - (SR_HIGH - SR_LOW) / K_HIP, SB1, SR_HIGH], [AW, SB1, SR_HIGH]], (0, 1))


def build() -> Builder:
    B = Builder(FRAME)
    party_walls(B)
    materials(B)
    north_front(B)
    main_block(B)
    east_wing(B)
    south_range(B)
    return B


if __name__ == "__main__":
    from tools.build import main

    main(["b100200000100022132"])
