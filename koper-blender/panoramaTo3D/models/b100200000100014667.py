"""Building 100200000100014667 (Koper, Titov trg 1-2, north-west corner of the square), from the facade sheets and the lidar.

Two houses under one cadastre id, plus a rear wing:
  - the corner palazzo (a 7.45-15.9 on the square, the whole east face to the street between the square and the
    Loggia): a 19th-century three-storey house in warm cream render with white stone dressings. Grey stone plinth,
    a string course over the ground floor, a sill band under the second floor, an ornamented frieze and a moulded
    cornice (eaves 25.0, lidar). Rusticated quoins at the corners. Framed windows with louvred shutters (closed in
    the photos); on the first floor flat cornices and aprons, and in the central bay of the east face, triangular
    pediments over a stone balcony on consoles with a wrought-iron railing. Ground floor: barred windows, an arched
    double door (east), a panelled door (east), the pharmacy door with its sign (south). Over the central east bay
    an attic storey (eaves 27.2, lidar) with three windows and a hipped roof (ridge 28.5); lean-to hips front and
    back against it, all in terracotta tile.
  - the narrow lower house to the west (a 1.5-7.45 on the square): three storeys, brown shutters folded open,
    stone window frames, an eave with soffit at 23.6 (lidar), a hipped roof, and a small roof-top room with one
    shuttered window and its own hipped roof (lidar 25.5).
  - a rear wing behind the lower house (a 0-6.3, b 0.3-14.3): three tiled shed roofs from the lidar.

Coordinates: building frame (a, b, z); a along the square (south) facade from west to east, b from the north party
wall southwards to the square, z absolute height as the lidar. Facade positions and heights were read off
out/<name>/sheets/{S,E}_grid.jpg (wall planes S b = 21.0 and E a = 15.9 from where the eave and ground points
of the lidar stop) and checked in perspective cuts of the panoramas; roof shapes from the lidar and the orthophoto.
The S sheet (mostly panorama GWrQ, 4.7 m from the wall) reads the ground floor ~0.25 m high and the second floor
~0.15 m low, a scale error of that panorama's distance; the E sheet's levels agree with the lidar eaves and ground,
so the palazzo's floor levels are the E sheet's on both faces. The north end of the E sheet comes from an oblique
panorama that reads everything there (cornice and bands too) ~0.5 m low; the facade is one design, levels kept.

Poses: see POSES below (fitted to the lidar roof edges; the job's COLMAP poses were not used). All panoramas that
see this building are 2013-14 captures; the 2018 and 2024 panoramas of the job either do not see it or could not be
fitted, so no newer photo could overrule the old ones.

Build:  uv run python -m tools.build b100200000100014667   (see .claude/skills/build-building/SKILL.md)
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

JOB = "100200000100014667"
ID = "100200000100014667"
INFERRED = [
    "north faces above the neighbouring roofs (party wall to the north): plain render, no openings seen",
    "west face of the rear wing over the courtyard and the west gable of the attic: plain render (no panorama sees them)",
    "rear wing (a 0-6.3, b 0.3-14.3): roof shapes from the lidar only, walls plain",
    "the side and back faces of the roof-top room on the lower house",
    "balcony door: the middle first-floor opening of the east central bay is taken as a door (the banner hides its foot)",
    "roof tiles, ridges and hips: from the orthophoto and lidar; colour from the photos",
]


# --- poses ---------------------------------------------------------------------------------------------------
# The job's COLMAP poses miss this building's roof edges by 4-7 px (at 6656 px per turn) and the area's ground-fitted
# poses by 3-6 px. models/b100200000100014667_posefit.py fits every panorama to the lidar roof edges around the square
# ("global"), then scores the candidates on the edges within 35 m of this building only and refines the best one
# there ("local"). A panorama is used with the better of its global and locally refined pose when that scores
# <= POSE_MAX px; panoramas that see too few of the nearby edges (< 150 points), or score worse, are left out.
POSE_MAX = 3.5
POSE_BAD: set[str] = set()  # checked by eye and found wrong


def _poses():
    f = Path(__file__).parent / "data" / "building_poses" / "b100200000100014667.json"
    out = {}
    for pid, v in json.loads(f.read_text()).items():
        loc = v.get("local", {})
        g, r = loc.get("global", {}).get("score"), loc.get("refined", {}).get("score")
        pick = None
        if r is not None and (g is None or r <= g) and r <= POSE_MAX:
            pick = v["local_pose"]
        elif g is not None and g <= POSE_MAX:
            pick = {k: v[k] for k in ("centre", "cam_from_world", "warp")}
        out[pid] = {"skip": True} if pick is None or pid in POSE_BAD else pick
    return out


POSES = _poses()
USED_POSES = sorted(p for p, v in POSES.items() if not v.get("skip"))

# a along the south (square) facade from west to east, b southwards (from the north party wall to the square)
FRAME = Frame([-4.61, 7.34], [0.99595, -0.08996])

# wall name -> left and right end as seen from outside, in (a, b)
SHEETS = {
    "S": {"left": (1.0, 21.0), "right": (15.9, 21.0), "z1": 30.0},
    "E": {"left": (15.9, 21.0), "right": (15.9, 0.2), "z1": 30.0},
}
# Materials pass: photo patches each material should resemble (tools/swatches.py), (WALL, S0, S1, Z0, Z1) on the sheets
SWATCHES = {
    "render": [("E", 2.85, 4.0, 22.2, 23.2), ("E", 16.95, 18.0, 18.4, 19.6), ("S", 9.9, 10.5, 18.3, 19.6)],
    "render_lh": [("S", 2.85, 3.95, 18.0, 19.1), ("S", 2.85, 3.95, 20.8, 22.0), ("S", 3.0, 3.8, 15.9, 16.8)],
    "stone": [("E", 0.2, 0.8, 18.5, 20.0), ("E", 19.75, 20.3, 18.5, 20.0)],
    "plinth": [("E", 2.8, 3.8, 12.9, 13.8), ("E", 5.5, 6.3, 12.9, 13.8)],
    "frieze": [("E", 1.0, 6.0, 23.95, 24.55)],
    "shutter": [("E", 1.65, 2.6, 18.3, 19.8), ("E", 4.25, 5.15, 22.1, 23.3), ("S", 8.6, 9.5, 22.1, 23.2)],
    "shutter_br": [("S", 0.9, 1.4, 18.0, 19.0), ("S", 0.9, 1.4, 20.9, 22.1)],
    "door_brown": [("E", 18.0, 18.8, 13.5, 15.2)],
    "door_arch": [("E", 10.6, 11.85, 13.3, 15.5)],
    "tiles": [("ROOF", 9.0, 14.0, 16.0, 20.0), ("ROOF", 8.0, 12.0, 1.0, 5.0), ("ROOF", 7.0, 11.0, 8.0, 12.0)],
}
SHOTS = [
    {"name": "corner_se", "eye": (30.0, 38.0, 16.0), "target": (12.0, 15.0, 21.0), "fov_deg": 60},
    {"name": "roof_ne", "eye": (35.0, -15.0, 40.0), "target": (9.0, 10.0, 25.0), "fov_deg": 50},
]

# --- levels --------------------------------------------------------------------------------------------------
GROUND = 12.5                  # lidar class 2 along the south and east walls (12.3-12.7)
G = GROUND - 0.3
PLINTH = 14.0                  # top of the palazzo's stone plinth (E sheet)
SC0, SC1 = 16.8, 17.1          # string course over the ground floor
SB0, SB1 = 21.75, 21.95        # sill band under the second floor
FR0, CO0, EAVE = 23.9, 24.65, 25.05   # frieze bottom, cornice bottom, cornice top = eaves (lidar 25.0)
CO_D = 0.45                    # cornice projection (lidar: eave points reach 0.45 m past the wall)
GF = (14.1, 15.5)              # palazzo ground-floor windows
F1 = (18.2, 19.9)              # first floor (piano nobile)
F2 = (SB1 + 0.01, 23.4)             # second floor
AT = (25.6, 26.7)              # attic windows
AT_TOP, AT_CO = 26.95, 27.25   # attic wall top, attic cornice top = attic eaves (lidar 27.2)
SLOPE, AT_SLOPE = 0.28, 0.30   # roof pitches (lidar)

# lower house
LH_A0, LH_A1 = 1.5, 7.45
LH_EAVE = 23.6                 # lidar
LH_F = {"gf": (14.0, 15.45), "f1": (17.7, 19.25), "f2": (20.7, 22.4)}

# wall lines (lidar)
S_B, E_A, N_B = 21.0, 15.9, 0.3
P_A0 = 7.45                    # palazzo front starts here (quoins), its rear part reaches back to a 6.3
P_AW = 6.3
AT_B0, AT_B1 = 6.4, 14.3       # attic block (lidar step at the eave line 27.2)


# --- generated textures ----------------------------------------------------------------------------------------
def roof_tiles(base=(176, 114, 88), n=256, cols=8, rows=4, seed=51):
    """Canal (coppo) tiles in rows running down the slope: rounded caps and channels, courses, mixed old tones."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:n, 0:n]
    cw, rh = n / cols, n / rows
    u = (xx % cw) / cw                     # across one tile column
    v = (yy % rh) / rh                     # down one course
    prof = 0.5 + 0.5 * np.cos(2 * np.pi * (u - 0.5))   # cap in the middle of each column
    h = 0.25 + 0.75 * prof
    h *= np.clip(0.75 + 0.35 * v, 0, 1)     # each tile overlaps the next one down: thicker at its lower end
    shade = 0.78 + 0.3 * prof - 0.18 * (v < 0.06)
    tone = np.ones((n, n, 3))
    for i in range(cols):
        for j in range(rows):
            k = (xx // cw == i) & (yy // rh == j)
            t = np.asarray(base, float) / 255 * (0.82 + 0.3 * rng.random())
            if rng.random() < 0.18:
                t = t * np.array([0.85, 0.9, 0.95])  # greyed, weathered
            tone[k] = t
    noise = 1 + 0.05 * tx._periodic_noise(n, 1.4, seed + 1)
    img = tone * 255 * (shade * noise)[..., None]
    return tx._img(img, relief=0.03, height=h)


def frieze(base=(214, 208, 192), n=256, h=96, seed=52):
    """Stucco frieze under the cornice: a running scroll with rosettes, low relief (tile_u, 0.8 m per repeat)."""
    a = np.ones((h, n, 3)) * np.asarray(base, float)
    hh = np.full((h, n), 0.3)
    yy, xx = np.mgrid[0:h, 0:n]
    t = xx / n * 2 * np.pi * 2
    curve = h / 2 + h * 0.22 * np.sin(t)
    stem = np.abs(yy - curve) < 3.2
    hh[stem] = 0.9
    for k in range(4):                     # rosettes in the scroll's loops
        cx, cy = (k + 0.25) * n / 4, h / 2 - h * 0.22 * (1 if k % 2 == 0 else -1) * 0.2
        r = np.hypot(xx - cx, yy - (h / 2 + (h * 0.18 if k % 2 else -h * 0.18)))
        hh[r < 7] = 1.0
        hh[(r > 9) & (r < 11)] = 0.75
    hh[:6] = hh[-6:] = 0.8                 # fillets top and bottom
    hh = np.asarray(Image.fromarray((hh * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2)), float) / 255
    a *= (0.8 + 0.22 * hh)[..., None]
    return tx._img(a, relief=0.012, height=hh)


def railing(iron=(36, 36, 38), n=256):
    """Wrought-iron balcony railing (RGBA): top and bottom rails, bars, a scroll between every pair of bars."""
    rgb = np.broadcast_to(np.asarray(iron, float), (n, n, 3)).copy()
    alpha = np.zeros((n, n))
    im = Image.new("L", (n, n), 0)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, n, 9], fill=255)
    d.rectangle([0, n - 12, n, n], fill=255)
    d.rectangle([0, int(n * 0.72), n, int(n * 0.72) + 4], fill=255)
    pitch = n // 8
    for k in range(8):
        x = k * pitch
        d.rectangle([x, 0, x + 4, n], fill=255)
        cx = x + pitch // 2
        d.ellipse([cx - 11, int(n * 0.3) - 11, cx + 11, int(n * 0.3) + 11], outline=255, width=3)
        d.ellipse([cx - 11, int(n * 0.5) - 11, cx + 11, int(n * 0.5) + 11], outline=255, width=3)
    alpha = np.asarray(im, float)
    return Image.fromarray(np.dstack([rgb, alpha]).clip(0, 255).astype(np.uint8), "RGBA")


def grille(bar=(206, 204, 198), n=256):
    """Window bars (RGBA): a square grid of painted bars (uv fit over the window)."""
    im = Image.new("L", (n, n), 0)
    d = ImageDraw.Draw(im)
    for k in range(1, 7):
        x = k * n // 7
        d.rectangle([x - 3, 0, x + 3, n], fill=255)
    for k in range(1, 5):
        y = k * n // 5
        d.rectangle([0, y - 3, n, y + 3], fill=255)
    rgb = np.broadcast_to(np.asarray(bar, float), (n, n, 3))
    return Image.fromarray(np.dstack([rgb, np.asarray(im, float)]).clip(0, 255).astype(np.uint8), "RGBA")


def arched_door(wood=(104, 64, 40), stone=(222, 219, 208), w=256, h=512):
    """Double door with a semicircular fanlight (uv fit over the opening): stone spandrels, a dark barred fanlight
    with radial bars, two panelled leaves."""
    a = np.ones((h, w, 3)) * np.asarray(wood, float)
    yy, xx = np.mgrid[0:h, 0:w]
    r = w / 2
    cy = r
    top = yy < cy
    inside = np.hypot(xx - w / 2, yy - cy) < r - 4
    a[top & ~inside] = stone
    fan = top & inside
    a[fan] = (40, 40, 42)
    ang = np.degrees(np.arctan2(cy - yy, xx - w / 2))
    rays = fan & ((np.abs((ang % 22.5) - 11.25) > 10.0) | (np.abs(np.hypot(xx - w / 2, yy - cy) - r * 0.45) < 3))
    a[rays] = (70, 70, 70)
    a[(yy >= cy - 3) & (yy < cy + 5)] = np.asarray(wood, float) * 0.7          # transom
    leaf = yy > cy + 5
    a[leaf & (np.abs(xx - w / 2) < 3)] = np.asarray(wood, float) * 0.6          # meeting stiles
    for x0 in (14, w // 2 + 14):                                                # raised panels
        for y0, y1 in ((cy + 25, cy + 150), (cy + 175, h - 25)):
            pnl = leaf & (xx > x0) & (xx < x0 + w // 2 - 28) & (yy > y0) & (yy < y1)
            edge = pnl & ~((xx > x0 + 5) & (xx < x0 + w // 2 - 33) & (yy > y0 + 5) & (yy < y1 - 5))
            a[edge] *= 0.75
    a *= (1 + 0.04 * tx._periodic_noise(512, 1.2, 61)[:h, :w])[..., None]
    return tx._img(a)


def materials(B: Builder):
    render = (224, 210, 184)     # palazzo: warm cream (overcast E sheet greys it; the sunlit far views are warmer)
    render_lh = (224, 217, 202)  # lower house: paler, cooler cream
    stone = (224, 223, 216)      # Istrian stone dressings, white paint
    B.material("render", render, texture=tx.grain(render, low=0.03, fine=0.012, seed=11), tile=(4, 4),
               sem=("plaster", "base", "concrete"))
    B.material("render_lh", render_lh, texture=tx.grain(render_lh, low=0.035, fine=0.012, seed=12), tile=(4, 4),
               sem=("plaster", "base", "concrete"))
    B.material("render_back", (214, 204, 184), texture=tx.grain((214, 204, 184), low=0.04, seed=13), tile=(4, 4),
               sem=("plaster", "base", "concrete"))
    B.material("stone", stone, texture=tx.grain(stone, low=0.025, fine=0.02, seed=14), tile=(2, 2),
               sem=("plaster", "base", "stone"))
    B.material("plinth", (186, 188, 186), texture=tx.grain((186, 188, 186), low=0.05, fine=0.03, seed=15), tile=(2, 2),
               sem=("plaster", "base", "stone"))
    B.material("frieze", (206, 201, 190), texture=frieze((206, 201, 190)), uv="tile_u", tile=(0.8, 1), sem=("plaster", "base", "stone"))
    B.material("tiles", (172, 112, 86), texture=roof_tiles(), tile=(1.4, 1.4), rough=0.85, sem=("roof", "base", "concrete"))
    B.material("tiles_e", (172, 112, 86), texture=_rot(roof_tiles()),
               tile=(1.4, 1.4), rough=0.85, sem=("roof", "base", "concrete"))
    B.material("shutter", (198, 196, 190), rough=0.7, texture=tx.blind((198, 196, 190), slats=26), uv="fit",
               sem=("blind", "object", "wood"))
    B.material("shutter_br", (116, 78, 58), rough=0.7, texture=tx.blind((116, 78, 58), slats=26), uv="fit",
               sem=("blind", "object", "wood"))
    B.material("glass", (46, 56, 70), rough=0.12, metal=0.4, texture=tx.glass_dark(), uv="fit")
    B.material("glass_curtain", (90, 100, 115), rough=0.2, metal=0.2, texture=tx.glass_curtain(), uv="fit")
    B.material("shop_glass", (52, 64, 74), rough=0.1, metal=0.4, texture=tx.shop_glass(), uv="tile_u", tile=(2.6, 1))
    B.material("frame", (212, 210, 202), rough=0.6, sem=("other", "object", "wood"))
    B.material("grille", (206, 204, 198), rough=0.5, metal=0.5, texture=grille(), uv="fit", sem=("ironwork", "object", "metal"))
    B.material("railing", (36, 36, 38), rough=0.5, metal=0.6, texture=railing(), uv="tile_u", tile=(1.0, 1),
               sem=("ironwork", "object", "metal"))
    B.material("door_arch", (64, 42, 30), rough=0.7, texture=arched_door(wood=(64, 42, 30)), uv="fit", sem=("door", "object", "wood"))
    B.material("door_brown", (106, 78, 58), rough=0.7, texture=tx.planks((106, 78, 58), boards=8), tile=(1.0, 1.0))
    B.material("door_red", (122, 42, 36), rough=0.7, texture=tx.planks((122, 42, 36), boards=4), tile=(1.0, 1.0),
               sem=("door", "object", "wood"))
    B.material("sign", (232, 232, 226), rough=0.5, sem=("other", "object", "plastic"))
    B.material("pipe", (88, 84, 80), rough=0.5, metal=0.5, sem=("metal", "object", "metal"))
    B.material("dark", (30, 30, 32))


def _rot(im):
    """The same texture turned 90 degrees, height field included (tile rows then run along world x)."""
    out = im.transpose(Image.Transpose.ROTATE_90)
    if "height" in im.info:
        out.info["height"] = np.rot90(im.info["height"])
        out.info["relief"] = im.info["relief"]
    return out


# --- helpers ---------------------------------------------------------------------------------------------------
def frame_box(w: Wall, s0, s1, z0, z1, t=0.13, p=0.04, sill=True, jamb_from=None, head=True):
    """White stone surround of an opening: jambs, a head piece and a projecting sill."""
    zj = z0 if jamb_from is None else jamb_from
    zt = z1 if head else z1
    w.box("stone", s0 - t, s0, zj, zt, -p, 0.0, faces="fLR")
    w.box("stone", s1, s1 + t, zj, zt, -p, 0.0, faces="fLR")
    if head:
        w.box("stone", s0 - t, s1 + t, z1, z1 + t, -p, 0.0, faces="fLRtu")
    if sill:
        w.box("stone", s0 - t - 0.05, s1 + t + 0.05, z0 - 0.08, z0, -p - 0.03, 0.0, faces="fLRtu")


def cornice_over(w: Wall, s0, s1, z, t=0.13):
    """Flat window cornice: a moulded slab 0.18 m high over the surround."""
    w.box("stone", s0 - t - 0.12, s1 + t + 0.12, z + 0.18, z + 0.36, -0.15, 0.0, faces="fLRtu")


def pediment(w: Wall, s0, s1, z, t=0.13, rise=0.42):
    """Triangular pediment over a window: base slab and a triangle 0.14 m proud."""
    a0, a1 = s0 - t - 0.12, s1 + t + 0.12
    zb, zt = z + 0.16, z + 0.28
    w.box("stone", a0, a1, zb, zt, -0.15, 0.0, faces="fLRtu")
    B = w.b
    am, d = 0.5 * (a0 + a1), -0.14
    up = np.array([0, 0, 1.0])
    B.poly3_out("stone", [w.pt(a0, zt, d), w.pt(a1, zt, d), w.pt(am, zt + rise, d)], w.n)
    for p, q in ((a0, am), (am, a1)):
        zp, zq = (zt, zt + rise) if p == a0 else (zt + rise, zt)
        quad = [w.pt(p, zp, d), w.pt(q, zq, d), w.pt(q, zq, 0.0), w.pt(p, zp, 0.0)]
        slope_out = up * 1.0 + (-w.d if p == a0 else w.d) * (rise / (0.5 * (a1 - a0)))
        B.poly3_out("stone", quad, slope_out)


def quoins(w: Wall, corner, ranges, long_=0.75, short=0.45, course=0.48, joint=0.025, p=0.04, ext=0.0, side_faces=True):
    """Rusticated corner blocks, alternately long and short, from the corner at s = corner (0 or w.length).
    ext: the blocks reach this far past the corner (to cover the other wall's blocks); side_faces False drops
    the face at the corner (it lies inside the other wall's blocks)."""
    k = 0
    for z0, z1 in ranges:
        z = z0
        while z + 0.2 < z1:
            zt = min(z + course, z1)
            wd = long_ if k % 2 == 0 else short
            if corner == 0:
                s0, s1, f = -ext, wd, ("fRtu" if not side_faces else "fLRtu")
            else:
                s0, s1, f = corner - wd, corner + ext, ("fLtu" if not side_faces else "fLRtu")
            w.box("stone", s0, s1, z, zt - joint, -p, 0.0, faces=f)
            z = zt
            k += 1


def opening(w: Wall, s0, s1, z0, z1, kind, panes=2, reveal=0.2, frame=0.04):
    w.window(s0, s1, z0, z1, kind=kind, reveal=reveal, panes=panes, frame=frame)


def plinth_segments(w: Wall, cuts, z1=PLINTH, p=0.06):
    """Plinth slab 6 cm proud from G to z1 along the wall, interrupted at doors (cuts = [(s0, s1), ...])."""
    edges = [0.0] + [x for c in sorted(cuts) for x in c] + [w.length]
    for s0, s1 in zip(edges[::2], edges[1::2]):
        if s1 - s0 > 0.01:
            w.box("plinth", s0, s1, G, z1, -p, 0.0, faces="ftLR")


def sloped_wall(B: Builder, mat, pts_abz, out_ab):
    """Vertical polygon from (a, b, z) points, front looking along out_ab (a direction in the frame)."""
    P = B.W(np.asarray(pts_abz, float))
    o = B.W([out_ab[0], out_ab[1], 0.0]) - B.W([0.0, 0.0, 0.0])
    if len(P) <= 4:
        B.poly3_out(mat, P, o)
    else:  # convex polygon: fan of triangles (poly3 winds larger polygons by their projection)
        for k in range(1, len(P) - 1):
            B.poly3_out(mat, [P[0], P[k], P[k + 1]], o)


def plane_roof(B: Builder, mat, poly_ab, zfun):
    """Roof face over a polygon (a, b) with heights from zfun(a, b), facing up."""
    pts = [(a, b, zfun(a, b)) for a, b in poly_ab]
    B.poly3_out(mat, B.W(np.asarray(pts, float)), [0, 0, 1.0])


def pipe(w: Wall, s, z0, z1):
    w.box("pipe", s - 0.05, s + 0.05, z0, z1, -0.17, -0.07, faces="fLR")


# --- the palazzo -----------------------------------------------------------------------------------------------
QR = [(PLINTH + 0.01, SC0), (SC1 + 0.01, SB0), (SB1 + 0.01, FR0)]   # quoin runs between the bands


def palazzo(B: Builder):
    # ---------------- south face (S sheet), s = a - 7.45 ----------------
    s = Wall(B, (P_A0, S_B), (E_A, S_B), "S", mat="render")
    s.check_outward((11.0, 10.0))
    L = s.length
    cols = [(2.05, 3.15), (5.4, 6.5)]
    for s0, s1 in cols:
        opening(s, s0, s1, *F2, "shutter")
        frame_box(s, s0, s1, *F2, sill=False)
        opening(s, s0, s1, *F1, "shutter")
        frame_box(s, s0, s1, *F1)
        cornice_over(s, s0, s1, F1[1])
        s.box("render", s0 - 0.05, s1 + 0.05, 17.45, 17.98, -0.025, 0.0, faces="fLRtu")   # apron under the sill
    opening(s, 2.25, 3.2, *GF, "glass", panes=2)
    s.rect("grille", 2.25, 3.2, *GF, 0.07)
    frame_box(s, 2.25, 3.2, *GF, t=0.16, sill=False, jamb_from=PLINTH)
    opening(s, 5.25, 6.62, GROUND + 0.05, 15.4, "shop_glass", panes=2, reveal=0.25)        # pharmacy door
    frame_box(s, 5.25, 6.62, GROUND + 0.05, 15.4, t=0.16, sill=False, jamb_from=PLINTH)
    s.box("sign", 4.95, 6.92, 15.62, 16.22, -0.38, 0.0, faces="fLRtu")                   # pharmacy sign box
    plinth_segments(s, [(5.09, 6.78)])
    s.box("stone", 0.0, L + 0.08, SC0, SC1, -0.08, 0.0, faces="fLRtu")                  # string course
    s.box("stone", 0.0, L + 0.05, SB0, SB1, -0.05, 0.0, faces="fLRtu")                  # sill band
    quoins(s, 0, QR)
    quoins(s, L, QR, ext=0.04)
    pipe(s, 4.2, G, CO0)
    s.panel("render", 0, L, PLINTH, FR0)
    s.rect("frieze", 0, L, FR0, CO0, 0.0)
    s.box("stone", 0.0, L + CO_D, CO0, EAVE, -CO_D, 0.0, faces="fLRtu")                 # cornice, round the corner

    # ---------------- east face (E sheet), s = 21.0 - b ----------------
    e = Wall(B, (E_A, S_B), (E_A, N_B), "E", mat="render")
    e.check_outward((8.0, 10.0))
    L = e.length
    side = [(1.6, 2.65), (4.2, 5.2), (15.9, 16.8), (18.2, 19.2)]
    centre = [(7.5, 8.55), (10.15, 11.2), (12.8, 13.85)]
    for s0, s1 in side + centre:
        opening(e, s0, s1, *F2, "shutter")
        frame_box(e, s0, s1, *F2, sill=False)
    for s0, s1 in side:
        opening(e, s0, s1, *F1, "shutter")
        frame_box(e, s0, s1, *F1)
        cornice_over(e, s0, s1, F1[1])
        e.box("render", s0 - 0.05, s1 + 0.05, 17.45, 17.98, -0.025, 0.0, faces="fLRtu")
    BAL = (7.1, 14.25, 17.3, 17.75)
    for s0, s1 in centre:
        if s0 == 10.15:   # balcony door (INFERRED: its foot is behind the banner)
            opening(e, s0, s1, BAL[3], F1[1], "shutter")
            frame_box(e, s0, s1, BAL[3], F1[1], sill=False)
        else:
            opening(e, s0, s1, *F1, "shutter")
            frame_box(e, s0, s1, *F1)
        pediment(e, s0, s1, F1[1])
    # balcony: stone slab on consoles, wrought-iron railing on three sides
    e.box("stone", BAL[0], BAL[1], BAL[2], BAL[3], -1.0, 0.0, faces="fLRtu")
    for c in np.linspace(BAL[0] + 0.35, BAL[1] - 0.35, 7):
        e.box("stone", c - 0.1, c + 0.1, 17.0, BAL[2], -0.6, 0.0, faces="fLRu")
        e.box("stone", c - 0.09, c + 0.09, 16.55, 17.0, -0.3, 0.0, faces="fLRu")
    e.rect("railing", BAL[0] + 0.03, BAL[1] - 0.03, BAL[3], BAL[3] + 1.0, -0.97)
    e.side("railing", BAL[0] + 0.03, -0.97, -0.0, BAL[3], BAL[3] + 1.0, face=-1)
    e.side("railing", BAL[1] - 0.03, -0.97, -0.0, BAL[3], BAL[3] + 1.0, face=1)
    # ground floor: barred windows, the arched double door, the panelled door
    for s0, s1 in [(1.7, 2.65), (4.2, 5.1), (7.3, 8.15), (13.0, 13.9), (15.8, 16.7)]:
        opening(e, s0, s1, *GF, "glass", panes=2)
        e.rect("grille", s0, s1, *GF, 0.07)
        frame_box(e, s0, s1, *GF, t=0.16, sill=False, jamb_from=PLINTH)
    # arched door: on a seam of the E sheet (9.3-10.2 in one panorama, 10.5-11.95 in the other); centred between
    # the two readings, 0.25 m right of the window column above as the more complete view shows it
    opening(e, 10.2, 11.65, GROUND + 0.05, 16.25, "door_arch", panes=1, reveal=0.3, frame=0.03)
    frame_box(e, 10.2, 11.65, GROUND + 0.05, 16.25, t=0.2, sill=False, jamb_from=PLINTH)
    opening(e, 17.9, 18.9, GROUND + 0.05, 15.6, "door_brown", panes=2, reveal=0.25, frame=0.03)
    frame_box(e, 17.9, 18.9, GROUND + 0.05, 15.6, t=0.16, sill=False, jamb_from=PLINTH)
    cornice_over(e, 17.9, 18.9, 15.6, t=0.16)
    plinth_segments(e, [(10.0, 11.85), (17.74, 19.06)])
    e.box("stone", 0.0, L, SC0, SC1, -0.08, 0.0, faces="Rftu")
    e.box("stone", 0.0, L, SB0, SB1, -0.05, 0.0, faces="Rftu")
    quoins(e, 0, QR, side_faces=False)
    quoins(e, L, QR)
    for sp in (6.45, 14.6):   # plain pilaster strips at the edges of the central bay
        e.box("stone", sp, sp + 0.3, PLINTH, FR0, -0.03, 0.0, faces="fLR")
        pipe(e, sp + 0.15, G, CO0)
    e.panel("render", 0, L, PLINTH, FR0)
    e.rect("frieze", 0, L, FR0, CO0, 0.0)
    e.box("stone", 0.0, L, CO0, EAVE, -CO_D, 0.0, faces="fRtu")
    # attic over the central bay (b 6.4-14.3): three shuttered windows over the window columns below
    sa0, sa1 = S_B - AT_B1, S_B - AT_B0
    for s0, s1 in centre:
        opening(e, s0, s1, *AT, "shutter")
        frame_box(e, s0, s1, *AT, t=0.1, sill=True)
    e.panel("render", sa0, sa1, EAVE, AT_TOP)

    # ---------------- north face over the neighbour (INFERRED) ----------------
    n = Wall(B, (E_A, N_B), (P_AW, N_B), "N palazzo", mat="render")
    n.panel("render", 0, n.length, 23.4, CO0)
    n.box("stone", -CO_D, n.length, CO0, EAVE, -CO_D, 0.0, faces="fLRtu")

    # ---------------- west walls over the lower house and the rear wing ----------------
    # front part (a 7.45, b 14.3-21.0): up to the front roof slope
    zf = lambda b: EAVE + SLOPE * (S_B + CO_D - b)
    sloped_wall(B, "render", [(P_A0, AT_B1, 23.3), (P_A0, S_B, 23.3), (P_A0, S_B, zf(S_B)), (P_A0, AT_B1, zf(AT_B1))], (-1, 0))
    # rear part and attic gable (a 6.3, b 0.3-14.3): rear slope, then the attic's gable (INFERRED)
    zr = lambda b: EAVE + SLOPE * (b - (N_B - CO_D))
    zan = lambda b: AT_CO + AT_SLOPE * (b - (AT_B0 - 0.3))
    ridge_b = 0.5 * (AT_B0 + AT_B1)
    zridge = zan(ridge_b)
    sloped_wall(B, "render_back", [(P_AW, N_B, 23.3), (P_AW, AT_B0, 23.3), (P_AW, AT_B0, zr(AT_B0)), (P_AW, N_B, zr(N_B))], (-1, 0))
    sloped_wall(B, "render_back", [(P_AW, AT_B0, 23.3), (P_AW, AT_B1, 23.3), (P_AW, AT_B1, zan(AT_B0)),
                                   (P_AW, ridge_b, zridge), (P_AW, AT_B0, zan(AT_B0))], (-1, 0))
    # attic side walls above the lean-to roofs (they start under the roof surfaces)
    Wall(B, (E_A, AT_B0), (P_AW, AT_B0), "attic north").panel("render", 0, E_A - P_AW, 24.9, AT_TOP)
    Wall(B, (P_AW, AT_B1), (E_A, AT_B1), "attic south").panel("render", 0, E_A - P_AW, 24.9, AT_TOP)

    # ---------------- roofs ----------------
    ze = lambda a: EAVE + SLOPE * (E_A + CO_D - a)
    fo, eo, no = S_B + CO_D, E_A + CO_D, N_B - CO_D
    hip_f = eo - (fo - AT_B1)      # where the front hip meets the attic wall
    hip_r = eo - (AT_B0 - no)
    plane_roof(B, "tiles", [(P_A0, fo), (eo, fo), (hip_f, AT_B1), (P_A0, AT_B1)], lambda a, b: zf(b))
    plane_roof(B, "tiles_e", [(eo, fo), (eo, AT_B1), (hip_f, AT_B1)], lambda a, b: ze(a))
    plane_roof(B, "tiles", [(P_AW, no), (P_AW, AT_B0), (hip_r, AT_B0), (eo, no)], lambda a, b: zr(b))
    plane_roof(B, "tiles_e", [(eo, no), (hip_r, AT_B0), (eo, AT_B0)], lambda a, b: ze(a))
    # attic cornice and hipped roof (gable to the west)
    ao0, ao1, ae = AT_B0 - 0.3, AT_B1 + 0.3, E_A + 0.3
    # attic cornice on its three free sides; tops lie under the roof, the west end is the gable
    e.box("stone", S_B - ao1, S_B - ao0, AT_TOP, AT_CO, -0.3, 0.0, faces="fLRu")
    Wall(B, (E_A, AT_B0), (P_AW, AT_B0), "attic cornice n").box("stone", 0.0, E_A - P_AW, AT_TOP, AT_CO, -0.3, 0.0, faces="fRu")
    Wall(B, (P_AW, AT_B1), (E_A, AT_B1), "attic cornice s").box("stone", 0.0, E_A - P_AW, AT_TOP, AT_CO, -0.3, 0.0, faces="fLu")
    zas = lambda b: AT_CO + AT_SLOPE * (ao1 - b)
    zae = lambda a: AT_CO + AT_SLOPE * (ae - a)
    ra = ae - (ridge_b - ao0)
    plane_roof(B, "tiles", [(P_AW, ao0), (P_AW, ridge_b), (ra, ridge_b), (ae, ao0)], lambda a, b: zan(b))
    plane_roof(B, "tiles", [(P_AW, ao1), (ae, ao1), (ra, ridge_b), (P_AW, ridge_b)], lambda a, b: zas(b))
    plane_roof(B, "tiles_e", [(ae, ao0), (ra, ridge_b), (ae, ao1)], lambda a, b: zae(a))


# --- the lower house -------------------------------------------------------------------------------------------
def lower_house(B: Builder):
    w = Wall(B, (LH_A0, S_B), (LH_A1, S_B), "S", mat="render_lh")   # same plane as the palazzo's S wall
    w.check_outward((4.0, 10.0))
    L = w.length
    for key in ("f2", "f1"):
        z0, z1 = LH_F[key]
        for s0, s1 in [(0.95, 1.8), (4.6, 5.45)]:
            opening(w, s0, s1, z0, z1, "glass_curtain" if key == "f1" else "glass", panes=2, reveal=0.18)
            frame_box(w, s0, s1, z0, z1, t=0.1)
            for a0, a1 in ((s0 - 0.1 - 0.4, s0 - 0.1), (s1 + 0.1, s1 + 0.5)):   # shutters folded open
                w.rect("shutter_br", max(a0, 0.02), min(a1, L - 0.02), z0, z1 + 0.05, -0.03, face=1)
            if key == "f1":
                w.box("stone", s0 - 0.22, s1 + 0.22, z1 + 0.18, z1 + 0.32, -0.1, 0.0, faces="fLRtu")
    for s0, s1 in [(2.9, 3.7), (4.83, 5.58)]:
        opening(w, s0, s1, *LH_F["gf"], "glass_curtain", panes=2, reveal=0.18)
        frame_box(w, s0, s1, *LH_F["gf"], t=0.12)
    opening(w, 1.1, 1.95, GROUND + 0.05, 15.4, "door_red", panes=1, reveal=0.2, frame=0.03)
    frame_box(w, 1.1, 1.95, GROUND + 0.05, 15.4, t=0.12, sill=False)
    w.box("stone", 0.0, L, 17.1, 17.32, -0.05, 0.0, faces="fLtu")      # band over the ground floor
    w.box("stone", 0.0, L, 23.15, 23.45, -0.08, 0.0, faces="fLtu")     # eave moulding
    w.panel("render_lh", 0, L, G, 23.15)
    # eave: soffit and fascia under the roof overhang
    w.hquad("render_lh", 0.0, L, -0.5, -0.08, 23.45, face=-1)
    w.rect("stone", 0.0, L, 23.45, LH_EAVE, -0.5, face=1)
    # west wall above nothing that a panorama sees (INFERRED, mostly against the pink neighbour)
    sloped_wall(B, "render_lh", [(LH_A0, AT_B1, G), (LH_A0, S_B, G), (LH_A0, S_B, LH_EAVE), (LH_A0, AT_B1, LH_EAVE)], (-1, 0))
    # hipped roof: front plane from the fascia, side planes from the side walls
    fo = S_B + 0.5
    am = 0.5 * (LH_A0 + LH_A1)
    p = 0.4
    zf = lambda a, b: LH_EAVE + p * (fo - b)
    zw = lambda a, b: LH_EAVE + p * (a - LH_A0)
    zee = lambda a, b: LH_EAVE + p * (LH_A1 - a)
    hb = fo - (am - LH_A0)
    plane_roof(B, "tiles", [(LH_A0, fo), (LH_A1, fo), (am, hb)], zf)
    plane_roof(B, "tiles_e", [(LH_A0, fo), (am, hb), (am, AT_B1), (LH_A0, AT_B1)], zw)
    plane_roof(B, "tiles_e", [(LH_A1, fo), (LH_A1, AT_B1), (am, AT_B1), (am, hb)], zee)
    # roof-top room (lidar 25.2-25.5 at a 2.6-5.6), just behind the eave gutter (its front wall and window show above
    # the eave in the street photos): one shuttered window to the square
    r0, r1, rb0, rb1 = 2.6, 5.6, AT_B1, 20.8
    RZ = 25.15   # room eaves; ridge 25.15 + 0.25 * 1.8 = 25.6 (lidar 25.5)
    rf = Wall(B, (r0, rb1), (r1, rb1), "LH room", mat="render_lh")
    opening(rf, 1.15, 1.85, 24.05, 24.95, "glass", panes=2, reveal=0.12)
    frame_box(rf, 1.15, 1.85, 24.05, 24.95, t=0.08)
    rf.rect("shutter_br", 0.73, 1.07, 24.05, 25.0, -0.03, face=1)
    rf.rect("shutter_br", 1.93, 2.27, 24.05, 25.0, -0.03, face=1)
    rf.panel("render_lh", 0, r1 - r0, 23.7, RZ)
    Wall(B, (r1, rb1), (r1, rb0), "LH room east").panel("render_lh", 0, rb1 - rb0, 23.7, RZ)
    Wall(B, (r0, rb0), (r0, rb1), "LH room west").panel("render_lh", 0, rb1 - rb0, 23.7, RZ)
    ro0, ro1, rbo = r0 - 0.3, r1 + 0.3, rb1 + 0.3
    q = 0.25
    rm = 0.5 * (ro0 + ro1)
    rhb = rbo - (rm - ro0)
    plane_roof(B, "tiles", [(ro0, rbo), (ro1, rbo), (rm, rhb)], lambda a, b: RZ + q * (rbo - b))
    plane_roof(B, "tiles_e", [(ro0, rbo), (rm, rhb), (rm, rb0), (ro0, rb0)], lambda a, b: RZ + q * (a - ro0))
    plane_roof(B, "tiles_e", [(ro1, rbo), (ro1, rb0), (rm, rb0), (rm, rhb)], lambda a, b: RZ + q * (ro1 - a))
    for (a0, a1) in ((ro0, r0), (r1, ro1)):   # soffits of the side overhangs
        B.flat("render_lh", [(a0, rb0), (a1, rb0), (a1, rbo), (a0, rbo)], RZ, up=False)
    B.flat("render_lh", [(r0, rb1), (r1, rb1), (r1, rbo), (r0, rbo)], RZ, up=False)


# --- the rear wing (INFERRED faces, lidar roofs) -------------------------------------------------------------------
def rear_wing(B: Builder):
    za = lambda a, b: 23.8 + 0.22 * (a - 0.1)
    zb = lambda a, b: 22.5 + 0.27 * (a - 0.1)
    zc = lambda a, b: 24.4 + 0.30 * (b - 8.8)
    W0, W1, W2, W3 = (0.07, N_B), (0.2, 4.2), (0.42, 8.8), (0.79, AT_B1)
    plane_roof(B, "tiles_e", [W0, (P_AW, N_B), (P_AW, 4.2), W1], za)
    plane_roof(B, "tiles_e", [W1, (P_AW, 4.2), (P_AW, 8.8), W2], zb)
    plane_roof(B, "tiles", [W2, (P_AW, 8.8), (P_AW, AT_B1), W3], zc)
    # steps between the sheds
    sloped_wall(B, "render_back", [(W1[0], 4.2, zb(W1[0], 0)), (P_AW, 4.2, zb(P_AW, 0)), (P_AW, 4.2, za(P_AW, 0)),
                                   (W1[0], 4.2, za(W1[0], 0))], (0, 1))
    sloped_wall(B, "render_back", [(W2[0], 8.8, zb(W2[0], 0)), (P_AW, 8.8, zb(P_AW, 0)), (P_AW, 8.8, 24.4),
                                   (W2[0], 8.8, 24.4)], (0, -1))
    # walls: west over the courtyard and the neighbours, north over the neighbour, south over the lower house
    sloped_wall(B, "render_back", [(W0[0], N_B, 12.9), (W1[0], 4.2, 12.9), (W1[0], 4.2, za(W1[0], 0)), (W0[0], N_B, za(W0[0], 0))], (-1, 0))
    sloped_wall(B, "render_back", [(W1[0], 4.2, 12.9), (W2[0], 8.8, 12.9), (W2[0], 8.8, zb(W2[0], 0)), (W1[0], 4.2, zb(W1[0], 0))], (-1, 0))
    sloped_wall(B, "render_back", [(W2[0], 8.8, 18.3), (W3[0], AT_B1, 18.3), (W3[0], AT_B1, zc(0, AT_B1)), (W2[0], 8.8, 24.4)], (-1, 0))
    sloped_wall(B, "render_back", [(W0[0], N_B, 23.3), (P_AW, N_B, 23.3), (P_AW, N_B, za(P_AW, 0)), (W0[0], N_B, za(W0[0], 0))], (0, -1))
    sloped_wall(B, "render_back", [(W3[0], AT_B1, 23.3), (P_AW, AT_B1, 23.3), (P_AW, AT_B1, zc(0, AT_B1)), (W3[0], AT_B1, zc(0, AT_B1))], (0, 1))


def build() -> Builder:
    B = Builder(FRAME)
    materials(B)
    palazzo(B)
    lower_house(B)
    rear_wing(B)
    return B


if __name__ == "__main__":
    from tools.build import main

    main(["b100200000100014667"])
