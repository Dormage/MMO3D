"""Building 100200000100022108 (Koper old town, east edge of Titov trg, between the Praetorian palace and the
cathedral apse): an ochre-rendered three-storey block on an arcade, L-shaped, under a hipped tiled roof.

What it is (photos and lidar):
  - an open arcade along the north (N, 11 round arches) and east (E, 13 arches) street faces, the walkway 2.75 m
    deep behind slender square stone columns; on the west face (W, onto the square) the first arch is the mouth of
    the north walkway, the other four arches hold glazed shopfronts; on the south face (S) one arch ends the east
    walkway and the rest of the ground floor is a plain wall with a stone plinth,
  - two floors of tall windows above it in light stone surrounds (jambs running through both floors, sills),
    French windows with iron railings on the top floor, white frames, a stone cornice band and a tiled hipped roof
    with roof windows (orthophoto); the courtyard side of the east wing is taller (eave 24.8): the roof is
    asymmetric (lidar).

Coordinates: building frame (a, b, z): a northwards along the east face from its south end, b eastwards (b = 0
at the north wing's west face), z absolute height as the lidar. Wall lines, corners, column positions on N and E
(lidar points between 12.3 and 15.3 m), eave and ridge heights and roof slopes are lidar (tools.probe); levels,
window rows and the arcade heights were read off out/<name>/sheets/*_grid*.jpg (N, S and the good parts of E and
W, which agree with the lidar eave within ~0.2 m), the W face also from an undistorted crop of panorama suZr (2013).

Camera poses: the job's COLMAP poses are loose (15 of 53 registered, scale 0.78). Every job panorama was fitted
to the lidar building edges around it (models/b100200000100022108_posefit.py, a copy of the Loggia builder's
method); the model uses those fits, or the area's kerb fit where the edge fit failed. 2013-14 and 2024 photos agree
on the structure (only shop signs differ); the 2024 ones are used where they see a face (N, E, S). Left out: the
2018/2020 panoramas (Google's own poses only, none sees this building well), the 2024 car panoramas on the lane
3-4 m east of the E face (their facade sheets came out ~1.4x too tall against the lidar eave whichever pose was
used: kerb fit or roof-edge fit), qusY (inside the palace arcade) and hs3z (its W sheet sat ~4 m off the others).

Build:  uv run python -m tools.build b100200000100022108   (see .claude/skills/build-building/SKILL.md)
"""
from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image
from shapely.geometry import Point, Polygon

from p3d import facade_materials as fm
from p3d import textures as tx
from p3d.frame import Frame
from p3d.kit import Builder, Wall
from p3d.palette import standard_materials

JOB = "100200000100022108"
ID = "100200000100022108"
INFERRED = [
    "courtyard faces (west face of the east wing, south face of the north wing): no panorama sees them; the west "
    "face of the east wing has the street faces' window rows, the north wing's south face (mostly a party wall) is "
    "plain render",
    "east face between s 8 and 20 (behind trees in the usable panoramas): columns, windows and walkway repeated "
    "from the visible bays; the two doors on the east walkway's back wall are placed from distorted close views",
    "walkway depth (2.75 m) measured on the east and south faces only, used for the north walkway too",
    "walkway ceilings and back walls: flat render with a stone plinth, shopfronts on the north one",
    "roof window sizes (positions from the orthophoto)",
    "line of the north wing's south (party) wall: set 4 cm off house 100200000100022132's north wall, not measured",
]

# --- camera poses -------------------------------------------------------------------------------------------
# 1. models/b100200000100022108_posefit.py: every job panorama fitted to the lidar building edges around it
#    (chamfer match), kept where the fit converged and still sees most of its edges afterwards.
# 2. otherwise the area pose file's kerb fit (models/data/poses/a400700_46050_200x200.json, kept == "fit").
# 3. anything else (Google's own poses, "google_seed") and POSE_BAD are left out.
_ROOT = Path(__file__).resolve().parents[1]
_D = (40.0, -30.0, 0.0)          # job origin - area origin
POSE_BAD: set[str] = {
    "hs3zz75k_sa4KDlGkPfPmw",   # 2014, its W sheet part sits ~4 m off the suZr one (fit converged on the tower)
    "qusY_eET84WclVtxw6l9Cw",   # inside the Praetorian palace arcade: sees the W face only past a column
    # 2024 car panoramas on the lane 3-4 m east of the E facade, under the trees: neither the kerb fit nor a fit to
    # the roof edges (posefit --buildings-only) gets their distance right; their E sheets came out ~1.4x too tall
    # against the lidar eave and the S/N sheets, so they are left out
    "j2x9fPxp5Vtb0DmKsLMqog", "rEaFYwouW1cWFMiFeH4IKw", "579X_1fCueZAqDhbNoLozw", "E9bejmeFwSA383mcgSUI9w",
}


def _poses():
    fit = json.loads((_ROOT / "models" / "data" / "building_poses" / f"b{ID}.json").read_text())
    area = json.loads((_ROOT / "models" / "data" / "poses" / "a400700_46050_200x200.json").read_text())
    job = json.loads((_ROOT / JOB / "job.json").read_text())
    out = {}
    for q in job["panoramas"]:
        pid = q["pano_id"]
        f = fit.get(pid, {}).get("fit", {})
        if pid in POSE_BAD:
            out[pid] = {"skip": True}
        elif f.get("kept") == "fit" and f.get("n_points_after", 0) >= 0.5 * f.get("n_points", 1):
            out[pid] = fit[pid]
        elif area.get(pid, {}).get("fit", {}).get("kept") == "fit":
            v = area[pid]
            out[pid] = {"centre": [v["centre"][i] - _D[i] for i in range(3)], "cam_from_world": v["cam_from_world"],
                        "warp": v.get("warp")}
        else:
            out[pid] = {"skip": True}
    return out


POSES = _poses()
FRAME = Frame([-22.41, -20.12], [0.17301971219925008, 0.9849183616881597])

# --- plan: corners (a, b) from the lidar wall points (tools.probe wall, z 14-21); the walls are not quite square ---
SE = (1.22, 26.43)
NE = (33.05, 26.06)
NW = (33.33, -0.26)
# the north wing's south face (a party wall for most of its length) runs 4 cm north of, and parallel to, the north
# party wall of house 100200000100022132 as that model has it (a = 20.709 + 0.0362 (b - 0.23), 2 degrees off the
# cadastre line a = 20.8): on the cadastre line the two walls crossed and flickered (coplanar overlap)
_NB = lambda b: 20.709 + 0.0362 * (b - 0.23) + 0.04
SW_N = (_NB(-0.06), -0.06)       # north wing's west face meets the neighbour
IC = (_NB(13.87), 13.87)         # inner (courtyard) corner
SW = (1.02, 13.73)
OUTLINE = [SW, SE, NE, NW, SW_N, IC]

SHEETS = {
    "N": {"left": NE, "right": NW, "z1": 27.0},
    "W": {"left": NW, "right": SW_N, "z1": 27.0},
    "E": {"left": SE, "right": NE, "z1": 27.0},
    "S": {"left": SW, "right": SE, "z1": 27.0},
}

SHOTS = [
    {"name": "arcade_ne", "eye": (40.0, 33.0, 14.5), "target": (30.0, 24.0, 15.5), "fov_deg": 60},
    {"name": "square_w", "eye": (30.0, -18.0, 14.0), "target": (27.0, 0.0, 17.0), "fov_deg": 55},
    {"name": "south_se", "eye": (-12.0, 34.0, 15.0), "target": (2.0, 22.0, 17.0), "fov_deg": 55},
]

# Materials pass: photo patches each material should resemble (tools/swatches.py). (WALL, S0, S1, Z0, Z1)
SWATCHES = {
    "plaster": [("S", 2.0, 8.0, 13.2, 14.6), ("N", 3.0, 9.0, 19.25, 19.75), ("W", 6.0, 11.0, 19.25, 19.75),
                ("S", 4.0, 9.0, 19.2, 19.75)],
    "stone": [("N", 4.35, 4.6, 12.8, 14.6), ("N", 6.75, 7.0, 12.8, 14.6), ("S", 11.95, 12.6, 13.0, 14.5)],
    "plinth": [("S", 3.0, 9.0, 12.2, 12.6)],
    "roof": [("ROOF", 4.0, 9.0, 21.5, 24.5), ("ROOF", 13.0, 18.0, 22.0, 25.0), ("ROOF", 28.0, 31.0, 2.0, 10.0)],
    "shop_glass": [("W", 5.5, 7.0, 12.3, 14.8), ("W", 8.0, 9.4, 12.3, 14.8)],
    "glass": [("S", 0.65, 1.35, 16.8, 18.6), ("S", 4.1, 4.8, 16.8, 18.6)],
}

# --- levels (lidar; window rows from the N, S and W sheets) -------------------------------------------------
GROUND = 11.85                   # ground next to every wall (lidar class 2: 11.83-11.99)
G = GROUND - 0.3
WALK = 12.05                     # walkway floor (a step above the street)
SPRING = 14.85                   # arch springing (top of the columns; N and W sheets: crowns at 15.7-15.8)
CEIL = 16.35                     # walkway ceiling / top of the arcade band
COL_W, ARC_T = 0.48, 0.5         # column width along the facade, thickness of the arcade wall
ARC_D = 2.75                     # walkway depth behind the facade plane (S face: lidar gap b 23.70 - 25.65)
F1 = (16.45, 18.95)              # first-floor window glass
F2 = (20.05, 21.90)              # top-floor French windows
SILL1, SILL2 = 16.30, 19.90      # stone sills (tops are F1[0] / F2[0])
JAMB_TOP = 22.0
RAIL = (20.10, 20.95)            # iron railing of the French windows
BAND = (22.12, 22.27)            # stone cornice band
WIN_W = 0.96                     # window opening width (the windows nearly fill the 1.17-1.22 m pitch)
JAMB = 0.075                     # stone jamb strip either side
OVER = 0.35                      # roof overhang beyond the walls (lidar roof edge 0.3-0.4 m out)
SOFFIT_T = 0.06                  # roof thickness at the eaves

# --- arcade rhythm --------------------------------------------------------------------------------------------
# N: s from the NE corner; column centres from the lidar; corner piers 0-0.5 (NE) and 25.8-26.3 (NW)
N_COLS = [1.96, 4.46, 6.86, 9.16, 11.76, 14.09, 16.51, 18.86, 21.26, 23.56]
N_PIERS = ((0.0, 0.5), (25.82, None))
# E: s from the SE corner; the columns at s 7.7 and 9.9 have few or no lidar points (behind a tree)
E_COLS = [2.78, 5.28, 7.68, 9.94, 12.43, 14.8, 17.18, 19.58, 21.98, 24.33, 26.73, 29.23]
E_PIERS = ((0.0, 0.5), (31.33, None))
# W: s from the NW corner: open arch (mouth of the N walkway), then four glazed arches; end pier against the neighbour
W_COLS = [2.65, 5.1, 7.6, 10.0]
W_PIERS = ((0.0, 0.5), (12.0, None))
# S: the end arch of the E walkway between the walkway back wall and the SE pier
S_ARCH = (9.97, 11.9)

# --- roof (lidar): planes through the eave lines, z = eave + slope * distance inside the wall line ------------
#   east, south 22.5 / 0.40, north 22.5 / 0.41, west face 22.8 / 0.42 (hip of the north wing),
#   courtyard side of the east wing 24.8 / 0.44 (ridge at b 17.0, 26.2), courtyard side of the north wing 25.3 / 0.3
ROOF_PLANES = {
    "E": (SE, NE, 22.5, 0.40), "S": (SW, SE, 22.5, 0.40), "N": (NE, NW, 22.5, 0.41), "W": (NW, SW_N, 22.8, 0.42),
    "Ws": (IC, SW, 24.8, 0.44), "SN": (SW_N, IC, 25.3, 0.30),
}
WINGS = {"east": ("S", "E", "N", "Ws"), "north": ("SN", "E", "N", "W")}
# roof windows from the orthophoto (ROOF sheet): centre (a, b), size along a and b
SKYLIGHTS = [(24.9, 5.65, 0.6, 0.5), (27.3, 7.9, 0.9, 0.7), (27.3, 11.8, 0.9, 0.7), (27.15, 16.75, 0.9, 0.7),
             (27.0, 18.75, 0.9, 0.7), (30.3, 14.6, 0.5, 0.5), (9.55, 20.8, 0.7, 0.9), (13.3, 21.0, 0.7, 0.9),
             (18.5, 20.8, 0.7, 0.9), (23.15, 20.9, 0.7, 0.9), (25.3, 20.8, 0.5, 0.5)]


# --- generated textures -------------------------------------------------------------------------------------
def clay_tiles(base=(176, 100, 74), n=256, rows=5, cols=6, seed=61):
    """Mediterranean barrel tiles (coppi) seen from above, one metre square: courses down the slope, rounded
    channels across it, tones varying tile by tile, a shadow line at each course overlap."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:n, 0:n]
    ch, cw = n / rows, n / cols
    shift = (yy // ch % 2) * cw / 2
    r, c = (yy // ch).astype(int), ((xx + shift) // cw).astype(int) % cols
    tone = 0.9 + 0.18 * rng.random((rows, cols))
    tint = 1 + 0.05 * rng.normal(size=(rows, cols, 3))
    u = ((xx + shift) % cw) / cw
    v = (yy % ch) / ch
    round_ = np.sin(np.pi * u) ** 0.6
    a = np.ones((n, n, 3)) * np.asarray(base, float)
    a *= (tone[r, c] * (0.78 + 0.28 * round_))[..., None] * tint[r, c]
    a *= (1 - 0.35 * np.exp(-((1 - v) / 0.06) ** 2))[..., None]
    a *= (1 + 0.07 * tx._periodic_noise(n, 1.4, seed + 1))[..., None]
    return tx._img(a, relief=0.04, height=round_ * (0.6 + 0.4 * v))


def iron_railing(n=256, iron=(40, 42, 44), bars=9):
    """Plain iron railing (RGBA), one metre wide: top and bottom rails, vertical bars."""
    rgb = np.broadcast_to(np.asarray(iron, float), (n, n, 3)).copy()
    alpha = np.zeros((n, n))
    alpha[:12] = 1.0
    alpha[-9:] = 1.0
    for k in range(bars):
        x = int((k + 0.5) * n / bars)
        alpha[:, x - 2:x + 3] = 1.0
    alpha[:, :4] = 1.0
    alpha[:, -4:] = 1.0
    return Image.fromarray(np.dstack([rgb, alpha * 255]).clip(0, 255).astype(np.uint8), "RGBA")


def materials(B: Builder):
    plaster = (206, 166, 130)    # ochre render, daylight (swatches: photo patches 195,161,133 after shade correction)
    standard_materials(B, {"plaster": plaster}, blind=(214, 214, 208))
    stone = (202, 198, 190)      # Istrian limestone (photos 175,170,167 under an overcast sky): columns, arches, window surrounds, cornice
    B.material("stone", stone, texture=tx.grain(stone, low=0.035, fine=0.025, seed=62), tile=(2, 2),
               sem=("plaster", "base", "stone"))
    B.material("plinth", (190, 180, 164), texture=tx.grain((190, 180, 164), low=0.04, fine=0.03, seed=63), tile=(2, 2),
               sem=("plaster", "base", "stone"))
    roof = (172, 112, 90)        # orthophoto 175,136,135 with its blue/pink haze taken out
    B.material("roof", roof, texture=clay_tiles(roof), tile=(1.0, 1.0), sem=("roof", "base", "stone"))
    B.material("frame_white", (228, 228, 224), rough=0.5, sem=("metal", "object", "plastic"))
    B.material("iron_rail", (40, 42, 44), rough=0.5, metal=0.5, texture=iron_railing(), uv="tile_u", tile=(1.0, 1),
               sem=("metal", "object", "metal"))
    # window glass: the photos show the overcast sky in it (swatches 146,155,152), lighter than the stock dark glass
    B.material("glass", (104, 114, 122), rough=0.12, metal=0.4, texture=fm.window_glass(sky=(160, 170, 176), room=(40, 44, 48)), uv="fit")
    B.material("door", (60, 66, 72), rough=0.4, metal=0.3, texture=tx.glass_dark(), uv="fit")
    B.material("skylight", (60, 70, 82), rough=0.1, metal=0.4, sem=("glass", "object", "glass"))
    B.material("soffit", (226, 214, 196), texture=tx.grain((226, 214, 196), low=0.02, seed=64), tile=(3, 3))


# --- plan helpers -----------------------------------------------------------------------------------------------
def _line(p, q):
    """Start point, unit direction and inward normal (towards the building) of the wall line p -> q in (a, b)."""
    p, q = np.asarray(p, float), np.asarray(q, float)
    d = (q - p) / np.linalg.norm(q - p)
    n = np.array([-d[1], d[0]])
    m = 0.5 * (p + q)
    if not Polygon(OUTLINE).contains(Point(*(m + 0.05 * n))):
        n = -n
    return p, d, n


def _offset(p, q, dist):
    """The wall line p -> q moved `dist` inwards (negative: outwards)."""
    p0, d, n = _line(p, q)
    return p0 + dist * n, np.asarray(q, float) + dist * n


def _cross(l1, l2):
    (p1, q1), (p2, q2) = l1, l2
    p1, q1, p2, q2 = map(lambda x: np.asarray(x, float), (p1, q1, p2, q2))
    d1, d2 = q1 - p1, q2 - p2
    cr = lambda u, v: u[0] * v[1] - u[1] * v[0]
    t = cr(p2 - p1, d2) / cr(d1, d2)
    return tuple(p1 + t * d1)


@lru_cache(maxsize=None)
def _coef(key):
    """Roof plane as z = c0 + ca a + cb b."""
    p, q, z0, k = ROOF_PLANES[key]
    p0, _, n = _line(p, q)
    return (z0 - k * float(np.dot(p0, n)), k * n[0], k * n[1])


def plane(key):
    c = _coef(key)
    return lambda ab: c[0] + c[1] * ab[0] + c[2] * ab[1]


def _half(c_le, c_other, big=200.0):
    """Polygon where plane c_le <= plane c_other."""
    A, Bc, C = c_le[1] - c_other[1], c_le[2] - c_other[2], c_other[0] - c_le[0]   # A a + B b <= C
    sq = [(-big, -big), (big, -big), (big, big), (-big, big)]
    f = lambda p: A * p[0] + Bc * p[1] - C
    out = []
    for i in range(4):
        p, q = sq[i], sq[(i + 1) % 4]
        fp, fq = f(p), f(q)
        if fp <= 0:
            out.append(p)
        if fp * fq < 0:
            t = fp / (fp - fq)
            out.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
    return Polygon(out) if len(out) >= 3 else Polygon()


@lru_cache(maxsize=None)
def _wing_poly(wing):
    keys = WINGS[wing]
    lines = [_offset(*ROOF_PLANES[k][:2], -OVER) for k in keys]
    return Polygon([_cross(lines[i - 1], lines[i]) for i in range(len(lines))]).buffer(1e-6, join_style=2)


def roof_z(ab):
    """Roof surface height at (a, b): the higher of the two wings, each the lowest of its planes."""
    best = -1e9
    pt = Point(float(ab[0]), float(ab[1]))
    for wing, keys in WINGS.items():
        if _wing_poly(wing).contains(pt):
            best = max(best, min(plane(k)(ab) for k in keys))
    return best


def _polys(g):
    if g.is_empty:
        return []
    if g.geom_type == "Polygon":
        return [g] if g.area > 1e-4 else []
    return [p for gg in getattr(g, "geoms", []) for p in _polys(gg)]


def roof(B: Builder):
    """Roof faces: each wing's hip faces (lowest of its planes), the two wings joined by the highest (valleys)."""
    co = {k: _coef(k) for k in ROOF_PLANES}
    pieces = {}
    for w, keys in WINGS.items():
        for p in keys:
            r = _wing_poly(w)
            for q in keys:
                if q != p:
                    r = r.intersection(_half(co[p], co[q]))
            pieces[(w, p)] = r
    E, N = _wing_poly("east"), _wing_poly("north")
    out = []   # (polygon, plane key)
    for p in WINGS["east"]:
        rp = pieces[("east", p)]
        out += [(g, p) for g in _polys(rp.difference(N))]
        for q in WINGS["north"]:
            cell = rp.intersection(pieces[("north", q)])
            if p == q:
                out += [(g, p) for g in _polys(cell)]
            else:
                out += [(g, p) for g in _polys(cell.intersection(_half(co[q], co[p])))]
                out += [(g, q) for g in _polys(cell.intersection(_half(co[p], co[q])))]
    for q in WINGS["north"]:
        out += [(g, q) for g in _polys(pieces[("north", q)].difference(E))]
    for g, k in out:
        pts = list(g.simplify(1e-3).exterior.coords)[:-1]
        if len(pts) >= 3:
            f = plane(k)
            B.flat("roof", pts, [f(p) for p in pts], up=True)
    # roof windows: glass a few centimetres above the tiles, in the roof plane
    for a, b, la, lb in SKYLIGHTS:
        pts = [(a - la / 2, b - lb / 2), (a + la / 2, b - lb / 2), (a + la / 2, b + lb / 2), (a - la / 2, b + lb / 2)]
        B.flat("skylight", pts, [roof_z(p) + 0.05 for p in pts], up=True)


def _breaks(p, q, step=0.1):
    """Parameters t in [0, 1] along p -> q where the roof height above the line changes slope."""
    p, q = np.asarray(p, float), np.asarray(q, float)
    L = float(np.linalg.norm(q - p))
    ts = np.linspace(0, 1, max(2, int(L / step) + 1))
    zz = np.array([roof_z(p + (q - p) * t) for t in ts])
    keep = [0]
    for i in range(1, len(ts) - 1):
        if abs((zz[i + 1] - zz[i]) - (zz[i] - zz[i - 1])) > 0.004:
            keep.append(i)
    keep.append(len(ts) - 1)
    return [float(ts[i]) for i in keep]


def profile(p, q):
    """(s, roof z) breakpoints along the wall line p -> q."""
    p, q = np.asarray(p, float), np.asarray(q, float)
    L = float(np.linalg.norm(q - p))
    return [(t * L, roof_z(p + (q - p) * t)) for t in _breaks(p, q)]


def wall_top(w: Wall, p, q, zbase):
    """Wall surface from zbase up to the underside of the roof along the wall (the soffit line)."""
    pr = profile(p, q)
    for (s0, z0), (s1, z1) in zip(pr[:-1], pr[1:]):
        z0, z1 = z0 - SOFFIT_T, z1 - SOFFIT_T
        if max(z0, z1) > zbase + 1e-3:
            pts = [(s0, zbase), (s1, zbase)] + [(s, z) for s, z in ((s1, z1), (s0, z0)) if z > zbase + 1e-3]
            w.b.poly3_out(w.mat, [w.pt(s, z) for s, z in pts], w.n)


def eaves(B: Builder):
    """Underside of the roof overhang (soffit) and its fascia, all round, mitred at the corners."""
    n = len(OUTLINE)
    for i in range(n):
        p, q = np.asarray(OUTLINE[i], float), np.asarray(OUTLINE[(i + 1) % n], float)
        p_prev, q_next = OUTLINE[i - 1], OUTLINE[(i + 2) % n]
        lo = _offset(p, q, -OVER)
        a0 = np.asarray(_cross(_offset(p_prev, p, -OVER), lo))
        a1 = np.asarray(_cross(lo, _offset(q, q_next, -OVER)))
        ts = sorted(set(_breaks(p, q) + _breaks(a0, a1)))
        inner = [p + (q - p) * t for t in ts]
        outer = [a0 + (a1 - a0) * t for t in ts]
        zi = [roof_z(x) - SOFFIT_T for x in inner]
        zo = [roof_z(x) - SOFFIT_T for x in outer]
        _, _, nrm = _line(p, q)
        out_dir = B.W([-nrm[0], -nrm[1], 0.0]) - B.W([0.0, 0.0, 0.0])
        for k in range(len(ts) - 1):
            quad = [[*inner[k], zi[k]], [*inner[k + 1], zi[k + 1]], [*outer[k + 1], zo[k + 1]], [*outer[k], zo[k]]]
            B.poly3_out("soffit", B.W(quad), [0, 0, -1])
            fas = [[*outer[k], zo[k]], [*outer[k + 1], zo[k + 1]], [*outer[k + 1], zo[k + 1] + SOFFIT_T],
                   [*outer[k], zo[k] + SOFFIT_T]]
            B.poly3_out("soffit", B.W(fas), out_dir)


# --- facade helpers -------------------------------------------------------------------------------------------
def win(w: Wall, s0, s1, z0, z1, kind="glass", reveal=0.16, panes=2, frame=0.06, fmat="frame_white", transom=None):
    """Window as Wall.window, with white frames; with a transom the panes divide only the part above it."""
    w.holes.append((s0, s1, z0, z1))
    w._opening("window", s0, s1, z0, z1, 0.0)
    w.reveal(w.mat, s0, s1, z0, z1, 0.0, reveal)
    w.rect(kind, s0, s1, z0, z1, reveal)
    d = reveal - 0.015
    w.rect(fmat, s0, s1, z1 - frame, z1, d)
    w.rect(fmat, s0, s1, z0, z0 + frame, d)
    w.rect(fmat, s0, s0 + frame, z0 + frame, z1 - frame, d)
    w.rect(fmat, s1 - frame, s1, z0 + frame, z1 - frame, d)
    zp = z0 + frame
    if transom:
        w.rect(fmat, s0 + frame, s1 - frame, transom - frame / 2, transom + frame / 2, d)
        zp = transom + frame / 2
    for k in range(1, panes):
        sm = s0 + (s1 - s0) * k / panes
        w.rect(fmat, sm - frame / 2, sm + frame / 2, zp, z1 - frame, d)


KINDS = ["glass", "glass", "blind_half", "glass", "glass_curtain", "glass", "blind_half"]


def window_column(w: Wall, c, k, rail=True):
    """One column of windows centred at s = c: first-floor window and top-floor French window in a stone surround
    (jambs through both floors, sills, a lintel over the first floor), iron railing on the top floor."""
    s0, s1 = c - WIN_W / 2, c + WIN_W / 2
    win(w, s0, s1, F1[0], F1[1], kind=KINDS[k % len(KINDS)], transom=F1[0] + 1.45)   # N photo: big lower pane
    w.box("stone", s0, s1, F1[1], F1[1] + 0.15, -0.03, 0.0, faces="fu")
    win(w, s0, s1, F2[0], F2[1], kind=KINDS[(k + 3) % len(KINDS)])
    for a0, a1 in ((s0 - JAMB, s0), (s1, s1 + JAMB)):
        w.box("stone", a0, a1, F1[0], JAMB_TOP, -0.04, 0.0, faces="fLRt")
    if rail:
        w.rect("iron_rail", s0, s1, RAIL[0], RAIL[1], 0.03, face=1)


def window_rows(w: Wall, centres):
    """Window columns plus the continuous stone sill bands under both rows (as in the photos)."""
    for k, c in enumerate(centres):
        window_column(w, c, k)
    s0, s1 = min(centres) - WIN_W / 2 - JAMB - 0.01, max(centres) + WIN_W / 2 + JAMB + 0.01
    w.box("stone", s0, s1, SILL1, F1[0], -0.06, 0.0, faces="fLRtu")
    w.box("stone", s0, s1, SILL2, F2[0], -0.06, 0.0, faces="fLRtu")


def arch(w: Wall, s0, s1, depth, glazed=False, nseg=12):
    """Round arch between column faces s0, s1 springing at SPRING: corner fills on the facade, intrados, a stone
    archivolt; open arches get the arcade wall's back face, glazed ones a shopfront in the arch at `depth`."""
    B = w.b
    r = (s1 - s0) / 2
    sc, zc = (s0 + s1) / 2, SPRING
    crown = zc + r
    w.holes.append((s0, s1, G, crown))
    w._opening("shopfront" if glazed else "arch", s0, s1, WALK, crown, 0.0)
    ts = np.linspace(math.pi, 0, nseg + 1)
    arc = [(sc + r * math.cos(t), zc + r * math.sin(t)) for t in ts]
    half = nseg // 2
    for corner, part in (((s0, crown), arc[: half + 1]), ((s1, crown), arc[half:])):
        for (sa, za), (sb, zb) in zip(part[:-1], part[1:]):
            B.poly3_out("plaster", [w.pt(*corner), w.pt(sa, za), w.pt(sb, zb)], w.n)
    for (sa, za), (sb, zb), t in zip(arc[:-1], arc[1:], (ts[:-1] + ts[1:]) / 2):
        inward = -math.cos(t) * w.d - math.sin(t) * np.array([0, 0, 1.0])
        B.poly3_out("stone", [w.pt(sa, za, 0), w.pt(sb, zb, 0), w.pt(sb, zb, depth), w.pt(sa, za, depth)], inward)
    ro = r + 0.16                 # archivolt: a stone band 0.16 wide, 2 cm proud of the render
    outer = [(sc + ro * math.cos(t), zc + ro * math.sin(t)) for t in ts]
    for i in range(nseg):
        B.poly3_out("stone", [w.pt(*arc[i], -0.02), w.pt(*arc[i + 1], -0.02), w.pt(*outer[i + 1], -0.02),
                              w.pt(*outer[i], -0.02)], w.n)
    if glazed:
        f = 0.07
        w.rect("shop_glass", s0, s1, G, zc, depth, face=1)
        for (sa, za), (sb, zb) in zip(arc[:-1], arc[1:]):
            B.poly3_out("shop_glass", [w.pt(sc, zc, depth), w.pt(sa, za, depth), w.pt(sb, zb, depth)], w.n)
        d = depth - 0.02
        w.rect("steel", s0, s1, zc - f, zc, d, face=1)            # transom at the springing
        w.rect("steel", s0, s1, WALK, WALK + f, d, face=1)
        for sm in (s0 + f / 2, sc, s1 - f / 2):
            w.rect("steel", sm - f / 2, sm + f / 2, WALK + f, zc - f, d, face=1)
    else:                         # back face of the arcade wall, into the walkway
        for corner, part in (((s0, crown), arc[: half + 1]), ((s1, crown), arc[half:])):
            for (sa, za), (sb, zb) in zip(part[:-1], part[1:]):
                B.poly3_out("plaster", [w.pt(*corner, depth), w.pt(sa, za, depth), w.pt(sb, zb, depth)], -w.n)
        if CEIL > crown + 1e-3:
            w.rect("plaster", s0, s1, crown, CEIL, depth, face=-1)


def column(w: Wall, c, depth_l, depth_r, back=None):
    """Stone column centred at s = c on the arcade line: front (stone, cut out of the panel), sides into the bays to
    depth_l / depth_r, back face at `back` (into the walkway), impost block under the arches."""
    s0, s1 = c - COL_W / 2, c + COL_W / 2
    zi = SPRING - 0.14
    w.holes.append((s0, s1, G, SPRING))
    w.rect("stone", s0, s1, G, zi, 0.0, face=1)
    w.side("stone", s0, 0.0, depth_l, G, zi, face=-1)
    w.side("stone", s1, 0.0, depth_r, G, zi, face=1)
    if back is not None:
        w.rect("stone", s0, s1, G, zi, back, face=-1)
        w.rect("plaster", s0, s1, SPRING, CEIL, back, face=-1)   # arcade wall's back face above the column
    w.box("stone", s0 - 0.06, s1 + 0.06, zi, SPRING, -0.04, max(depth_l, depth_r) + 0.04,
          faces="fbLRtu" if back is not None else "fLRtu")


def arcade_face(w: Wall, cols, piers, glazed_from=None, open_depth=ARC_T, glass_depth=0.3):
    """Columns and arches along a face. piers: (s0, s1) of the corner piers (s1 None = to the wall end); their
    fronts are drawn by the panel. glazed_from: index of the first glazed bay."""
    (pa0, pa1), (pb0, pb1) = piers
    edges = [pa1] + [x for c in cols for x in (c - COL_W / 2, c + COL_W / 2)] + [pb0]
    bays = [(edges[2 * i], edges[2 * i + 1]) for i in range(len(cols) + 1)]
    glz = [glazed_from is not None and i >= glazed_from for i in range(len(bays))]
    for i, (s0, s1) in enumerate(bays):
        arch(w, s0, s1, glass_depth if glz[i] else open_depth, glazed=glz[i])
    for i, c in enumerate(cols):
        dl = glass_depth if glz[i] else open_depth
        dr = glass_depth if glz[i + 1] else open_depth
        column(w, c, dl, dr, back=None if (glz[i] and glz[i + 1]) else open_depth)


def street_face(B, name, left, right, inside, windows, cols=(), piers=None, glazed_from=None, ground=None):
    w = Wall(B, left, right, name)
    w.check_outward(inside)
    if piers:
        arcade_face(w, cols, piers, glazed_from=glazed_from)
    if ground:
        ground(w)
    window_rows(w, windows)
    # cornice band (stone), 1 cm higher on N/S than on E/W so the bands do not overlap at the corners
    dz = 0.01 if name in ("N", "S") else 0.0
    # it runs round the street corners, but stops at the W face's end against house 100200000100022132 and at the
    # S face's courtyard end
    e0 = 0.0 if name == "S" else -0.15
    e1 = 0.0 if name == "W" else w.length + 0.15
    w.box("stone", e0, e1, BAND[0] + dz, BAND[1] + dz, -0.15, 0.0, faces="ftu" + ("L" if name == "S" else "") + ("R" if name == "W" else ""))
    zb = min(z for _, z in profile(left, right)) - SOFFIT_T
    w.panel("plaster", 0, w.length, G, zb)
    wall_top(w, left, right, zb)
    return w


def pairs(cols, piers, length):
    """Window centres: two per arcade bay, a quarter of the bay (0.6 m in a 2.4 m bay) either side of its centre."""
    (pa0, pa1), (pb0, pb1) = piers
    pts = [0.5 * (pa0 + pa1)] + list(cols) + [0.5 * (pb0 + (length if pb1 is None else pb1))]
    out = []
    for c0, c1 in zip(pts[:-1], pts[1:]):
        m, q = 0.5 * (c0 + c1), 0.25 * (c1 - c0)
        out += [m - q, m + q]
    return out


def _len(p, q):
    return float(np.linalg.norm(np.subtract(q, p)))


# --- build --------------------------------------------------------------------------------------------------
def build() -> Builder:
    B = Builder(FRAME)
    materials(B)
    centre = (20.0, 20.0)

    # N face: open arcade, 20 window columns (N sheet, pitch 1.225 from s 1.45)
    street_face(B, "N", NE, NW, centre, [1.45 + 1.225 * k for k in range(20)], N_COLS, N_PIERS)
    # E face: open arcade, two windows per bay
    street_face(B, "E", SE, NE, centre, pairs(E_COLS, E_PIERS, _len(SE, NE)), E_COLS, E_PIERS)
    # W face: mouth of the N walkway, then four glazed arches (shops)
    street_face(B, "W", NW, SW_N, centre, [c - 0.2 for c in pairs(W_COLS, W_PIERS, _len(NW, SW_N))], W_COLS, W_PIERS,
                glazed_from=1)   # tools.check: the W windows sit 0.2 m left of the bay pairs

    # S face: plain ground floor with a stone plinth, the end arch of the E walkway, the SE pier
    def s_ground(w):
        arch(w, *S_ARCH, ARC_T)
        w.side("stone", S_ARCH[0], 0.0, ARC_T, G, SPRING, face=1)
        w.side("stone", S_ARCH[1], 0.0, ARC_T, G, SPRING, face=-1)
        w.box("plinth", 0.0, S_ARCH[0], G, 12.75, -0.03, 0.0, faces="fRt")

    s_win = [1.2 + 1.165 * k for k in range(10)]     # S sheet + tools.check: 1.2 ... 11.7, evenly spaced
    street_face(B, "S", SW, SE, centre, s_win, ground=s_ground)

    # corner piers: sides into the bays next to them (their fronts are the panels)
    for name, left, right, s_side, face, depth in (("N", NE, NW, N_PIERS[0][1], 1, ARC_T),
                                                   ("N", NE, NW, N_PIERS[1][0], -1, ARC_T),
                                                   ("E", SE, NE, E_PIERS[0][1], 1, 0.8),
                                                   ("E", SE, NE, E_PIERS[1][0], -1, ARC_T),
                                                   ("W", NW, SW_N, W_PIERS[0][1], 1, ARC_T),
                                                   ("W", NW, SW_N, W_PIERS[1][0], -1, 0.3)):
        w = Wall(B, left, right, name + " pier")
        w.side("stone", s_side, 0.0, depth, G, SPRING - 0.14, face=face)

    # walkway back walls, ARC_D behind the facade planes: render with a stone plinth (E: two entrance doors),
    # shopfronts on the N one
    e_back, n_back = _offset(SE, NE, ARC_D), _offset(NE, NW, ARC_D)
    s_line, w_line = (SW, SE), (NW, SW_N)
    p_s = _cross(_offset(*s_line, ARC_T), e_back)         # starts behind the S arch
    p_ne = _cross(e_back, n_back)
    p_w = _cross(n_back, _offset(*w_line, ARC_T))         # ends in the W face's arcade wall
    eb = Wall(B, p_s, p_ne, "E back")
    eb.check_outward(centre)
    doors = ((10.9, 12.1), (14.9, 16.0))                   # INFERRED positions (distorted close views)
    for d0, d1 in doors:
        eb.holes.append((d0, d1, WALK, 14.6))
        eb.reveal("plaster", d0, d1, WALK, 14.6, 0.0, 0.12)
        eb.rect("door", d0, d1, WALK, 14.6, 0.12, face=1)
    for p0, p1 in ((0.0, doors[0][0]), (doors[0][1], doors[1][0]), (doors[1][1], eb.length)):
        eb.box("plinth", p0, p1, G, 12.85, -0.03, 0.0, faces="fLRt")
    eb.panel("plaster", 0, eb.length, G, CEIL)
    nb = Wall(B, p_ne, p_w, "N back")
    nb.check_outward(centre)
    nb.glazing(1.0, nb.length - 0.6, WALK, 15.0, depth=0.12, module=1.2, transom=14.3)
    nb.panel("plaster", 0, nb.length, G, CEIL)
    # walkway ceiling
    B.flat("soffit", [_cross(s_line, e_back), SE, NE, NW, _cross(n_back, w_line), p_ne], CEIL, up=False)

    # courtyard faces (INFERRED): the west face of the east wing with the street faces' window rows; the north
    # wing's south face (against the neighbour for most of its length) plain
    ws = Wall(B, IC, SW, "Ws")
    ws.check_outward(centre)
    window_rows(ws, [3.0 + 1.225 * i for i in range(14)])
    zb = min(z for _, z in profile(IC, SW)) - SOFFIT_T
    ws.panel("plaster", 0, ws.length, G, zb)
    wall_top(ws, IC, SW, zb)
    sn = Wall(B, SW_N, IC, "SN")
    sn.check_outward((27.0, 6.0))
    zb = min(z for _, z in profile(SW_N, IC)) - SOFFIT_T
    # its first 0.31 m (b < 0.25) is left out below 22.05: house 100200000100022132 has a small end block there
    # (b 0.01-0.12, faces at a 20.74 and 20.85, up to 22.0) that would lie in this face's plane; that house closes it
    sn.panel("plaster", 0.31, sn.length, G, zb)
    sn.panel("plaster", 0, 0.31, 22.05, zb)
    wall_top(sn, SW_N, IC, zb)

    roof(B)
    eaves(B)
    return B


if __name__ == "__main__":
    from tools.build import main

    main(["b100200000100022108"])
