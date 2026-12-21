"""Building 100200000100013834 (Koper, Titov trg): the campanile (city tower) next to the cathedral.

A square stone bell tower, about 7.6 m wide and 53 m high, from the lidar and the facade sheets:
  - a battered shaft of brown-grey sandstone ashlar in three stages, each set back a few centimetres behind the
    one below and divided by thin stone string courses (20.35, 29.0, 39.1); narrow slit windows in a central
    column on every face plus small slits near the corners; a square window on the north face, the door with a
    white stone frame on the west face and the large clock on the west face (stage 3),
  - the belfry stage (39.1 to 48.3): four round-arched openings on every face with white stone sills, a small
    stone console under the west openings, an arched corbel frieze and a white stone cornice carrying the
    terrace at 49.1 (lidar), with a stone balustrade (top 50.3, lidar),
  - a white octagonal lantern (49.1 to 54.3) with blind arches and an arched frieze under its cornice,
  - an octagonal stone spire to 65.5 (lidar) with an iron cross / weather vane to 67.6 (lidar).

Coordinates: building frame (a, b, z); a runs west along the south face (a = 0 near the east face), b north,
z absolute height as the lidar. Wall lines per stage are lidar medians (tools.probe; the shaft narrows about
0.35 m per side from the ground to the belfry on the south, north and west faces; the east face stays vertical).
Heights of the terrace, balustrade, lantern cornice, spire tip and cross are lidar; string courses, belfry
openings, slits, door and clock were read off the sheets (out/<name>/sheets/*_grid*.jpg) and checked with
tools.check and by blending the street renders over the photos (they register within a few centimetres on W, S).

Panoramas: the 18 COLMAP-registered panoramas of the job with the job's own poses (AREA_POSES = False: the area
pose file's ground-fitted poses for these panoramas miss the tower by 2-5 m), every camera centre lowered by
POSE_DZ = 1.0 m (POSES): with the job's heights the tower foot, the door and the terrace all read about 1 m high
against the lidar. The 22 unregistered panoramas were left out (neither Google's pose nor the area ground fit
lines up with the tower). The registered views are 2013-2014 captures plus one 2024 view (NkO0JcB, from the
south-east), which shows the same tower; nothing was found where old and new photos disagree.

Build:  uv run python -m tools.build b100200000100013834   (see .claude/skills/build-building/SKILL.md)
"""
from __future__ import annotations

import io
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from models import campanile_stone
from p3d import textures as tx
from p3d.frame import Frame
from p3d.kit import Builder, Wall

JOB = "100200000100013834"
ID = "100200000100013834"
INFERRED = [
    "Wear on the projecting stone mouldings, sill, arches and upper corners is inferred.",
    "Individual sandstone courses, pits, chips and depth of mortar are visual estimates.",
    "east face below the neighbouring roof (b > 3, z < 29): hidden by the adjoining building, plain ashlar",
    "east face belfry openings and frieze copied from the other faces (only seen obliquely)",
    "lowest stage below 18 m on the south and east faces: plain ashlar, no openings seen",
    "lantern faces towards the south-east and east (blind arches repeated from the visible faces)",
    "baluster count and spacing (read roughly from distant views)",
]
# the area pose file's ground-fitted poses are 2-5 m off on this tower; the job's COLMAP poses fit it (p3d.data.Job)
AREA_POSES = False
# the job's camera centres sit about 1 m too high against the lidar (tower foot, door and terrace in the sheets)
POSE_DZ = -1.0


def _poses():
    """The job's refined poses with every camera centre POSE_DZ lower (p3d.data.Job POSES override)."""
    import json
    from pathlib import Path

    al = json.loads((Path(__file__).resolve().parents[1] / JOB / "alignment.json").read_text())["refined_poses"]
    return {pid: {"centre": [p["centre"][0], p["centre"][1], p["centre"][2] + POSE_DZ], "cam_from_world": p["cam_from_world"]}
            for pid, p in al.items()}


POSES = _poses()
# a along the south face from its east end westwards, b northwards into the building
FRAME = Frame([4.59, 0.15], [-0.99785, 0.06541])

SHEETS = {
    "S": {"left": (7.55, -0.6), "right": (-0.1, -0.6), "z1": 66.0},
    "E": {"left": (-0.1, -0.6), "right": (-0.1, 7.05), "z1": 66.0},
    "N": {"left": (-0.1, 7.05), "right": (7.55, 7.05), "z1": 66.0},
    "W": {"left": (7.55, 7.05), "right": (7.55, -0.6), "z1": 66.0},
}
SWATCHES = {
    "ashlar": [("S", 1.0, 6.0, 35.0, 39.0), ("E", 0.5, 2.5, 33.0, 38.0), ("W", 1.5, 3.0, 21.0, 24.0)],
    "stone_white": [("N", 0.6, 1.8, 54.2, 55.2), ("N", 2.6, 3.4, 53.8, 54.6)],
    "spire": [("N", 1.2, 2.4, 58.0, 60.0)],
}
SHOTS = [
    {"name": "top_nw", "eye": (30.0, 24.0, 40.0), "target": (3.7, 3.3, 52.0), "fov_deg": 40},
    {"name": "belfry_s", "eye": (3.7, -25.0, 45.0), "target": (3.7, 3.3, 47.0), "fov_deg": 35},
    {"name": "base_w", "eye": (25.0, 3.0, 14.0), "target": (5.0, 3.3, 20.0), "fov_deg": 60},
]

# --- levels -------------------------------------------------------------------------------------------------
GROUND = 11.86                    # lowest ground next to the walls (lidar: S 11.94, E 11.86, W 12.13, N 12.24)
G = GROUND - 0.3
BANDS = (20.35, 29.0, 39.1)       # string courses (top), from the sheets corrected with zc()
BELFRY_TOP = 48.3                 # underside of the cornice
TERRACE = 49.1                    # lidar
RAIL_TOP = 50.3                   # lidar
LANT_TOP = 54.3                   # top of the lantern cornice (lidar ring at 54.3)
SPIRE_TIP = 65.5                  # lidar
CROSS_TOP = 67.6                  # lidar
CA, CB = 3.66, 3.31               # axis of lantern and spire (lidar)

# per stage: z0, z1 and the wall lines (lidar medians): b of the south face, b north, a east, a west
STAGES = [
    (G, BANDS[0], -0.72, 7.28, -0.07, 7.80),
    (BANDS[0], BANDS[1], -0.65, 7.16, -0.07, 7.63),
    (BANDS[1], BANDS[2], -0.54, 7.05, -0.07, 7.50),
    (BANDS[2], BELFRY_TOP, -0.38, 6.93, -0.05, 7.39),
]
CORNICE = (-0.53, 7.08, -0.20, 7.54)  # lidar at 49.5


def zc(z_sheet):
    """Slit heights as first read on the uncorrected sheets -> true height (offset found with tools.check on the
    sheets made with POSE_DZ, which agree with the lidar at the foot and the balustrade within 0.3 m)."""
    return z_sheet - (1.2 - 0.5 * (z_sheet - 13.3) / 37.7) - 0.5


# --- generated textures -------------------------------------------------------------------------------------
def arch_frieze(base=(212, 206, 192), w=128, h=96, seed=4):
    """One bay of a corbel-arch frieze (a small round arch on corbels), used with tile_u 0.5 m."""
    a = np.ones((h, w, 3)) * np.asarray(base, float)
    hh = np.ones((h, w)) * 0.8
    yy, xx = np.mgrid[0:h, 0:w]
    cx, cy, r = w / 2, h * 0.55, w * 0.38
    inside = (((xx - cx) ** 2 + (yy - cy) ** 2 < r * r) & (yy > h * 0.2)) | ((np.abs(xx - cx) < r) & (yy >= cy) & (yy < h * 0.85))
    a[inside] *= 0.72
    hh[inside] = 0.2
    ring = (np.abs(np.hypot(xx - cx, yy - cy) - r) < 3) & (yy < cy)
    a[ring] *= 0.85
    a[int(h * 0.88):] *= 0.9
    a *= (1 + 0.04 * tx._periodic_noise(max(w, h), 1.2, seed)[:h, :w])[..., None]
    hh = np.asarray(Image.fromarray((hh * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2)), float) / 255
    return tx._img(a, relief=0.05, height=hh)


def clock_dial(n=512):
    """White dial with a dark ring, hour marks and hands (generated)."""
    im = Image.new("RGB", (n, n), (226, 224, 216))
    d = ImageDraw.Draw(im)
    c = n / 2
    d.ellipse([4, 4, n - 4, n - 4], outline=(60, 58, 56), width=10)
    d.ellipse([n * 0.12, n * 0.12, n * 0.88, n * 0.88], outline=(70, 68, 64), width=3)
    for k in range(12):
        t = math.radians(k * 30)
        for dt in ((-0.035, 0.0, 0.035) if k % 3 == 0 else (-0.02, 0.02)):
            x0, y0 = c + math.sin(t + dt) * n * 0.36, c - math.cos(t + dt) * n * 0.36
            x1, y1 = c + math.sin(t + dt) * n * 0.44, c - math.cos(t + dt) * n * 0.44
            d.line([x0, y0, x1, y1], fill=(40, 38, 36), width=4)
        num = ("XII", "I", "II", "III", "IIII", "V", "VI", "VII", "VIII", "IX", "X", "XI")[k]
        xn, yn = c + math.sin(t) * n * 0.29, c - math.cos(t) * n * 0.29
        d.text((xn, yn), num, fill=(36, 34, 32), anchor="mm", font_size=34)
    d.line([c, c, c + n * 0.03, c - n * 0.33], fill=(30, 30, 30), width=9)
    d.line([c, c, c + n * 0.20, c + n * 0.06], fill=(30, 30, 30), width=12)
    d.ellipse([c - 12, c - 12, c + 12, c + 12], fill=(30, 30, 30))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=90)
    buf.seek(0)
    out = Image.open(buf)
    out.load()
    return out


def materials(B: Builder):
    # daylight colours from tools.colour on sunlit patches (S, E sheets) and shade-corrected ones (W, N)
    campanile_stone.materials(B)
    white = B.materials["stone_white"]["rgb"]
    B.material("frieze", white, texture=arch_frieze(white), uv="tile_u", tile=(0.5, 1), sem=("plaster", "base", "stone"))
    spire = (140, 138, 126)  # weathered grey stone, darker than the lantern
    B.material("spire", spire, texture=tx.grain(spire, low=0.05, fine=0.03, seed=43), tile=(2.0, 2.0), sem=("roof", "base", "stone"))
    B.material("dark", (26, 24, 22), sem=("other", "object", "stone"))
    B.material("door_brown", (92, 62, 44), rough=0.7, texture=tx.planks((92, 62, 44), boards=8), tile=(1.0, 1.0))
    B.material("clock", (226, 224, 216), rough=0.5, texture=clock_dial(), uv="fit", sem=("other", "object", "metal"))
    B.material("iron", (44, 44, 46), rough=0.5, metal=0.6, sem=("metal", "object", "metal"))
    B.material("frame", (44, 47, 52), rough=0.6)


# --- helpers ------------------------------------------------------------------------------------------------
def square(bS, bN, aE, aW):
    return [(aE, bS), (aW, bS), (aW, bN), (aE, bN)]


def octagon(apothem, ca=CA, cb=CB):
    r = apothem / math.cos(math.pi / 8)
    return [(ca + r * math.cos(math.pi / 8 + k * math.pi / 4), cb + r * math.sin(math.pi / 8 + k * math.pi / 4)) for k in range(8)]


def faces_of(bS, bN, aE, aW):
    """Wall ends (left, right as seen from outside) of a square stage: S, E, N, W."""
    return {"S": ((aW, bS), (aE, bS)), "E": ((aE, bS), (aE, bN)), "N": ((aE, bN), (aW, bN)), "W": ((aW, bN), (aW, bS))}


def sheet_to_wall(face, s_sheet, left):
    """A position along a sheet (s from the sheet's left end) -> s on a stage wall of the same face."""
    la, lb = left
    sl = SHEETS[face]["left"]
    if face == "S":
        return la - (sl[0] - s_sheet)
    if face == "N":
        return (sl[0] + s_sheet) - la
    if face == "E":
        return (sl[1] + s_sheet) - lb
    return lb - (sl[1] - s_sheet)


def slit(w: Wall, s, z0, z1, width=0.13, depth=0.3):
    s0, s1 = s - width / 2, s + width / 2
    w._opening("window", s0, s1, z0, z1, 0.0)
    campanile_stone.slit(w, s0, s1, z0, z1, depth)
    w.rect("dark", s0, s1, z0, z1, depth)


def arch(w: Wall, s0, s1, z0, zt, depth, reveal_mat, back_mat, fill_mat, nseg=8, register=True):
    """Round-arched opening (or blind niche) s0..s1 from sill z0 to apex zt, `depth` deep."""
    B = w.b
    r = (s1 - s0) / 2
    sc, zs = (s0 + s1) / 2, zt - r
    w.holes.append((s0, s1, z0, zt))
    if register:
        w._opening("window", s0, s1, z0, zt, 0.0)
    ts = np.linspace(math.pi, 0, nseg + 1)
    arc = [(sc + r * math.cos(t), zs + r * math.sin(t)) for t in ts]
    half = nseg // 2
    # triangles one by one (poly3 orders polygons of more than four points by their projection, not as given)
    for corner, part in (((s0, zt), arc[: half + 1]), ((s1, zt), arc[half:])):
        for (sa, za), (sb, zb) in zip(part[:-1], part[1:]):
            B.poly3_out(fill_mat, [w.pt(*corner), w.pt(sa, za), w.pt(sb, zb)], w.n)
    w.side(reveal_mat, s0, 0.0, depth, z0, zs, face=1)
    w.side(reveal_mat, s1, 0.0, depth, z0, zs, face=-1)
    w.hquad(reveal_mat, s0, s1, 0.0, depth, z0, face=1)
    for (sa, za), (sb, zb), t in zip(arc[:-1], arc[1:], (ts[:-1] + ts[1:]) / 2):
        inward = -math.cos(t) * w.d - math.sin(t) * np.array([0, 0, 1.0])
        B.poly3_out(reveal_mat, [w.pt(sa, za, 0), w.pt(sb, zb, 0), w.pt(sb, zb, depth), w.pt(sa, za, depth)], inward)
    w.rect(back_mat, s0, s1, z0, zs, depth)
    for (sa, za), (sb, zb) in zip(arc[:-1], arc[1:]):
        B.poly3_out(back_mat, [w.pt(sc, zs, depth), w.pt(sa, za, depth), w.pt(sb, zb, depth)], w.n)


def clock(w: Wall, s, z, radius, n=28):
    """Dial disc 4 cm proud of the wall with a stone rim edge."""
    B = w.b
    pts, uvs = [], []
    for k in range(n):
        t = 2 * math.pi * k / n
        pts.append(w.pt(s + radius * math.cos(t), z + radius * math.sin(t), -0.04))
        uvs.append([0.5 + 0.5 * math.cos(t), 0.5 + 0.5 * math.sin(t)])
    if np.dot(np.cross(pts[1] - pts[0], pts[2] - pts[0]), w.n) < 0:
        pts, uvs = pts[::-1], uvs[::-1]
    B.poly3("clock", np.asarray(pts), uvs)
    for k in range(n):
        t0, t1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        p0 = w.pt(s + radius * math.cos(t0), z + radius * math.sin(t0), 0.0)
        p1 = w.pt(s + radius * math.cos(t1), z + radius * math.sin(t1), 0.0)
        out = math.cos((t0 + t1) / 2) * w.d + math.sin((t0 + t1) / 2) * np.array([0, 0, 1.0])
        B.poly3_out("stone_white", [p0, p1, p1 - 0.04 * w.n, p0 - 0.04 * w.n], out)


# --- slits read off the sheets: face -> (s on the sheet, z bottom, z top in sheet heights) -------------------
SLITS = {
    "S": [(3.2, 21.6, 22.4), (4.3, 28.3, 29.1), (3.2, 36.0, 36.6), (3.35, 38.3, 38.9)]
         + [(s, z, z + 0.4) for s in (1.2, 6.1) for z in (42.7, 37.4, 33.4, 26.7, 24.8, 18.7)],
    "E": [(2.65, 31.9, 32.6), (2.85, 35.8, 36.6), (3.2, 38.0, 38.9), (2.3, 20.0, 21.0)]
         + [(0.55, z, z + 0.4) for z in (42.5, 37.2, 33.2, 27.0, 22.7, 18.9)] + [(5.2, 42.9, 43.3)],
    "N": [(3.75, 31.7, 32.6), (3.7, 35.9, 36.6), (4.0, 38.3, 39.0), (3.4, 28.0, 28.8), (3.4, 24.7, 25.6)]
         + [(s, z, z + 0.4) for s in (1.7, 6.25) for z in (42.8, 37.5, 33.6, 27.2, 23.5, 19.0)],
    "W": [(3.6, 38.4, 39.0), (2.9, 36.0, 36.6), (3.6, 28.0, 28.9), (3.6, 24.6, 25.5), (3.6, 20.3, 21.2)]
         + [(s, z, z + 0.4) for s in (1.1, 6.1) for z in (42.6, 37.6, 33.0, 27.0, 23.0, 19.4)],
}
BELFRY_C = {"S": 3.5, "E": 3.7, "N": 4.2, "W": 3.4}  # centre of the four belfry openings on each sheet


def build() -> Builder:
    B = Builder(FRAME)
    materials(B)

    # ======================================================================================================
    # Shaft: four stages, each a little narrower (lidar), string courses between them
    # ======================================================================================================
    for k, (z0, z1, bS, bN, aE, aW) in enumerate(STAGES):
        perimeter = 2 * (bN - bS + aW - aE)
        offset = 0.0
        for face, (Lp, Rp) in faces_of(bS, bN, aE, aW).items():
            first_vertex = len(B.v["ashlar"])
            w = Wall(B, Lp, Rp, face, mat="ashlar")
            w.check_outward((CA, CB))
            S = lambda s_sheet, face=face, Lp=Lp: sheet_to_wall(face, s_sheet, Lp)
            for s_sh, za, zb in SLITS[face]:
                ta, tb = zc(za), zc(zb)
                if z0 + 0.35 <= ta and tb <= z1 - 0.45:
                    if face == "E" and S(s_sh) > 3.0 and tb < 29.5:
                        continue  # behind the adjoining building
                    slit(w, S(s_sh), ta, tb)
            if k == 0 and face == "W":   # door with a white stone frame (W sheet bottom)
                s0, s1 = sorted((S(2.9), S(3.9)))
                arch(w, s0, s1, GROUND + 0.27, 14.35, 0.35, "stone_white", "door_brown", "stone_white")
                campanile_stone.trim(w, "stone_white", s0 - 0.35, s0, GROUND + 0.25, 14.95, -0.06, 0.0, ends="LR")
                campanile_stone.trim(w, "stone_white", s1, s1 + 0.35, GROUND + 0.25, 14.95, -0.06, 0.0, ends="LR")
                campanile_stone.trim(w, "stone_white", s0 - 0.45, s1 + 0.45, 14.95, 15.25, -0.1, 0.0, ends="LRtu")
            if k == 0 and face == "N":   # square window under the first string course (N sheet)
                s = S(3.36)
                w.window(s - 0.3, s + 0.3, zc(20.2), zc(21.0), kind="dark", reveal=0.4, panes=1, frame=0.0001)
            if k == 2 and face == "W":   # clock (W sheet s 3.34; centre z 33.0 and 3.6 m across from panorama 0ba-RuPJ)
                clock(w, S(3.34), 33.0, 1.78)
            if k == 3:
                c = S(BELFRY_C[face])    # belfry: four round-arched openings with white stone sills
                for off in (-1.65, -0.55, 0.55, 1.65):
                    s0, s1 = c + off - 0.31, c + off + 0.31
                    arch(w, s0, s1, 43.9, 46.25, 0.9, "stone_white", "dark", "ashlar")
                    campanile_stone.trim(w, "stone_white", s0 - 0.04, s1 + 0.04, 43.0, 43.9, -0.03, 0.0, ends="LRt")
                if face == "W":          # stone console under the openings (W sheet, s 2.7-3.9)
                    s0, s1 = sorted((S(2.7), S(3.9)))
                    campanile_stone.trim(w, "stone_white", s0, s1, 40.1, 41.2, -0.45, 0.0, ends="LRtu")
                w.rect("frieze", 0.0, w.length, 47.65, BELFRY_TOP, 0.0)   # corbel-arch frieze under the cornice
            campanile_stone.panel(w, z0, 47.65 if k == 3 else z1, offset, perimeter, first_vertex, street=k == 0)
            offset += w.length
        if k < 3:   # string course: stone band 7 cm proud of the stage below, 0.28 m high, with its underside
            outer = square(bS - 0.07, bN + 0.07, aE - 0.07, aW + 0.07)
            campanile_stone.ledge(B, "stone_band", outer, square(bS, bN, aE, aW), z1 - 0.28, z1)

    # ======================================================================================================
    # Cornice and terrace (lidar 49.1), balustrade (lidar top 50.3)
    # ======================================================================================================
    cS, cN, cE, cW = CORNICE
    outer = square(cS, cN, cE, cW)
    _, _, bS, bN, aE, aW = STAGES[3]
    campanile_stone.ledge(B, "stone_white", outer, square(bS, bN, aE, aW), BELFRY_TOP, TERRACE)
    i = 0.06
    for face, (Lp, Rp) in faces_of(cS + i, cN - i, cE + i, cW - i).items():
        w = Wall(B, Lp, Rp, f"balustrade {face}")
        L = w.length
        # each face draws its plinth, rail and corner pier up to the corner on its right; the left corner belongs to
        # the neighbouring face (no doubled faces at the corners)
        campanile_stone.trim(w, "stone_white", 0.0, L - 0.22, TERRACE, TERRACE + 0.18, 0.0, 0.22, ends="btL")      # plinth
        campanile_stone.trim(w, "stone_white", 0.0, L - 0.25, RAIL_TOP - 0.16, RAIL_TOP, 0.0, 0.25, ends="btuL")   # handrail
        campanile_stone.trim(w, "stone_white", L - 0.34, L, TERRACE + 0.18, RAIL_TOP - 0.16, 0.0, 0.34, ends="bLR")  # corner pier
        campanile_stone.trim(w, "stone_white", L / 2 - 0.17, L / 2 + 0.17, TERRACE + 0.18, RAIL_TOP - 0.16, 0.0, 0.3, ends="bLR")
        for p, q in ((0.34, L / 2 - 0.17), (L / 2 + 0.17, L - 0.34)):                        # balusters
            n = int((q - p) / 0.3)
            pitch = (q - p) / n
            for j in range(n):
                sm = p + (j + 0.5) * pitch
                campanile_stone.trim(w, "stone_white", sm - 0.055, sm + 0.055, TERRACE + 0.18, RAIL_TOP - 0.16, 0.06, 0.17, ends="bLR")

    # ======================================================================================================
    # Lantern: white octagon (apothem 3.05, lidar) with blind arches, arched frieze, cornice
    # ======================================================================================================
    oct_ = octagon(3.05)
    LZ1 = LANT_TOP - 0.35
    for k in range(8):
        p, q = oct_[k], oct_[(k + 1) % 8]
        w = Wall(B, q, p, f"lantern {k}", mat="stone_white")
        w.check_outward((CA, CB))
        L = w.length
        if k % 2 == 1:   # faces on the main axes: one large blind arch
            arch(w, 0.45, L - 0.45, 50.0, 52.95, 0.12, "stone_white", "stone_white", "stone_white", register=False)
        else:            # diagonal faces: two smaller blind arches
            arch(w, 0.3, L / 2 - 0.08, 50.4, 52.5, 0.1, "stone_white", "stone_white", "stone_white", register=False)
            arch(w, L / 2 + 0.08, L - 0.3, 50.4, 52.5, 0.1, "stone_white", "stone_white", "stone_white", register=False)
        w.rect("frieze", 0.0, L, LZ1 - 0.5, LZ1, 0.0)
        campanile_stone.lantern(w, TERRACE, LZ1 - 0.5)
    oc = octagon(3.18)
    campanile_stone.ledge(B, "stone_white", oc, oct_, LZ1, LANT_TOP)

    # ======================================================================================================
    # Spire (lidar tip 65.5) and the iron cross / vane (lidar 67.6)
    # ======================================================================================================
    base = campanile_stone.clipped(octagon(3.0), 0.038 if B.lod < 3 else 0)
    tip = B.W([CA, CB, SPIRE_TIP])
    for k, p in enumerate(base):
        q = base[(k + 1) % len(base)]
        tri = [B.W([*p, LANT_TOP]), B.W([*q, LANT_TOP]), tip]
        out = B.W([(p[0] + q[0]) / 2, (p[1] + q[1]) / 2, 0.3]) - B.W([CA, CB, 0.0])
        B.poly3_out("spire", tri, out)
    finial = square(CB - 0.18, CB + 0.18, CA - 0.18, CA + 0.18)
    B.prism("stone_white", campanile_stone.clipped(finial, 0.019 if B.lod < 3 else 0), SPIRE_TIP - 0.3, SPIRE_TIP + 0.15)
    B.box_ab("iron", CA - 0.03, CA + 0.03, CB - 0.03, CB + 0.03, SPIRE_TIP + 0.15, CROSS_TOP)              # rod
    B.box_ab("iron", CA - 0.45, CA + 0.45, CB - 0.03, CB + 0.03, 66.75, 66.83)                              # arms
    B.box_ab("iron", CA - 0.03, CA + 0.03, CB - 0.45, CB + 0.45, 66.55, 66.63)
    return B


if __name__ == "__main__":
    from tools.build import main

    main(["b100200000100013834"])
