# -*- coding: utf-8 -*-
"""Thommy: a confused, clever-but-lazy 18-year-old student.

Standalone generator for the character, the study table / stools / books, and
the presentation renders.  Thommy uses the same object-level, vertex-painted
rig style as the Townsfolk and Famnit characters: no armature, no textures.

Run headless:
    /snap/blender/current/blender -b --factory-startup --python-exit-code 1 \
        -P art/thommy/build.py -- --no-render

The `--no-render` flag skips the (Cycles CPU) presentation renders while still
building, saving and exporting everything.  Optional presentation flags:
`--closeup`, `--test-ponder`, `--test-walk`, `--hero`, `--furniture`.
"""
from __future__ import annotations

import math
import os
import sys
from math import copysign, cos, pi, radians, sin, sqrt, tau
from pathlib import Path

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

ROOT = Path(__file__).resolve().parents[2]
ART = Path(__file__).resolve().parent
OUT = ROOT / "assets" / "models" / "thommy"

SCENE = bpy.context.scene
COL_THOMMY = None
PAINT = None
_COL_CACHE = {}

# Global geometry buffers used by the extracted Famnit helpers.
pivot = Vector((0, 0, 0))
vs = []
fs = []
cs = []
sm = []

# ---------------------------------------------------------------------------
# Palette
# ---------------------------------------------------------------------------
SKIN = "eabf98"
SKIN_LIGHT = "f9dab6"
SKIN_SHADE = "b77f60"
LIP = "8f5548"
LIP_LIGHT = "b47b69"
TEETH = "f2eadc"
MOUTH = "3d1c22"

HAIR = "4a3322"
HAIR2 = "5b3f2a"
HAIR3 = "6b4c34"
BROW = "332218"
BROW2 = "422c1e"
GLASS = "22252d"

HOOD = "3e7d75"
HOOD_D = "2b5a54"
HOOD_L = "609d95"
TEE = "efe3cd"

JEANS = "2c3951"
JEANS_L = "455b7e"
JEANS_D = "1e2736"

CANVAS = "d8ccb5"
CANVAS_D = "b6a88e"
RUBBER = "f1e8d6"
LACE = "f8f1e1"
STRIPE = "262a31"
PATCH = "e2d8c2"

BEANIE = "c1913f"
BEANIE_D = "9d7129"
BEANIE_L = "d7ad55"
BEANIE_TAG = "f2e3c5"

BAG = "b85b2f"
BAG_D = "8d4121"
BAG_L = "d47743"
LEATHER = "4d2e20"
BRASS = "e3ae4a"
STITCH = "f2dfbd"
BOTTLE = "3d8691"
BOTTLE_CAP = "294750"
NOTEBOOK = "3d8f90"

# Rest positions of the limb chains (world space, character faces -Y).
HIPS_PIVOT = Vector((0.0, 0.0, 0.865))
WAIST_PIVOT = Vector((0.0, 0.0, 0.930))
NECK_PIVOT = Vector((0.0, 0.0, 1.280))
BAG_PIVOT = Vector((0.09, 0.24, 1.01))

ARM = {
    -1: {
        "shoulder": Vector((-0.205, 0.0, 1.145)),
        "elbow": Vector((-0.250, 0.0, 0.930)),
        "hand": Vector((-0.255, -0.025, 0.715)),
    },
    1: {
        "shoulder": Vector((0.205, 0.0, 1.145)),
        "elbow": Vector((0.250, 0.0, 0.930)),
        "hand": Vector((0.255, -0.025, 0.715)),
    },
}
LEG = {
    -1: {"hip": Vector((-0.105, 0.0, 0.865)), "knee": Vector((-0.105, 0.0, 0.500))},
    1: {"hip": Vector((0.105, 0.0, 0.865)), "knee": Vector((0.105, 0.0, 0.500))},
}

HEAD_ROWS = [
    (0.0, -0.036, 1.286, 0.079, 0.094),
    (0.0, -0.018, 1.340, 0.146, 0.142),
    (0.0, 0.000, 1.458, 0.186, 0.180),
    (0.0, 0.008, 1.592, 0.180, 0.170),
    (0.0, 0.010, 1.690, 0.097, 0.097),
]
EYE_X = 0.078
EYE_Z = 1.462

TORSO_ROWS = [
    (0.0, 0.000, 0.800, 0.206, 0.172),
    (0.0, 0.000, 0.875, 0.190, 0.150),
    (0.0, 0.000, 1.075, 0.218, 0.176),
    (0.0, 0.000, 1.185, 0.212, 0.142),
    (0.0, 0.000, 1.245, 0.090, 0.088),
]
# The Famnit front_y/plastron helpers use a compact (z, rx, ry) profile.
TORSO_PROFILE = [(z, rx, ry) for _cx, _cy, z, rx, ry in TORSO_ROWS]

# ---------------------------------------------------------------------------
# Shared vertex-paint geometry / face helpers (adapted from Famnit)
# ---------------------------------------------------------------------------
# Geometry and face helpers adapted from art/famnit/build.py.

# --- col ---
def col(c):
    """sRGB hex -> linear RGBA tuple (cached)."""
    if isinstance(c, tuple):
        return c
    if c in _COL_CACHE:
        return _COL_CACHE[c]
    s = c.lstrip("#")
    v = tuple((int(s[i:i + 2], 16) / 255.0) ** 2.2 for i in (0, 2, 4)) + (1.0,)
    _COL_CACHE[c] = v
    return v

# --- mix ---
def mix(c1, c2, t):
    a = col(c1)
    b = col(c2)
    return tuple(a[i] * (1.0 - t) + b[i] * t for i in range(4))

# --- shade ---
def shade(c, k):
    """Brighten/darken a colour (linear multiplier)."""
    r, g, b, a = col(c)
    return (min(1.0, r * k), min(1.0, g * k), min(1.0, b * k), 1.0)

# --- rings ---
def rings(rows, c, n=12, rot=(0, 0, 0), pos=(0, 0, 0), phase=0, cap=True, smooth=True):
    """Elliptical loft. rows: [(cx, cy, z, rx, ry), ...] in local space."""
    start = len(vs)
    m = Euler(rot, "XYZ").to_matrix()
    color = col(c)
    for i, (x, y, z, a, b) in enumerate(rows):
        for j in range(n):
            t = tau * j / n + phase
            q = m @ Vector((x + a * cos(t), y + b * sin(t), z)) + Vector(pos) - pivot
            vs.append(q)
            cs.append(color)
            if i:
                k = start + i * n + j
                l = start + i * n + (j + 1) % n
                fs.append((k - n, l - n, l, k))
                sm.append(smooth)
    if cap:
        fs.append(tuple(reversed(range(start, start + n))))
        sm.append(smooth)
        fs.append(tuple(range(len(vs) - n, len(vs))))
        sm.append(smooth)

# --- ball ---
def ball(p, r, c, tilt=0, n=10, rot=None, smooth=True):
    """Ellipsoid built from latitude rings; r=(rx, ry, rz)."""
    a, b, h = r
    rr = (0, tilt, 0) if rot is None else rot
    rows = [
        (0, 0, h * sin(i * 0.38), max(a * cos(i * 0.38), 0.001), max(b * cos(i * 0.38), 0.001))
        for i in range(-4, 5)
    ]
    rings(rows, c, n=n, rot=rr, pos=p, smooth=smooth)

# --- rod ---
def rod(a, b, r, c, end=None, n=8, smooth=True):
    A = Vector(a)
    B = Vector(b)
    d = B - A
    if d.length < 1e-7:
        return
    e = r if end is None else end
    rot = d.to_track_quat("Z", "Y").to_euler()
    rings([(0, 0, 0, r, r), (0, 0, d.length, e, e)], c, n=n, rot=rot, pos=A, smooth=smooth)

# --- line ---
def line(points, r, c, n=6):
    pts = [Vector(p) for p in points]
    for i in range(len(pts) - 1):
        rod(pts[i], pts[i + 1], r, c, n=n)

# --- torus ---
def torus(p, R, r, c, rot=(0, 0, 0), M=14, K=5, smooth=True):
    """Torus in local XY plane (axis Z), transformed by rot and translated to p."""
    start = len(vs)
    m = Euler(rot, "XYZ").to_matrix()
    color = col(c)
    pos = Vector(p)
    for i in range(M):
        a = tau * i / M
        ca, sa = cos(a), sin(a)
        for j in range(K):
            b = tau * j / K
            cb, sb = cos(b), sin(b)
            q = Vector(((R + r * cb) * ca, (R + r * cb) * sa, r * sb))
            vs.append(m @ q + pos - pivot)
            cs.append(color)
    for i in range(M):
        i2 = (i + 1) % M
        for j in range(K):
            j2 = (j + 1) % K
            a = start + i * K + j
            b = start + i2 * K + j
            c2 = start + i2 * K + j2
            d = start + i * K + j2
            fs.append((a, b, c2, d))
            sm.append(smooth)

# --- hoop ---
def hoop(p, rx, ry, r, c, rot=(0, 0, 0), M=20, K=5, smooth=True):
    """Elliptical torus in local XY plane (axis Z)."""
    start = len(vs)
    m = Euler(rot, "XYZ").to_matrix()
    color = col(c)
    pos = Vector(p)
    for i in range(M):
        a = tau * i / M
        ca, sa = cos(a), sin(a)
        for j in range(K):
            b = tau * j / K
            cb, sb = cos(b), sin(b)
            q = Vector((rx * ca + r * ca * cb, ry * sa + r * sa * cb, r * sb))
            vs.append(m @ q + pos - pivot)
            cs.append(color)
    for i in range(M):
        i2 = (i + 1) % M
        for j in range(K):
            j2 = (j + 1) % K
            a = start + i * K + j
            b = start + i2 * K + j
            c2 = start + i2 * K + j2
            d = start + i * K + j2
            fs.append((a, b, c2, d))
            sm.append(smooth)

# --- gem ---
def gem(p, r, c, rot=(0, 0, 0)):
    """Octahedral faceted stud; r=(rx, ry, rz) or scalar radius."""
    if isinstance(r, (tuple, list)):
        rx, ry, rz = r
    else:
        rx = ry = rz = r
    m = Euler(rot, "XYZ").to_matrix()
    pts = [
        Vector((rx, 0, 0)), Vector((-rx, 0, 0)),
        Vector((0, ry, 0)), Vector((0, -ry, 0)),
        Vector((0, 0, rz)), Vector((0, 0, -rz)),
    ]
    start = len(vs)
    base = Vector(p) - pivot
    color = col(c)
    for q in pts:
        vs.append(m @ q + base)
        cs.append(color)
    A, B, C, D, E, F = (start + i for i in range(6))
    for f in (
        (A, C, E), (C, B, E), (B, D, E), (D, A, E),
        (A, F, C), (C, F, B), (B, F, D), (D, F, A),
    ):
        fs.append(f)
        sm.append(False)

# --- box ---
def box(x, y, z, hx, hy, hz, c, rot=(0, 0, 0), smooth=False):
    """Oriented box from centre and half extents."""
    m = Euler(rot, "XYZ").to_matrix()
    base = Vector((x, y, z)) - pivot
    corners = [
        (-hx, -hy, -hz), (hx, -hy, -hz), (-hx, hy, -hz), (hx, hy, -hz),
        (-hx, -hy, hz), (hx, -hy, hz), (-hx, hy, hz), (hx, hy, hz),
    ]
    start = len(vs)
    color = col(c)
    for q in corners:
        vs.append(m @ Vector(q) + base)
        cs.append(color)
    v000, v100, v010, v110, v001, v101, v011, v111 = (start + i for i in range(8))
    for f in (
        (v000, v001, v011, v010),  # -X
        (v100, v110, v111, v101),  # +X
        (v000, v100, v101, v001),  # -Y
        (v010, v011, v111, v110),  # +Y
        (v000, v010, v110, v100),  # -Z
        (v001, v101, v111, v011),  # +Z
    ):
        fs.append(f)
        sm.append(smooth)

# --- slab ---
def slab(x, y, z, w, d, h, c, tilt=0):
    box(x, y, z, w, d, h, c, rot=(0, tilt, 0))

# --- smooth_tube ---
def smooth_tube(points, r, c, n=6, end_caps=True):
    """One continuous tube along a polyline (avoids visible rod joints)."""
    P = [Vector(p) for p in points]
    if len(P) < 2:
        return
    color = col(c)
    start = len(vs)
    up_ref = Vector((0, 1, 0))
    for i, p in enumerate(P):
        if i == 0:
            tan = P[1] - P[0]
        elif i == len(P) - 1:
            tan = P[-1] - P[-2]
        else:
            tan = P[i + 1] - P[i - 1]
        if tan.length < 1e-7:
            tan = Vector((0, 0, 1))
        tan.normalize()
        side = tan.cross(up_ref)
        if side.length < 1e-5:
            side = tan.cross(Vector((1, 0, 0)))
        if side.length < 1e-5:
            side = Vector((1, 0, 0))
        side.normalize()
        up = side.cross(tan)
        up.normalize()
        for j in range(n):
            a = tau * j / n
            q = p + side * (r * cos(a)) + up * (r * sin(a))
            vs.append(q - pivot)
            cs.append(color)
    for i in range(len(P) - 1):
        for j in range(n):
            j2 = (j + 1) % n
            a = start + i * n + j
            b = start + i * n + j2
            cc = start + (i + 1) * n + j2
            d = start + (i + 1) * n + j
            fs.append((a, d, cc, b))
            sm.append(True)
    if end_caps:
        fs.append(tuple(range(start, start + n)))
        sm.append(True)
        last = start + (len(P) - 1) * n
        fs.append(tuple(reversed(range(last, last + n))))
        sm.append(True)

# --- surf_y ---
def surf_y(rows, x, z):
    """Front (-Y) surface of a lofted profile at (x,z).

    rows: [(cx, cy, z, rx, ry), ...] ordered by ascending z.
    """
    if z <= rows[0][2]:
        r0 = r1 = rows[0]
        t = 0.0
    elif z >= rows[-1][2]:
        r0 = r1 = rows[-1]
        t = 0.0
    else:
        r0, r1, t = rows[0], rows[-1], 0.0
        for i in range(len(rows) - 1):
            if rows[i][2] <= z <= rows[i + 1][2]:
                r0, r1 = rows[i], rows[i + 1]
                span = r1[2] - r0[2]
                t = 0.0 if span < 1e-9 else (z - r0[2]) / span
                break
    cx = r0[0] + (r1[0] - r0[0]) * t
    cy = r0[1] + (r1[1] - r0[1]) * t
    rx = r0[3] + (r1[3] - r0[3]) * t
    ry = r0[4] + (r1[4] - r0[4]) * t
    ratio = max(-0.999, min(0.999, (x - cx) / max(rx, 1e-5)))
    return cy - ry * sqrt(1.0 - ratio * ratio)

# --- front_y ---
def front_y(zrows, x, z):
    """Front surface of torso rows [(z, rx, ry), ...]."""
    return surf_y([(0, 0, zz, rx, ry) for zz, rx, ry in zrows], x, z)

# --- make_torso ---
def make_torso(zrows, color, n=18):
    rings([(0, 0, z, rx, ry) for z, rx, ry in zrows], color, n=n)

# --- plastron ---
def plastron(zrows, z0, z1, w_top, w_bot, color, bulge=0.050, n=12):
    """Soft rounded inner-tunic panel on the front of the torso."""
    rows = []
    ts = (0.0, 0.16, 0.50, 0.84, 1.0)
    wf = (0.70, 1.00, 1.05, 0.95, 0.58)
    for t, q in zip(ts, wf):
        z = z0 + (z1 - z0) * t
        w = w_bot + (w_top - w_bot) * t
        fy = front_y(zrows, 0.0, z)
        b = bulge * q
        cy = fy + bulge * 0.16
        rows.append((0, cy, z, w * q, b))
    rings(rows, color, n=n)

# --- make_neck ---
def make_neck(skin, r=0.078, z0=1.18, z1=1.41, n=9):
    rod((0, 0, z0), (0, 0, z1), r, skin, n=n)

# --- band ---
def band(z, w, d, h, c, y=0.0, n=20):
    rings([(0, y, z, w, d), (0, y, z + h, w, d)], c, n=n)

# --- make_face ---
def make_face(rows, skin, n=18):
    rings([(cx, cy, z, rx, ry) for cx, cy, z, rx, ry in rows], skin, n=n)

# --- make_quiff_cap ---
def make_quiff_cap(rows, color, color2=None, nt=40, nv=9, front_z=1.585,
                   back_z=1.470, top_z=1.780, dome_z=1.670,
                   top_x=0.020, top_y=-0.060, off=0.006, part_z=0.0):
    """Single seamless short-hair cap with a forward, raised crown (quiff)."""
    c = col(color)
    c2 = col(color2) if color2 else c

    def head_at(z):
        if z <= rows[0][2]:
            return rows[0][1], rows[0][3], rows[0][4]
        for i in range(len(rows) - 1):
            a, b = rows[i], rows[i + 1]
            if a[2] <= z <= b[2]:
                t = (z - a[2]) / (b[2] - a[2]) if b[2] > a[2] else 0.0
                return (a[1] * (1 - t) + b[1] * t,
                        a[3] * (1 - t) + b[3] * t,
                        a[4] * (1 - t) + b[4] * t)
        r = rows[-1]
        return r[1], r[3], r[4]

    cy0, rx0, ry0 = head_at(dome_z)
    R0x, R0y = rx0 + off, ry0 + off
    start = len(vs)
    ts = [2 * pi * i / nt for i in range(nt)]
    for i, t in enumerate(ts):
        u = t + pi / 2
        zb = front_z + (back_z - front_z) * (1 - cos(u)) * 0.5
        zb += part_z * cos(t)
        for j in range(nv):
            v = j / nv
            z = zb + (top_z - zb) * v
            if z <= dome_z:
                cy, rx, ry = head_at(z)
                x = (rx + off) * cos(t)
                y = cy + (ry + off) * sin(t)
            else:
                f = (z - dome_z) / (top_z - dome_z)
                cy = cy0 * (1 - f) + top_y * f
                cx = top_x * f
                shrink = (max(0.0, 1.0 - f * f)) ** 0.5
                x = cx + R0x * shrink * cos(t)
                y = cy + R0y * shrink * sin(t)
            vs.append(Vector((x, y, z)) - pivot)
            cs.append(c if (i // 4 + j) % 2 else c2)
    apex = len(vs)
    vs.append(Vector((top_x, top_y, top_z)) - pivot)
    cs.append(c)
    for i in range(nt):
        i2 = (i + 1) % nt
        for j in range(nv - 1):
            a = start + i * nv + j
            b = start + i2 * nv + j
            cc = start + i2 * nv + j + 1
            d = start + i * nv + j + 1
            fs.append((a, b, cc, d))
            sm.append(True)
        a = start + i * nv + (nv - 1)
        b = start + i2 * nv + (nv - 1)
        fs.append((a, b, apex))
        sm.append(True)

# --- make_ears ---
def make_ears(rows, skin, skin_shade, z, size, x=None, inner=True, lobe=False,
              earring=None, earring_side=1, tilt=0.22, n=8):
    if x is None:
        x = max(r[3] for r in rows) * 0.985
    for s in (-1, 1):
        ball((s * x, 0.004, z), size, skin, tilt=s * tilt, n=n)
        if inner:
            ball((s * (x + 0.007), -0.011, z + 0.002),
                 (size[0] * 0.48, size[1] * 0.58, size[2] * 0.58),
                 skin_shade, tilt=s * tilt, n=6)
        if lobe:
            ball((s * (x + 0.002), -0.002, z - size[2] * 0.82),
                 (size[0] * 0.55, size[1] * 0.62, size[2] * 0.28),
                 skin, tilt=s * tilt, n=6)
        if earring and s == earring_side:
            torus((s * (x + 0.012), -0.008, z - size[2] * 1.02), 0.020, 0.005,
                  earring, rot=(pi / 2, 0, 0), M=12, K=4)

# --- make_eyes ---
def make_eyes(rows, eye_x, eye_z, size=(0.048, 0.016, 0.041), iris="7a4a24",
              gaze=(0.0, 0.0), sclera="fff7e6", pupil="1c1311",
              hl="fffdf7", hl2="ffe8c4", hl_scale=1.0,
              n_sclera=9, n_iris=7, n_pupil=6, iris_scale=0.54,
              pupil_scale=0.25):
    ew, ed, eh = size
    for s in (-1, 1):
        ex = s * eye_x
        ey = surf_y(rows, ex, eye_z) + 0.003
        ball((ex, ey, eye_z), (ew, ed, eh), sclera, tilt=-s * 0.10, n=n_sclera)
        gx, gz = gaze
        ball((ex + gx, ey - 0.013, eye_z + gz - 0.002),
             (ew * iris_scale, 0.012, eh * 0.72), iris, n=n_iris)
        ball((ex + gx, ey - 0.022, eye_z + gz - 0.002),
             (ew * pupil_scale, 0.008, eh * 0.36), pupil, n=n_pupil)
        ball((ex + gx - ew * 0.19, ey - 0.029, eye_z + gz + eh * 0.38),
             (ew * 0.17 * hl_scale, 0.006, eh * 0.22 * hl_scale), hl, n=5)
        ball((ex + gx + ew * 0.20, ey - 0.027, eye_z + gz - eh * 0.28),
             (ew * 0.085 * hl_scale, 0.004, eh * 0.11 * hl_scale), hl2, n=4)

# --- make_brow ---
def make_brow(rows, s, eye_x, z, length, thick, arch, color, x_shift=0.0,
              y_push=0.011, n=6, tuft_col=None, tuft_len=0.45):
    bx = s * (eye_x + x_shift)
    by = surf_y(rows, bx, z) - y_push
    ball((bx, by, z), (length, 0.013, thick), color, tilt=-s * arch, n=n)
    if tuft_col:
        tx = s * (eye_x - length * 0.55)
        ty = surf_y(rows, tx, z - 0.004) - y_push
        ball((tx, ty, z - 0.004), (length * tuft_len, 0.012, thick * 0.92),
             tuft_col, tilt=-s * arch * 0.5, n=max(5, n - 1))

# --- make_nose ---
def make_nose(rows, style, skin, skin_light, skin_shade, z=1.415):
    sy = surf_y(rows, 0.0, z)
    if style == "button":
        ball((0, sy - 0.002, z), (0.024, 0.027, 0.022), skin, n=8)
        ball((0, sy - 0.023, z + 0.005), (0.012, 0.010, 0.010), skin_light, n=5)
        for s in (-1, 1):
            ball((s * 0.016, sy - 0.019, z - 0.013),
                 (0.006, 0.005, 0.005), skin_shade, n=5)
    elif style == "small":
        ball((0, sy - 0.002, z), (0.020, 0.024, 0.019), skin, n=7)
        for s in (-1, 1):
            ball((s * 0.013, sy - 0.017, z - 0.011),
                 (0.005, 0.004, 0.004), skin_shade, n=5)
    elif style == "straight":
        rod((0, sy + 0.006, z + 0.060), (0, sy - 0.006, z + 0.008), 0.013,
            skin, end=0.021, n=8)
        ball((0, sy - 0.010, z + 0.001), (0.024, 0.028, 0.023), skin, n=8)
        ball((0, sy - 0.032, z + 0.003), (0.012, 0.010, 0.010), skin_light, n=5)
        for s in (-1, 1):
            ball((s * 0.015, sy - 0.026, z - 0.014),
                 (0.006, 0.005, 0.005), skin_shade, n=5)
    elif style == "long":
        rod((0, sy + 0.006, z + 0.072), (0, sy - 0.012, z + 0.014), 0.012,
            skin, end=0.020, n=8)
        ball((0, sy - 0.016, z + 0.002), (0.022, 0.027, 0.027), skin, n=8)
        ball((0, sy - 0.035, z + 0.006), (0.011, 0.010, 0.011), skin_light, n=5)
        for s in (-1, 1):
            ball((s * 0.015, sy - 0.027, z - 0.016),
                 (0.006, 0.005, 0.005), skin_shade, n=5)
    elif style == "broad":
        rod((0, sy + 0.006, z + 0.052), (0, sy - 0.004, z + 0.010), 0.016,
            skin, end=0.022, n=8)
        ball((0, sy - 0.006, z + 0.002), (0.036, 0.031, 0.026), skin, n=9)
        ball((0, sy - 0.031, z + 0.004), (0.016, 0.012, 0.012), skin_light, n=5)
        for s in (-1, 1):
            ball((s * 0.024, sy - 0.001, z - 0.004),
                 (0.019, 0.020, 0.017), skin, n=6)
            ball((s * 0.021, sy - 0.020, z - 0.018),
                 (0.006, 0.005, 0.005), skin_shade, n=5)
    elif style == "hooked":
        rod((0, sy + 0.008, z + 0.064), (0, sy - 0.022, z + 0.020), 0.014,
            skin, end=0.020, n=8)
        ball((0, sy - 0.029, z + 0.004), (0.024, 0.028, 0.023), skin, n=8)
        ball((0, sy - 0.046, z + 0.007), (0.011, 0.010, 0.010), skin_light, n=5)
        for s in (-1, 1):
            ball((s * 0.016, sy - 0.038, z - 0.014),
                 (0.006, 0.005, 0.005), skin_shade, n=5)
    else:  # bulbous
        ball((0, sy - 0.006, z), (0.032, 0.035, 0.029), skin, n=9)
        ball((0, sy + 0.008, z + 0.044), (0.017, 0.020, 0.030), skin, n=7)
        ball((0, sy - 0.035, z + 0.002), (0.014, 0.011, 0.012), skin_light, n=5)
        for s in (-1, 1):
            ball((s * 0.021, sy - 0.029, z - 0.015),
                 (0.006, 0.005, 0.005), skin_shade, n=5)

# --- make_mouth_smooth ---
def make_mouth_smooth(rows, z=1.354, width=0.050, asym=0.002, y_push=0.012,
                      lip="78332e", lip_light="b9655a", teeth="fff8ea",
                      open_col="4a1c23"):
    """Open smile with continuous lip tubes instead of jointed segments."""
    w = width

    def y_at(x, zz):
        return surf_y(rows, x, zz) - y_push

    ball((0, y_at(0, z) - 0.001, z), (w * 0.88, 0.009, 0.014),
         open_col, n=9)
    ball((0, y_at(0, z) - 0.008, z + 0.004), (w * 0.66, 0.005, 0.007),
         teeth, n=8)
    up = []
    for f in (-1.0, -0.62, -0.25, 0.0, 0.25, 0.62, 1.0):
        zz = z + 0.014 + 0.006 * (1.0 - abs(f))
        if asym:
            zz += asym * (0.45 + 0.55 * f)
        x = f * w * 1.01
        up.append((x, surf_y(rows, x, zz) - y_push - 0.007, zz))
    smooth_tube(up, 0.0038, lip, n=6)
    lo = []
    for f in (-0.72, -0.36, 0.0, 0.36, 0.72):
        zz = z - 0.016 - 0.004 * (1.0 - abs(f) / 0.72)
        x = f * w
        lo.append((x, surf_y(rows, x, zz) - y_push - 0.004, zz))
    smooth_tube(lo, 0.0042, lip_light, n=6)
    for s in (-1, 1):
        xe = s * w * 0.96
        zz = z + 0.011 + asym * (0.45 + 0.55 * s)
        ball((xe, surf_y(rows, xe, zz) - y_push + 0.001, zz),
             (0.0065, 0.0055, 0.0065), lip, n=5)

# --- make_glasses_round ---
def make_glasses_round(rows, eye_x, eye_z, R=0.059, tube=0.0075,
                       color="8a5a2e", glint=True, ear_x=None, temple=True,
                       y_extra=0.0, M=16, K=5):
    gy = surf_y(rows, 0.0, eye_z) - 0.025 - y_extra
    if ear_x is None:
        ear_x = max(r[3] for r in rows) * 0.985
    for s in (-1, 1):
        cx = s * eye_x
        torus((cx, gy, eye_z), R, tube, color, rot=(pi / 2, 0, 0), M=M, K=K)
        if glint:
            rod((cx - R * 0.62, gy - 0.007, eye_z + R * 0.45),
                (cx - R * 0.22, gy - 0.007, eye_z + R * 0.14), 0.0032,
                "cfe8f7", n=4)
            rod((cx - R * 0.56, gy - 0.007, eye_z + R * 0.18),
                (cx - R * 0.36, gy - 0.007, eye_z - R * 0.02), 0.0025,
                "cfe8f7", n=4)
        if temple:
            rod((s * (eye_x + R * 0.98), gy + 0.003, eye_z + R * 0.15),
                (s * (ear_x + 0.008), -0.006, eye_z + 0.022), tube * 0.85,
                color, n=5)
    line([
        (-(eye_x - R * 0.97), gy, eye_z + R * 0.20),
        (-eye_x * 0.42, gy, eye_z + R * 0.33),
        (0.0, gy, eye_z + R * 0.37),
        (eye_x * 0.42, gy, eye_z + R * 0.33),
        (eye_x - R * 0.97, gy, eye_z + R * 0.20),
    ], tube * 0.9, color, n=5)

# --- make_sideburns ---
def make_sideburns(rows, color, z=1.485, h=0.055, w=0.018, xfac=0.955,
                   y=-0.025, n=6):
    ex = max(r[3] for r in rows) * xfac
    for s in (-1, 1):
        ball((s * ex, y, z), (w, 0.036, h), color, n=n)

# ---------------------------------------------------------------------------
# Scene / material helpers
# ---------------------------------------------------------------------------
def clear_scene():
    """Remove every object, mesh, material, light, camera, and world."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for coll in list(bpy.data.collections):
        bpy.data.collections.remove(coll)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)
    for light in list(bpy.data.lights):
        bpy.data.lights.remove(light)
    for cam in list(bpy.data.cameras):
        bpy.data.cameras.remove(cam)
    for world in list(bpy.data.worlds):
        bpy.data.worlds.remove(world)
    bpy.context.view_layer.update()


def make_collection(name):
    coll = bpy.data.collections.new(name)
    SCENE.collection.children.link(coll)
    return coll


def make_paint_material():
    """One opaque vertex-colour material, matching the Famnit/Townsfolk look."""
    mat = bpy.data.materials.new("ThommyPaint")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    out.location = (300, 0)
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (0, 0)
    attr = nodes.new("ShaderNodeVertexColor")
    attr.layer_name = "Paint"
    attr.location = (-300, 0)
    links.new(attr.outputs["Color"], bsdf.inputs["Base Color"])
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Roughness"].default_value = 0.56
    # Blender 4.x / 5.x name; older files may not have it.
    try:
        bsdf.inputs["Specular IOR Level"].default_value = 0.36
    except KeyError:
        pass
    mat.use_backface_culling = False
    return mat


def make_flat_material(name, color, roughness=0.8):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    return mat


# ---------------------------------------------------------------------------
# Mesh assembly (collection-aware versions of Famnit's group/finish)
# ---------------------------------------------------------------------------
def group(name, p=(0, 0, 0), collection=None):
    global pivot, vs, fs, cs, sm
    pivot = Vector(p)
    vs, fs, cs, sm = [], [], [], []
    coll = collection or COL_THOMMY or SCENE.collection
    obj = bpy.data.objects.new(name, bpy.data.meshes.new(name))
    coll.objects.link(obj)
    obj.location = pivot
    return obj


def finish(obj):
    mesh = obj.data
    mesh.from_pydata([tuple(v) for v in vs], [], fs)
    mesh.materials.append(PAINT)
    layer = mesh.color_attributes.new(name="Paint", type="BYTE_COLOR", domain="POINT")
    layer.data.foreach_set("color", [v for c in cs for v in c])
    try:
        mesh.color_attributes.active_color = layer
    except Exception:
        pass
    try:
        layer.active_render = True
    except Exception:
        pass
    if len(sm) == len(fs):
        mesh.polygons.foreach_set("use_smooth", sm)
    mesh.update()
    return obj


def rbox_loft(rows, color, n=16, power=4.0, smooth=True, cap=True):
    """Loft with rounded-rectangle (superellipse) cross sections.

    rows: [(cx, cy, z, rx, ry), ...]; built in the current group's local space.
    """
    start = len(vs)
    c = col(color)
    for i, (cx, cy, z, rx, ry) in enumerate(rows):
        for j in range(n):
            t = tau * j / n
            ct, st = cos(t), sin(t)
            x = cx + rx * copysign(abs(ct) ** (2.0 / power), ct)
            y = cy + ry * copysign(abs(st) ** (2.0 / power), st)
            vs.append(Vector((x, y, z)) - pivot)
            cs.append(c)
            if i:
                k = start + i * n + j
                l = start + i * n + (j + 1) % n
                fs.append((k - n, l - n, l, k))
                sm.append(smooth)
    if cap:
        fs.append(tuple(reversed(range(start, start + n))))
        sm.append(smooth)
        fs.append(tuple(range(len(vs) - n, len(vs))))
        sm.append(smooth)


# ---------------------------------------------------------------------------
# Character pieces
# ---------------------------------------------------------------------------
def build_pelvis():
    o = group("Thommy_Pelvis", HIPS_PIVOT)
    rows = [
        (0.0, 0.0, 0.735, 0.130, 0.105),
        (0.0, 0.0, 0.800, 0.182, 0.140),
        (0.0, 0.0, 0.880, 0.196, 0.146),
        (0.0, 0.0, 0.925, 0.170, 0.130),
    ]
    rings(rows, JEANS, n=16)

    def front_y(x, z):
        """Front surface of the pelvis rows, used to seat belt loops."""
        for a, b in zip(rows, rows[1:]):
            if a[2] <= z <= b[2]:
                f = (z - a[2]) / (b[2] - a[2])
                rx = a[3] + (b[3] - a[3]) * f
                ry = a[4] + (b[4] - a[4]) * f
                return -ry * sqrt(max(0.0, 1.0 - (x / rx) ** 2))
        return -rows[-1][4]

    # Belt loops / waist seam just visible under the hoodie hem.  The outer
    # loops follow the curved waist instead of sitting in front of it.
    for x in (-0.115, -0.040, 0.040, 0.115):
        box(x, front_y(x, 0.890) - 0.003, 0.890, 0.012, 0.006, 0.030, JEANS_L)
    return finish(o)


def build_torso():
    o = group("Thommy_Torso", WAIST_PIVOT)
    rings(TORSO_ROWS, HOOD, n=18)
    # Ribbed hem and collar.
    band(0.792, 0.210, 0.176, 0.034, HOOD_D)
    band(1.192, 0.083, 0.078, 0.019, TEE)
    # Skin neck.
    make_neck(SKIN, r=0.078, z0=1.172, z1=1.412, n=9)
    # Hood lying behind the neck.
    hoop((0.0, 0.092, 1.214), 0.132, 0.096, 0.030, HOOD_D, M=20, K=5)
    ball((0.0, 0.116, 1.252), (0.112, 0.066, 0.060), HOOD, n=8)
    ball((0.0, 0.100, 1.292), (0.058, 0.058, 0.038), HOOD_D, n=8)
    # Kangaroo pocket.
    plastron(TORSO_PROFILE, 0.838, 0.958, 0.074, 0.086, HOOD_D, bulge=0.032, n=14)
    pz = 0.958
    ply = front_y(TORSO_PROFILE, 0.0, pz) - 0.038
    line([(-0.070, ply, pz), (-0.035, ply - 0.004, pz + 0.001), (0.0, ply - 0.005, pz + 0.002),
          (0.035, ply - 0.004, pz + 0.001), (0.070, ply, pz)], 0.0046, HOOD_L, n=5)
    # Drawstrings.
    for s in (-1, 1):
        x = s * 0.034
        pts = []
        for zz in (1.180, 1.130, 1.070, 1.010, 0.975):
            pts.append((x + s * 0.003 * (1.18 - zz), front_y(TORSO_PROFILE, x, zz) - 0.008, zz))
        smooth_tube(pts, 0.0065, "f2e3c6", n=6)
        ball((pts[-1][0], pts[-1][1] - 0.002, pts[-1][2] - 0.014),
             (0.010, 0.009, 0.016), BRASS, n=6)
        # Tiny stitch line near the pocket opening.
    return finish(o)


def make_mouth_unsure(rows, z=1.352, width=0.026, asym=0.006, edge=0.002,
                      lip="a56757", lip_light="bd8673", teeth="f2eadc",
                      open_col="3d1c22"):
    """Small open mouth without a heavy upper-lip tube (which read as a moustache)."""
    w = width

    def sy(x, zz):
        return surf_y(rows, x, zz)

    # Small, slightly tilted open mouth.
    ball((0.0, sy(0.0, z) - edge - 0.001, z), (w * 0.92, 0.006, 0.011),
         open_col, rot=(0.0, 0.10, 0.0), n=9)
    # Only the upper part of the opening shows teeth.
    ball((0.0, sy(0.0, z + 0.004) - edge - 0.006, z + 0.004),
         (w * 0.62, 0.003, 0.0055), teeth, n=8)
    # Thin lower lip.
    lo = []
    for f in (-0.7, -0.35, 0.0, 0.35, 0.7):
        zz = z - 0.013 - 0.002 * (1.0 - abs(f) / 0.7) + asym * 0.25 * f
        x = f * w
        lo.append((x, sy(x, zz) - edge - 0.002, zz))
    smooth_tube(lo, 0.0035, lip_light, n=6)
    # Uneven mouth corners.
    for s in (-1, 1):
        xe = s * w * 0.94
        zz = z + 0.006 + asym * 0.45 * s
        ball((xe, sy(xe, zz) - edge - 0.001, zz),
             (0.006, 0.0045, 0.006), lip, n=5)


def build_head():
    o = group("Thommy_Head", NECK_PIVOT)
    rows = HEAD_ROWS
    make_face(rows, SKIN, n=18)
    # Messy short dark hair; the beanie will sit over most of it.
    make_quiff_cap(
        rows, HAIR, HAIR2, nt=38, nv=9,
        front_z=1.560, back_z=1.448, top_z=1.735, dome_z=1.660,
        top_x=0.010, top_y=-0.030, off=0.007,
    )
    make_sideburns(rows, HAIR, z=1.468, h=0.053, w=0.018, xfac=0.950, y=-0.020)

    make_ears(rows, SKIN, SKIN_SHADE, z=1.428, size=(0.039, 0.028, 0.052),
              inner=True, lobe=False)
    # Eyes look slightly toward the books on his right.
    make_eyes(
        rows, EYE_X, EYE_Z, size=(0.043, 0.014, 0.036), iris="6a4a2f",
        gaze=(-0.004, 0.001), sclera="fff3e1", pupil="1c1311",
        hl_scale=1.06, iris_scale=0.55, pupil_scale=0.24,
    )
    # Round student glasses.
    make_glasses_round(rows, EYE_X, EYE_Z, R=0.054, tube=0.0065,
                       color=GLASS, glint=False, y_extra=0.0)
    # Asymmetric brows: one raised, one furrowed.
    make_brow(rows, -1, EYE_X, EYE_Z + 0.075, 0.036, 0.010, -0.18, BROW,
              tuft_col=BROW2, tuft_len=0.38)
    make_brow(rows, 1, EYE_X, EYE_Z + 0.060, 0.034, 0.010, 0.24, BROW,
              tuft_col=BROW2, tuft_len=0.34)
    make_nose(rows, "small", SKIN, SKIN_LIGHT, SKIN_SHADE, z=1.410)
    # Small, uncertain sideways mouth.
    make_mouth_unsure(rows, z=1.352, width=0.026, asym=0.007,
                      edge=0.002, lip=LIP, lip_light=LIP_LIGHT,
                      teeth=TEETH, open_col=MOUTH)
    # Freckles.
    freckle = mix(SKIN, "8b5a3f", 0.34)
    for fxx, fzz in [(-0.118, 1.404), (-0.100, 1.392), (-0.080, 1.402), (-0.128, 1.382),
                     (0.118, 1.404), (0.100, 1.392), (0.080, 1.402), (0.128, 1.382)]:
        fyy = surf_y(rows, fxx, fzz) - 0.0002
        ball((fxx, fyy, fzz), (0.0044, 0.00055, 0.0032), freckle, n=4)
    return finish(o)


def build_hat():
    o = group("Thommy_Hat", NECK_PIVOT)
    # Folded, ribbed cuff of a slouchy mustard beanie.  The extra bottom row
    # rounds the fold instead of making a hard helmet-like brim.
    rings(
        [
            (0.000, 0.006, 1.570, 0.188, 0.182),
            (0.000, 0.006, 1.576, 0.196, 0.190),
            (0.000, 0.006, 1.606, 0.202, 0.196),
            (0.000, 0.006, 1.640, 0.198, 0.192),
        ],
        BEANIE, n=26,
    )
    # Low, slouchy crown that flops back and slightly toward his left.
    crown_rows = [
        (0.000, 0.006, 1.625, 0.188, 0.182),
        (0.000, 0.010, 1.650, 0.193, 0.187),
        (0.000, 0.012, 1.690, 0.195, 0.189),
        (0.007, 0.026, 1.735, 0.180, 0.174),
        (0.020, 0.048, 1.770, 0.143, 0.138),
        (0.036, 0.072, 1.790, 0.082, 0.078),
        (0.050, 0.086, 1.798, 0.030, 0.030),
    ]
    rings(crown_rows, BEANIE, n=24)

    def crown_at(z):
        if z <= crown_rows[0][2]:
            r = crown_rows[0]
            return r[0], r[1], r[3], r[4]
        for i in range(len(crown_rows) - 1):
            a, b = crown_rows[i], crown_rows[i + 1]
            if a[2] <= z <= b[2]:
                f = (z - a[2]) / (b[2] - a[2]) if b[2] > a[2] else 0.0
                return (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f,
                        a[3] + (b[3] - a[3]) * f, a[4] + (b[4] - a[4]) * f)
        r = crown_rows[-1]
        return r[0], r[1], r[3], r[4]

    # Knit ribs running up the crown.
    for j in range(24):
        t = tau * j / 24
        # The tube starts inside the tucked crown base and reaches the
        # surface below the cuff top, so it emerges from under the fold
        # instead of leaving a row of little triangular ends.
        pts = [(0.176 * cos(t), 0.006 + 0.170 * sin(t), 1.625)]
        for zz in (1.640, 1.690, 1.735, 1.770, 1.788):
            cx, cy, rx, ry = crown_at(zz)
            pts.append((cx + (rx - 0.0005) * cos(t), cy + (ry - 0.0005) * sin(t), zz))
        smooth_tube(pts, 0.0028, BEANIE_D, n=5)

    return finish(o)


def build_backpack():
    o = group("Thommy_Backpack", BAG_PIVOT)
    # Soft canvas body, rounded rectangular section.
    rbox_loft(
        [
            (0.090, 0.240, 0.845, 0.100, 0.058),
            (0.090, 0.240, 0.865, 0.140, 0.081),
            (0.090, 0.240, 1.020, 0.149, 0.087),
            (0.090, 0.240, 1.160, 0.141, 0.081),
            (0.090, 0.240, 1.190, 0.101, 0.059),
        ],
        BAG, n=18, power=3.6,
    )
    # Reinforced leather base.
    rbox_loft(
        [
            (0.090, 0.240, 0.838, 0.102, 0.060),
            (0.090, 0.240, 0.860, 0.143, 0.083),
            (0.090, 0.240, 0.884, 0.149, 0.087),
        ],
        BAG_D, n=18, power=3.6,
    )
    # Outer flap.
    box(0.090, 0.332, 1.104, 0.132, 0.012, 0.074, BAG_D, smooth=False)
    box(0.090, 0.345, 1.112, 0.110, 0.006, 0.010, BAG_L, smooth=False)
    # Leather flap straps and brass buckles.
    for sx in (0.028, 0.152):
        smooth_tube(
            [(sx, 0.306, 1.188), (sx, 0.350, 1.168), (sx, 0.352, 1.132),
             (sx, 0.352, 1.060), (sx, 0.350, 1.020)],
            0.010, LEATHER, n=6,
        )
        box(sx, 0.363, 1.030, 0.021, 0.006, 0.020, BRASS, smooth=False)
        box(sx, 0.365, 1.030, 0.009, 0.007, 0.009, LEATHER, smooth=False)
    # Top carry handle.
    smooth_tube(
        [(0.052, 0.240, 1.190), (0.056, 0.240, 1.235), (0.090, 0.240, 1.252),
         (0.124, 0.240, 1.235), (0.128, 0.240, 1.190)],
        0.013, LEATHER, n=6,
    )
    # Left side pouch and a bottle of water.
    ball((0.245, 0.240, 0.955), (0.040, 0.074, 0.086), BAG_D, n=8)
    ball((0.258, 0.240, 0.985), (0.035, 0.064, 0.070), BAG, n=8)
    rings(
        [
            (0.255, 0.240, 0.925, 0.031, 0.031),
            (0.255, 0.240, 1.010, 0.036, 0.036),
            (0.255, 0.240, 1.085, 0.034, 0.034),
            (0.255, 0.240, 1.125, 0.025, 0.025),
            (0.255, 0.240, 1.140, 0.021, 0.021),
        ],
        BOTTLE, n=10,
    )
    rings(
        [(0.255, 0.240, 1.140, 0.022, 0.022), (0.255, 0.240, 1.170, 0.024, 0.024)],
        BOTTLE_CAP, n=10,
    )
    band(1.000, 0.037, 0.037, 0.025, "e9ddc2", y=0.240)
    # Loose right shoulder strap, hanging off the bag.
    smooth_tube(
        [(0.010, 0.185, 1.185), (0.002, 0.245, 1.200), (0.000, 0.330, 1.120),
         (0.002, 0.345, 1.010), (0.008, 0.340, 0.930)],
        0.017, LEATHER, n=6,
    )
    box(0.006, 0.353, 0.942, 0.025, 0.006, 0.020, BRASS, smooth=False)
    # Main strap over the left shoulder and down the chest.
    smooth_tube(
        [(0.148, 0.180, 1.155), (0.160, 0.115, 1.195), (0.155, 0.030, 1.218),
         (0.146, -0.060, 1.208), (0.150, -0.132, 1.128), (0.163, -0.180, 1.035),
         (0.165, -0.178, 0.965)],
        0.021, LEATHER, n=7,
    )
    # Adjuster buckle on the chest strap.
    box(0.153, -0.167, 1.070, 0.023, 0.010, 0.020, BRASS, rot=(radians(-8), 0, 0), smooth=False)
    box(0.153, -0.172, 1.070, 0.010, 0.008, 0.009, LEATHER, rot=(radians(-8), 0, 0), smooth=False)
    # A teal notebook peeking out of the top.
    box(0.158, 0.238, 1.196, 0.038, 0.052, 0.008, NOTEBOOK, rot=(0, 0, radians(-8)), smooth=False)
    box(0.158, 0.238, 1.202, 0.033, 0.046, 0.003, "f3ead8", rot=(0, 0, radians(-8)), smooth=False)
    return finish(o)


def build_arm_upper(side):
    A = ARM[side]
    S, E = A["shoulder"], A["elbow"]
    suffix = "R" if side < 0 else "L"
    o = group(f"Thommy_Arm_{suffix}_Upper", S)
    ball(S, (0.094, 0.100, 0.096), HOOD, n=8)
    rod(S, E, 0.085, HOOD, end=0.078, n=8)
    ball(E, (0.078, 0.078, 0.078), HOOD, n=8)
    if side < 0:
        d = (E - S).normalized()
        rod(E - d * 0.022, E + d * 0.022, 0.085, HOOD_D, end=0.085, n=8)
    return finish(o)


def build_arm_lower(side):
    A = ARM[side]
    E, H = A["elbow"], A["hand"]
    suffix = "R" if side < 0 else "L"
    o = group(f"Thommy_Arm_{suffix}_Lower", E)
    if side < 0:
        # Pushed-up sleeve on the right: bare forearm.
        d = (H - E).normalized()
        rod(E - d * 0.010, H, 0.064, SKIN, end=0.052, n=8)
        ball(E, (0.062, 0.062, 0.062), SKIN, n=7)
        # A thin leather bracelet.
        p = E.lerp(H, 0.72)
        rod(p - d * 0.010, p + d * 0.010, 0.062, LEATHER, end=0.062, n=8)
        ball(p - d * 0.010, (0.064, 0.064, 0.014), BRASS, n=8)
    else:
        # Left sleeve stays down.
        S = A["shoulder"]
        p_sleeve = E.lerp(H, 0.845)
        rod(E, p_sleeve, 0.068, HOOD, end=0.067, n=8)
        c0 = E.lerp(H, 0.735)
        c1 = E.lerp(H, 0.852)
        rod(c0, c1, 0.073, HOOD_D, end=0.072, n=8)
        rod(E.lerp(H, 0.80), H, 0.052, SKIN, end=0.048, n=8)
    # Hand, finger blobs, and thumb.  Chibi hands are deliberately simple.
    hr = 0.060
    ball(H, (hr, hr * 1.04, hr * 0.96), SKIN, n=8)
    for i in range(4):
        fp = (H.x - side * hr * 0.26, H.y - hr * 0.75, H.z + hr * 0.36 * (i - 1.5))
        ball(fp, (hr * 0.66, hr * 0.46, hr * 0.27), SKIN, n=6)
    tp = (H.x - side * hr * 0.67, H.y - hr * 0.28, H.z + hr * 0.53)
    ball(tp, (hr * 0.46, hr * 0.62, hr * 0.46), SKIN, n=6)
    return finish(o)


def build_arm(side):
    upper = build_arm_upper(side)
    lower = build_arm_lower(side)
    return upper, lower


def build_leg_upper(side):
    L = LEG[side]
    H, K = L["hip"], L["knee"]
    suffix = "R" if side < 0 else "L"
    o = group(f"Thommy_Leg_{suffix}_Upper", H)
    rod((H.x * 0.86, 0.0, H.z), K, 0.070, JEANS, end=0.061, n=9)
    ball(K, (0.062, 0.064, 0.068), JEANS, n=8)
    return finish(o)


def build_leg_lower(side):
    L = LEG[side]
    H, K = L["hip"], L["knee"]
    suffix = "R" if side < 0 else "L"
    x = K.x
    st = 0.94
    o = group(f"Thommy_Leg_{suffix}_Lower", K)
    # Lower jeans and little cuff, based on the Famnit high-top leg.
    rod((x, 0.0, 0.500), (x, 0.0, 0.205), 0.061, JEANS, end=0.061, n=9)
    rod((x, 0.0, 0.205), (x, 0.0, 0.185), 0.062, JEANS, end=0.064, n=9)
    # High-top canvas upper.
    ball((x, -0.050 * st, 0.073), (0.071 * st, 0.146 * st, 0.058 * st), CANVAS, n=9)
    ball((x, -0.148 * st, 0.066), (0.065 * st, 0.067 * st, 0.050 * st), "e1d5bf", n=9)
    # The canvas shaft ends at the bottom of the jeans cuff, so no shoe
    # surface overlaps the trouser shell.
    rod((x, 0.002 * st, 0.074), (x, 0.002 * st, 0.185), 0.058 * st, CANVAS, end=0.060 * st, n=9)
    # Rubbery sole, a touch higher so the character sits exactly on z=0.
    ball((x, -0.052 * st, 0.013), (0.074 * st, 0.160 * st, 0.013 * st), RUBBER, n=9)
    hoop((x, -0.052 * st, 0.015), 0.073 * st, 0.159 * st, 0.0048 * st, STRIPE, M=18, K=4)
    # Laces.
    for zz in (0.105, 0.130, 0.155, 0.180):
        y = -0.054 * st
        rod((x - 0.038 * st, y, zz), (x + 0.038 * st, y, zz), 0.0055 * st, LACE, n=5)
    # Ankle patch on the outer side.
    px = x + side * 0.058 * st
    ball((px, -0.004 * st, 0.166), (0.007 * st, 0.032 * st, 0.032 * st), PATCH, n=8)
    return finish(o)


def build_leg(side):
    upper = build_leg_upper(side)
    lower = build_leg_lower(side)
    return upper, lower


# ---------------------------------------------------------------------------
# Rig assembly
# ---------------------------------------------------------------------------
def parent_local(child, parent, child_pivot, parent_pivot):
    """Parent while keeping child_pivot exactly where it was in rest pose."""
    child.parent = parent
    child.matrix_parent_inverse.identity()
    child.location = Vector(child_pivot) - Vector(parent_pivot)


def build_thommy(collection):
    global COL_THOMMY
    COL_THOMMY = collection

    root = bpy.data.objects.new("Thommy", None)
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = 0.25
    collection.objects.link(root)

    hips = bpy.data.objects.new("Thommy_Hips", None)
    hips.empty_display_type = "PLAIN_AXES"
    hips.empty_display_size = 0.18
    collection.objects.link(hips)
    hips.location = HIPS_PIVOT

    rig = {
        "root": root,
        "hips": hips,
        "pelvis": build_pelvis(),
        "torso": build_torso(),
        "head": build_head(),
        "hat": build_hat(),
        "backpack": build_backpack(),
    }
    for side in (-1, 1):
        suffix = "R" if side < 0 else "L"
        upper, lower = build_arm(side)
        rig[f"arm_upper_{suffix}"] = upper
        rig[f"arm_lower_{suffix}"] = lower
        upper, lower = build_leg(side)
        rig[f"leg_upper_{suffix}"] = upper
        rig[f"leg_lower_{suffix}"] = lower

    # Parent everything.  All rest rotations are zero so local offsets are
    # simply the pivot differences.
    parent_local(hips, root, HIPS_PIVOT, (0, 0, 0))
    parent_local(rig["pelvis"], hips, HIPS_PIVOT, HIPS_PIVOT)
    parent_local(rig["torso"], hips, WAIST_PIVOT, HIPS_PIVOT)
    parent_local(rig["head"], rig["torso"], NECK_PIVOT, WAIST_PIVOT)
    parent_local(rig["hat"], rig["head"], NECK_PIVOT, NECK_PIVOT)
    parent_local(rig["backpack"], rig["torso"], BAG_PIVOT, WAIST_PIVOT)
    for side in (-1, 1):
        suffix = "R" if side < 0 else "L"
        A = ARM[side]
        parent_local(rig[f"arm_upper_{suffix}"], rig["torso"], A["shoulder"], WAIST_PIVOT)
        parent_local(rig[f"arm_lower_{suffix}"], rig[f"arm_upper_{suffix}"], A["elbow"], A["shoulder"])
        L = LEG[side]
        parent_local(rig[f"leg_upper_{suffix}"], hips, L["hip"], HIPS_PIVOT)
        parent_local(rig[f"leg_lower_{suffix}"], rig[f"leg_upper_{suffix}"], L["knee"], L["hip"])

    # Rotation modes: quaternions for the arm chain so the IK poses interpolate
    # safely; Euler for everything else.
    for obj in rig.values():
        if isinstance(obj, bpy.types.Object) and obj.type != "MESH":
            obj.rotation_mode = "XYZ"
    for suffix in ("R", "L"):
        rig[f"arm_upper_{suffix}"].rotation_mode = "QUATERNION"
        rig[f"arm_lower_{suffix}"].rotation_mode = "QUATERNION"

    rig["rest_loc"] = {name: obj.location.copy() for name, obj in rig.items()
                       if isinstance(obj, bpy.types.Object)}
    rig["rest_quat"] = {name: obj.rotation_quaternion.copy() for name, obj in rig.items()
                        if isinstance(obj, bpy.types.Object) and obj.rotation_mode == "QUATERNION"}
    rig["rest_euler"] = {name: obj.rotation_euler.copy() for name, obj in rig.items()
                         if isinstance(obj, bpy.types.Object) and obj.rotation_mode != "QUATERNION"}
    bpy.context.view_layer.update()
    return rig


def character_bounds(rig):
    """World-space min/max over all character meshes."""
    lo = Vector((1e9, 1e9, 1e9))
    hi = Vector((-1e9, -1e9, -1e9))
    for obj in rig.values():
        if not isinstance(obj, bpy.types.Object) or obj.type != "MESH":
            continue
        mw = obj.matrix_world
        for v in obj.data.vertices:
            p = mw @ v.co
            lo.x = min(lo.x, p.x)
            lo.y = min(lo.y, p.y)
            lo.z = min(lo.z, p.z)
            hi.x = max(hi.x, p.x)
            hi.y = max(hi.y, p.y)
            hi.z = max(hi.z, p.z)
    return lo, hi


def character_triangle_count(rig):
    n = 0
    for obj in rig.values():
        if not isinstance(obj, bpy.types.Object) or obj.type != "MESH":
            continue
        for poly in obj.data.polygons:
            n += max(0, len(poly.vertices) - 2)
    return n


# ---------------------------------------------------------------------------
# Animation (object-level rig, matching the Townsfolk NLA-export pattern)
# ---------------------------------------------------------------------------
ANIMATED = [
    "root", "hips", "torso", "head",
    "arm_upper_R", "arm_lower_R", "arm_upper_L", "arm_lower_L",
    "leg_upper_R", "leg_lower_R", "leg_upper_L", "leg_lower_L",
]

BASE_TORSO_X = radians(3.0)
BASE_HEAD_X = radians(5.0)

# Targets are in torso-local space (origin at the waist) unless noted.
POCKET_LOCAL = Vector((0.085, -0.050, -0.042))
POLE_L = Vector((0.650, 0.100, 0.100))
POLE_R = Vector((-0.700, 0.080, 0.100))

# Right-hand pose targets are in head-local space (origin at the neck).
HEAD_SCRATCH_LOCAL = Vector((-0.240, -0.040, 0.260))
CHIN_LOCAL = Vector((-0.095, -0.190, 0.075))
NECK_LOCAL = NECK_PIVOT - WAIST_PIVOT

IDENTITY_Q = Quaternion((1.0, 0.0, 0.0, 0.0))


def smoothstep(edge0, edge1, x):
    if edge1 == edge0:
        return 1.0 if x >= edge1 else 0.0
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def blend_identity(q, amount):
    """Slerp q with the identity by amount, taking the short arc."""
    q = q.copy()
    if q.w < 0.0:
        q.negate()
    return IDENTITY_Q.slerp(q, amount)


def arm_ik(rig, side, target_local, pole_local):
    """Two-bone IK in torso-local space for the shoulder/elbow/hand chain."""
    A = ARM[side]
    S = A["shoulder"] - WAIST_PIVOT
    E = A["elbow"] - WAIST_PIVOT
    H = A["hand"] - WAIST_PIVOT
    L1 = (E - S).length
    L2 = (H - E).length

    T = Vector(target_local)
    dvec = T - S
    d = dvec.length
    max_reach = L1 + L2 - 1e-4
    min_reach = abs(L1 - L2) + 1e-4
    if d > max_reach:
        d = max_reach
        dvec = dvec.normalized() * max_reach
        T = S + dvec
    elif d < min_reach:
        d = min_reach
        if dvec.length < 1e-9:
            dvec = Vector((0.0, 0.0, -1.0)) * min_reach
        else:
            dvec = dvec.normalized() * min_reach
        T = S + dvec

    dirv = dvec.normalized()
    a = (L1 * L1 - L2 * L2 + d * d) / (2.0 * d)
    h = sqrt(max(0.0, L1 * L1 - a * a))

    pole = Vector(pole_local)
    pv = pole - S
    pv = pv - dirv * pv.dot(dirv)
    if pv.length < 1e-6:
        pv = Vector((0.0, 0.0, -1.0)) - dirv * dirv.z
    pv.normalize()
    elbow = S + dirv * a + pv * h

    rest_upper = (E - S).normalized()
    rest_lower = (H - E).normalized()
    target_upper = (elbow - S).normalized()
    target_lower = (T - elbow).normalized()

    upper_turn = rest_upper.rotation_difference(target_upper)
    lower_world_turn = rest_lower.rotation_difference(target_lower)
    lower_turn = upper_turn.inverted() @ lower_world_turn
    upper_turn.normalize()
    lower_turn.normalize()
    return upper_turn, lower_turn


def set_arm_rotations(rig, side, upper_q, lower_q, blend=1.0):
    suffix = "R" if side < 0 else "L"
    if blend < 1.0:
        upper_q = blend_identity(upper_q, blend)
        lower_q = blend_identity(lower_q, blend)
    rig[f"arm_upper_{suffix}"].rotation_quaternion = upper_q
    rig[f"arm_lower_{suffix}"].rotation_quaternion = lower_q


def reset_pose(rig):
    for name, obj in rig.items():
        if not isinstance(obj, bpy.types.Object):
            continue
        if name in rig["rest_loc"]:
            obj.location = rig["rest_loc"][name]
        if obj.rotation_mode == "QUATERNION":
            obj.rotation_quaternion = IDENTITY_Q.copy()
        else:
            obj.rotation_euler = (0.0, 0.0, 0.0)
    bpy.context.view_layer.update()


def leg_min_z(rig):
    mz = 1e9
    for name in ("leg_lower_R", "leg_lower_L"):
        obj = rig[name]
        mw = obj.matrix_world
        for vert in obj.data.vertices:
            z = (mw @ vert.co).z
            if z < mz:
                mz = z
    return mz


def ground_hips(rig):
    """Drop/raise the pelvis so the lowest shoe vertex rests exactly on z=0."""
    bpy.context.view_layer.update()
    mz = leg_min_z(rig)
    rig["hips"].location.z -= mz
    bpy.context.view_layer.update()
    return mz


def pose_idle(rig, f, length):
    a = tau * f / length
    look = 0.5 - 0.5 * cos(a)

    root = rig["root"]
    root.location = rig["rest_loc"]["root"]
    root.rotation_euler = (0.0, 0.0, 0.0)

    hips = rig["hips"]
    hips.location = rig["rest_loc"]["hips"]
    hips.rotation_euler = (0.0, 0.0, 0.0)

    torso = rig["torso"]
    torso.location = rig["rest_loc"]["torso"] + Vector((0.0, 0.0, 0.004 * sin(2.0 * a)))
    torso.rotation_euler = (
        BASE_TORSO_X + radians(1.0) * sin(2.0 * a),
        radians(2.5) * sin(a),
        radians(-3.0) * look,
    )

    head = rig["head"]
    head.rotation_euler = (
        BASE_HEAD_X + radians(7.0) * look,
        radians(-4.0) * look + radians(1.5) * sin(a),
        radians(-14.0) * look,
    )

    for suffix in ("R", "L"):
        rig[f"leg_upper_{suffix}"].rotation_euler = (0.0, 0.0, 0.0)
        rig[f"leg_lower_{suffix}"].rotation_euler = (0.0, 0.0, 0.0)

    # Right arm hangs; left hand is buried in the hoodie pocket.
    set_arm_rotations(rig, -1, IDENTITY_Q.copy(), IDENTITY_Q.copy())
    q_up, q_lo = arm_ik(rig, 1, POCKET_LOCAL, POLE_L)
    set_arm_rotations(rig, 1, q_up, q_lo)
    ground_hips(rig)


def pose_ponder(rig, f, length):
    a = tau * f / length
    w_head = smoothstep(0.0, 30.0, f) * (1.0 - smoothstep(72.0, 96.0, f))
    w_chin = smoothstep(72.0, 96.0, f) * (1.0 - smoothstep(114.0, 150.0, f))

    root = rig["root"]
    root.location = rig["rest_loc"]["root"]
    root.rotation_euler = (0.0, 0.0, 0.0)

    hips = rig["hips"]
    hips.location = rig["rest_loc"]["hips"]
    hips.rotation_euler = (0.0, 0.0, 0.0)

    torso = rig["torso"]
    torso.location = rig["rest_loc"]["torso"] + Vector((0.0, 0.0, 0.003 * sin(2.0 * a)))
    torso.rotation_euler = (
        BASE_TORSO_X + radians(2.0) * w_head - radians(6.0) * w_chin + radians(0.8) * sin(2.0 * a),
        radians(-1.5) * w_head + radians(1.5) * w_chin,
        radians(-4.0) * w_head + radians(3.0) * w_chin,
    )

    head = rig["head"]
    head.rotation_euler = (
        BASE_HEAD_X + radians(6.0) * w_head - radians(23.0) * w_chin
        + radians(1.5) * w_head * sin(2.0 * a),
        radians(-9.0) * w_head + radians(6.0) * w_chin
        + radians(1.5) * w_head * sin(3.0 * a),
        radians(-12.0) * w_head + radians(5.0) * w_chin
        + radians(2.0) * w_head * sin(3.0 * a),
    )

    for suffix in ("R", "L"):
        rig[f"leg_upper_{suffix}"].rotation_euler = (0.0, 0.0, 0.0)
        rig[f"leg_lower_{suffix}"].rotation_euler = (0.0, 0.0, 0.0)

    # Left hand stays in the pocket, following the breathing torso pose.
    q_up, q_lo = arm_ik(rig, 1, POCKET_LOCAL, POLE_L)
    set_arm_rotations(rig, 1, q_up, q_lo)

    # Right hand: rest -> scratch head -> chin tap -> rest.
    head_q = head.rotation_euler.to_quaternion()
    if f <= 30.0:
        target = HEAD_SCRATCH_LOCAL
        arm_blend = smoothstep(0.0, 30.0, f)
    elif f <= 72.0:
        scratch = sin(tau * (f - 30.0) / 14.0)
        target = HEAD_SCRATCH_LOCAL + Vector((0.0, 0.008 * scratch, 0.012 * scratch))
        arm_blend = 1.0
    elif f < 96.0:
        t = smoothstep(72.0, 96.0, f)
        target = HEAD_SCRATCH_LOCAL.lerp(CHIN_LOCAL, t)
        arm_blend = 1.0
    elif f <= 114.0:
        tap = sin(tau * (f - 96.0) / 18.0)
        target = CHIN_LOCAL + Vector((0.0, -0.005 * tap, 0.004 * tap))
        arm_blend = 1.0
    else:
        target = CHIN_LOCAL
        arm_blend = 1.0 - smoothstep(114.0, 150.0, f)

    if f >= 150.0:
        set_arm_rotations(rig, -1, IDENTITY_Q.copy(), IDENTITY_Q.copy())
    else:
        target_torso = NECK_LOCAL + head_q @ target
        q_up, q_lo = arm_ik(rig, -1, target_torso, POLE_R)
        set_arm_rotations(rig, -1, q_up, q_lo, arm_blend)

    ground_hips(rig)


def pose_circle_walk(rig, f, length, radius=0.46, cycles=4.0):
    p = f / length
    theta = tau * p
    phase = tau * cycles * p
    slow = theta

    root = rig["root"]
    root.location = Vector((radius * cos(theta), radius * sin(theta), 0.0))
    root.rotation_euler = (0.0, 0.0, pi + theta)

    hips = rig["hips"]
    hips.location = rig["rest_loc"]["hips"]
    hips.rotation_euler = (
        0.0,
        radians(1.5) * sin(phase),
        radians(3.0) * sin(phase + 0.5),
    )

    torso = rig["torso"]
    torso.location = rig["rest_loc"]["torso"]
    torso.rotation_euler = (
        -radians(6.0) + radians(2.0) * sin(2.0 * phase),
        radians(2.5) * sin(phase),
        radians(-3.0) * sin(phase),
    )

    head = rig["head"]
    head.rotation_euler = (
        -radians(24.0) + radians(3.0) * sin(2.0 * phase),
        radians(-5.0) + radians(5.0) * sin(slow + 0.5),
        radians(6.0) * sin(slow),
    )

    swing = radians(12.0)
    knee = radians(28.0)
    base_knee = radians(4.0)
    # Left leg is forward at phase 0; knees bend during the forward swing.
    rig["leg_upper_L"].rotation_euler = (-swing * cos(phase), 0.0, 0.0)
    rig["leg_upper_R"].rotation_euler = (swing * cos(phase), 0.0, 0.0)
    rig["leg_lower_L"].rotation_euler = (base_knee + knee * max(0.0, -sin(phase)), 0.0, 0.0)
    rig["leg_lower_R"].rotation_euler = (base_knee + knee * max(0.0, sin(phase)), 0.0, 0.0)

    for side in (-1, 1):
        arm_swing = side * radians(14.0) * cos(phase)
        abduction = -side * radians(7.0)
        bend = -radians(10.0) - radians(3.0) * cos(phase)
        q_up = Euler((arm_swing, abduction, 0.0), "XYZ").to_quaternion()
        q_lo = Euler((bend, 0.0, 0.0), "XYZ").to_quaternion()
        set_arm_rotations(rig, side, q_up, q_lo)

    ground_hips(rig)


def make_clip(rig, name, length, pose_fn, step=2):
    reset_pose(rig)
    prev_quat = {}
    frames = list(range(0, length + 1, step))
    if frames[-1] != length:
        frames.append(length)
    for f in frames:
        pose_fn(rig, f, length)
        for key in ANIMATED:
            obj = rig[key]
            if obj.rotation_mode == "QUATERNION":
                q = obj.rotation_quaternion.copy()
                if key in prev_quat and prev_quat[key].dot(q) < 0.0:
                    q.negate()
                obj.rotation_quaternion = q
                prev_quat[key] = q.copy()
                obj.keyframe_insert("rotation_quaternion", frame=f)
            else:
                obj.keyframe_insert("rotation_euler", frame=f)
                if key in ("root", "hips", "torso"):
                    obj.keyframe_insert("location", frame=f)
    # Push each object's action onto a clip-named NLA track.
    for key in ANIMATED:
        obj = rig[key]
        anim = obj.animation_data
        if anim is None or anim.action is None:
            continue
        action = anim.action
        action.name = f"{name}_{obj.name}"
        anim.action = None
        track = anim.nla_tracks.new()
        track.name = name
        strip = track.strips.new(name, 0, action)
        strip.name = name
        track.mute = True
    reset_pose(rig)


def build_animations(rig):
    make_clip(rig, "Idle", 120, pose_idle, step=2)
    make_clip(rig, "Ponder", 180, pose_ponder, step=2)
    make_clip(rig, "CircleWalk", 180, pose_circle_walk, step=2)
    SCENE.frame_start = 0
    SCENE.frame_end = 180
    SCENE.frame_set(0)
    print("THOMMY CLIPS", ["Idle", "Ponder", "CircleWalk"])


def solo_clip(rig, clip):
    """Unmute only the named clip so it can be inspected or rendered."""
    for name, obj in rig.items():
        if not isinstance(obj, bpy.types.Object):
            continue
        anim = obj.animation_data
        if anim is None:
            continue
        anim.action = None
        for track in anim.nla_tracks:
            track.mute = (track.name != clip)


def mute_all_tracks(rig):
    for name, obj in rig.items():
        if not isinstance(obj, bpy.types.Object):
            continue
        anim = obj.animation_data
        if anim is None:
            continue
        for track in anim.nla_tracks:
            track.mute = True
    reset_pose(rig)
    SCENE.frame_set(0)



# ---------------------------------------------------------------------------
# Study-corner props (vertex-painted, texture-free, same material as Thommy)
# ---------------------------------------------------------------------------
WOOD = "8e5c38"
WOOD_LIGHT = "ac794b"
WOOD_DARK = "684128"
WOOD_EDGE = "7b4c31"
STOOL_WOOD = "7c4e31"
STOOL_LIGHT = "98633e"
STOOL_DARK = "5b3822"
BOOK_PAGE = "eadfc9"
BOOK_PAGE_LINE = "d8c9ad"
BOOK_LABEL = "efe2c7"
BOOK_ACCENT = "c8974a"
BOOK_LABEL_LINE = "4a3224"


def loft_flat_caps(rows, body_color, n=36, top_color=None, bottom_color=None,
                   side_smooth=True, cap_smooth=False):
    """Closed loft with optionally flat-shaded caps (crisp tabletop / seat edge)."""
    start = len(vs)
    rings(rows, body_color, n=n, cap=False, smooth=side_smooth)
    if bottom_color is not None:
        cs[start:start + n] = [col(bottom_color)] * n
    if top_color is not None:
        top_start = start + (len(rows) - 1) * n
        cs[top_start:top_start + n] = [col(top_color)] * n
    fs.append(tuple(reversed(range(start, start + n))))
    sm.append(cap_smooth)
    fs.append(tuple(range(len(vs) - n, len(vs))))
    sm.append(cap_smooth)
    return start


def make_empty(name, collection, location=(0.0, 0.0, 0.0)):
    obj = bpy.data.objects.new(name, None)
    collection.objects.link(obj)
    obj.location = location
    obj.empty_display_size = 0.15
    return obj


def parent_keep_local(child, parent):
    child.parent = parent
    child.matrix_parent_inverse.identity()


def build_book(name, cover, spine, width, depth, thickness, collection,
               page=BOOK_PAGE, label=BOOK_LABEL, accent=BOOK_ACCENT,
               label_text=BOOK_LABEL_LINE, show_label=True):
    """Local book: bottom at z=0, spine on -X, rounded spine, cream page block."""
    obj = group(name, (0.0, 0.0, 0.0), collection)
    cover_t = 0.0065
    page_inset_x = 0.007
    page_inset_y = 0.005

    # Cover boards.
    box(0.0, 0.0, cover_t * 0.5, width * 0.5, depth * 0.5, cover_t * 0.5,
        cover, smooth=False)
    box(0.0, 0.0, thickness - cover_t * 0.5, width * 0.5, depth * 0.5,
        cover_t * 0.5, cover, smooth=False)

    # Page block (inset under the overhanging covers).
    page_h = thickness - 2.0 * cover_t
    box(0.0, 0.0, thickness * 0.5, width * 0.5 - page_inset_x,
        depth * 0.5 - page_inset_y, page_h * 0.5, page, smooth=False)

    # Rounded spine, slightly inset from the front/back edges to avoid coplanar caps.
    spine_x = -width * 0.5 + thickness * 0.5
    # Keep the rod caps a couple of millimetres inside the page block so they
    # cannot sit almost coplanar with its end faces.
    spine_y = depth * 0.5 - 0.007
    rod((spine_x, -spine_y, thickness * 0.5),
        (spine_x, spine_y, thickness * 0.5),
        thickness * 0.5, spine, n=12)

    # Gold bands wrapping the spine.
    for by in (-depth * 0.28, depth * 0.28):
        torus((spine_x, by, thickness * 0.5), thickness * 0.5,
              0.0022, accent, rot=(pi * 0.5, 0.0, 0.0), M=20, K=6)

    # Cream cover label.  Only books with an exposed top get one; labels on
    # buried stack books just intersect the book above.
    if show_label:
        label_t = 0.0014
        label_w = width * 0.46
        label_d = depth * 0.42
        label_z = thickness + label_t * 0.5 - 0.0002
        box(0.0, 0.0, label_z, label_w * 0.5, label_d * 0.5, label_t * 0.5,
            label, smooth=False)

    finish(obj)
    return obj


def build_table(collection):
    root = make_empty("StudyTable", collection)
    wood = group("StudyTable_Wood", (0.0, 0.0, 0.0), collection)

    # Round top: z=0.72 top surface, beveled rim.
    top_rows = [
        (0.0, 0.0, 0.674, 0.380, 0.380),
        (0.0, 0.0, 0.682, 0.410, 0.410),
        (0.0, 0.0, 0.710, 0.410, 0.410),
        (0.0, 0.0, 0.720, 0.392, 0.392),
    ]
    loft_flat_caps(top_rows, WOOD, n=48, top_color=WOOD_LIGHT,
                   bottom_color=WOOD_DARK, side_smooth=True, cap_smooth=False)

    # Apron ring under the top.
    torus((0.0, 0.0, 0.660), 0.300, 0.020, WOOD_DARK, M=48, K=7)

    # Four splayed, tapered legs.
    leg_angles = (radians(45), radians(135), radians(225), radians(315))
    leg_tops = []
    for a in leg_angles:
        top = Vector((cos(a) * 0.280, sin(a) * 0.280, 0.686))
        # The angled end-cap would dip below z=0; lift the centre by 2 mm.
        bot = Vector((cos(a) * 0.335, sin(a) * 0.335, 0.0020))
        rod(top, bot, 0.028, WOOD_DARK, end=0.022, n=10)
        leg_tops.append(top)

    # Central hub and X stretchers at z=0.20.
    ball((0.0, 0.0, 0.200), (0.040, 0.040, 0.034), WOOD_DARK, n=10)
    for a in leg_angles:
        r_at = 0.335 + (0.280 - 0.335) * (0.200 / 0.674)
        leg_pt = Vector((cos(a) * r_at, sin(a) * r_at, 0.200))
        rod((0.0, 0.0, 0.200), leg_pt, 0.014, WOOD_DARK, n=8)

    finish(wood)
    parent_keep_local(wood, root)

    # Colorful books: stack of four plus two loose books on the tabletop.
    stack = [
        ("Book_Red", "b33a2c", "8a2a21", 0.285, 0.205, 0.050, -0.015, 0.015, radians(8.0)),
        ("Book_Blue", "315f8c", "24476a", 0.265, 0.190, 0.044, -0.025, 0.020, radians(-7.0)),
        ("Book_Gold", "d3a12e", "a5781f", 0.250, 0.185, 0.046, -0.010, 0.018, radians(15.0)),
        ("Book_Green", "3e7d5a", "2c5b40", 0.240, 0.175, 0.040, -0.020, 0.010, radians(-11.0)),
    ]
    z = 0.720
    for i, (name, cover, spine, w, d, t, ox, oy, rot) in enumerate(stack):
        book = build_book(name, cover, spine, w, d, t, collection,
                          show_label=(i == len(stack) - 1))
        book.location = (ox, oy, z)
        book.rotation_euler = (0.0, 0.0, rot)
        parent_keep_local(book, root)
        z += t

    loose = [
        ("Book_Orange", "c96636", "964a28", 0.250, 0.180, 0.045, 0.185, -0.235, radians(30.0)),
        ("Book_Purple", "6b4a8a", "4c3366", 0.235, 0.170, 0.042, -0.190, -0.220, radians(-24.0)),
    ]
    for name, cover, spine, w, d, t, ox, oy, rot in loose:
        book = build_book(name, cover, spine, w, d, t, collection)
        book.location = (ox, oy, 0.720)
        book.rotation_euler = (0.0, 0.0, rot)
        parent_keep_local(book, root)

    return root


def build_stool(collection):
    root = make_empty("StudyStool", collection)
    wood = group("StudyStool_Wood", (0.0, 0.0, 0.0), collection)

    # Round seat, top at z=0.45.
    seat_rows = [
        (0.0, 0.0, 0.405, 0.150, 0.150),
        (0.0, 0.0, 0.414, 0.175, 0.175),
        (0.0, 0.0, 0.442, 0.175, 0.175),
        (0.0, 0.0, 0.450, 0.162, 0.162),
    ]
    loft_flat_caps(seat_rows, STOOL_WOOD, n=40, top_color=STOOL_LIGHT,
                   bottom_color=STOOL_DARK, side_smooth=True, cap_smooth=False)

    # Four splayed, tapered legs.
    leg_angles = (radians(45), radians(135), radians(225), radians(315))
    for a in leg_angles:
        top = Vector((cos(a) * 0.125, sin(a) * 0.125, 0.415))
        # Same angled-cap lift as the table legs.
        bot = Vector((cos(a) * 0.175, sin(a) * 0.175, 0.0022))
        rod(top, bot, 0.024, STOOL_DARK, end=0.018, n=9)

    # Footrest ring and apron ring.
    torus((0.0, 0.0, 0.180), 0.153, 0.012, STOOL_DARK, M=40, K=6)
    torus((0.0, 0.0, 0.395), 0.124, 0.014, STOOL_DARK, M=40, K=6)

    finish(wood)
    parent_keep_local(wood, root)
    return root


def duplicate_tree(root, new_root_name, collection):
    dup = root.copy()
    dup.name = new_root_name
    dup.animation_data_clear()
    collection.objects.link(dup)
    for child in root.children:
        c = child.copy()
        c.name = child.name.replace(root.name, new_root_name, 1)
        c.data = child.data  # shared mesh data: both stools stay identical
        c.parent = dup
        c.matrix_parent_inverse.identity()
        collection.objects.link(c)
    return dup


def select_tree(root):
    """Select a root and all descendants; deselect everything else."""
    for obj in bpy.context.view_layer.objects:
        obj.select_set(False)
    objects = [root] + list(root.children_recursive)
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = root
    return objects


def export_glb_selection(path, roots):
    for obj in bpy.context.view_layer.objects:
        obj.select_set(False)
    for root in roots:
        for obj in [root] + list(root.children_recursive):
            obj.select_set(True)
    bpy.context.view_layer.objects.active = roots[0]
    bpy.ops.export_scene.gltf(
        filepath=str(path),
        export_format="GLB",
        use_selection=True,
        export_animations=False,
        export_vertex_color="ACTIVE",
        export_apply=False,
    )
    print("exported", path)


def arrange_study_corner(table_root, stool_a, stool_b):
    # Corner relative to Thommy (who stands at the origin).
    table_root.location = (-0.86, -0.20, 0.0)
    table_root.rotation_euler = (0.0, 0.0, radians(-25.0))
    stool_a.location = (-1.45, 0.05, 0.0)
    stool_a.rotation_euler = (0.0, 0.0, radians(20.0))
    stool_b.location = (-1.22, -0.78, 0.0)
    stool_b.rotation_euler = (0.0, 0.0, radians(35.0))



# ---------------------------------------------------------------------------
# Studio + preview
# ---------------------------------------------------------------------------
def add_area(name, location, energy, color, size, target):
    data = bpy.data.lights.new(name, "AREA")
    data.energy = energy
    data.color = color
    data.shape = "DISK"
    data.size = size
    obj = bpy.data.objects.new(name, data)
    SCENE.collection.objects.link(obj)
    obj.location = location
    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return obj


def setup_studio():
    studio = make_collection("ThommyStudio")
    # Floor.
    mesh = bpy.data.meshes.new("StudioFloor")
    obj = bpy.data.objects.new("StudioFloor", mesh)
    studio.objects.link(obj)
    mesh.from_pydata([(-8, -8, 0), (8, -8, 0), (8, 8, 0), (-8, 8, 0)], [], [(0, 1, 2, 3)])
    mesh.materials.append(make_flat_material("StudioFloorMat", (0.013, 0.018, 0.035), 0.72))
    # Backdrop.
    mesh = bpy.data.meshes.new("StudioBackdrop")
    obj = bpy.data.objects.new("StudioBackdrop", mesh)
    studio.objects.link(obj)
    mesh.from_pydata([(-9, 3.2, 0), (9, 3.2, 0), (9, 3.2, 8), (-9, 3.2, 8)], [], [(0, 1, 2, 3)])
    mesh.materials.append(make_flat_material("StudioBackdropMat", (0.006, 0.009, 0.022), 0.9))
    # World.
    world = bpy.data.worlds.new("StudioWorld")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.012, 0.018, 0.040, 1.0)
    bg.inputs["Strength"].default_value = 0.45
    SCENE.world = world
    # Lights.
    add_area("KeyLight", (-2.2, -3.0, 3.1), 520.0, (1.0, 0.83, 0.68), 2.8, (0, 0, 1.0))
    add_area("FillLight", (2.6, -2.2, 1.8), 150.0, (0.64, 0.80, 1.0), 3.0, (0, 0, 1.0))
    add_area("RimLight", (1.2, 1.8, 2.7), 480.0, (1.0, 0.72, 0.52), 2.2, (0, 0, 1.05))
    # Camera.
    cam_data = bpy.data.cameras.new("PreviewCamera")
    cam = bpy.data.objects.new("PreviewCamera", cam_data)
    studio.objects.link(cam)
    cam.location = (2.35, -4.05, 1.58)
    target = Vector((0.0, 0.0, 1.02))
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam_data.lens = 64.0
    SCENE.camera = cam
    # Render settings.
    SCENE.render.engine = "CYCLES"
    SCENE.cycles.device = "CPU"
    SCENE.cycles.samples = 40
    SCENE.cycles.use_denoising = True
    SCENE.cycles.use_adaptive_sampling = True
    SCENE.cycles.adaptive_threshold = 0.03
    SCENE.render.resolution_x = 900
    SCENE.render.resolution_y = 1120
    SCENE.render.resolution_percentage = 100
    SCENE.render.image_settings.file_format = "PNG"
    SCENE.render.film_transparent = False
    try:
        SCENE.view_settings.view_transform = "AgX"
    except Exception:
        pass
    try:
        SCENE.view_settings.look = "AgX - Punchy"
    except Exception:
        pass
    try:
        SCENE.view_settings.exposure = 0.0
    except Exception:
        pass
    return studio


def render_still(path):
    SCENE.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    print("rendered", path)


def set_camera(position, target, lens):
    cam = SCENE.camera
    cam.location = position
    cam.rotation_euler = (Vector(target) - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens



def export_character():
    """Export the character (before the studio/props are added to the scene)."""
    OUT.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(OUT / "thommy.glb"),
        export_format="GLB",
        export_animations=True,
        export_animation_mode="NLA_TRACKS",
        export_vertex_color="ACTIVE",
        export_force_sampling=True,
        export_optimize_animation_size=False,
        export_optimize_animation_keep_anim_object=True,
    )
    print("exported", OUT / "thommy.glb")


# ---------------------------------------------------------------------------
# Main (character-only preview stage while iterating)
# ---------------------------------------------------------------------------
def main():
    global SCENE, PAINT
    clear_scene()
    SCENE = bpy.context.scene
    SCENE.render.fps = 30
    PAINT = make_paint_material()
    coll = make_collection("Thommy")
    rig = build_thommy(coll)
    lo, hi = character_bounds(rig)
    print("THOMAS BOUNDS", tuple(round(v, 4) for v in lo), tuple(round(v, 4) for v in hi))
    print("THOMMY TRIS", character_triangle_count(rig))
    print("THOMMY OBJECTS", len([o for o in rig.values() if hasattr(o, "type")]))
    build_animations(rig)
    export_character()
    # The glTF exporter evaluates the NLA clips and can leave the rig in its
    # last sampled pose.  Restore the rest pose before any preview or save.
    mute_all_tracks(rig)
    setup_studio()
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if "--no-render" not in args:
        render_still(ART / "thommy_preview.png")
        if "--closeup" in args:
            old_cam = (SCENE.camera.location.copy(), SCENE.camera.rotation_euler.copy(),
                       SCENE.camera.data.lens, SCENE.render.resolution_x, SCENE.render.resolution_y)
            set_camera((0.92, -1.85, 1.58), (0.0, 0.0, 1.50), 82.0)
            SCENE.render.resolution_x = 900
            SCENE.render.resolution_y = 900
            render_still(ART / "thommy_face.png")
            SCENE.camera.location, SCENE.camera.rotation_euler = old_cam[0], old_cam[1]
            SCENE.camera.data.lens = old_cam[2]
            SCENE.render.resolution_x, SCENE.render.resolution_y = old_cam[3], old_cam[4]
        if "--test-ponder" in args:
            old = (SCENE.camera.location.copy(), SCENE.camera.rotation_euler.copy(),
                   SCENE.camera.data.lens, SCENE.render.resolution_x, SCENE.render.resolution_y)
            solo_clip(rig, "Ponder")
            SCENE.frame_set(50)
            set_camera((1.75, -3.05, 1.58), (0.0, 0.0, 1.16), 64.0)
            SCENE.render.resolution_x = 900
            SCENE.render.resolution_y = 1000
            render_still(ART / "thommy_ponder_test.png")
            SCENE.camera.location, SCENE.camera.rotation_euler = old[0], old[1]
            SCENE.camera.data.lens = old[2]
            SCENE.render.resolution_x, SCENE.render.resolution_y = old[3], old[4]
            mute_all_tracks(rig)
        if "--test-walk" in args:
            old = (SCENE.camera.location.copy(), SCENE.camera.rotation_euler.copy(),
                   SCENE.camera.data.lens, SCENE.render.resolution_x, SCENE.render.resolution_y)
            solo_clip(rig, "CircleWalk")
            SCENE.frame_set(45)
            set_camera((-3.0, -3.1, 1.85), (0.0, 0.46, 1.0), 60.0)
            SCENE.render.resolution_x = 900
            SCENE.render.resolution_y = 1000
            render_still(ART / "thommy_walk_test.png")
            SCENE.camera.location, SCENE.camera.rotation_euler = old[0], old[1]
            SCENE.camera.data.lens = old[2]
            SCENE.render.resolution_x, SCENE.render.resolution_y = old[3], old[4]
            mute_all_tracks(rig)
    # --- Furniture / study corner -------------------------------------------------
    props = make_collection("StudyCorner")
    table = build_table(props)
    stool = build_stool(props)
    export_glb_selection(OUT / "study_table.glb", [table])
    export_glb_selection(OUT / "stool.glb", [stool])
    # Two stools in the corner; the single-stool GLB was exported above and stays at origin.
    stool.name = "StudyStool_A"
    for child in stool.children:
        child.name = "StudyStool_A_Wood"
    stool_b = duplicate_tree(stool, "StudyStool_B", props)
    arrange_study_corner(table, stool, stool_b)
    export_glb_selection(OUT / "study_corner.glb", [table, stool, stool_b])

    if "--no-render" not in args and "--hero" in args:
        old = (SCENE.camera.location.copy(), SCENE.camera.rotation_euler.copy(),
               SCENE.camera.data.lens, SCENE.render.resolution_x, SCENE.render.resolution_y,
               SCENE.view_settings.exposure)
        solo_clip(rig, "Ponder")
        SCENE.frame_set(50)
        set_camera((-2.6, -4.2, 1.65), (-0.45, -0.35, 0.95), 56.0)
        SCENE.render.resolution_x = 1400
        SCENE.render.resolution_y = 1000
        SCENE.view_settings.exposure = -0.25
        render_still(ART / "thommy_hero.png")
        SCENE.camera.location, SCENE.camera.rotation_euler = old[0], old[1]
        SCENE.camera.data.lens = old[2]
        SCENE.render.resolution_x, SCENE.render.resolution_y = old[3], old[4]
        SCENE.view_settings.exposure = old[5]
        mute_all_tracks(rig)

    if "--no-render" not in args and "--furniture" in args:
        old = (SCENE.camera.location.copy(), SCENE.camera.rotation_euler.copy(),
               SCENE.camera.data.lens, SCENE.render.resolution_x, SCENE.render.resolution_y,
               SCENE.view_settings.exposure, coll.hide_render)
        mute_all_tracks(rig)
        coll.hide_render = True
        set_camera((-2.2, -3.6, 1.6), (-1.05, -0.35, 0.48), 62.0)
        SCENE.render.resolution_x = 1400
        SCENE.render.resolution_y = 1000
        SCENE.view_settings.exposure = -0.25
        render_still(ART / "study_corner.png")
        SCENE.camera.location, SCENE.camera.rotation_euler = old[0], old[1]
        SCENE.camera.data.lens = old[2]
        SCENE.render.resolution_x, SCENE.render.resolution_y = old[3], old[4]
        SCENE.view_settings.exposure = old[5]
        coll.hide_render = old[6]

    bpy.ops.wm.save_as_mainfile(filepath=str(ART / "Thommy.blend"))
    print("saved", ART / "Thommy.blend")


if __name__ == "__main__":
    main()
