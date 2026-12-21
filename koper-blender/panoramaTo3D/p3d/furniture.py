"""Street furniture of an area: lamp posts, signs, bollards, hoops, chains, posts, hydrants, bins, cabinets, boards.

Input: the upright items of the furniture layer (models/data/layers/furniture.json: `at` (a, b), `kind`, heights,
plates, colours, shapes), the model frame and a terrain height function. Flat items (manhole, service_cover,
grate, valve) belong to the paint/decal module and are skipped here.

    scene = build_furniture(items, frame, terrain)          # trimesh.Scene, glTF axes (+x east, +y up, -z north)
    info  = furniture_instances(items, frame, terrain)      # signs.json-style list (id, kind, position, heading)
    stats = export_furniture(items, frame, terrain, path)   # writes the GLB (+ sidecar JSON), returns counts

Conventions
- `terrain(xy)` takes local-frame world points (N, 2) (x east, y north) and returns ground heights (N,). Pass
  `p3d.area.Area.terrain`, or a function that samples the built ground mesh so bases sit on the surface.
- heading_deg is in the model frame: 0 = +a, 90 = +b (the frame is mirrored: b is to the right of a). For a sign it
  is the direction its face looks to (towards the traffic it is for), for a lamp the direction of its arm.
- Every prototype is built in a local z-up frame: origin at the ground under the item, +x = heading. Bases go
  0.2 m into the ground, so small terrain errors never leave a gap.
- Identical items share one mesh (glTF nodes reference the same mesh): lamps by height and base, signs by plate
  set, bollards, hoops, posts. Only chains/ropes (catenaries between two posts) are unique world-space meshes.
- Materials are glTF PBR. Textures are generated: a galvanised (spangle) map for posts, poles, frames and plate
  backs and a neutral grain map for concrete, each multiplied by its colour,
  a dome-bollard side map, and one sign-face atlas (every face drawn from its meaning, never photo pixels).
"""
from __future__ import annotations

import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image, ImageDraw, ImageFont

from .kit import srgb_to_linear
from .textures import _periodic_noise, sign_face

FLAT_KINDS = {"manhole", "service_cover", "grate", "valve"}
from .fonts import bold_font  # noqa: E402

FONT = bold_font()
PX_PER_M = 1000  # sign-face texture resolution (1 mm/px: legible text and symbol edges up close; 300 was blurry)
BOARD_PX_PER_M = 350  # large boards / posters: generic faces, big areas
BURY = 0.2      # how far bases reach below the terrain

GALV = (188, 190, 190)
CONCRETE = (176, 173, 166)
RED, WHITE, BLUE = (200, 30, 35), (245, 245, 240), (20, 70, 160)
BLACK, YELLOW, ORANGE = (25, 25, 25), (235, 190, 20), (235, 120, 30)


# ================================================================================================================
# mesh buffer (one list of vertices/faces/uvs per material) and primitives, all in a local z-up frame
class Buf:
    def __init__(self):
        self.v = defaultdict(list)
        self.f = defaultdict(list)
        self.uv = defaultdict(list)
        self.n = defaultdict(int)

    def add(self, mat, V, F, UV=None):
        V = np.asarray(V, float)
        F = np.asarray(F, int)
        UV = np.zeros((len(V), 2)) if UV is None else np.asarray(UV, float)
        self.v[mat].append(V)
        self.f[mat].append(F + self.n[mat])
        self.uv[mat].append(UV)
        self.n[mat] += len(V)

    def merge(self, other: "Buf", M=None):
        for mat in other.v:
            off = 0  # faces are stored with offsets into the material's vertex list
            for V, F, UV in zip(other.v[mat], other.f[mat], other.uv[mat]):
                V2 = V if M is None else V @ M[:3, :3].T + M[:3, 3]
                self.add(mat, V2, F - off, UV)
                off += len(V)

    def arrays(self, mat):
        return np.vstack(self.v[mat]), np.vstack(self.f[mat]), np.vstack(self.uv[mat])

    def triangles(self):
        return sum(len(F) for fs in self.f.values() for F in fs)


def round_sides(r, sides):
    """Segments for a round part of radius r: poles and posts must read as cylinders, not prisms. At least 16 and
    about one segment per 1.5 cm of circumference (up to 40), whatever a prototype asks for."""
    return int(max(sides, min(40, max(16, np.ceil(2 * np.pi * r / 0.015)))))


def cyl(B, mat, r0, r1, z0, z1, sides=8, cx=0.0, cy=0.0, top=True, bottom=False, uv_tile=0.5, v_range=None,
        u_range=(0.0, 1.0)):
    """Side of a (tapered) cylinder with shared ring vertices (smooth), optional flat caps.
    UVs: u around (metres / uv_tile, or u_range), v up (metres / uv_tile, or v_range)."""
    sides = round_sides(max(r0, r1), sides)
    t = np.linspace(0, 2 * np.pi, sides + 1)
    c, s = np.cos(t), np.sin(t)
    V = np.r_[np.c_[cx + r0 * c, cy + r0 * s, np.full(sides + 1, z0)], np.c_[cx + r1 * c, cy + r1 * s, np.full(sides + 1, z1)]]
    if v_range is None:
        circ = 2 * np.pi * max(r0, r1)
        u = t / (2 * np.pi) * circ / uv_tile
        v0, v1 = z0 / uv_tile, z1 / uv_tile
    else:
        u = u_range[0] + t / (2 * np.pi) * (u_range[1] - u_range[0])
        v0, v1 = v_range
    UV = np.r_[np.c_[u, np.full(sides + 1, v0)], np.c_[u, np.full(sides + 1, v1)]]
    F = []
    for i in range(sides):
        a, b, c2, d = i, i + 1, sides + 1 + i + 1, sides + 1 + i
        F += [[a, b, c2], [a, c2, d]]
    B.add(mat, V, F, UV)
    if top and r1 > 0:
        disc(B, mat, r1, z1, sides, cx, cy, up=True, uv_tile=uv_tile)
    if bottom and r0 > 0:
        disc(B, mat, r0, z0, sides, cx, cy, up=False, uv_tile=uv_tile)


def disc(B, mat, r, z, sides=8, cx=0.0, cy=0.0, up=True, uv_tile=0.5, uv=None):
    sides = round_sides(r, sides)
    t = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    V = np.c_[cx + r * np.cos(t), cy + r * np.sin(t), np.full(sides, z)]
    F = [[0, i, i + 1] if up else [0, i + 1, i] for i in range(1, sides - 1)]
    UV = V[:, :2] / uv_tile if uv is None else np.tile(uv, (sides, 1))
    B.add(mat, V, F, UV)


def box(B, mat, x0, x1, y0, y1, z0, z1, uv_tile=0.5, faces="all"):
    """Axis-aligned box with flat faces (separate vertices per face)."""
    P = np.array([[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0], [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]])
    quads = {"bottom": [0, 3, 2, 1], "top": [4, 5, 6, 7], "-y": [0, 1, 5, 4], "+x": [1, 2, 6, 5], "+y": [2, 3, 7, 6], "-x": [3, 0, 4, 7]}
    for name, q in quads.items():
        if faces != "all" and name not in faces:
            continue
        V = P[q]
        if name in ("top", "bottom"):
            UV = V[:, :2] / uv_tile
        elif name in ("-y", "+y"):
            UV = V[:, [0, 2]] / uv_tile
        else:
            UV = V[:, [1, 2]] / uv_tile
        B.add(mat, V, [[0, 1, 2], [0, 2, 3]], UV)


def tube(B, mat, path, r, sides=6, uv_tile=0.5):
    """Tube swept along a 3D polyline (no end caps), rotation-minimising frames."""
    if r >= 0.015:  # (hair-thin tubes, e.g. painted rails of 8 mm, stay light)
        sides = round_sides(r, sides)
    P = np.asarray(path, float)
    T = np.gradient(P, axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    ref = np.array([0.0, 0.0, 1.0]) if abs(T[0, 2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    N = np.cross(T[0], ref)
    N /= np.linalg.norm(N)
    rings, L = [], np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    t = np.linspace(0, 2 * np.pi, sides + 1)
    for i in range(len(P)):
        if i:
            N = N - T[i] * (N @ T[i])
            N /= np.linalg.norm(N)
        Bn = np.cross(T[i], N)
        rings.append(P[i] + r * (np.outer(np.cos(t), N) + np.outer(np.sin(t), Bn)))
    V = np.vstack(rings)
    UV = np.c_[np.tile(t / (2 * np.pi) * 2 * np.pi * r / uv_tile, len(P)), np.repeat(L / uv_tile, sides + 1)]
    F, k = [], sides + 1
    for i in range(len(P) - 1):
        for j in range(sides):
            a, b = i * k + j, i * k + j + 1
            F += [[a, b, b + k], [a, b + k, a + k]]
    B.add(mat, V, F, UV)


def cap_dome(B, mat, r, z0, hz, sides=16, rings=3, uv=None, uv_tile=0.5):
    """Ellipsoidal cap (radius r, height hz) from z0 up, fan to the apex."""
    sides = round_sides(r, sides)
    phis = np.linspace(0, np.pi / 2, rings + 1)
    t = np.linspace(0, 2 * np.pi, sides + 1)
    V, UV = [], []
    for p in phis[:-1]:
        rr, zz = r * np.cos(p), z0 + hz * np.sin(p)
        V += np.c_[rr * np.cos(t), rr * np.sin(t), np.full(sides + 1, zz)].tolist()
    V.append([0, 0, z0 + hz])
    V = np.asarray(V)
    UV = np.tile(uv, (len(V), 1)) if uv is not None else V[:, :2] / uv_tile
    F, k = [], sides + 1
    for i in range(rings - 1):
        for j in range(sides):
            a, b = i * k + j, i * k + j + 1
            F += [[a, b, b + k], [a, b + k, a + k]]
    apex = len(V) - 1
    for j in range(sides):
        a = (rings - 1) * k + j
        F.append([a, a + 1, apex])
    B.add(mat, V, F, UV)


def slab(B, front, back, outline_uv, x0, thick, uvs_front, uvs_back=None):
    """Flat plate facing +x: outline in (y, z), front face at x0 + thick (atlas UVs), back and rim in `back`
    (or the back face in `front` with `uvs_back`, for two-sided boards)."""
    O = np.asarray(outline_uv, float)
    n = len(O)
    from .kit import triangulate

    tri = triangulate(np.c_[O[:, 0], O[:, 1]])  # in (y, z): counter-clockwise seen from +x
    Vf = np.c_[np.full(n, x0 + thick), O]
    B.add(front, Vf, tri, uvs_front)
    Vb = np.c_[np.full(n, x0), O]
    if uvs_back is None:
        B.add(back, Vb, [[a, c, b] for a, b, c in tri], Vb[:, 1:] / 0.5)
    else:
        B.add(front, Vb, [[a, c, b] for a, b, c in tri], uvs_back)
    for i in range(n):
        j = (i + 1) % n
        q = np.array([[x0, *O[i]], [x0, *O[j]], [x0 + thick, *O[j]], [x0 + thick, *O[i]]])
        B.add(back, q, [[0, 1, 2], [0, 2, 3]], q[:, 1:] / 0.5)


# ================================================================================================================
# sign faces: drawn from the plate's meaning (RGB, the whole rectangle filled so edges never show black)
def _font(px):
    try:
        return ImageFont.truetype(FONT, max(6, int(px)))
    except OSError:
        return ImageFont.load_default(size=max(6, int(px)))


def _text(d, text, box_, fill, px):
    x0, y0, x1, y1 = box_
    while px > 6:
        f = _font(px)
        l, t, r, b = d.textbbox((0, 0), text, font=f)
        if r - l <= (x1 - x0) and b - t <= (y1 - y0):
            break
        px *= 0.92
    d.text(((x0 + x1) / 2 - (r + l) / 2, (y0 + y1) / 2 - (b + t) / 2), text, font=f, fill=fill)


def _from_sign_face(kind, W, H, bg):
    src = sign_face(kind, n=max(W, H) * 2)
    out = Image.new("RGBA", src.size, (*bg, 255))
    out.alpha_composite(src)
    return out.convert("RGB").resize((W, H), Image.LANCZOS)


def _bands(W, H, w_m, h_m, f, c0, c1):
    yy, xx = np.mgrid[0:H, 0:W] + 0.5
    x, y = xx / W * w_m, (H - yy) / H * h_m
    m = f(x, y)
    a = np.where(m[..., None], np.asarray(c1, float), np.asarray(c0, float))
    return Image.fromarray(a.astype(np.uint8))


BROWN, GREY_DIR, LIGHT_BLUE = (118, 66, 40), (92, 98, 104), (60, 140, 215)


def _arrow(d, x0, x1, yc, th, head, fill):
    """Arrow pointing right from x0 to x1 at height yc: shaft thickness th, head length/half-height head."""
    d.rectangle([x0, yc - th / 2, x1 - head * 0.9, yc + th / 2], fill=fill)
    d.polygon([(x1, yc), (x1 - head, yc - head * 0.8), (x1 - head, yc + head * 0.8)], fill=fill)


def _pictogram(d, name, x0, y0, s, fill, bg):
    """Destination pictogram in an s x s square at (x0, y0) (direction panels): court (scales), bed (hostel, hotel),
    church, cart (shop), hospital, parking, info. Unknown names draw nothing."""
    W_ = max(2, int(0.07 * s))
    P = lambda u, v: (x0 + u * s, y0 + v * s)
    if name in ("court", "scales"):
        d.line([P(0.5, 0.12), P(0.5, 0.86)], fill=fill, width=W_)
        d.line([P(0.16, 0.24), P(0.84, 0.24)], fill=fill, width=W_)
        d.rectangle([*P(0.3, 0.84), *P(0.7, 0.92)], fill=fill)
        for cx in (0.22, 0.78):
            d.line([P(cx, 0.24), P(cx - 0.12, 0.52)], fill=fill, width=max(1, W_ // 2))
            d.line([P(cx, 0.24), P(cx + 0.12, 0.52)], fill=fill, width=max(1, W_ // 2))
            d.pieslice([*P(cx - 0.15, 0.4), *P(cx + 0.15, 0.64)], 0, 180, fill=fill)
    elif name in ("bed", "hostel", "hotel"):
        d.rectangle([*P(0.06, 0.25), *P(0.14, 0.86)], fill=fill)          # head board
        d.rectangle([*P(0.06, 0.56), *P(0.94, 0.68)], fill=fill)          # mattress
        d.rectangle([*P(0.86, 0.56), *P(0.94, 0.86)], fill=fill)          # foot
        d.ellipse([*P(0.18, 0.36), *P(0.36, 0.54)], fill=fill)            # head
        d.rounded_rectangle([*P(0.38, 0.4), *P(0.9, 0.56)], radius=0.05 * s, fill=fill)  # body
    elif name == "church":
        d.rectangle([*P(0.12, 0.45), *P(0.6, 0.9)], fill=fill)            # nave
        d.polygon([P(0.06, 0.48), P(0.36, 0.26), P(0.66, 0.48)], fill=fill)
        d.rectangle([*P(0.6, 0.22), *P(0.86, 0.9)], fill=fill)            # tower
        d.polygon([P(0.56, 0.24), P(0.73, 0.06), P(0.9, 0.24)], fill=fill)
        d.rectangle([*P(0.3, 0.64), *P(0.42, 0.9)], fill=bg)              # door
    elif name in ("cart", "shop"):
        d.line([P(0.04, 0.18), P(0.2, 0.18), P(0.32, 0.66), P(0.84, 0.66)], fill=fill, width=W_)
        d.polygon([P(0.24, 0.28), P(0.94, 0.28), P(0.84, 0.56), P(0.3, 0.56)], fill=fill)
        for cx in (0.38, 0.78):
            d.ellipse([*P(cx - 0.07, 0.74), *P(cx + 0.07, 0.88)], fill=fill)
    elif name == "hospital":
        d.rectangle([*P(0.38, 0.12), *P(0.62, 0.88)], fill=fill)
        d.rectangle([*P(0.12, 0.38), *P(0.88, 0.62)], fill=fill)
    elif name == "parking":
        d.rectangle([*P(0.08, 0.08), *P(0.92, 0.92)], outline=fill, width=W_)
        f = _font(0.7 * s)
        d.text(P(0.5, 0.52), "P", font=f, fill=fill, anchor="mm")
    elif name == "info":
        f = _font(0.8 * s)
        d.text(P(0.5, 0.52), "i", font=f, fill=fill, anchor="mm")


def _dog(d, w, h, cx, cy, s, fill):
    """Side view of a dog, centred on (cx, cy), about s wide."""
    d.ellipse([cx - 0.32 * s, cy - 0.12 * s, cx + 0.22 * s, cy + 0.10 * s], fill=fill)          # body
    d.ellipse([cx + 0.14 * s, cy - 0.30 * s, cx + 0.38 * s, cy - 0.06 * s], fill=fill)          # head
    d.polygon([(cx + 0.33 * s, cy - 0.2 * s), (cx + 0.5 * s, cy - 0.12 * s), (cx + 0.33 * s, cy - 0.08 * s)], fill=fill)  # snout
    for x in (-0.28, -0.18, 0.08, 0.16):
        d.rectangle([cx + x * s, cy, cx + (x + 0.06) * s, cy + 0.3 * s], fill=fill)            # legs
    d.line([(cx - 0.3 * s, cy - 0.06 * s), (cx - 0.46 * s, cy - 0.24 * s)], fill=fill, width=max(2, int(0.05 * s)))  # tail


def _bus(d, cx, cy, s, fill):
    d.rounded_rectangle([cx - 0.5 * s, cy - 0.22 * s, cx + 0.5 * s, cy + 0.18 * s], radius=0.06 * s, fill=fill)
    for k in range(4):  # windows
        x = cx - 0.42 * s + k * 0.2 * s
        d.rectangle([x, cy - 0.15 * s, x + 0.15 * s, cy - 0.02 * s], fill=WHITE)
    for x in (-0.3, 0.3):
        d.ellipse([cx + (x - 0.1) * s, cy + 0.1 * s, cx + (x + 0.1) * s, cy + 0.3 * s], fill=fill)


def _person(d, cx, cy, s, fill):
    """Walking pedestrian, s tall, centred at (cx, cy)."""
    lw = max(2, int(0.1 * s))
    d.ellipse([cx - 0.09 * s, cy - 0.5 * s, cx + 0.09 * s, cy - 0.32 * s], fill=fill)
    d.line([(cx, cy - 0.3 * s), (cx, cy + 0.05 * s)], fill=fill, width=lw)
    d.line([(cx, cy + 0.05 * s), (cx - 0.15 * s, cy + 0.5 * s)], fill=fill, width=lw)
    d.line([(cx, cy + 0.05 * s), (cx + 0.15 * s, cy + 0.5 * s)], fill=fill, width=lw)
    d.line([(cx - 0.17 * s, cy - 0.05 * s), (cx, cy - 0.25 * s), (cx + 0.17 * s, cy - 0.1 * s)], fill=fill, width=lw)


def _bicycle(d, cx, cy, s, fill):
    lw = max(2, int(0.06 * s))
    r = 0.22 * s
    for x in (-0.3, 0.3):
        d.ellipse([cx + x * s - r, cy + 0.1 * s - r, cx + x * s + r, cy + 0.1 * s + r], outline=fill, width=lw)
    d.line([(cx - 0.3 * s, cy + 0.1 * s), (cx - 0.05 * s, cy - 0.2 * s), (cx + 0.25 * s, cy - 0.2 * s), (cx + 0.3 * s, cy + 0.1 * s)], fill=fill, width=lw)
    d.line([(cx - 0.05 * s, cy - 0.2 * s), (cx, cy + 0.1 * s), (cx + 0.25 * s, cy - 0.2 * s)], fill=fill, width=lw)
    d.ellipse([cx - 0.02 * s, cy - 0.62 * s, cx + 0.16 * s, cy - 0.44 * s], fill=fill)          # rider's head
    d.line([(cx + 0.05 * s, cy - 0.42 * s), (cx - 0.08 * s, cy - 0.22 * s)], fill=fill, width=lw)


def _text_cap(d, text, x0, x1, yc, cap_px, fill, align="left"):
    """One line of sign lettering by cap height: the capital letters (not accents such as the caron of Č, nor
    descenders) span cap_px and are centred on yc; left-aligned at x0 (or centred in x0..x1). Too long a text is
    first narrowed (down to 70 %, as sign lettering is condensed), and only then made smaller, so the panels of a
    stack keep one letter height and one left edge, as real ones do."""
    px = cap_px / 0.72
    f = _font(px)
    l, t, r, b = d.textbbox((0, 0), text, font=f)
    H0 = d.textbbox((0, 0), "H", font=f)
    room = x1 - x0
    sq = 1.0 if r - l <= room else max(0.7, room / (r - l))
    if (r - l) * sq > room:  # still too long: smaller as well
        k = room / ((r - l) * sq)
        return _text_cap(d, text, x0, x1, yc, cap_px * k, fill, align)
    pad = int(0.5 * px)
    tmp = Image.new("L", (int(r - l) + 2 * pad, int(px * 1.6) + 2 * pad), 0)
    ImageDraw.Draw(tmp).text((pad - l, pad), text, font=f, fill=255)
    if sq < 1.0:
        tmp = tmp.resize((max(1, int(tmp.width * sq)), tmp.height), Image.LANCZOS)
    w_txt = (r - l) * sq
    x = x0 if align == "left" else (x0 + x1) / 2 - w_txt / 2
    y = yc - (H0[1] + H0[3]) / 2 - pad
    d._image.paste(Image.new("RGB", tmp.size, fill), (int(round(x - pad * sq)), int(round(y))), tmp)


def _text_lines(d, w, h, lines, box_, fill):
    """Several centred text lines filling box_ (fractions of w, h)."""
    x0, y0, x1, y1 = box_
    n = len(lines)
    for i, t in enumerate(lines):
        _text(d, t, (x0 * w, (y0 + (y1 - y0) * i / n) * h, x1 * w, (y0 + (y1 - y0) * (i + 1) / n) * h), fill, (y1 - y0) / n * h * 0.8)


# Destination panels (finger / stacked direction signs, tourist and local signage): one layout for every panel, so
# the panels of a stack line up as real ones do. Fractions of the panel width (x) or height (y):
#   [margin][pictogram column][rule][gap][text column ............][arrow][margin]
# - the pictogram column is kept on every panel, also without a pictogram, so all texts start at one x;
# - a panel with a pictogram has a thin rule after it in the text colour, the full height of the panel;
# - one letter (cap) height for one- and two-line panels; long names are condensed, not shrunk (p3d.furniture
#   _text_cap); the arrow sits at the side it points to (the text column moves to the other side for a left arrow).
# Face key: 'dir:<scheme>:[<icon>]<line 1>/<line 2>[|left]'; scheme white / brown / grey / green / blue / yellow;
# icon a _pictogram name (court, bed, church, cart, hospital, parking, info).
DIR_PANEL = {"margin_x": 0.03, "icon_y": 0.62, "rule_gap_x": 0.015, "rule_w_x": 0.008, "text_gap_x": 0.03,
             "cap_y": 0.24, "line_gap": 0.55, "arrow_x": (0.84, 0.96), "arrow_th_y": 0.1}
DIR_SCHEMES = {"white": ((236, 236, 230), (25, 25, 25)), "brown": (BROWN, WHITE), "grey": (GREY_DIR, WHITE),
               "green": ((0, 110, 70), WHITE), "blue": ((20, 70, 160), WHITE), "yellow": ((245, 200, 40), (25, 25, 25))}


def dir_panel(d, w, h, arg, P=DIR_PANEL):
    """Draw one destination panel (see DIR_PANEL) on a w x h px canvas."""
    scheme, _, text = arg.partition(":")
    if scheme not in DIR_SCHEMES:
        scheme, text = "grey", arg
    side = "right"
    if text.endswith("|left"):
        side, text = "left", text[:-5]
    icon = None
    if text.startswith("["):
        icon, _, text = text[1:].partition("]")
    bg, fg = DIR_SCHEMES[scheme]
    d.rectangle([0, 0, w, h], fill=bg)
    lines = [t.strip() for t in text.split("/") if t.strip()] or ["····"]
    flip = (lambda x0, x1: (w - x1, w - x0)) if side == "left" else (lambda x0, x1: (x0, x1))
    a0, a1 = P["arrow_x"]
    x_arrow = flip(a0 * w, a1 * w)
    # the content block (pictogram, rule, text) sits on the side away from the arrow
    off = (1 - a0) * w + 0.0 if side == "left" else 0.0
    isz = P["icon_y"] * h
    ix = P["margin_x"] * w + off
    xs = ix + isz + P["rule_gap_x"] * w
    if icon:
        _pictogram(d, icon.strip().lower(), ix, (h - isz) / 2, isz, fg, bg)
        d.rectangle([xs - P["rule_w_x"] / 2 * w, 0, xs + P["rule_w_x"] / 2 * w, h], fill=fg)
    tx = xs + P["text_gap_x"] * w
    t_end = (w - P["margin_x"] * w) if side == "left" else (a0 - 0.04) * w
    n = len(lines)
    cap = P["cap_y"] * h
    gap = P["line_gap"] * cap
    y_top = h / 2 - (n * cap + (n - 1) * gap) / 2
    for i, t in enumerate(lines):
        _text_cap(d, t, tx, t_end, y_top + i * (cap + gap) + cap / 2, cap, fg)
    head = min(0.06 * w, 0.3 * h)
    if side == "right":
        _arrow(d, x_arrow[0], x_arrow[1], h / 2, P["arrow_th_y"] * h, head, fg)
    else:  # mirrored arrow
        x0, x1, th = x_arrow[0], x_arrow[1], P["arrow_th_y"] * h
        d.rectangle([x0 + head * 0.9, h / 2 - th / 2, x1, h / 2 + th / 2], fill=fg)
        d.polygon([(x0, h / 2), (x0 + head, h / 2 - head * 0.8), (x0 + head, h / 2 + head * 0.8)], fill=fg)


def draw_face(key, W, H, w_m, h_m) -> Image.Image:
    """Face texture for a plate of w_m x h_m metres drawn at W x H px. key = 'kind' or 'kind:arg' (see face_key)."""
    kind, _, arg = key.partition(":")
    if kind in ("right", "keep_right", "roundabout"):
        return _from_sign_face(kind, W, H, WHITE)
    if kind == "no_stopping":
        return _from_sign_face(kind, W, H, RED)
    if kind in ("delineator", "chevron"):  # yellow plate with black horizontal bands (island markers here)
        return _bands(W, H, w_m, h_m, lambda x, y: ((y - 0.06) / 0.22) % 1 < 0.48, YELLOW, BLACK)
    S = 4
    w, h = W * S, H * S
    bgs = {"give_way": RED, "stop": RED, "no_entry": RED, "dir": WHITE, "hotel_sym": BLUE, "hotel_text": BLUE,
           "intervention": RED, "supp": BLACK, "board": (150, 150, 150), "lanes": WHITE, "cycle_foot": WHITE,
           "street": WHITE, "beacon_panel": WHITE}
    im = Image.new("RGB", (w, h), bgs.get(kind, WHITE))
    d = ImageDraw.Draw(im)
    if kind == "parking":
        d.rectangle((0, 0, w, h), fill=BLUE)
        d.text((w/2, h/2), "P", font=_font(0.94 * h), fill=WHITE, anchor="mm")
    elif kind == "accessible":
        d.rectangle((0, 0, w, h), fill=BLUE)
        size = min(w, h)
        def xy(x, y):
            return (w / 2 + size * x, h / 2 + size * y)
        stroke = max(1, round(0.067 * size))
        d.ellipse([xy(-.16, -.43), xy(.01, -.26)], fill=WHITE)
        d.arc([xy(-.35, -.11), xy(.17, .41)], 28, 252, fill=WHITE, width=stroke)
        d.line([xy(-.09, -.23), xy(-.06, .04), xy(.15, .04), xy(.26, .29), xy(.35, .25)],
               fill=WHITE, width=stroke, joint="curve")
        d.line([xy(-.08, -.12), xy(.1, -.12)], fill=WHITE, width=stroke)
    elif kind == "give_way":  # point-down triangle (the plate is the triangle), red border, white inside
        cx, cy = w / 2, h / 3
        tri = np.array([[0, 0], [w, 0], [w / 2, h]], float)
        inner = (tri - [cx, cy]) * 0.68 + [cx, cy]
        d.polygon([tuple(p) for p in inner], fill=WHITE)
    elif kind == "stop":
        k = 0.06 * w
        t = np.radians(22.5 + 45 * np.arange(8))
        d.polygon([(w / 2 + (w / 2 - k) / np.cos(np.radians(22.5)) * np.cos(a), h / 2 + (h / 2 - k) / np.cos(np.radians(22.5)) * np.sin(a)) for a in t],
                  outline=WHITE, width=int(0.03 * w))
        _text(d, "STOP", (0.12 * w, 0.3 * h, 0.88 * w, 0.7 * h), WHITE, 0.32 * h)
    elif kind == "no_entry":  # red disc, white bar
        d.rectangle([0.18 * w, 0.4 * h, 0.82 * w, 0.6 * h], fill=WHITE)
    elif kind in ("no_vehicles", "speed", "weight", "no_bus", "no_dogs"):  # white field, red ring
        sq = arg.endswith("square")
        m = 0.08 * w if sq else 0.0
        d.ellipse([m, m, w - m, h - m], fill=RED)
        k = m + (0.08 if sq else 0.11) * w
        d.ellipse([k, k, w - k, h - k], fill=WHITE)
        if kind == "speed":
            _text(d, arg or "50", (0.22 * w, 0.25 * h, 0.78 * w, 0.75 * h), BLACK, 0.42 * h)
        elif kind == "weight":  # e.g. "5,5 t": the integer big, decimal and unit small to its right
            num = arg or "3,5 t"
            whole, _, rest = num.partition(",")
            dec, unit = (rest.split(" ") + [""])[:2] if rest else ("", num.split(" ")[-1])
            _text(d, whole.replace(" t", ""), (0.2 * w, 0.24 * h, 0.56 * w, 0.76 * h), BLACK, 0.5 * h)
            _text(d, unit or "t", (0.56 * w, 0.24 * h, 0.76 * w, 0.48 * h), BLACK, 0.22 * h)
            if dec:
                _text(d, "," + dec, (0.52 * w, 0.5 * h, 0.8 * w, 0.76 * h), BLACK, 0.24 * h)
        elif kind == "no_bus":
            _bus(d, w / 2, h / 2, 0.5 * w, BLACK)
        elif kind == "no_dogs":
            _dog(d, w, h, w / 2, 0.5 * h, 0.55 * w, BLACK)
            d.line([(0.25 * w, 0.25 * h), (0.75 * w, 0.75 * h)], fill=RED, width=int(0.08 * w))
    elif kind == "cycle_foot":  # blue disc: bicycle and pedestrian (shared cycle and foot path)
        d.ellipse([0, 0, w - 1, h - 1], fill=BLUE)
        _bicycle(d, 0.36 * w, 0.56 * h, 0.42 * w, WHITE)
        _person(d, 0.7 * w, 0.52 * h, 0.42 * h, WHITE)
    elif kind == "lanes":  # blue plate, white border: left lane straight on, a lane added on the right
        b = max(2, int(0.05 * w))
        d.rectangle([b, b, w - b - 1, h - b - 1], fill=LIGHT_BLUE)
        th = 0.07 * w
        _lw = max(2, int(0.03 * w))
        for y in np.arange(0.12, 0.9, 0.12):  # dashed lane divider
            d.rectangle([0.5 * w - _lw, y * h, 0.5 * w + _lw, (y + 0.06) * h], fill=WHITE)
        d.rectangle([0.27 * w - th / 2, 0.3 * h, 0.27 * w + th / 2, 0.88 * h], fill=WHITE)
        d.polygon([(0.27 * w, 0.1 * h), (0.14 * w, 0.32 * h), (0.40 * w, 0.32 * h)], fill=WHITE)
        d.rectangle([0.73 * w - th / 2, 0.3 * h, 0.73 * w + th / 2, 0.88 * h], fill=WHITE)
        d.polygon([(0.73 * w, 0.1 * h), (0.60 * w, 0.32 * h), (0.86 * w, 0.32 * h)], fill=WHITE)
        d.line([(0.73 * w, 0.88 * h), (0.86 * w, 0.62 * h)], fill=LIGHT_BLUE, width=int(0.02 * w))
    elif kind == "beacon_panel":  # keep-right disc on top, red and white bands below (round-topped panel)
        d.rectangle([0, 0, w, h], fill=WHITE)
        dk = w
        disc = sign_face("keep_right", n=int(dk)).convert("RGBA")
        im.paste(disc, (0, 0), disc)
        top = dk / h
        n = 5
        for i in range(n):
            if i % 2 == 0:
                d.rectangle([0, (top + (1 - top) * i / n) * h, w, (top + (1 - top) * (i + 1) / n) * h], fill=RED)
    elif kind == "notice":  # white plate: camera pictogram, OPOZORILO / ATTENZIONE, small print
        d.rectangle([0, 0, w - 1, h - 1], outline=(40, 40, 40), width=max(2, int(0.03 * w)))
        d.rectangle([0.32 * w, 0.08 * h, 0.62 * w, 0.2 * h], fill=BLACK)                      # camera body
        d.polygon([(0.62 * w, 0.11 * h), (0.72 * w, 0.07 * h), (0.72 * w, 0.22 * h), (0.62 * w, 0.18 * h)], fill=BLACK)
        _text(d, "OPOZORILO", (0.1 * w, 0.3 * h, 0.9 * w, 0.42 * h), RED, 0.1 * h)
        _text(d, "ATTENZIONE", (0.1 * w, 0.43 * h, 0.9 * w, 0.53 * h), BLACK, 0.09 * h)
        for i in range(4):
            d.rectangle([0.14 * w, (0.6 + 0.08 * i) * h, (0.86 - 0.1 * (i % 2)) * w, (0.63 + 0.08 * i) * h], fill=(110, 110, 110))
    elif kind == "tow_away":  # white plate: two lines of small text, red tow truck lifting a car
        d.rectangle([0, 0, w - 1, h - 1], outline=(40, 40, 40), width=max(2, int(0.03 * w)))
        for i in range(2):
            d.rectangle([0.18 * w, (0.1 + 0.08 * i) * h, 0.82 * w, (0.14 + 0.08 * i) * h], fill=(60, 60, 60))
        d.rectangle([0.12 * w, 0.52 * h, 0.5 * w, 0.78 * h], fill=RED)                         # truck body
        d.rectangle([0.2 * w, 0.4 * h, 0.4 * w, 0.52 * h], fill=RED)                           # cab
        d.line([(0.5 * w, 0.6 * h), (0.68 * w, 0.4 * h)], fill=RED, width=max(2, int(0.05 * w)))  # crane
        d.rectangle([0.62 * w, 0.42 * h, 0.86 * w, 0.78 * h], fill=RED)                        # lifted car
        for x in (0.2, 0.42):
            d.ellipse([x * w, 0.74 * h, (x + 0.1) * w, 0.84 * h], fill=BLACK)
    elif kind == "text":  # white supplementary plate with a dark border and n lines of small print
        d.rectangle([0, 0, w - 1, h - 1], outline=(40, 40, 40), width=max(2, int(0.035 * min(w, h))))
        n = int(arg or 3)
        for i in range(n):
            y = 0.18 + 0.64 * i / max(n - 1, 1)
            d.rectangle([0.12 * w, (y - 0.04) * h, (0.88 - 0.12 * (i % 2)) * w, (y + 0.04) * h], fill=(70, 70, 70))
    elif kind == "street":  # street-name plate: red field, white border, white text lines split by '/'
        b = max(2, int(0.05 * h))
        d.rectangle([b, b, w - b - 1, h - b - 1], fill=(178, 40, 40))
        _text_lines(d, w, h, [t.strip() for t in (arg or "ULICA").split("/")], (0.06, 0.12, 0.94, 0.88), WHITE)
    elif kind == "supp":  # white supplementary plate, dark (or red) border, short symbol/text lines
        if arg == "red":
            d.rectangle([0, 0, w - 1, h - 1], fill=RED)
        b = max(2, int(0.06 * min(w, h)))
        d.rectangle([b, b, w - b - 1, h - b - 1], fill=WHITE)
        _text(d, "+1", (0.2 * w, 0.2 * h, 0.8 * w, 0.8 * h), BLACK, 0.55 * h) if "+1" in arg else \
            [d.rectangle([0.18 * w, (0.33 + 0.22 * i) * h, (0.82 - 0.18 * i) * w, (0.43 + 0.22 * i) * h], fill=(60, 60, 60)) for i in range(2)]
    elif kind == "dir":  # destination panel: see DIR_PANEL and dir_panel()
        dir_panel(d, w, h, arg)
    elif kind == "hotel_text":
        b = max(2, int(0.03 * min(w, h)))
        d.rectangle([0, 0, w - 1, h - 1], outline=WHITE, width=b)
        _text_lines(d, w, h, [t.strip() for t in (arg or "HOTEL").split("/")], (0.08, 0.1, 0.92, 0.9), WHITE)
    elif kind == "hotel_sym":  # two white squares (bed, knife and fork), "50m" with a turn arrow under each
        b = max(2, int(0.03 * min(w, h)))
        d.rectangle([0, 0, w - 1, h - 1], outline=WHITE, width=b)
        s = 0.5 * h
        for i, x0 in enumerate((0.08 * w, 0.54 * w)):
            d.rectangle([x0, 0.08 * h, x0 + s, 0.08 * h + s], fill=(225, 225, 220))
            cx, cy = x0 + s / 2, 0.08 * h + s / 2
            if i == 0:  # bed
                d.rectangle([cx - 0.35 * s, cy - 0.02 * s, cx + 0.35 * s, cy + 0.12 * s], fill=BLACK)
                d.rectangle([cx - 0.35 * s, cy - 0.25 * s, cx - 0.28 * s, cy + 0.3 * s], fill=BLACK)
                d.rectangle([cx + 0.28 * s, cy + 0.0 * s, cx + 0.35 * s, cy + 0.3 * s], fill=BLACK)
                d.ellipse([cx - 0.25 * s, cy - 0.2 * s, cx - 0.08 * s, cy - 0.04 * s], fill=BLACK)
            else:  # knife and fork crossed
                lw = max(2, int(0.07 * s))
                d.line([(cx - 0.3 * s, cy - 0.32 * s), (cx + 0.3 * s, cy + 0.32 * s)], fill=BLACK, width=lw)
                d.line([(cx + 0.3 * s, cy - 0.32 * s), (cx - 0.3 * s, cy + 0.32 * s)], fill=BLACK, width=lw)
            _text(d, "50m", (x0 + 0.3 * s, 0.66 * h, x0 + 1.05 * s, 0.94 * h), WHITE, 0.24 * h)
            d.arc([x0 - 0.02 * s, 0.68 * h, x0 + 0.3 * s, 0.92 * h], 180, 360, fill=WHITE, width=max(2, int(0.04 * h)))
    elif kind == "intervention":  # red border, white field, red text
        b = max(2, int(0.07 * min(w, h)))
        d.rectangle([b, b, w - b - 1, h - b - 1], fill=WHITE)
        _text(d, "INTERVENCIJSKA", (0.1 * w, 0.2 * h, 0.9 * w, 0.48 * h), RED, 0.24 * h)
        _text(d, "POT", (0.1 * w, 0.52 * h, 0.9 * w, 0.8 * h), RED, 0.24 * h)
    elif kind == "poster":  # advertising board: a lit poster in a slim frame (generic, no readable content)
        rng = np.random.default_rng(int(hashlib.md5(key.encode()).hexdigest()[:6], 16))
        b = int(0.04 * w)
        d.rectangle([0, 0, w, h], fill=(70, 72, 76))
        bg = tuple(int(c) for c in rng.choice([[30, 90, 190], [220, 120, 40], [240, 240, 235], [200, 40, 50]]))
        d.rectangle([b, b, w - b, h - b], fill=bg)
        acc = tuple(int(c) for c in rng.choice([[250, 210, 40], [255, 255, 255], [30, 30, 40]]))
        d.rectangle([b * 2, int(0.1 * h), w - b * 2, int(0.34 * h)], fill=acc)  # headline band
        d.ellipse([int(0.2 * w), int(0.42 * h), int(0.8 * w), int(0.42 * h + 0.6 * w)], fill=tuple(min(255, c + 40) for c in bg))
        d.rectangle([b * 2, int(0.86 * h), int(0.6 * w), int(0.92 * h)], fill=acc)
    elif kind == "board":  # information board: frame, light panel, blue header, grey blocks (no readable content)
        b = int(0.05 * w)
        d.rectangle([b, b, w - b, h - b], fill=(226, 226, 220))
        d.rectangle([b, b, w - b, b + 0.14 * h], fill=(40, 70, 120))
        rng = np.random.default_rng(int(hashlib.md5(key.encode()).hexdigest()[:6], 16))
        y = b + 0.18 * h
        while y < h - b - 0.06 * h:
            hh = rng.uniform(0.03, 0.14) * h
            g = rng.uniform(120, 185)
            d.rectangle([b * 2, y, w - b * 2 - rng.uniform(0, 0.3) * w, min(y + hh, h - 2 * b)], fill=(int(g), int(g + 3), int(g + 8)))
            y += hh + 0.03 * h
    return im.resize((W, H), Image.LANCZOS)


def face_key(plate) -> str | None:
    """Which face a plate shows. An explicit "face" wins (e.g. "keep_right", "dir:brown:Stolnica/Duomo",
    "weight:5,5 t", "street:KOLODVORSKA CESTA/STRADA DELLA STAZIONE", "text:3", "notice", "tow_away", "no_entry",
    "no_bus", "cycle_foot", "lanes", "beacon_panel", "no_dogs:square"); otherwise it is read from the meaning
    (only the words before any parenthesis, so a note like "(roundabout island)" never picks the face), shape
    and colour."""
    if plate.get("face"):
        return str(plate["face"])
    full, s, c = plate.get("meaning", "").lower(), plate.get("shape", ""), plate.get("colour", "").lower()
    m = full.split("(")[0].strip() or full
    if m in ("accessible", "no_vehicles"):
        return m
    if s == "cylinder":
        return None
    if "give_way" in m:
        return "give_way"
    if s == "octagon" or m == "stop":
        return "stop"
    if "pass_right" in m or "mandatory_right" in m:
        return "right"
    if "keep_right" in m:
        return "keep_right"
    if "roundabout" in m:
        return "roundabout"
    if "no_entry" in m:
        return "no_entry"
    if "delineator_plate" in m or "chevron" in c:
        return "chevron"
    if "delineator" in m:
        return "delineator"
    if "speed" in m:
        n = re.search(r"\d+", m)
        return f"speed:{n.group() if n else '50'}"
    if "no_stopping" in m:
        return "no_stopping"
    if "no_dogs" in m:
        return "no_dogs:square" if s in ("rect", "square") else "no_dogs"
    if "direction" in m:
        t = re.search(r"\(([^)]*)\)", plate.get("meaning", ""))
        t = t.group(1).replace("->", "").strip() if t else ""
        return f"dir:grey:{'' if 'finger' in t else t}"
    if "hotel" in full and "symbol" in full:
        return "hotel_sym"
    if "hotel" in full or "vodisek" in full:
        return f"hotel_text:{plate.get('meaning', 'HOTEL')}"
    if "intervencijska" in full:
        return "intervention"
    tag = "red" if "red" in c else ""
    if "+1" in m:
        tag += "+1"
    return f"supp:{tag}"


def plate_size(plate):
    s = plate.get("size_m", 0.6)
    if isinstance(s, (list, tuple)):
        return float(s[0]), float(s[1])
    s = float(s)
    if plate.get("shape") == "triangle_down":
        return s, s * np.sqrt(3) / 2
    return s, s


def plate_outline(shape, w, h):
    """Outline (u right, v up, centred) of a plate shape, counter-clockwise."""
    if shape == "round":
        t = np.linspace(0, 2 * np.pi, 20, endpoint=False)
        return np.c_[w / 2 * np.cos(t), h / 2 * np.sin(t)]
    if shape == "octagon":
        t = np.radians(22.5 + 45 * np.arange(8))
        k = 1 / np.cos(np.radians(22.5))
        return np.c_[w / 2 * k * np.cos(t), h / 2 * k * np.sin(t)]
    if shape == "triangle_down":
        return np.array([[0, -h / 2], [w / 2, h / 2], [-w / 2, h / 2]])
    if shape == "arrow_rect":
        return np.array([[-w / 2, -h / 2], [w / 2 - h / 2, -h / 2], [w / 2, 0], [w / 2 - h / 2, h / 2], [-w / 2, h / 2]])
    if shape == "round_top":  # tall panel with a semicircular top (beacon panels)
        t = np.linspace(0, np.pi, 11)
        top = np.c_[w / 2 * np.cos(t), h / 2 - w / 2 + w / 2 * np.sin(t)]
        return np.r_[[[-w / 2, -h / 2], [w / 2, -h / 2]], top]
    return np.array([[-w / 2, -h / 2], [w / 2, -h / 2], [w / 2, h / 2], [-w / 2, h / 2]])


class Atlas:
    """Sign faces packed into one texture (shelf packing), deduplicated by face and pixel size."""

    def __init__(self, width=4096):
        self.W = width
        self.regions = {}
        self.faces = {}

    def need(self, key, w_m, h_m):
        ppm = BOARD_PX_PER_M if key.startswith(("board:", "poster:")) else PX_PER_M
        W = int(np.clip(round(w_m * ppm), 64, 1400))
        H = int(np.clip(round(h_m * ppm), 64, 1400))
        k = (key, W, H)
        self.faces.setdefault(k, (w_m, h_m))
        return k

    def pack(self):
        pad = 3
        x = y = shelf = 0
        for k in sorted(self.faces, key=lambda k: -k[2]):
            _, W, H = k
            if x + W + 2 * pad > self.W:
                x, y, shelf = 0, y + shelf, 0
            self.regions[k] = (x + pad, y + pad, W, H)
            x += W + 2 * pad
            shelf = max(shelf, H + 2 * pad)
        AH = int(2 ** np.ceil(np.log2(max(64, y + shelf))))
        im = Image.new("RGB", (self.W, AH), (128, 128, 128))
        for k, (x0, y0, W, H) in self.regions.items():
            face = draw_face(k[0], W, H, *self.faces[k])
            big = face.resize((W + 2 * pad, H + 2 * pad), Image.NEAREST)  # bleed the border colours into the padding
            im.paste(big, (x0 - pad, y0 - pad))
            im.paste(face, (x0, y0))
        self.image, self.H = im, AH
        return im

    def uv(self, k, uvp, w_m, h_m):
        x0, y0, W, H = self.regions[k]
        px = x0 + np.clip(uvp[:, 0] / w_m + 0.5, 0, 1) * (W - 1) + 0.5
        py = y0 + np.clip(0.5 - uvp[:, 1] / h_m, 0, 1) * (H - 1) + 0.5
        return np.c_[px / self.W, 1 - py / self.H]


# ================================================================================================================
# prototypes (local frame, origin on the ground, +x = heading)
def _mat_name(prefix, rgb):
    return f"{prefix}_{'%02x%02x%02x' % tuple(int(c) for c in rgb)}"


def frustum(B, mat, bx, by, tx, ty, z0, z1, uv_tile=0.5):
    """Square footing tapering from bx*by at the ground (z=0) to tx*ty at z1, its sides carried on straight down
    to z0 (buried); flat faces (separate vertices per face), no bottom."""
    k = (bx - tx) / 2 / max(z1, 1e-6), (by - ty) / 2 / max(z1, 1e-6)  # inward lean per metre of height
    hb = lambda z: (bx / 2 - k[0] * z, by / 2 - k[1] * z)
    (x0, y0), (x1, y1) = hb(z0), hb(z1)
    lo = [[-x0, -y0, z0], [x0, -y0, z0], [x0, y0, z0], [-x0, y0, z0]]
    hi = [[-x1, -y1, z1], [x1, -y1, z1], [x1, y1, z1], [-x1, y1, z1]]
    for i in range(4):
        j = (i + 1) % 4
        V = np.array([lo[i], lo[j], hi[j], hi[i]])
        d = np.linalg.norm(V[1, :2] - V[0, :2])
        UV = np.array([[0, z0], [d, z0], [d, z1], [0, z1]]) / uv_tile
        B.add(mat, V, [[0, 1, 2], [0, 2, 3]], UV)
    V = np.array(hi)
    B.add(mat, V, [[0, 1, 2], [0, 2, 3]], V[:, :2] / uv_tile)


def lamp_base(base):
    """Footing of a lamp post from the furniture layer's "base": (kind, bx, by, tx, ty, h).
    dict {"type": ..., "size_m": [bx, by, h], "top_m": [tx, ty]}: type "none" (pole straight into the ground or
    grass, only the steel flange), "plate" (low flat slab), anything with "taper"/"plinth" (truncated pyramid,
    top_m default 0.65 of the base), else a block. Strings: "small ..." a small block, else a low plinth."""
    if isinstance(base, dict):
        t = str(base.get("type", "")).lower()
        if t.startswith("none"):
            return ("none", 0, 0, 0, 0, 0.0)
        sx, sy, sz = [float(v) for v in base.get("size_m", [0.45, 0.45, 0.05])]
        if "plate" in t:
            return ("plate", sx, sy, sx, sy, sz)
        if "taper" in t or "plinth" in t:
            tx, ty = [float(v) for v in base.get("top_m", [0.65 * sx, 0.65 * sy])]
            return ("taper", sx, sy, tx, ty, sz)
        return ("block", sx, sy, sx, sy, sz)
    if not base:
        return ("plate", 0.45, 0.45, 0.45, 0.45, 0.05)
    return ("block", 0.35, 0.35, 0.35, 0.35, 0.1) if "small" in str(base) else ("taper", 0.5, 0.5, 0.33, 0.33, 0.15)


def proto_lamp(it):
    B = Buf()
    H = float(it.get("height_m", 10.0))
    metal = _mat_name("galv", it.get("colour", GALV))
    kind, sx, sy, tx, ty, sz = lamp_base(it.get("base", {}))
    if kind == "taper":
        frustum(B, "concrete", sx, sy, tx, ty, -BURY, sz)
    elif kind != "none":
        box(B, "concrete", -sx / 2, sx / 2, -sy / 2, sy / 2, -BURY, sz, faces=("top", "-y", "+x", "+y", "-x"))
    else:
        sz = -0.03  # the flange sits on the ground (grass hides its foot)
    if it.get("head_type") == "twin_globe":
        # Paired opal globes on a short crossarm, total height includes the lenses.
        z = H - 0.235
        cyl(B, metal, 0.15, 0.13, sz, 0.09, top=True)
        cyl(B, metal, 0.085, 0.055, 0.09, z - 0.28)
        box(B, metal, -0.37, 0.37, -0.04, 0.04, z - 0.32, z - 0.26)
        for cx in (-0.30, 0.30):
            cyl(B, metal, 0.06, 0.11, z - 0.26, z - 0.20, cx=cx)
            angles = np.linspace(-1.1, np.pi / 2 - 0.01, 13)
            for i, (a, b) in enumerate(zip(angles, angles[1:])):
                cyl(B, "lamp_lens", 0.235*np.cos(a), 0.235*np.cos(b),
                    z + 0.235*np.sin(a), z + 0.235*np.sin(b), sides=32, cx=cx,
                    top=i == len(angles)-2)
        return B
    if H < 3:  # low garden lamp: slim post with a small round head
        cyl(B, metal, 0.045, 0.04, sz, H - 0.3, sides=8, top=False)
        cyl(B, "lamp_lens", 0.13, 0.13, H - 0.3, H - 0.12, sides=10, top=False)
        cyl(B, metal, 0.15, 0.15, H - 0.12, H - 0.06, sides=10, top=False)
        cap_dome(B, metal, 0.15, H - 0.06, 0.06, sides=10, rings=2)
        return B
    top = H - 0.3
    cyl(B, metal, 0.13, 0.12, sz, sz + 0.06, sides=8, top=True)       # base flange
    cyl(B, metal, 0.085, 0.05, sz + 0.06, top, sides=8, top=True)     # tapered pole
    arm = 1.5
    path = [[0, 0, top - 0.1], [0.02, 0, top + 0.12], [0.18, 0, top + 0.24], [0.5, 0, top + 0.28], [arm, 0, top + 0.33]]
    tube(B, metal, path, 0.035, sides=6)
    hx0, hx1 = arm - 0.15, arm + 0.45
    box(B, "lamp_head", hx0, hx1, -0.15, 0.15, top + 0.26, top + 0.36, faces=("top", "-y", "+x", "+y", "-x"))
    box(B, "lamp_lens", hx0 + 0.04, hx1 - 0.04, -0.12, 0.12, top + 0.255, top + 0.26, faces=("bottom",))
    return B


def proto_sign(it, atlas):
    """Post(s) with every plate; returns (Buf, plate list after resolving overlaps)."""
    B = Buf()
    post_mat = _mat_name("galv", it.get("colour", GALV))
    plates = [dict(p) for p in it.get("plates", [])]
    flat = [p for p in plates if p.get("shape") != "cylinder"]
    # plates stacked on one post must not overlap: keep the highest where it is, push the ones below down
    flat.sort(key=lambda p: -(p.get("bottom_m", 2.0) + plate_size(p)[1]))
    for i in range(1, len(flat)):
        lo = flat[i - 1]["bottom_m"]
        if flat[i]["bottom_m"] + plate_size(flat[i])[1] > lo - 0.02:
            flat[i]["bottom_m_given"] = flat[i]["bottom_m"]
            flat[i]["bottom_m"] = round(lo - 0.02 - plate_size(flat[i])[1], 3)
    tops = [p["bottom_m"] + plate_size(p)[1] for p in flat]
    post_top = max([float(it.get("post_height_m", it.get("height_m", 2.5)))] + [t - 0.05 for t in tops])
    two = "two" in str(it.get("base", ""))
    r = 0.03
    # posts: "posts_u" (offsets across the face, metres, + = right seen from the front), else one post at 0
    posts = [float(u) for u in it.get("posts_u", [-0.5, 0.5] if two else [0.0])]
    for y in posts:
        cyl(B, post_mat, r, r, -BURY, post_top, sides=6, cy=y)
    fr = it.get("frame")  # gantry over a plate stack: bar along the top to u_far, then down to the stack's top
    if fr:
        u0, top_m, down = float(fr["u_far"]), float(fr.get("top_m", post_top)), float(fr.get("down_to_m", max(tops) if tops else post_top))
        top_m = max(top_m, down + 0.08)  # the bar runs above the plates (a frame top below them made a box inside out)
        lo_u, hi_u = sorted((u0, posts[0]))
        box(B, post_mat, -0.025, 0.025, lo_u - 0.025, hi_u + 0.025, top_m - 0.05, top_m)
        box(B, post_mat, -0.025, 0.025, u0 - 0.025, u0 + 0.025, down, top_m - 0.05)
        if fr.get("bottom_rail"):
            zb = min(p["bottom_m"] for p in flat) - 0.04
            ws = [plate_size(p)[0] / 2 for p in flat]
            us = [float(p.get("offset_m", 0.0)) for p in flat]
            box(B, post_mat, -0.025, 0.025, min(u - w for u, w in zip(us, ws)), max(u + w for u, w in zip(us, ws)), zb, zb + 0.04)
    for p in plates:
        if p.get("shape") == "cylinder":  # beacon: banded cylinder round the post
            d, hgt = p.get("size_m", [0.15, 0.9])
            z0, n = float(p.get("bottom_m", 0.0)), 6
            for k in range(n):
                cyl(B, "refl_red" if k % 2 == 0 else "refl_white", d / 2, d / 2 * (0.85 if k == n - 1 else 1),
                    z0 + hgt * k / n - (BURY if k == 0 else 0), z0 + hgt * (k + 1) / n, sides=10, top=(k == n - 1))
    for p in flat:
        w, h = plate_size(p)
        key = face_key(p)
        k = atlas.need(key, w, h)
        O = plate_outline(p.get("shape", "rect"), w, h)
        du = (w / 2 - 0.08) if p.get("shape") == "arrow_rect" else 0.0  # fingers start at the post
        du += float(p.get("offset_m", 0.0))  # plate centre right (+) or left (-) of the post, seen from the front
        zc = p["bottom_m"] + h / 2
        Oyz = np.c_[O[:, 0] + du, O[:, 1] + zc]
        p["_k"], p["_O"], p["_Oyz"] = k, O, Oyz
        p["_posts"] = [y for y in posts if Oyz[:, 0].min() - 0.01 <= y <= Oyz[:, 0].max() + 0.01] or [posts[0]]
    return B, flat, r


def finish_sign(B, flat, r, atlas):
    for p in flat:
        w, h = plate_size(p)
        slab(B, "sign_faces", "sign_back", p["_Oyz"], r + 0.012, 0.015, atlas.uv(p["_k"], p["_O"], w, h))
        for y in p.get("_posts", [0.0]):  # clamps on every post behind the plate
            box(B, "sign_back", r - 0.005, r + 0.012, y - 0.03, y + 0.03, p["bottom_m"] + min(0.08, h * 0.2), p["bottom_m"] + min(0.14, h * 0.45))
            if h > 0.5:
                box(B, "sign_back", r - 0.005, r + 0.012, y - 0.03, y + 0.03, p["bottom_m"] + h - 0.14, p["bottom_m"] + h - 0.08)


def proto_dome(it):
    """Squat white concrete bollard: cylinder with an ellipsoidal top, slanted red reflective stripes (texture)."""
    B = Buf()
    H = float(it.get("height_m", 0.45))
    # photos (T12_KdDIvC): ~0.52 m across, a straight side just over half the height and a full, nearly
    # hemispherical top; 32 sides and 7 rings with smooth normals (geom() caches them) so it is not faceted
    R, side = 0.26, min(0.26, H - 0.12)
    cyl(B, "dome", R, R * 0.985, -0.05, side, sides=32, top=False, v_range=(-0.05 / side, 1.0))
    cap_dome(B, "dome", R * 0.985, side, H - side, sides=32, rings=7, uv=[0.01, 0.995])
    return B


def proto_flexpost(it):
    B = Buf()
    H = float(it.get("height_m", 1.0))
    cyl(B, "rubber_black", 0.1, 0.09, -0.01, 0.03, sides=8)
    bands = [(0, 0.55, "refl_red"), (0.55, 0.65, "refl_white"), (0.65, 0.75, "refl_red"), (0.75, 0.85, "refl_white"), (0.85, 1.0, "refl_red")]
    for z0, z1, m in bands:
        cyl(B, m, 0.04, 0.04, max(z0 * H, 0.03), z1 * H, sides=8, top=(z1 == 1.0))
    return B


def proto_hoop(it):
    """U-hoop barrier in the local x-z plane (parallel to the heading), tube ~50 mm."""
    B = Buf()
    H, w, rc = float(it.get("height_m", 0.9)), 1.0, 0.15
    arc = [[w / 2 - rc + rc * np.cos(t), 0, H - rc + rc * np.sin(t)] for t in np.linspace(0, np.pi / 2, 4)]
    path = [[w / 2, 0, -BURY]] + arc + [[-p[0], 0, p[2]] for p in arc[::-1]] + [[-w / 2, 0, -BURY]]
    tube(B, _mat_name("steel", it.get("colour", (60, 60, 60))), path, 0.025, sides=6)
    return B


def proto_post(it):
    """Thin steel post with reflective bands read from its description."""
    B = Buf()
    H = float(it.get("height_m", 1.0))
    s = it.get("shape", "")
    r = 0.02
    body = _mat_name("paint", it.get("colour", (35, 35, 35)))
    if s == "cast iron":
        # Flared foot, two collars, tapered shaft and ball finial.
        profile = [(-BURY, .085), (.07 * H, .085), (.16 * H, .054),
                   (.30 * H, .042), (.32 * H, .054), (.36 * H, .054),
                   (.39 * H, .035), (.77 * H, .031), (.80 * H, .048),
                   (.83 * H, .048), (.85 * H, .031), (.91 * H, .066)]
        for (z0, r0), (z1, r1) in zip(profile, profile[1:]):
            cyl(B, body, r0, r1, z0, z1, top=False)
        cap_dome(B, body, .066, .91 * H, .09 * H, rings=4)
        return B
    bands = []
    if "two orange" in s:
        bands = [(H - 0.12, H - 0.04, "refl_orange"), (H - 0.3, H - 0.22, "refl_orange")]
    elif "orange" in s:
        bands = [(H - 0.1, H - 0.02, "refl_orange")]
    if "white band" in s:
        bands.append((0.55 * H, 0.63 * H, "refl_white"))
    edges = sorted({-BURY, H, *[z for b in bands for z in b[:2]]})
    for z0, z1 in zip(edges[:-1], edges[1:]):
        m = next((b[2] for b in bands if b[0] <= z0 + 1e-6 and z1 <= b[1] + 1e-6), body)
        cyl(B, m, r, r, z0, z1, sides=6, top=(z1 == H))
    return B


def proto_hydrant(it):
    B = Buf()
    H = float(it.get("height_m", 0.85))
    m = _mat_name("paint", it.get("colour", (190, 30, 30)))
    cyl(B, m, 0.15, 0.15, -BURY, 0.05, sides=10)
    cyl(B, m, 0.1, 0.1, 0.05, H - 0.15, sides=10, top=False)
    cyl(B, m, 0.125, 0.125, H - 0.15, H - 0.11, sides=10, top=False, bottom=True)
    cap_dome(B, m, 0.115, H - 0.11, 0.09, sides=10, rings=2)
    cyl(B, "metal_dark", 0.025, 0.025, H - 0.02, H + 0.01, sides=6)  # operating nut
    for sgn in (-1, 1):
        tube(B, m, [[0, sgn * 0.08, H - 0.33], [0, sgn * 0.17, H - 0.33]], 0.045, sides=8)
    tube(B, m, [[0.08, 0, H - 0.4], [0.18, 0, H - 0.4]], 0.055, sides=8)
    return B


def proto_guardrail(it):
    B = Buf()
    m = _mat_name("steel", it.get("colour", (65, 68, 70)))
    w, h = it.get("width_m", 1.1) / 2, it.get("height_m", 1.1)
    for x in (-w, w):
        cyl(B, m, .055, .055, -.035, .014, cx=x)
    tube(B, m, [[-w, 0, -.05], [-w, 0, h-.04], [.04-w, 0, h],
                [w-.04, 0, h], [w, 0, h-.04], [w, 0, -.05]], .018, sides=10)
    tube(B, m, [[-w, 0, h*.49], [w, 0, h*.49]], .016, sides=10)
    return B


def proto_planter(it):
    B = Buf()
    clay = "paint_986342"
    cyl(B, clay, .16, .14, -BURY, .08, sides=16)
    cyl(B, clay, .13, .17, .08, .39, sides=16)
    cyl(B, clay, .184, .184, .39, .44, sides=16)
    disc(B, "paint_423529", .15, .442, sides=16)
    radii = [.09, .125, .11, .13, .095, .105, .08, .069, .05, .01]
    levels = np.linspace(.44, it.get("height_m", 1.9), len(radii))
    for i, (r0, r1) in enumerate(zip(radii, radii[1:])):
        cyl(B, "paint_384729", r0, r1, levels[i], levels[i+1], sides=11,
            top=i == len(radii)-2)
    return B


def proto_bin(it):
    B = Buf()
    H = float(it.get("height_m", 1.0))
    m = _mat_name("galv", it.get("colour", (110, 112, 110)))
    if it.get("shape") == "perforated cylinder":
        cyl(B, m, .23, .225, -BURY, H-.34, sides=32)
        cyl(B, "metal_dark", .20, .20, H-.34, H-.04, sides=32)
        for i in range(20):
            a = i*np.pi/10
            tube(B, m, [[.218*np.cos(t), .218*np.sin(t), H-.34+j*.15]
                        for j,t in enumerate([a, a+.16, a])], .019)
        cyl(B, m, .23, .23, H-.04, H, sides=32)
        return B
    cyl(B, m, 0.025, 0.025, -BURY, H - 0.05, sides=6, top=False)
    cyl(B, m, 0.17, 0.175, H - 0.42, H, sides=12, top=False, bottom=True, cx=0.2)
    disc(B, "metal_dark", 0.16, H - 0.03, sides=12, cx=0.2)
    return B


def proto_dog_bin(it):
    B = Buf()
    H = float(it.get("height_m", 1.27))
    m = _mat_name("paint", it.get("colour", (40, 90, 50)))
    cyl(B, "galv_bcbebe", 0.03, 0.03, -BURY, H - 0.4, sides=6, top=False)
    box(B, m, 0.03, 0.33, -0.175, 0.175, H - 0.45, H)
    box(B, "metal_dark", 0.33, 0.335, -0.12, 0.12, H - 0.12, H - 0.06, faces=("+x",))  # slot
    box(B, m, 0.03, 0.13, -0.09, 0.09, H - 0.75, H - 0.5)  # bag dispenser
    return B


def proto_cabinet(it):
    """Low open concrete service box (or a plain cabinet when taller)."""
    B = Buf()
    H = float(it.get("height_m", 0.25))
    w, d = 0.8, 0.6
    box(B, "concrete", -w / 2, w / 2, -d / 2, d / 2, -BURY, H, faces=("-y", "+x", "+y", "-x"))
    t = 0.07
    for x0, x1, y0, y1 in [(-w / 2, w / 2, -d / 2, -d / 2 + t), (-w / 2, w / 2, d / 2 - t, d / 2),
                           (-w / 2, -w / 2 + t, -d / 2 + t, d / 2 - t), (w / 2 - t, w / 2, -d / 2 + t, d / 2 - t)]:
        box(B, "concrete", x0, x1, y0, y1, H - 0.001, H, faces=("top",))
    zs = H - 0.12 if H > 0.15 else 0.008  # a low pit: its dark inside just above the grass, below the rim
    box(B, "soil_dark", -w / 2 + t, w / 2 - t, -d / 2 + t, d / 2 - t, zs, zs + 0.01, faces=("top",))
    return B


def proto_sculpture(it):
    """Stand-in for a one-off sculpture (SKILL: one-off objects): plinth from "base", then a block-faced disc standing
    on edge (faces toward local +-x = the item's heading) built from stepped slabs, and two fins on top. Reads right
    from the street at the measured size; not a portrait of the piece."""
    B = Buf()
    base = it.get("base", {}).get("size_m", [1.2, 2.2, 0.3])
    bx, by, bz = float(base[0]), float(base[1]), float(base[2])
    box(B, "concrete", -bx / 2, bx / 2, -by / 2, by / 2, -BURY, bz)
    H = float(it.get("height_m", 2.6))
    R = min(0.95, (H - bz) / 2.6)  # the fins rise ~0.6 R above the disc
    t = min(bx * 0.85, 1.1)
    zc = bz + R
    rng = np.random.default_rng(int(_key(it, "id"), 16) % 2**32)
    n = 7
    for k in range(n):  # stepped slabs: each row a slightly different thickness and offset, like the cast blocks
        z0, z1 = zc - R + 2 * R * k / n, zc - R + 2 * R * (k + 1) / n
        zm = (z0 + z1) / 2 - zc
        w = 2 * np.sqrt(max(R * R - zm * zm, 0.0)) + 0.06
        tk = t * rng.uniform(0.75, 1.0)
        dx = rng.uniform(-0.08, 0.08)
        box(B, "concrete", dx - tk / 2, dx + tk / 2, -w / 2, w / 2, z0, z1)
        if 1 <= k <= n - 2:  # a protruding block on the face
            y = rng.uniform(-w / 3, w / 3)
            box(B, "concrete", dx + tk / 2, dx + tk / 2 + 0.12, y - 0.18, y + 0.18, z0 + 0.03, z1 - 0.03)
    for y, h in ((-0.35 * R, 0.75 * R), (-0.05 * R, 0.6 * R)):  # the two fins on the upper left
        box(B, "concrete", -0.07, 0.07, y - 0.12, y + 0.12, zc + 0.7 * R, zc + R + h)
    return B


def proto_board(it, atlas):
    """Free-standing information board on two legs; both sides show a generated panel."""
    B = Buf()
    H = float(it.get("height_m", 2.9))
    m = _mat_name("galv", it.get("colour", (150, 150, 150)))
    w, h = (float(v) for v in it.get("panel_m", (1.0, 1.6)))  # panel width, height (m)
    for y in (-(w / 2 - 0.02), w / 2 - 0.02):
        cyl(B, m, 0.035, 0.035, -BURY, H, sides=6, cy=y)
    poster = "advertis" in str(it.get("shape", "")).lower() or "citylight" in it["id"]
    k = atlas.need(f"{'poster' if poster else 'board'}:{it['id']}", w, h)
    O = plate_outline("rect", w, h)
    return B, (k, O, np.c_[O[:, 0], O[:, 1] + H - 0.1 - h / 2], w, h)


def finish_board(B, spec, atlas):
    k, O, Oyz, w, h = spec
    # both sides show the panel; the back's u is mirrored so it reads correctly from behind
    slab(B, "sign_faces", "sign_back", Oyz, -0.03, 0.06, atlas.uv(k, O, w, h), atlas.uv(k, np.c_[-O[:, 0], O[:, 1]], w, h))


# ================================================================================================================
def _frame_dir(frame, heading_deg):
    h = np.radians(heading_deg)
    d = np.cos(h) * frame.u + np.sin(h) * frame.v
    return float(np.degrees(np.arctan2(d[1], d[0])))


def _M(xy, z, yaw_deg):
    c, s = np.cos(np.radians(yaw_deg)), np.sin(np.radians(yaw_deg))
    M = np.eye(4)
    M[:2, :2] = [[c, -s], [s, c]]
    M[:3, 3] = [xy[0], xy[1], z]
    return M


def _line_heading(line, p):
    """Heading (model frame) of the polyline segment nearest to p."""
    L = np.asarray(line, float)
    best, h = 1e9, 0.0
    for a, b in zip(L[:-1], L[1:]):
        d = b - a
        t = np.clip((p - a) @ d / (d @ d), 0, 1)
        dist = np.linalg.norm(a + t * d - p)
        if dist < best:
            best, h = dist, float(np.degrees(np.arctan2(d[1], d[0])))
    return h


def _along(line, spacing, margin=0.5):
    L = np.asarray(line, float)
    seg = np.linalg.norm(np.diff(L, axis=0), axis=1)
    cum = np.r_[0, np.cumsum(seg)]
    n = max(1, int((cum[-1] - 2 * margin) / spacing) + 1)
    ss = np.linspace(margin, cum[-1] - margin, n) if n > 1 else [cum[-1] / 2]
    out = []
    for s in ss:
        i = min(np.searchsorted(cum, s, side="right") - 1, len(seg) - 1)
        out.append(L[i] + (L[i + 1] - L[i]) * (s - cum[i]) / seg[i])
    return np.array(out)


def _key(it, *fields):
    return hashlib.md5(json.dumps({f: it.get(f) for f in fields}, sort_keys=True, default=str).encode()).hexdigest()[:8]


def plan(items):
    """Instances of every upright item: (instance id, item, prototype kind, prototype key, (a, b), heading_deg, note)."""
    out = []
    groups = defaultdict(list)
    for it in items:
        if it["kind"] == "other" and "board" in it.get("shape", ""):
            groups[re.sub(r"_\d+$", "", it["id"])].append(it)
    for it in items:
        kind, iid = it["kind"], it["id"]
        if kind in FLAT_KINDS or kind in ("chain", "fence"):
            continue  # flat items are decals; chains and fences are built along their lines in world space
        ab = np.asarray(it["at"], float)
        hd = float(it.get("heading_deg", 0.0))
        if kind == "lamp_post":
            fields = ("height_m", "base", "colour")
            if it.get("head_type") == "twin_globe":
                fields += ("head_type",)
            out.append((iid, it, "lamp", "lamp_" + _key(it, *fields), ab, hd, ""))
        elif kind == "sign":
            out.append((iid, it, "sign", "sign_" + _key(it, "plates", "post_height_m", "height_m", "colour", "base", "posts_u", "frame"), ab, hd, ""))
        elif kind == "bollard" and "line" in it:
            pts = np.linspace(*np.asarray(it["line"], float)[[0, -1]], int(it.get("count", 2)))
            h = _line_heading(it["line"], pts[0])
            for k, p in enumerate(pts):
                out.append((f"{iid}_{k}", it, "flexpost", "flex_" + _key(it, "height_m"), p, h, "spaced evenly along the line"))
        elif kind == "bollard":
            out.append((iid, it, "dome", "dome_" + _key(it, "height_m"), ab, hd, ""))
        elif kind == "other" and "hoop" in it.get("shape", ""):
            pts = np.asarray(it["points"], float) if "points" in it else _along(it["line"], 2.2)
            note = "" if "points" in it else "INFERRED: hoops spaced ~2.2 m along the traced line"
            for k, p in enumerate(pts):
                out.append((f"{iid}_{k}", it, "hoop", "hoop_" + _key(it, "height_m", "colour"), p, _line_heading(it.get("line", pts), p), note))
        elif kind == "other" and "board" in it.get("shape", ""):
            g = groups[re.sub(r"_\d+$", "", iid)]
            if "heading_deg" not in it and len(g) >= 2:
                P = np.array([x["at"] for x in g], float)
                d = P[-1] - P[0]
                hd = float(np.degrees(np.arctan2(d[1], d[0]))) + 90  # face across the row (two-sided)
            out.append((iid, it, "board", "board_" + _key(it, "height_m", "colour") + re.sub(r"_\d+$", "", iid)[-6:], ab, hd, ""))
        elif kind == "post":
            out.append((iid, it, "post", "post_" + _key(it, "height_m", "colour", "shape"), ab, hd, ""))
        elif kind == "sculpture":
            out.append((iid, it, "sculpture", "sculpture_" + _key(it, "id"), ab, hd, "stand-in for a one-off object"))
        elif kind in ("guardrail", "planter") or (kind == "bin" and it.get("shape") == "perforated cylinder"):
            key = _key(it, "height_m", "width_m", "colour", "shape")
            out.append((iid, it, kind, f"{kind}_{key}", ab, hd, ""))
        elif kind in ("hydrant", "bin", "dog_bin", "cabinet"):
            out.append((iid, it, kind, f"{kind}_" + _key(it, "height_m", "colour"), ab, hd, ""))
        else:
            out.append((iid, it, "post", "post_" + _key(it, "height_m", "colour", "shape"), ab, hd, f"unknown kind {kind}: drawn as a post"))
    return out


def _fence_tex():
    """1 m wide, full-height strip of corrugated galvanised sheet: vertical ribs every ~7.6 cm, a dark lap joint at
    each 1 m panel edge, faint rust/dirt towards the bottom."""
    W, H = 256, 256
    x = (np.arange(W) + 0.5) / W
    y = (np.arange(H) + 0.5) / H  # 0 at the top
    rib = 0.5 + 0.5 * np.sin(2 * np.pi * x * 13)
    tone = 150 + 55 * rib  # lit and shaded flanks of the ribs
    img = np.repeat(tone[None, :], H, 0)
    img = img * (1 - 0.18 * np.clip((y[:, None] - 0.85) / 0.15, 0, 1))  # splash dirt at the foot
    img[:, :3] *= 0.45
    img[:, -2:] *= 0.6
    rng = np.random.default_rng(3)
    img *= 1 + 0.03 * rng.normal(size=img.shape)
    rgb = np.dstack([img * 0.99, img, img * 1.01])
    rgb[int(H * 0.04):int(H * 0.06)] *= 0.8  # top rail
    return Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8))


def _galvanised_tex(n=512, seed=11):
    """Tileable hot-dip galvanised steel, 0.5 m per tile (the furniture UVs): spangle (zinc crystals 1-4 cm, each a
    little lighter or darker with a soft gradient across it), faint streaks along v (rolling / run-off), a few dull
    weathered patches. Neutral grey around 1, multiplied by each metal colour."""
    rng = np.random.default_rng(seed)
    from scipy.spatial import cKDTree
    k = 900  # crystals per 0.5 m tile: ~1.7 cm
    pts = rng.random((k, 2))
    tiled = np.concatenate([pts + [dx, dy] for dx in (-1, 0, 1) for dy in (-1, 0, 1)])
    yy, xx = np.mgrid[0:n, 0:n] / n
    _, idx = cKDTree(tiled).query(np.c_[xx.ravel(), yy.ravel()])
    idx = idx % k
    tone = rng.normal(0, 0.045, k)
    ang = rng.uniform(0, 2 * np.pi, k)
    cen = pts[idx]
    dx = (xx.ravel() - cen[:, 0] + 0.5) % 1 - 0.5
    dy = (yy.ravel() - cen[:, 1] + 0.5) % 1 - 0.5
    grad = (dx * np.cos(ang[idx]) + dy * np.sin(ang[idx])) * 1.6  # sheen across each crystal
    sp = (1 + tone[idx] + grad).reshape(n, n)
    streak = 1 + 0.025 * np.repeat(rng.normal(size=(1, n)), n, 0)  # along v
    streak = np.roll(streak, 0, 1)
    dull = 1 - 0.06 * np.clip(_periodic_noise(n, 2.5, seed + 1), 0, None)
    g = np.clip(sp * streak * dull, 0.75, 1.25)
    img = 205 * g
    return Image.fromarray(np.clip(np.dstack([img * 0.985, img, img * 1.01]), 0, 255).astype(np.uint8))


def _materials(atlas_img):
    rng = np.random.default_rng(5)
    g = 1 + 0.05 * _periodic_noise(64, 1.6, 7) + 0.03 * rng.normal(size=(64, 64))
    grain = Image.fromarray(np.clip(235 * g, 0, 255).astype(np.uint8)).convert("RGB")
    grain_mean = np.asarray(grain, float).mean() / 255
    # dome side: white concrete with four slanted red stripes on the upper straight part
    W, H = 256, 64
    yy, xx = np.mgrid[0:H, 0:W] + 0.5
    circ, side = 2 * np.pi * 0.3, 0.35
    xm, zm = xx / W * circ, (H - yy) / H * side - 0.05  # metres round and up (v=0 at z=-0.05)
    slant = 1 / np.tan(np.radians(60))
    m = np.zeros((H, W), bool)
    for k in range(4):
        x0 = k * circ / 4 + (zm - 0.08) * slant
        m |= (zm > 0.08) & (zm < 0.28) & ((xm - x0) % circ < 0.08)
    conc = (232 * (1 + 0.04 * _periodic_noise(64, 1.5, 9)))[np.arange(H)[:, None] % 64, np.arange(W)[None, :] % 64]
    dome = np.dstack([conc, conc, conc * 0.975])
    dome[m] = [205, 35, 35]
    dome_img = Image.fromarray(np.clip(dome, 0, 255).astype(np.uint8))

    def flat(rgb, rough=0.6, metal=0.0):
        return {"rgb": rgb, "rough": rough, "metal": metal, "tex": None}

    def tinted(rgb, rough, metal):
        return {"rgb": tuple(c / grain_mean for c in rgb), "rough": rough, "metal": metal, "tex": grain}

    galv_img = _galvanised_tex()
    galv_mean = np.asarray(galv_img, float).mean() / 255

    def galvanised(rgb, rough, metal):
        return {"rgb": tuple(min(255, c / galv_mean) for c in rgb), "rough": rough, "metal": metal, "tex": galv_img}

    fixed = {
        "concrete": tinted(CONCRETE, 0.9, 0.0),
        # retroreflective sheeting on aluminium plate: a metallic sheen on the face, bare aluminium at the back
        "sign_faces": {"rgb": (255, 255, 255), "rough": 0.28, "metal": 0.35, "tex": atlas_img},
        "sign_back": galvanised((176, 178, 177), 0.32, 0.85),  # aluminium / galvanised backs, light grey in the photos
        "lamp_head": flat((92, 94, 96), 0.5, 0.3),
        "lamp_lens": flat((228, 228, 220), 0.25),
        "dome": {"rgb": (255, 255, 255), "rough": 0.8, "metal": 0.0, "tex": dome_img},
        "refl_red": flat((205, 35, 35), 0.35), "refl_white": flat((242, 242, 238), 0.35),
        "refl_orange": flat(ORANGE, 0.35), "rubber_black": flat((32, 32, 32), 0.8),
        "metal_dark": flat((45, 45, 45), 0.5, 0.4), "soil_dark": flat((52, 46, 40), 0.95),
        "fence_sheet": {"rgb": (255, 255, 255), "rough": 0.45, "metal": 0.3, "tex": _fence_tex()},
    }

    def spec(name):
        if name in fixed:
            return fixed[name]
        prefix, hx = name.rsplit("_", 1)
        rgb = tuple(int(hx[i:i + 2], 16) for i in (0, 2, 4))
        if prefix == "galv":
            return galvanised(rgb, 0.4, 0.75)  # galvanised posts, lamp poles and frames: spangled metal
        if prefix == "steel":
            return galvanised(rgb, 0.45, 0.6)
        return flat(rgb, 0.55)

    return spec


def material_semantics(name, plastic=()):
    """What a furniture material is (p3d.semantics), by its short name (the GLB name is "furniture_<name>").
    plastic: names used for plastic parts (chains / ropes) whatever their prefix."""
    from .semantics import sem

    if name == "lamp_lens":
        return sem("lamp_lens", "object", "glass")
    if name == "soil_dark":  # the open inside of a service pit
        return sem("soil", "object", "soil")
    if name in ("concrete", "dome"):
        return sem("furniture", "object", "concrete")
    if name in plastic or name.startswith(("refl_", "rubber")):
        return sem("furniture", "object", "plastic")
    return sem("furniture", "object", "metal")  # galvanised / painted steel, sign plates, lamp heads, fence sheet


# collision stand-ins per prototype kind: (shape, radius_m) for cylinders; boxes come from the prototype's bounds
COLLISION = {"lamp": ("cylinder", 0.15), "dome": ("cylinder", 0.26), "flexpost": ("cylinder", 0.05),
             "post": ("cylinder", 0.03), "hydrant": ("cylinder", 0.15), "bin": ("cylinder", 0.18),
             "hoop": ("box", None), "dog_bin": ("box", None), "cabinet": ("box", None), "sculpture": ("box", None),
             "board": ("box", None)}
INTERACTIVE = {"bin", "dog_bin", "hydrant", "bench", "board"}
_FRAME = []  # the model frame of the build in progress (applies_to headings -> local yaw)


def _plate_info(p):
    """A sign plate for instances.json: the layer's fields, with its code (current Slovenian numbering) when the layer
    has one (the legacy "II-xx" numbers inside some meanings are not codes)."""
    keep = ("shape", "colour", "meaning", "code", "role", "applies_to", "face", "size_m", "bottom_m", "offset_m", "text")
    e = {k: p[k] for k in keep if k in p}
    if isinstance(p.get("code_stage1"), dict) and "confidence" in p["code_stage1"]:
        e["code_confidence"] = p["code_stage1"]["confidence"]
    return e


def _proto_bounds(B):
    """Local bounds (z-up, +x = heading) of a prototype above the ground: (lo, hi) over all its materials."""
    V = np.vstack([np.vstack(B.v[m]) for m in B.v])
    V = V[V[:, 2] >= -0.01] if (V[:, 2] >= -0.01).any() else V
    return V.min(0), V.max(0)


def _instance_record(iid, it, pk, B, xy, z, yaw, nodes, note):
    """One entry of instances.json for a placed prototype (positions in the model's local frame)."""
    lo, hi = _proto_bounds(B)
    H = float(max(hi[2], 0.0))
    ext = (hi - lo)
    rec = {"id": iid, "kind": it["kind"], "type": pk, "nodes": nodes, "position_m": [round(float(xy[0]), 3), round(float(xy[1]), 3), round(z, 3)],
           "yaw_deg": round(yaw, 1)}
    shape, r = COLLISION.get(pk, ("box", None))
    c = (lo + hi) / 2
    if pk == "sign":
        posts = [float(u) for u in it.get("posts_u", [-0.5, 0.5] if "two" in str(it.get("base", "")) else [0.0])]
        post_top = float(max(it.get("post_height_m", it.get("height_m", 2.5)) or 2.5, H - 0.05))
        if len(posts) == 1:
            shape, r, c = "cylinder", 0.05, np.array([0.0, posts[0], 0.0])
        else:
            shape, c = "box", np.array([0.0, (min(posts) + max(posts)) / 2, 0.0])
            ext = np.array([0.1, max(posts) - min(posts) + 0.1, post_top])
        rec["plates"] = [_plate_info(p) for p in it.get("plates", [])]
        if it.get("role"):
            rec["role"] = it["role"]
        if isinstance(it.get("applies_to"), dict):
            at = dict(it["applies_to"])
            if at.get("traffic_heading_deg") is not None:  # model frame -> local frame (counter-clockwise from east)
                at["traffic_yaw_deg"] = round(_frame_dir(_FRAME[0], float(at["traffic_heading_deg"])), 1) if _FRAME else None
            rec["applies_to"] = at
    if shape == "cylinder":
        if pk == "post" and it.get("shape") == "cast iron":
            r = .085
        if pk == "lamp":
            base = lamp_base(it.get("base", {}))
            r = max(r, base[1] / 2, base[2] / 2) if base[0] != "none" else 0.13
        size = {"height_m": round(H, 2), "radius_m": round(float(r), 3)}
        col = {"shape": "cylinder", "radius_m": round(float(r), 3), "height_m": round(H, 2),
               "offset_m": [round(float(c[0]), 3), round(float(c[1]), 3)] if pk in ("bin", "sign") else [0.0, 0.0]}
    else:
        size = {"height_m": round(H, 2), "extents_m": np.round([ext[0], ext[1], H], 3).tolist()}
        col = {"shape": "box", "extents_m": np.round([ext[0], ext[1], H if pk != "sign" else ext[2]], 3).tolist(),
               "offset_m": [round(float(c[0]), 3), round(float(c[1]), 3)]}
    rec.update({"size": size, "collision": col, "interactive": it["kind"] in INTERACTIVE or pk in INTERACTIVE,
                "height_m": it.get("post_height_m", it.get("height_m")), "confidence": it.get("confidence")})
    if note:
        rec["note"] = note
    return rec


C_ZUP_TO_GLTF = np.array([[1, 0, 0, 0], [0, 0, 1, 0], [0, -1, 0, 0], [0, 0, 0, 1]], float)


def build_furniture(items, frame, terrain, y_up=True, report=None):
    """trimesh.Scene of every upright item. y_up: glTF axes (x, z, -y) like the ground GLB; else local z-up."""
    items = [it for it in items if it.get("kind") not in FLAT_KINDS]
    _FRAME[:] = [frame]
    atlas = Atlas()
    protos, sign_plates, boards = {}, {}, {}
    inst = plan(items)
    for iid, it, pk, key, ab, hd, note in inst:
        if key in protos:
            continue
        if pk == "lamp":
            protos[key] = proto_lamp(it)
        elif pk == "sign":
            B, flatp, r = proto_sign(it, atlas)
            protos[key], sign_plates[key] = B, (flatp, r)
        elif pk == "board":
            B, spec = proto_board(it, atlas)
            protos[key], boards[key] = B, spec
        else:
            protos[key] = {"dome": proto_dome, "flexpost": proto_flexpost, "hoop": proto_hoop, "post": proto_post,
                           "hydrant": proto_hydrant, "bin": proto_bin, "dog_bin": proto_dog_bin, "cabinet": proto_cabinet,
                           "guardrail": proto_guardrail, "planter": proto_planter, "sculpture": proto_sculpture}[pk](it)
    atlas_img = atlas.pack()
    for key, (flatp, r) in sign_plates.items():
        finish_sign(protos[key], flatp, r, atlas)
    for key, spec in boards.items():
        finish_board(protos[key], spec, atlas)

    # chains / ropes between two posts: catenary-like sag, world coordinates
    world = Buf()
    plastic, world_inst = set(), []
    by_id = {it["id"]: it for it in items}
    for it in items:
        if it["kind"] != "chain":
            continue
        a, b = by_id.get(it["from"]), by_id.get(it["to"])
        if a is None or b is None:
            continue
        ends = []
        for p in (a, b):
            xy = frame.to_world([*p["at"], 0])[:2]
            ends.append([*xy, float(terrain(xy[None])[0]) + float(p.get("height_m", 1.0)) - 0.05])
        P0, P1 = np.array(ends)
        t = np.linspace(0, 1, 17)[:, None]
        P = P0 + (P1 - P0) * t
        P[:, 2] -= 4 * float(it.get("sag_m", 0.3)) * (t[:, 0] * (1 - t[:, 0]))
        tube(world, _mat_name("paint", it.get("colour", (200, 200, 195))), P, 0.008, sides=4)
        plastic.add(_mat_name("paint", it.get("colour", (200, 200, 195))))
        world_inst.append({"id": it["id"], "kind": "chain", "type": "chain", "nodes": [f"chains|{_mat_name('paint', it.get('colour', (200, 200, 195)))}"],
                           "position_m": np.round(P0, 3).tolist(), "yaw_deg": round(float(np.degrees(np.arctan2(*(P1 - P0)[1::-1]))), 1),
                           "line_m": np.round(P, 3).tolist(), "size": {"length_m": round(float(np.linalg.norm((P1 - P0)[:2])), 2),
                                                                         "sag_m": float(it.get("sag_m", 0.3))},
                           "collision": {"shape": "none"}, "interactive": False, "from": it["from"], "to": it["to"]})

    # fences (construction hoarding): corrugated sheet panels between posts along the line, following the ground
    for it in items:
        if it["kind"] != "fence":
            continue
        line = np.asarray(it["line"], float)
        H = float(it.get("height_m", 2.0))
        seg = np.linalg.norm(np.diff(line, axis=0), axis=1)
        cum = np.r_[0, np.cumsum(seg)]
        ss = np.unique(np.r_[np.arange(0, cum[-1], 0.5), cum])
        P = np.array([np.interp(ss, cum, line[:, 0]), np.interp(ss, cum, line[:, 1])]).T
        W = np.array([frame.to_world([*q, 0])[:2] for q in P])
        Z = terrain(W)
        V, F, UV = [], [], []
        for k, (w, z, u) in enumerate(zip(W, Z, ss)):
            V += [[*w, z - 0.03], [*w, z + H]]
            UV += [[u / 1.0, 0.0], [u / 1.0, 1.0]]
            if k:
                a = 2 * (k - 1)
                F += [[a, a + 2, a + 3], [a, a + 3, a + 1]]
        world.add("fence_sheet", np.asarray(V), F, np.asarray(UV))
        sp = float(it.get("post_spacing_m", 3.5))
        for u in np.arange(0, cum[-1] + 1e-6, sp):
            q = np.array([np.interp(u, cum, line[:, 0]), np.interp(u, cum, line[:, 1])])
            w = frame.to_world([*q, 0])[:2]
            z = float(terrain(w[None])[0])
            tube(world, "galv_8c8e8c", np.array([[*w, z - 0.05], [*w, z + H + 0.05]]), 0.03, sides=6)
        # collision: one thin box per straight piece of the line (local metres, yaw counter-clockwise from east)
        Wl = np.array([frame.to_world([*q, 0])[:2] for q in line])
        boxes = []
        for a_, b_ in zip(Wl[:-1], Wl[1:]):
            d = b_ - a_
            zc = float(np.mean(terrain(np.array([a_, b_]))))
            boxes.append({"centre_m": np.round([*(a_ + b_) / 2, zc], 3).tolist(), "extents_m": [round(float(np.linalg.norm(d)), 3), 0.05, H],
                          "yaw_deg": round(float(np.degrees(np.arctan2(d[1], d[0]))), 1)})
        world_inst.append({"id": it["id"], "kind": "fence", "type": "fence", "nodes": ["chains|fence_sheet", "chains|galv_8c8e8c"],
                           "position_m": [round(float(Wl[0][0]), 3), round(float(Wl[0][1]), 3), round(float(terrain(Wl[:1])[0]), 3)],
                           "yaw_deg": boxes[0]["yaw_deg"] if boxes else 0.0, "line_m": np.round(Wl, 3).tolist(),
                           "size": {"height_m": H, "length_m": round(float(cum[-1]), 2)},
                           "collision": {"shape": "box", "boxes": boxes}, "interactive": False})

    spec = _materials(atlas_img)
    mats = {}

    def material(name):
        if name not in mats:
            s = spec(name)
            rgba = [*np.clip(srgb_to_linear(np.clip(s["rgb"], 0, 255)), 0, 1).tolist(), 1.0]
            mats[name] = trimesh.visual.material.PBRMaterial(
                name=f"furniture_{name}", baseColorFactor=rgba, baseColorTexture=s["tex"],
                metallicFactor=s["metal"], roughnessFactor=s["rough"], doubleSided=name.startswith(("sign", "fence")))
        return mats[name]

    C = C_ZUP_TO_GLTF if y_up else np.eye(4)
    scene = trimesh.Scene()
    geoms = {}

    def geom(key, mat, B):
        gname = f"{key}|{mat}"
        if gname not in geoms:
            V, F, UV = B.arrays(mat)
            V = V @ C[:3, :3].T
            mesh = trimesh.Trimesh(V, F, process=False)
            mesh.visual = trimesh.visual.TextureVisuals(uv=UV, material=material(mat))
            if mat == "dome":
                _ = mesh.vertex_normals  # cached normals are exported: smooth shading on the round bollards
            geoms[gname] = mesh
        return gname, geoms[gname]

    used = set()
    placed, records = [], []
    for iid, it, pk, key, ab, hd, note in inst:
        xy = frame.to_world([*ab, 0])[:2]
        z = float(terrain(np.asarray(xy)[None])[0])
        yaw = _frame_dir(frame, hd)
        M = C @ _M(xy, z, yaw) @ C.T
        B = protos[key]
        nodes = []
        for mat in B.v:
            gname, mesh = geom(key, mat, B)
            node = f"{iid}|{mat}"
            nodes.append(node)
            if gname not in used:
                scene.add_geometry(mesh, node_name=node, geom_name=gname, transform=M)
                used.add(gname)
            else:
                scene.graph.update(frame_to=node, frame_from=scene.graph.base_frame, matrix=M, geometry=gname)
        placed.append({"id": iid, "kind": it["kind"], "proto": key, "xyz": [float(xy[0]), float(xy[1]), z], "ab": [float(ab[0]), float(ab[1])],
                       "heading_deg": round(hd, 1), "yaw_deg": round(yaw, 1), "triangles": B.triangles(), "note": note})
        records.append(_instance_record(iid, it, pk, B, xy, z, yaw, nodes, note))
    for mat in world.v:
        V, F, UV = world.arrays(mat)
        mesh = trimesh.Trimesh(V @ C[:3, :3].T, F, process=False)
        mesh.visual = trimesh.visual.TextureVisuals(uv=UV, material=material(mat))
        scene.add_geometry(mesh, node_name=f"chains|{mat}", geom_name=f"chains|{mat}")
    # what the materials are (GLB material extras, p3d.semantics), the instance list (instances.json) and the
    # prototypes in their local frames (orientation check: p3d.orient)
    scene.metadata["material_semantics"] = {f"furniture_{n}": material_semantics(n, plastic) for n in mats}
    scene.metadata["instances"] = records + world_inst
    if report is not None:
        report["prototypes_built"] = protos  # Buf per prototype key, local z-up (+x = heading)
        report["world_buf"] = world  # chains, ropes and fences in world coordinates
        report["proto_of"] = {iid: key for iid, it, pk, key, *_ in inst}
    if report is not None:
        report["instances"] = placed
        report["prototypes"] = len(protos)
        report["triangles_drawn"] = sum(p["triangles"] for p in placed) + world.triangles()
        report["triangles_stored"] = sum(len(m.faces) for m in geoms.values()) + world.triangles()
        report["atlas_px"] = list(atlas_img.size)
        report["faces"] = sorted({k[0] for k in atlas.regions})
        report["adjusted_plates"] = {iid: [(p["meaning"], p["bottom_m_given"], p["bottom_m"]) for p in sign_plates[key][0] if "bottom_m_given" in p]
                                     for iid, it, pk, key, *_ in inst if pk == "sign" and any("bottom_m_given" in p for p in sign_plates[key][0])}
    return scene


def furniture_instances(items, frame, terrain):
    """signs.json-style list: one entry per upright instance (id, kind, type, position in the local frame, heading).

    position: local frame metres (x east, y north, z = ground under the item); heading_deg: model frame (0 = +a);
    yaw_deg: local frame, counter-clockwise from +x (east) — the direction a sign's face or a lamp's arm points."""
    out = []
    for iid, it, pk, key, ab, hd, note in plan([it for it in items if it.get("kind") not in FLAT_KINDS]):
        xy = frame.to_world([*ab, 0])[:2]
        z = float(terrain(np.asarray(xy)[None])[0])
        e = {"id": iid, "kind": it["kind"], "type": pk, "model": key, "position": [round(float(xy[0]), 3), round(float(xy[1]), 3), round(z, 3)],
             "ab": [round(float(ab[0]), 3), round(float(ab[1]), 3)], "heading_deg": round(hd, 1), "yaw_deg": round(_frame_dir(frame, hd), 1),
             "height_m": it.get("post_height_m", it.get("height_m")), "confidence": it.get("confidence")}
        if pk == "sign":
            e["plates"] = [{k: p[k] for k in ("shape", "colour", "meaning", "size_m", "bottom_m") if k in p} for p in it.get("plates", [])]
        if note:
            e["note"] = note
        out.append(e)
    return out


signs_json = furniture_instances


def export_furniture(items, frame, terrain, path, instances_path=None):
    """Write the furniture GLB (and the instance list next to it); returns counts, triangles and bytes."""
    from .glb import dedupe_images

    rep = {}
    scene = build_furniture(items, frame, terrain, report=rep)
    path = Path(path)
    scene.export(path, include_normals=True)
    dedupe_images(path)
    info = furniture_instances(items, frame, terrain)
    (Path(instances_path) if instances_path else path.with_suffix(".json")).write_text(json.dumps(info, indent=1))
    counts = defaultdict(int)
    for e in info:
        counts[e["kind"]] += 1
    rep.update({"bytes": path.stat().st_size, "counts": dict(counts), "glb": str(path)})
    return rep


if __name__ == "__main__":  # self-test: build every item of the layer, write a preview GLB and print the totals
    import sys

    from models.nw_street_ground import AREA, FRAME
    from p3d.area import Area
    from tools.common import ROOT

    out = Path(sys.argv[1] if len(sys.argv) > 1 else "out/furniture_preview.glb")
    out.parent.mkdir(parents=True, exist_ok=True)
    layer = json.loads((ROOT / "models/data/layers/furniture.json").read_text())
    T = Area(ROOT / AREA).terrain
    rep = export_furniture(layer["items"], FRAME, T, out)
    print(json.dumps({k: v for k, v in rep.items() if k != "instances"}, indent=1))
