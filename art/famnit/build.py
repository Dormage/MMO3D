"""Standalone medieval scholar NPC generator for Blender 5.3.

Creates twelve distinct stylized, static, vertex-painted chibi scholars and
exports one GLB per character into ./models/.

Run with:  blender -b --factory-startup --python build.py
"""

import sys

import bpy
from pathlib import Path
from math import sin, cos, tan, pi, tau, sqrt, radians, atan2
from mathutils import Vector, Euler


# ---------------------------------------------------------------------------
# Output location and shared one-material setup
# ---------------------------------------------------------------------------
OUT_DIR = Path(__file__).resolve().parents[2] / "assets/models/famnit"
OUT_DIR.mkdir(parents=True, exist_ok=True)
SCENE = bpy.context.scene


def _build_material():
    mat = bpy.data.materials.get("ScholarPaint")
    if mat is None:
        mat = bpy.data.materials.new("ScholarPaint")
    mat.use_nodes = True
    mat.use_fake_user = True
    nt = mat.node_tree
    nodes = nt.nodes
    bsdf = next((n for n in nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    for n in list(nodes):
        if n.type == "VERTEX_COLOR":
            nodes.remove(n)
    vc = nodes.new("ShaderNodeVertexColor")
    vc.layer_name = "Paint"
    for link in list(nt.links):
        if link.to_node == bsdf and link.to_socket.name == "Base Color":
            nt.links.remove(link)
    nt.links.new(vc.outputs["Color"], bsdf.inputs["Base Color"])
    if "Roughness" in bsdf.inputs:
        bsdf.inputs["Roughness"].default_value = 0.64
    if "Metallic" in bsdf.inputs:
        bsdf.inputs["Metallic"].default_value = 0.0
    try:
        mat.use_backface_culling = False
    except Exception:
        pass
    return mat


MAT = _build_material()


# ---------------------------------------------------------------------------
# Vertex / face buffers and core geometry helpers adapted from base.py
# ---------------------------------------------------------------------------
_COL_CACHE = {}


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


def mix(c1, c2, t):
    a = col(c1)
    b = col(c2)
    return tuple(a[i] * (1.0 - t) + b[i] * t for i in range(4))


def shade(c, k):
    """Brighten/darken a colour (linear multiplier)."""
    r, g, b, a = col(c)
    return (min(1.0, r * k), min(1.0, g * k), min(1.0, b * k), 1.0)


pivot = Vector((0, 0, 0))
vs = []
fs = []
cs = []
sm = []
cur_obj = None


def group(name, p=(0, 0, 0), parent=None):
    global pivot, vs, fs, cs, sm, cur_obj
    pivot = Vector(p)
    vs, fs, cs, sm = [], [], [], []
    o = bpy.data.objects.new(name, bpy.data.meshes.new(name))
    SCENE.collection.objects.link(o)
    o.parent = parent
    o.location = pivot - (parent.matrix_world.translation if parent else Vector())
    cur_obj = o
    return o


def finish(o):
    mesh = o.data
    mesh.from_pydata(vs, [], fs)
    mesh.materials.append(MAT)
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
    return o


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


def ball(p, r, c, tilt=0, n=10, rot=None, smooth=True):
    """Ellipsoid built from latitude rings; r=(rx, ry, rz)."""
    a, b, h = r
    rr = (0, tilt, 0) if rot is None else rot
    rows = [
        (0, 0, h * sin(i * 0.38), max(a * cos(i * 0.38), 0.001), max(b * cos(i * 0.38), 0.001))
        for i in range(-4, 5)
    ]
    rings(rows, c, n=n, rot=rr, pos=p, smooth=smooth)


def rod(a, b, r, c, end=None, n=8, smooth=True):
    A = Vector(a)
    B = Vector(b)
    d = B - A
    if d.length < 1e-7:
        return
    e = r if end is None else end
    rot = d.to_track_quat("Z", "Y").to_euler()
    rings([(0, 0, 0, r, r), (0, 0, d.length, e, e)], c, n=n, rot=rot, pos=A, smooth=smooth)


def line(points, r, c, n=6):
    pts = [Vector(p) for p in points]
    for i in range(len(pts) - 1):
        rod(pts[i], pts[i + 1], r, c, n=n)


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


def slab(x, y, z, w, d, h, c, tilt=0):
    box(x, y, z, w, d, h, c, rot=(0, tilt, 0))


def leaf(p, t, c, size=0.1, n=6):
    x, y, z = p
    ball((x + size * 0.7 * sin(t), y, z + size * 0.7 * cos(t)),
         (size * 0.39, 0.018, size), c, t, n=n)


def wheel(x, y, z, r, c, teeth=0, tube=None, tube_n=5, M=16):
    """Toothed gear/ring lying in the XZ plane."""
    tt = r * 0.17 if tube is None else tube
    torus((x, y, z), r, tt, c, rot=(pi / 2, 0, 0), M=M, K=tube_n)
    for i in range(teeth):
        a = tau * i / teeth
        p0 = (x + r * cos(a), y, z + r * sin(a))
        p1 = (x + (r + tt * 2.4) * cos(a), y, z + (r + tt * 2.4) * sin(a))
        rod(p0, p1, tt * 0.85, c, n=4)


def bottle(x, y, z, c, s=1.0):
    rows = [
        (x, y, z + 0.000 * s, 0.036 * s, 0.036 * s),
        (x, y, z + 0.075 * s, 0.044 * s, 0.044 * s),
        (x, y, z + 0.155 * s, 0.030 * s, 0.030 * s),
        (x, y, z + 0.205 * s, 0.017 * s, 0.017 * s),
        (x, y, z + 0.250 * s, 0.021 * s, 0.021 * s),
    ]
    rings(rows, c, n=8)
    rod((x, y, z + 0.248 * s), (x, y, z + 0.300 * s), 0.017 * s, "6f4a2c", n=6)
    ball((x - 0.012 * s, y - 0.028 * s, z + 0.105 * s),
         (0.008 * s, 0.005 * s, 0.034 * s), "fffaf0", tilt=0.25, n=5)


# ---------------------------------------------------------------------------
# Surface / proportion utilities
# ---------------------------------------------------------------------------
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


def front_y(zrows, x, z):
    """Front surface of torso rows [(z, rx, ry), ...]."""
    return surf_y([(0, 0, zz, rx, ry) for zz, rx, ry in zrows], x, z)


# ---------------------------------------------------------------------------
# Body-building helpers
# ---------------------------------------------------------------------------
def make_legs(legx, st, pants, boot, sole, boot_top=0.34, cuff=None, strap=None,
              toe=None, buckle="e8b64c", knee=False, knee_col=None,
              boot_r=0.092, foot_r=0.096, n=8, boot_n=8, foot_n=8,
              strap_z=None, boot_lift=0.0):
    """Two chibi legs with boots planted on z=0."""
    for s in (-1, 1):
        x = s * legx
        rod((x * 0.84, 0.0, 0.865), (x, 0.0, 0.305), 0.071 * st, pants,
            end=0.083 * st, n=n)
        if knee:
            ball((x * 0.96, -0.006, 0.475), (0.079 * st, 0.083 * st, 0.105 * st),
                 knee_col or pants, n=n)
        rod((x, 0.0, 0.112 + boot_lift), (x, 0.0, boot_top), boot_r * st, boot,
            end=boot_r * st, n=boot_n)
        if cuff:
            rod((x, 0.0, boot_top - 0.036), (x, 0.0, boot_top + 0.012),
                boot_r * st + 0.010, cuff, end=boot_r * st + 0.004, n=boot_n)
        ball((x, -0.045 * st, 0.070 * st),
             (foot_r * st, 0.154 * st, 0.066 * st), boot, n=foot_n)
        if toe:
            ball((x, -0.138 * st, 0.062 * st),
                 (0.078 * st, 0.072 * st, 0.060 * st), toe, n=foot_n)
        ball((x, -0.052 * st, 0.031 * st),
             (0.101 * st, 0.162 * st, 0.031 * st), sole, n=foot_n)
        if strap:
            zs = strap_z if strap_z is not None else [0.225, 0.295]
            for zz in zs:
                if zz > boot_top - 0.02:
                    continue
                box(x, -(boot_r * st + 0.003), zz, 0.060 * st, 0.011, 0.017, strap)
                if buckle:
                    gem((x, -(boot_r * st + 0.018), zz),
                        (0.016 * st, 0.007, 0.019 * st), buckle)


def make_suit_legs(legx, st, pants, shoe, sole, shoe_light=None, crease=None,
                   n=9, ankle=True):
    """Two tailored trouser legs with low polished dress shoes on z=0."""
    cshoe = shoe_light or shoe
    for s in (-1, 1):
        x = s * legx
        # straight tapered trousers with a small break at the shoe
        rod((x * 0.86, 0.0, 0.865), (x, 0.0, 0.195), 0.067 * st, pants,
            end=0.059 * st, n=n)
        rod((x, 0.0, 0.195), (x, 0.0, 0.142), 0.059 * st, pants,
            end=0.061 * st, n=n)
        if crease:
            line([(x * 0.875, -0.076 * st, 0.820),
                  (x * 0.94, -0.074 * st, 0.520),
                  (x, -0.071 * st, 0.205)], 0.0032, crease, n=4)
        # low shoe: ankle, vamp, rounded cap toe and heel counter
        if ankle:
            ball((x, 0.004, 0.103), (0.064 * st, 0.075 * st, 0.061 * st),
                 shoe, n=n)
        ball((x, -0.050 * st, 0.062), (0.075 * st, 0.155 * st, 0.052 * st),
             shoe, n=n)
        ball((x, -0.142 * st, 0.064), (0.064 * st, 0.066 * st, 0.048 * st),
             cshoe, n=n)
        ball((x, 0.048 * st, 0.050), (0.060 * st, 0.058 * st, 0.034 * st),
             shoe, n=n)
        # thin, narrower rounded sole tucked under the upper
        ball((x, -0.052 * st, 0.009), (0.062 * st, 0.145 * st, 0.009 * st),
             sole, n=n)
        if shoe_light:
            # cap-toe seam
            rod((x - 0.060 * st, -0.118 * st, 0.076),
                (x + 0.060 * st, -0.118 * st, 0.076), 0.0038, shoe_light,
                n=4)


def make_allstars_legs(legx, st, jeans, jeans_l, canvas, canvas_d, rubber,
                       lace, patch="f0ece0", stripe="202226", toe=None, n=9):
    """Slim jeans with high-top canvas sneakers and rubber toe caps."""
    toe_col = toe or rubber
    for s in (-1, 1):
        x = s * legx
        # Straight, slightly tapered dark denim.
        rod((x * 0.86, 0.0, 0.865), (x, 0.0, 0.205), 0.068 * st, jeans,
            end=0.061 * st, n=n)
        rod((x, 0.0, 0.205), (x, 0.0, 0.185), 0.062 * st, jeans,
            end=0.064 * st, n=n)
        line([(x * 0.885, -0.069 * st, 0.825),
              (x * 0.95, -0.066 * st, 0.520),
              (x, -0.061 * st, 0.215)], 0.0028, jeans_l, n=4)
        # High-top canvas upper.
        ball((x, -0.050 * st, 0.073), (0.071 * st, 0.146 * st, 0.058 * st),
             canvas, n=n)
        ball((x, -0.148 * st, 0.066), (0.065 * st, 0.067 * st, 0.050 * st),
             toe_col, n=n)
        rod((x, 0.004 * st, 0.074), (x, 0.010 * st, 0.238), 0.058 * st,
            canvas, end=0.060 * st, n=n)
        hoop((x, 0.010 * st, 0.238), 0.059 * st, 0.060 * st, 0.006 * st,
             canvas_d, M=16, K=4)
        # White rubber sole and its black foxing stripe.
        ball((x, -0.052 * st, 0.012), (0.074 * st, 0.160 * st, 0.013 * st),
             rubber, n=n)
        hoop((x, -0.052 * st, 0.014), 0.073 * st, 0.159 * st, 0.0048 * st,
             stripe, M=18, K=4)
        # White laces across the front of the ankle shaft.
        for zz in (0.105, 0.130, 0.155, 0.180):
            y = -0.061 * st
            rod((x - 0.038 * st, y, zz), (x + 0.038 * st, y, zz),
                0.0055 * st, lace, n=5)
        # White circular ankle patch on the outer side.
        px = x + s * 0.058 * st
        ball((px, -0.004 * st, 0.166), (0.007 * st, 0.032 * st, 0.032 * st),
             patch, n=8)
        ball((px + s * 0.003 * st, -0.004 * st, 0.166),
             (0.004 * st, 0.017 * st, 0.017 * st), stripe, n=6)


def make_arm(side, shoulder, elbow, hand, sleeve, skin, cuff=None, cuff_trim=None,
             bell=0.0, rolled=False, glove=None, wrist=None, elbow_patch=None,
             r=1.0, n=7, hand_n=8, finger_n=5, fingers=True, shoulder_n=8,
             exposed=False, hand_col=None, finger_col=None, hand_r=None,
             shoulder_scale=1.0):
    """Poseable chibi arm with sleeve, cuff, hand and fingers.

    side = +1 is the character's viewer-right / prop hand (+X).
    """
    s = side
    A = Vector(shoulder)
    B = Vector(elbow)
    H = Vector(hand)
    r_up = 0.085 * r
    r_elb = 0.076 * r
    r_fore = 0.066 * r
    r_wrist = 0.050 * r
    hr = hand_r if hand_r is not None else 0.061 * (max(r, 0.7) ** 0.45)

    ball(A, (0.094 * r * shoulder_scale, 0.100 * r * shoulder_scale,
             0.096 * r * shoulder_scale), sleeve, n=shoulder_n)
    rod(A, B, r_up, sleeve, end=0.88 * r_up, n=n)
    ball(B, (r_elb * 1.02, r_elb * 1.02, r_elb), elbow_patch or sleeve, n=7)

    if rolled or exposed:
        e_s = 0.58
    elif bell > 0:
        e_s = 0.72
    else:
        e_s = 0.84
    P_end = B.lerp(H, e_s)
    rad_end = r_fore + bell
    rod(B, P_end, r_fore, sleeve, end=rad_end, n=n)

    if cuff:
        cf = B.lerp(H, max(0.0, e_s - (0.11 if bell <= 0 else 0.075)))
        ct = B.lerp(H, min(1.0, e_s + 0.012))
        rod(cf, ct, rad_end + 0.006, cuff, end=rad_end + 0.008, n=n)
        if cuff_trim:
            ct0 = B.lerp(H, max(0.0, e_s - 0.030))
            ct1 = B.lerp(H, max(0.01, e_s - 0.005))
            rod(ct0, ct1, rad_end + 0.011, cuff_trim, end=rad_end + 0.011, n=n)

    skin_start = B.lerp(H, 0.55 if (rolled or exposed) else 0.82)
    rod(skin_start, H, r_fore * 0.80, skin, end=r_wrist, n=n)
    if wrist:
        rod(B.lerp(H, 0.86), B.lerp(H, 0.96), r_wrist + 0.007, wrist,
            end=r_wrist + 0.004, n=n)

    hc = glove or hand_col or skin
    ball(H, (hr, hr * 1.04, hr * 0.96), hc, n=hand_n)
    if fingers:
        fc = glove or finger_col or skin
        for i in range(4):
            fp = (H.x - s * hr * 0.26, H.y - hr * 0.75, H.z + hr * 0.36 * (i - 1.5))
            ball(fp, (hr * 0.66, hr * 0.46, hr * 0.27), fc, n=finger_n)
        tp = (H.x - s * hr * 0.67, H.y - hr * 0.28, H.z + hr * 0.53)
        ball(tp, (hr * 0.46, hr * 0.62, hr * 0.46), fc, n=finger_n)


def make_torso(zrows, color, n=18):
    rings([(0, 0, z, rx, ry) for z, rx, ry in zrows], color, n=n)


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


def panel_buttons(zrows, zs, col, bulge=0.050, x=0.0, r=0.012, n=5):
    for z in zs:
        y = front_y(zrows, x, z) - bulge * 0.86 - 0.006
        gem((x, y, z), (r, r * 0.70, r), col)


def make_belt(z, w, d, h, col, trim=None, buckle=None, buckle_gem=None,
              buckle_shape="round", buckle_r=0.040, n=18):
    band(z - h / 2, w, d, h, col, n=n)
    if trim:
        band(z - h / 2, w + 0.004, d + 0.004, 0.012, trim, n=n)
        band(z + h / 2 - 0.012, w + 0.004, d + 0.004, 0.012, trim, n=n)
    if buckle:
        by = -(d + 0.013)
        if buckle_shape == "round":
            jewel(0.0, by, z, buckle_r, buckle_gem or buckle, buckle)
        else:
            box(0.0, by, z, buckle_r * 1.10, 0.015, buckle_r * 0.86, buckle)
            box(0.0, by - 0.017, z, buckle_r * 0.70, 0.008, buckle_r * 0.52,
                buckle_gem or shade(buckle, 0.55))
            gem((0.0, by - 0.028, z), (buckle_r * 0.26, 0.008, buckle_r * 0.26),
                buckle_gem or shade(buckle, 0.55))


def jewel(x, y, z, r, c, gold="f0c24a", n=5):
    ball((x, y, z), (r, 0.023, r * 1.35), gold, n=n)
    ball((x, y - 0.012, z), (r * 0.72, 0.021, r * 0.98), c, n=max(4, n - 1))


def make_pouch(x, y, z, colr, flap=None, buckle="e8b64c", s=0.9):
    ball((x, y, z), (0.062 * s, 0.048 * s, 0.078 * s), colr, n=8)
    box(x, y - 0.040 * s, z + 0.030 * s, 0.058 * s, 0.012 * s, 0.038 * s,
        flap or shade(colr, 0.65))
    gem((x, y - 0.055 * s, z + 0.014 * s), (0.014 * s, 0.008, 0.018 * s), buckle)


def make_neck(skin, r=0.078, z0=1.18, z1=1.41, n=9):
    rod((0, 0, z0), (0, 0, z1), r, skin, n=n)


def make_collar(z, w, d, h, colr, trim=None, n=18):
    band(z, w, d, h, colr, n=n)
    if trim:
        band(z + h - 0.012, w + 0.003, d + 0.003, 0.012, trim, n=n)
        band(z, w + 0.003, d + 0.003, 0.010, trim, n=n)


def band(z, w, d, h, c, y=0.0, n=20):
    rings([(0, y, z, w, d), (0, y, z + h, w, d)], c, n=n)


def xf(pos, rot, pt):
    """Transform a local point by Euler rotation then translation."""
    return Vector(pos) + Euler(rot, "XYZ").to_matrix() @ Vector(pt)


def star4(x, y, z, r, c, tilt=0.0, points=4):
    """Flat four- or eight-point star stud facing -Y."""
    gem((x, y, z), (r * 0.30, r * 0.34, r), c, rot=(0, tilt, 0))
    gem((x, y, z), (r, r * 0.34, r * 0.30), c, rot=(0, tilt, 0))
    if points >= 8:
        gem((x, y, z), (r * 0.66, r * 0.28, r * 0.66), c, rot=(0, tilt + pi / 4, 0))


def ico(p, r, c, rot=(0, 0, 0)):
    """Faceted icosahedron (12 verts / 20 tris) with unified radius."""
    t = (1.0 + sqrt(5.0)) * 0.5
    base = [
        (-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0),
        (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t),
        (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1),
    ]
    m = Euler(rot, "XYZ").to_matrix()
    pos = Vector(p) - pivot
    start = len(vs)
    color = col(c)
    for q in base:
        q = Vector(q).normalized() * r
        vs.append(m @ q + pos)
        cs.append(color)
    faces = (
        (0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11),
        (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
        (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9),
        (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1),
    )
    for f in faces:
        fs.append(tuple(start + i for i in f))
        sm.append(False)


# ---------------------------------------------------------------------------
# Face / hair / accessory helpers
# ---------------------------------------------------------------------------
def make_face(rows, skin, n=18):
    rings([(cx, cy, z, rx, ry) for cx, cy, z, rx, ry in rows], skin, n=n)


def make_beard_shell(rows, color, color2=None, nt=40, nz=12, z0=1.292,
                     z1=1.452, side=1.38, off=0.006, hole=None,
                     top_front=1.405, top_side=1.452):
    """Short beard as one smooth shell over the lower face, open at the mouth.

    The top edge climbs toward the sideburns; faces inside ``hole``
    (half-width, z0, z1) are skipped so the lips stay visible.
    """
    c = col(color)
    c2 = col(color2) if color2 else c

    def surface(z):
        if z <= rows[0][2]:
            r = rows[0]
            return r[1], r[3], r[4]
        for i in range(len(rows) - 1):
            a, b = rows[i], rows[i + 1]
            if a[2] <= z <= b[2]:
                t = (z - a[2]) / (b[2] - a[2]) if b[2] > a[2] else 0.0
                return (a[1] * (1 - t) + b[1] * t,
                        a[3] * (1 - t) + b[3] * t,
                        a[4] * (1 - t) + b[4] * t)
        r = rows[-1]
        return r[1], r[3], r[4]

    start = len(vs)
    ts = [-pi / 2 - side + 2 * side * i / (nt - 1) for i in range(nt)]
    zs = [z0 + (z1 - z0) * j / (nz - 1) for j in range(nz)]
    for j, z in enumerate(zs):
        cy, rx, ry = surface(z)
        for i, t in enumerate(ts):
            x = (rx + off) * cos(t)
            y = cy + (ry + off) * sin(t)
            vs.append(Vector((x, y, z)) - pivot)
            cs.append(c if (i // 5 + j // 4) % 2 else c2)
    for j in range(nz - 1):
        zc = (zs[j] + zs[j + 1]) / 2
        for i in range(nt - 1):
            tc = (ts[i] + ts[i + 1]) / 2
            u = tc + pi / 2
            zt = top_front + (top_side - top_front) * (abs(u) / side) ** 1.3
            if zc > zt:
                continue
            if hole:
                xc = (surface(zc)[1] + off) * cos(tc)
                if abs(xc) < hole[0] and hole[1] <= zc <= hole[2]:
                    continue
            a = start + j * nt + i
            b = start + j * nt + i + 1
            cc = start + (j + 1) * nt + i + 1
            d = start + (j + 1) * nt + i
            fs.append((a, b, cc, d))
            sm.append(True)


def make_hair_shell(rows, color, color2=None, nt=40, nv=4, front_z=1.615,
                    back_z=1.490, top_z=1.660, off=0.006):
    """Smooth short-hair shell with a low front hairline and nape hairline."""
    c = col(color)
    c2 = col(color2) if color2 else c

    def surface(z):
        if z <= rows[0][2]:
            r = rows[0]
            return r[1], r[3], r[4]
        for i in range(len(rows) - 1):
            a, b = rows[i], rows[i + 1]
            if a[2] <= z <= b[2]:
                t = (z - a[2]) / (b[2] - a[2]) if b[2] > a[2] else 0.0
                return (a[1] * (1 - t) + b[1] * t,
                        a[3] * (1 - t) + b[3] * t,
                        a[4] * (1 - t) + b[4] * t)
        r = rows[-1]
        return r[1], r[3], r[4]

    start = len(vs)
    ts = [2 * pi * i / nt for i in range(nt)]
    for i, t in enumerate(ts):
        u = t + pi / 2
        zb = front_z + (back_z - front_z) * (1 - cos(u)) * 0.5
        for j in range(nv + 1):
            v = j / nv
            z = zb + (top_z - zb) * v
            cy, rx, ry = surface(z)
            x = (rx + off) * cos(t)
            y = cy + (ry + off) * sin(t)
            vs.append(Vector((x, y, z)) - pivot)
            cs.append(c if (i // 4 + j) % 2 else c2)
    for i in range(nt):
        i2 = (i + 1) % nt
        for j in range(nv):
            a = start + i * (nv + 1) + j
            b = start + i2 * (nv + 1) + j
            cc = start + i2 * (nv + 1) + j + 1
            d = start + i * (nv + 1) + j + 1
            fs.append((a, b, cc, d))
            sm.append(True)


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


def make_brows(rows, eye_x, z, length, thick, arch, color, x_shift=0.0,
               y_push=0.011, n=6, tuft_col=None, tuft_len=0.45):
    for s in (-1, 1):
        make_brow(rows, s, eye_x, z, length, thick, arch, color, x_shift,
                  y_push, n, tuft_col, tuft_len)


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


def make_mouth_smooth(rows, z=1.354, width=0.050, asym=0.002, y_push=0.012,
                      lip="78332e", lip_light="b9655a", teeth="fff8ea",
                      open_col="4a1c23"):
    """Open smile with continuous lip tubes instead of jointed segments."""
    w = width

    def y_at(x, zz):
        return surf_y(rows, x, zz) - y_push

    ball((0, y_at(0, z) - 0.001, z), (w * 0.92, 0.010, 0.016),
         open_col, n=9)
    ball((0, y_at(0, z) - 0.008, z + 0.004), (w * 0.74, 0.006, 0.009),
         teeth, n=8)
    up = []
    for f in (-1.0, -0.62, -0.25, 0.0, 0.25, 0.62, 1.0):
        zz = z + 0.014 + 0.006 * (1.0 - abs(f))
        if asym:
            zz += asym * (0.45 + 0.55 * f)
        x = f * w * 1.01
        up.append((x, surf_y(rows, x, zz) - y_push - 0.007, zz))
    smooth_tube(up, 0.0055, lip, n=6)
    lo = []
    for f in (-0.72, -0.36, 0.0, 0.36, 0.72):
        zz = z - 0.016 - 0.004 * (1.0 - abs(f) / 0.72)
        x = f * w
        lo.append((x, surf_y(rows, x, zz) - y_push - 0.004, zz))
    smooth_tube(lo, 0.006, lip_light, n=6)
    for s in (-1, 1):
        xe = s * w * 0.96
        zz = z + 0.011 + asym * (0.45 + 0.55 * s)
        ball((xe, surf_y(rows, xe, zz) - y_push + 0.001, zz),
             (0.009, 0.007, 0.009), lip, n=5)


def make_mouth(rows, style="smile", z=1.357, width=0.050, asym=0.0,
               y_push=0.012, lip="78332e", lip_light="b9655a",
               teeth="fff6e6", open_col="4a1c23"):
    def y_at(x, zz):
        return surf_y(rows, x, zz) - y_push

    if style in ("smile", "smirk", "small"):
        if style == "small":
            width = min(width, 0.040)
        cl = z + 0.015 + (asym if asym < 0 else 0.0)
        cr = z + 0.015 + (asym if asym > 0 else 0.0)
        fr = (-1.0, -0.62, -0.30, 0.0, 0.30, 0.62, 1.0)
        pts = []
        for f in fr:
            if f < 0:
                zz = cl + (z - cl) * (abs(f) ** 1.15)
            elif f > 0:
                zz = cr + (z - cr) * (abs(f) ** 1.15)
            else:
                zz = z
            if abs(f) < 0.99:
                zz += 0.003 * (1.0 - abs(f))
            x = f * width
            pts.append((x, y_at(x, zz), zz))
        line(pts, 0.008, lip, n=5)
        for s, zz, xe in ((-1, cl, -width), (1, cr, width)):
            ball((xe, y_at(xe, zz) - 0.002, zz + 0.001),
                 (0.008, 0.007, 0.008), lip, n=5)
        ball((0, y_at(0, z) - 0.002, z - 0.014),
             (width * 0.52, 0.010, 0.008), lip_light, n=6)
    else:  # teeth / open grin
        w = width
        ball((0, y_at(0, z) - 0.001, z), (w * 0.92, 0.011, 0.022),
             open_col, n=9)
        ball((0, y_at(0, z) - 0.008, z + 0.005), (w * 0.76, 0.006, 0.011),
             teeth, n=8)
        # upper lip arc
        up_pts = []
        for f in (-1.0, -0.62, -0.25, 0.0, 0.25, 0.62, 1.0):
            zz = z + 0.018 + 0.010 * (1.0 - abs(f))
            if asym:
                zz += asym * (0.45 + 0.55 * f)
            x = f * w * 1.01
            up_pts.append((x, surf_y(rows, x, zz) - y_push - 0.007, zz))
        line(up_pts, 0.0065, lip, n=5)
        # lower lip arc
        lo_pts = []
        for f in (-0.72, -0.36, 0.0, 0.36, 0.72):
            zz = z - 0.021 - 0.007 * (1.0 - abs(f) / 0.72)
            x = f * w
            lo_pts.append((x, surf_y(rows, x, zz) - y_push - 0.004, zz))
        line(lo_pts, 0.007, lip_light, n=5)
        for s in (-1, 1):
            xe = s * w * 0.96
            zz = z + 0.013 + asym * (0.45 + 0.55 * s)
            ball((xe, surf_y(rows, xe, zz) - y_push + 0.001, zz),
                 (0.010, 0.008, 0.010), lip, n=5)


def make_glasses_rect(rows, eye_x, eye_z, half_w=0.060, half_h=0.042,
                      color="12131b", thick=0.007, top_thick=None,
                      style="bold", glint=True, ear_x=None, temple=True,
                      y_extra=0.0, bridge_drop=0.0, n=5):
    gy = surf_y(rows, 0.0, eye_z) - 0.025 - y_extra
    if ear_x is None:
        ear_x = max(r[3] for r in rows) * 0.985
    tt = top_thick if top_thick is not None else thick
    for s in (-1, 1):
        cx = s * eye_x
        if style == "bold":
            box(cx, gy, eye_z + half_h, half_w + tt, 0.0075, tt, color)
            box(cx, gy, eye_z - half_h, half_w + thick, 0.0070, thick * 0.85, color)
            box(cx - half_w, gy, eye_z, thick, 0.0072, half_h + 0.002, color)
            box(cx + half_w, gy, eye_z, thick, 0.0072, half_h + 0.002, color)
        else:
            rod((cx - half_w, gy, eye_z + half_h), (cx + half_w, gy, eye_z + half_h),
                tt, color, n=n)
            rod((cx - half_w, gy, eye_z - half_h), (cx + half_w, gy, eye_z - half_h),
                thick * 0.85, color, n=n)
            rod((cx - half_w, gy, eye_z - half_h), (cx - half_w, gy, eye_z + half_h),
                thick, color, n=n)
            rod((cx + half_w, gy, eye_z - half_h), (cx + half_w, gy, eye_z + half_h),
                thick, color, n=n)
        if glint:
            x0 = cx - half_w * 0.72
            z0 = eye_z + half_h * 0.60
            x1 = cx - half_w * 0.28
            z1 = eye_z + half_h * 0.22
            rod((x0, gy - 0.008, z0), (x1, gy - 0.008, z1), 0.0032,
                "c4def0", n=4)
        if temple:
            rod((s * (eye_x + half_w), gy + 0.003, eye_z + half_h * 0.55),
                (s * (ear_x + 0.008), -0.006, eye_z + 0.024), thick * 0.85,
                color, n=n)
    if style == "bold":
        box(0.0, gy, eye_z + bridge_drop, eye_x - half_w, 0.007, tt * 1.05, color)
    else:
        rod((-(eye_x - half_w), gy, eye_z + bridge_drop),
            (eye_x - half_w, gy, eye_z + bridge_drop), thick * 1.05, color, n=n)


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


def make_sideburns(rows, color, z=1.485, h=0.055, w=0.018, xfac=0.955,
                   y=-0.025, n=6):
    ex = max(r[3] for r in rows) * xfac
    for s in (-1, 1):
        ball((s * ex, y, z), (w, 0.036, h), color, n=n)


def make_stubble(rows, shadow_col, dot_col=None, strength=1.0, dots=10,
                 x_span=0.142, y_push=0.004):
    # soft jaw and chin shadow
    for s in (-1, 1):
        x = s * x_span * 0.78
        ball((x, surf_y(rows, x, 1.337) - y_push, 1.337),
             (0.056, 0.010, 0.030), shadow_col, tilt=s * 0.20, n=7)
        x2 = s * x_span
        ball((x2, surf_y(rows, x2, 1.365) - y_push + 0.007, 1.365),
             (0.030, 0.010, 0.038), shadow_col, tilt=s * 0.30, n=6)
    ball((0, surf_y(rows, 0, 1.315) - y_push, 1.316),
         (0.060, 0.010, 0.027), shadow_col, n=7)
    if dot_col and dots > 0:
        pts = [
            (-0.13, 1.365), (-0.115, 1.338), (-0.08, 1.325), (-0.045, 1.318),
            (0.0, 1.315), (0.045, 1.318), (0.08, 1.325), (0.115, 1.338),
            (0.13, 1.365), (-0.105, 1.355), (0.105, 1.355),
        ]
        for i, (x, zz) in enumerate(pts[:dots]):
            y = surf_y(rows, x, zz) - y_push - 0.003
            gem((x, y, zz), (0.005, 0.003, 0.005), dot_col)


def make_moustache(rows, color, z=1.394, width=0.068, thick=0.018,
                   droop=0.22, y_push=0.018, n=7):
    for s in (-1, 1):
        x = s * width * 0.43
        ball((x, surf_y(rows, x, z) - y_push, z),
             (width * 0.56, 0.016, thick), color, tilt=s * droop, n=n)
        x2 = s * width * 0.77
        ball((x2, surf_y(rows, x2, z) - y_push + 0.003, z - thick * 0.55),
             (width * 0.32, 0.014, thick * 0.80), color,
             tilt=s * (droop * 1.55), n=max(5, n - 1))
    ball((0, surf_y(rows, 0, z) - y_push - 0.002, z + 0.004),
         (width * 0.28, 0.014, thick * 0.85), color, n=max(5, n - 1))


def make_goatee_pointed(rows, color, color2=None, top_z=1.332, width=0.058,
                        tip_z=1.238, y_push=0.017):
    c2 = color2 or shade(color, 1.25)
    y0 = surf_y(rows, 0.0, top_z) - y_push
    y1 = surf_y(rows, 0.0, 1.310) - y_push - 0.005
    y2 = surf_y(rows, 0.0, 1.280) - 0.008
    ball((0, y0, top_z), (width, 0.032, 0.042), color, n=8)
    ball((0, y1, 1.296), (width * 0.74, 0.028, 0.044), color, n=7)
    ball((0, y2, tip_z + 0.030), (width * 0.48, 0.023, 0.052), color, n=7)
    ball((0, y2 - 0.003, tip_z + 0.008), (width * 0.27, 0.017, 0.036), c2, n=6)
    for s in (-1, 1):
        ball((s * width * 0.42, y0 + 0.006, top_z + 0.008),
             (width * 0.34, 0.022, 0.036), color, tilt=s * 0.18, n=6)


def make_goatee_rounded(rows, color, color2=None, top_z=1.326, width=0.066,
                        bottom_z=1.247, y_push=0.017):
    c2 = color2 or shade(color, 1.2)
    y0 = surf_y(rows, 0.0, top_z) - y_push
    ball((0, y0, top_z), (width, 0.034, 0.044), color, n=8)
    ball((0, y0 - 0.003, 1.297), (width * 0.82, 0.031, 0.045), color, n=8)
    ball((0, y0 - 0.004, bottom_z + 0.030), (width * 0.56, 0.026, 0.040), color, n=7)
    ball((0, y0 - 0.006, bottom_z + 0.026), (width * 0.28, 0.016, 0.030), c2, n=6)
    for s in (-1, 1):
        ball((s * width * 0.55, y0 + 0.001, top_z - 0.004),
             (width * 0.32, 0.027, 0.038), color, tilt=s * 0.12, n=6)


def make_trimmed_beard(rows, color, color2=None, jaw_span=0.195):
    c2 = color2 or shade(color, 1.18)
    # chin and jawline
    for s in (-1, 1):
        pts = [
            (s * 0.155, 1.372, 0.040, 0.034, 0.034),
            (s * 0.128, 1.342, 0.040, 0.033, 0.032),
            (s * 0.085, 1.320, 0.040, 0.033, 0.030),
        ]
        for x, z, rx, ry, rz in pts:
            y = surf_y(rows, x, z) - 0.006
            ball((x, y, z), (rx, ry, rz), color, tilt=s * 0.25, n=7)
    ball((0, surf_y(rows, 0, 1.316) - 0.010, 1.316),
         (0.064, 0.035, 0.040), color, n=8)
    for s in (-1, 1):
        ball((s * 0.166, surf_y(rows, s * 0.166, 1.414) - 0.001, 1.414),
             (0.017, 0.033, 0.060), color, tilt=s * 0.12, n=6)


# ---------------------------------------------------------------------------
# Character prop helpers
# ---------------------------------------------------------------------------
def prop_flute():
    """Silver transverse flute held diagonally in the right hand."""
    silver, silver_l, silver_d, hole = "b8c2c8", "e8f0f4", "7c878e", "1a1c20"
    p0 = (-0.020, -0.288, 1.020)
    p1 = (0.430, -0.288, 1.150)

    def at(t):
        return tuple(p0[i] + (p1[i] - p0[i]) * t for i in range(3))

    rod(p0, p1, 0.016, silver, n=8)
    ball(p0, (0.021, 0.021, 0.021), silver_l, n=8)
    ball(p1, (0.021, 0.021, 0.021), silver_d, n=8)
    # Embouchure plate and open holes.
    ball(at(0.06), (0.024, 0.012, 0.010), silver_l, n=7)
    gem((at(0.06)[0], p0[1] - 0.011, at(0.06)[2]),
        (0.011, 0.005, 0.007), hole)
    for t in (0.22, 0.31, 0.40, 0.49, 0.58, 0.67, 0.76, 0.85):
        cx = at(t)[0]
        gem((cx, p0[1] - 0.012, at(t)[2]), (0.007, 0.004, 0.008), hole)
        # slim key levers alongside the tube
        rod((cx - 0.006, p0[1] - 0.018, at(t)[2]),
            (cx + 0.016, p0[1] - 0.018, at(t)[2] + 0.020),
            0.0028, silver_d, n=4)


def prop_research_papers():
    """A small stack of research-paper sheets; the back page reads LGMLGN."""
    paper, paper2, paper3 = "f5f1e6", "e4decd", "f0e9da"
    ink, soft = "1c1c20", "716b60"
    cx, cy, cz = -0.185, -0.292, 1.173

    # A small fanned stack; the back page faces the viewer.
    box(cx - 0.017, cy + 0.006, cz - 0.004, 0.083, 0.0015, 0.111,
        paper2, rot=(0, 0.13, 0))
    box(cx + 0.018, cy + 0.010, cz + 0.003, 0.081, 0.0015, 0.109,
        paper3, rot=(0, -0.15, 0))
    box(cx, cy, cz, 0.088, 0.0015, 0.113, paper)

    yf = cy - 0.0015
    ly = yf - 0.0030

    # Header rule and a couple of abstract lines make it read as a paper.
    box(cx, yf - 0.0022, cz + 0.092, 0.060, 0.0012, 0.0015, soft)
    box(cx - 0.010, yf - 0.0022, cz - 0.070, 0.050, 0.0012, 0.0014, soft)
    box(cx + 0.005, yf - 0.0022, cz - 0.084, 0.065, 0.0012, 0.0014, soft)

    lw, lh, gap, t = 0.020, 0.060, 0.007, 0.006
    zt = cz + 0.022
    ns = 6
    total = ns * lw + (ns - 1) * gap
    x0 = cx - total * 0.5
    z0, z1 = zt - lh * 0.5, zt + lh * 0.5

    def bar(xa, za, xb, zb):
        dx, dz = xb - xa, zb - za
        box((xa + xb) * 0.5, ly, (za + zb) * 0.5,
            sqrt(dx * dx + dz * dz) * 0.5, 0.0012, t * 0.5,
            ink, rot=(0, atan2(-dz, dx), 0))

    def letter(which, x):
        if which == "L":
            bar(x - lw * 0.5, z0, x - lw * 0.5, z1)
            bar(x - lw * 0.5, z0, x + lw * 0.5, z0)
        elif which == "G":
            bar(x - lw * 0.5, z0, x - lw * 0.5, z1)
            bar(x - lw * 0.5, z1, x + lw * 0.5, z1)
            bar(x - lw * 0.5, z0, x + lw * 0.5, z0)
            bar(x + lw * 0.5, z0, x + lw * 0.5, zt)
            bar(x, zt, x + lw * 0.5, zt)
        elif which == "M":
            bar(x - lw * 0.5, z0, x - lw * 0.5, z1)
            bar(x + lw * 0.5, z0, x + lw * 0.5, z1)
            bar(x - lw * 0.5, z1, x, z0)
            bar(x + lw * 0.5, z1, x, z0)
        elif which == "N":
            bar(x - lw * 0.5, z0, x - lw * 0.5, z1)
            bar(x + lw * 0.5, z0, x + lw * 0.5, z1)
            bar(x - lw * 0.5, z1, x + lw * 0.5, z0)

    for i, ch in enumerate("LGMLGN"):
        letter(ch, x0 + lw * 0.5 + i * (lw + gap))


def prop_scroll_and_quill():
    """Jernej: held open parchment scroll with wax seal + feather quill."""
    cx, cy = 0.415, -0.365
    # two wooden rollers, horizontal along X
    for zz in (1.075, 1.438):
        rod((0.225, cy, zz), (0.605, cy, zz), 0.031, "8b5a36", n=10)
        for ex in (0.222, 0.608):
            gem((ex, cy, zz), (0.022, 0.022, 0.046), "e8b64c")
        for bx in (0.32, 0.51):
            rod((bx - 0.012, cy, zz), (bx + 0.012, cy, zz), 0.036, "f0c24a",
                n=9)
    # parchment sheet
    box(cx, cy - 0.002, 1.256, 0.176, 0.008, 0.174, "f4e4c1")
    # subtle horizontal curl lines top and bottom
    rod((0.245, cy - 0.012, 1.112), (0.585, cy - 0.012, 1.112), 0.007,
        "d9c298", n=4)
    rod((0.245, cy - 0.012, 1.402), (0.585, cy - 0.012, 1.402), 0.007,
        "d9c298", n=4)
    # writing lines
    lines = [
        (1.378, 0.292, 0.205, 0.010),
        (1.346, 0.262, 0.270, 0.006),
        (1.314, 0.244, 0.214, 0.006),
        (1.282, 0.262, 0.238, 0.006),
        (1.250, 0.244, 0.282, 0.006),
        (1.218, 0.262, 0.180, 0.006),
        (1.186, 0.244, 0.230, 0.006),
    ]
    for zz, x0, ln, rr in lines:
        rod((x0, cy - 0.014, zz), (x0 + ln, cy - 0.014, zz), rr,
            "4a3024", n=4)
    # red wax seal with ribbon
    box(0.512, cy - 0.016, 1.155, 0.020, 0.004, 0.045, "9b2432", rot=(0, 0.25, 0))
    ball((0.512, cy - 0.024, 1.152), (0.027, 0.010, 0.030), "b62b39", n=7)
    gem((0.512, cy - 0.035, 1.152), (0.014, 0.008, 0.016), "e8b64c")
    # quill held in off-hand
    qx, qy = -0.352, -0.302
    rod((qx, qy, 1.085), (qx - 0.045, qy, 1.372), 0.007, "efe5c7", n=6)
    ball((qx - 0.052, qy, 1.370), (0.018, 0.012, 0.055), "3d2c25", n=6)
    leaf((qx - 0.020, qy, 1.230), 0.58, "f5ecd6", 0.075, n=5)
    leaf((qx - 0.054, qy, 1.285), 0.86, "e9deca", 0.085, n=5)
    leaf((qx - 0.090, qy, 1.330), 1.10, "c7d0da", 0.065, n=5)
    rod((qx - 0.010, qy - 0.002, 1.164), (qx + 0.005, qy - 0.002, 1.182),
        0.010, "e8b64c", n=5)


def prop_scales():
    """Aleksandar: brass balance scales with two hanging pans and coins."""
    px, py = 0.392, -0.342
    brass, brass_l, brass_d = "e3ae45", "f7d374", "9a6a22"
    # upright post, turned collars and top finial
    rod((px, py, 0.985), (px, py, 1.535), 0.017, brass, n=9)
    for zz, rr in ((1.465, 0.025), (1.155, 0.023), (1.045, 0.024)):
        rod((px, py, zz - 0.014), (px, py, zz + 0.014), rr, brass_l,
            end=rr * 0.82, n=8)
    ball((px, py, 1.555), (0.030, 0.030, 0.024), brass_l, n=8)
    gem((px, py - 0.020, 1.560), (0.013, 0.008, 0.016), "2a9d8f")
    # beam and pivot
    beam_z = 1.505
    rod((px - 0.158, py, beam_z), (px + 0.158, py, beam_z), 0.013, brass,
        n=8)
    gem((px, py - 0.014, beam_z), (0.024, 0.014, 0.024), brass_l)
    for ex in (-0.158, 0.158):
        gem((px + ex, py, beam_z), (0.018, 0.020, 0.022), brass_l)
    # two pans, each hung by three slender chains
    for s, pan_z in ((-1, 1.175), (1, 1.155)):
        hx = px + s * 0.145
        # chains
        for ox, oy in ((0.068, 0.0), (-0.068, 0.0), (0.0, -0.054)):
            rod((px + s * 0.158, py, beam_z - 0.010),
                (hx + ox, py + oy, pan_z + 0.010), 0.0042, brass_d, n=4)
        # shallow dish and rolled rim
        ball((hx, py, pan_z), (0.080, 0.080, 0.030), brass, n=10)
        ball((hx, py, pan_z + 0.008), (0.070, 0.070, 0.018), brass_l, n=9)
        torus((hx, py, pan_z + 0.012), 0.080, 0.0085, brass_l, M=16, K=4)
        gem((hx, py, pan_z - 0.028), (0.018, 0.018, 0.016), brass_l)
    # coins piled in the higher pan
    hx = px - 0.145
    for ox, oy, rr, cc in ((-0.030, 0.004, 0.028, "f3cc63"),
                           (0.024, 0.018, 0.026, "e2ad45"),
                           (0.024, -0.020, 0.027, "f7d878"),
                           (-0.004, -0.002, 0.025, "d9a23c")):
        gem((hx + ox, py + oy, 1.198 + (0.007 if oy > 0 else 0.0)),
            (rr, rr, 0.009), cc)
    # single coin lying in lower pan
    gem((px + 0.145 + 0.018, py - 0.012, 1.177), (0.026, 0.026, 0.009),
        "f3cc63")
    # small merchant seal hanging from beam end
    rod((px + 0.158, py, beam_z - 0.010),
        (px + 0.165, py - 0.004, 1.345), 0.004, "6a452c", n=4)
    gem((px + 0.165, py - 0.006, 1.325), (0.022, 0.010, 0.028), "9b3d49")
    gem((px + 0.165, py - 0.014, 1.325), (0.011, 0.006, 0.014), brass_l)


def prop_compass():
    """Niki: large open brass pocket compass with green enamel dial."""
    cx, cy, cz = 0.400, -0.398, 1.208
    rot = (pi / 2 - 0.13, 0.0, 0.0)
    brass, brass_l, brass_d = "dca848", "f6d579", "996a24"
    # brass case and green dial facing front/up
    rings([(0, 0, -0.030, 0.124, 0.124), (0, 0, -0.018, 0.133, 0.133),
           (0, 0, 0.018, 0.133, 0.133), (0, 0, 0.028, 0.123, 0.123)],
          brass, n=20, rot=rot, pos=(cx, cy, cz))
    rings([(0, 0, 0.026, 0.113, 0.113), (0, 0, 0.034, 0.111, 0.111)],
          "245c42", n=20, rot=rot, pos=(cx, cy, cz))
    # cream inner ring, brass rim and glass glints
    torus(xf((cx, cy, cz), rot, (0, 0, 0.036)), 0.103, 0.0055, "f1e1b9",
          rot=rot, M=20, K=4)
    torus(xf((cx, cy, cz), rot, (0, 0, 0.031)), 0.133, 0.011, brass_l,
          rot=rot, M=22, K=5)
    # twelve dial ticks
    for i in range(12):
        a = i * tau / 12.0
        r0, r1 = (0.085, 0.100) if i % 3 == 0 else (0.090, 0.100)
        p0 = xf((cx, cy, cz), rot, (r0 * cos(a), r0 * sin(a), 0.038))
        p1 = xf((cx, cy, cz), rot, (r1 * cos(a), r1 * sin(a), 0.038))
        rod(p0, p1, 0.0045 if i % 3 == 0 else 0.0032, brass_l, n=4)
    # eight-point rose: cream cardinal rays, gold diagonal rays
    for i in range(8):
        a = i * tau / 8.0
        r = 0.074 if i % 2 == 0 else 0.050
        cc = "f6e7c2" if i % 2 == 0 else brass_l
        p0 = xf((cx, cy, cz), rot, (0, 0, 0.040))
        p1 = xf((cx, cy, cz), rot, (r * cos(a), r * sin(a), 0.040))
        rod(p0, p1, 0.0062 if i % 2 == 0 else 0.0048, cc, n=5)
    # north/south needle
    cn = xf((cx, cy, cz), rot, (0, 0, 0.044))
    n0 = xf((cx, cy, cz), rot, (0, 0, 0.050))
    n1 = xf((cx, cy, cz), rot, (0, 0.092, 0.050))
    s1 = xf((cx, cy, cz), rot, (0, -0.068, 0.050))
    rod(n0, n1, 0.0072, "c0392f", n=6)
    rod(n0, s1, 0.0072, "f4ead2", n=6)
    ball(n0, (0.021, 0.021, 0.010), brass_l, n=7)
    gem(n0, (0.012, 0.012, 0.012), "2a9d8f")
    # two glass glints
    for a, b in (((-0.070, 0.056), (-0.024, 0.095)),
                 ((-0.080, 0.026), (-0.055, 0.050))):
        p0 = xf((cx, cy, cz), rot, (a[0], a[1], 0.047))
        p1 = xf((cx, cy, cz), rot, (b[0], b[1], 0.047))
        rod(p0, p1, 0.0042, "e7fbff", n=4)
    # hinge and open lid above the dial
    rod((cx - 0.062, cy + 0.014, 1.337), (cx + 0.062, cy + 0.014, 1.337),
        0.014, brass_d, n=8)
    for sx in (-0.068, 0.068):
        rod((cx + sx - 0.012, cy + 0.014, 1.337),
            (cx + sx + 0.012, cy + 0.014, 1.337), 0.020, brass_l, n=8)
    lid_c = (cx, cy + 0.036, 1.425)
    ball(lid_c, (0.126, 0.022, 0.100), brass, n=12)
    ball((cx, cy + 0.018, 1.425), (0.100, 0.016, 0.078), brass_l, n=11)
    ball((cx, cy + 0.006, 1.425), (0.078, 0.010, 0.060), "245c42", n=10)
    star4(cx, cy - 0.006, 1.426, 0.038, "f6d579", points=8)
    # maker's mark / thumb loop at the bottom of case
    torus((cx, cy + 0.022, 1.080), 0.022, 0.006, brass_l,
          rot=(pi / 2, 0, 0), M=12, K=4)
    # wrist strap from hand to compass base
    rod((0.388, -0.310, 1.060), (0.398, -0.362, 1.078), 0.011, "6b452c",
        n=6)


def prop_book():
    """Domen: large open illuminated ledger held in both hands."""
    cx, cy, cz = 0.0, -0.334, 1.092
    ang = 0.19
    page, page_l, page_d = "f4e5c4", "fbf0d8", "d4bd94"
    cover, cover_l, spine = "6f2c2a", "8d3a35", "421b1b"
    gold, ink, red = "e8b64c", "4a3226", "a62a35"
    # leather covers behind the pages
    for s in (-1, 1):
        a = -s * ang
        box(s * 0.106, cy + 0.026, cz, 0.106, 0.011, 0.142, cover,
            rot=(0, 0, a))
        box(s * 0.106, cy + 0.013, cz, 0.099, 0.007, 0.136, cover_l,
            rot=(0, 0, a))
        # raised spine bands and page block side
        box(s * 0.101, cy + 0.004, cz + 0.132, 0.093, 0.011, 0.008, cover,
            rot=(0, 0, a))
        box(s * 0.101, cy + 0.004, cz - 0.132, 0.093, 0.011, 0.008, cover,
            rot=(0, 0, a))
    # rounded spine
    rod((0, cy + 0.030, cz - 0.140), (0, cy + 0.030, cz + 0.140), 0.030,
        spine, end=0.026, n=9)
    for zz in (cz - 0.100, cz - 0.020, cz + 0.060, cz + 0.118):
        rod((0, cy + 0.030, zz - 0.012), (0, cy + 0.030, zz + 0.012), 0.034,
            cover_l, end=0.033, n=9)
    # two page blocks, slightly fanned open
    for s in (-1, 1):
        a = -s * ang
        box(s * 0.103, cy - 0.010, cz, 0.095, 0.014, 0.131, page_l,
            rot=(0, 0, a))
        box(s * 0.101, cy - 0.006, cz, 0.093, 0.010, 0.128, page,
            rot=(0, 0, a))
        # curved page stack edges on top and outer side
        rod((s * 0.010, cy - 0.010, cz + 0.132),
            (s * 0.196, cy - 0.048, cz + 0.132), 0.0075, page_d, n=5)
        rod((s * 0.010, cy - 0.010, cz - 0.132),
            (s * 0.196, cy - 0.048, cz - 0.132), 0.0075, page_d, n=5)
        rod((s * 0.197, cy - 0.048, cz - 0.126),
            (s * 0.197, cy - 0.048, cz + 0.126), 0.008, page_d, n=5)
        # gold corner bosses on the leather cover border
        for sx0, sz0 in ((s * 0.201, cz + 0.130),
                         (s * 0.201, cz - 0.130)):
            gem((sx0, cy - 0.022, sz0), (0.018, 0.009, 0.024), gold,
                rot=(0, 0, a))
        # five lines of text per page
        for i, zz in enumerate((cz + 0.085, cz + 0.052, cz + 0.018,
                                cz - 0.018, cz - 0.054)):
            lx0 = -s * 0.074
            lx1 = s * (0.066 - (i % 2) * 0.014)
            if lx1 < lx0:
                lx0, lx1 = lx1, lx0
            p0 = xf((s * 0.103, cy - 0.010, zz), (0, 0, a),
                    (lx0, -0.016, 0))
            p1 = xf((s * 0.103, cy - 0.010, zz), (0, 0, a),
                    (lx1, -0.016, 0))
            rod(p0, p1, 0.0040, ink, n=4)
        # ruled margin line
        pm0 = xf((s * 0.103, cy - 0.010, cz - 0.082), (0, 0, a),
                 (s * 0.005, -0.015, 0))
        pm1 = xf((s * 0.103, cy - 0.010, cz + 0.104), (0, 0, a),
                 (s * 0.005, -0.015, 0))
        rod(pm0, pm1, 0.0028, "b9966b", n=4)
        # illuminated drop cap on each page
        cap = xf((s * 0.103, cy - 0.010, cz + 0.086), (0, 0, a),
                 (s * 0.070, -0.019, 0))
        gem(cap, (0.016, 0.007, 0.022), red if s < 0 else "2e5a8a",
            rot=(0, 0, a))
    # central gutter shadow
    rod((0, cy - 0.022, cz - 0.125), (0, cy - 0.022, cz + 0.125), 0.007,
        page_d, n=5)
    # red ribbon bookmark hanging from the spine
    box(0.024, cy - 0.010, cz - 0.187, 0.011, 0.004, 0.060, red,
        rot=(0, 0.08, 0))
    gem((0.030, cy - 0.012, cz - 0.248), (0.014, 0.006, 0.016), gold)
    # small brass clasp hanging at the outer right edge
    ball((0.205, cy - 0.014, cz + 0.016), (0.017, 0.010, 0.022), gold, n=6)


def prop_mallet():
    """Blaz: big wooden carpenter's mallet with brass bands."""
    hx, hy = 0.365, -0.320
    wood, wood_l, wood_d = "a4723f", "c89458", "734b2a"
    leather, brass, brass_l = "4c3122", "d59a3a", "f3cd70"
    # upright handle with shaped ends
    rod((hx, hy, 0.900), (hx, hy, 1.585), 0.021, wood, n=9)
    rod((hx, hy, 0.900), (hx, hy, 0.930), 0.027, wood_d, end=0.024, n=9)
    ball((hx, hy, 0.884), (0.030, 0.030, 0.026), wood_d, n=8)
    ball((hx, hy, 1.590), (0.032, 0.032, 0.030), wood, n=8)
    # leather wrapped grip with brass caps
    rod((hx, hy, 0.978), (hx, hy, 1.135), 0.028, leather, n=9)
    for zz in (0.984, 1.129):
        rod((hx, hy, zz - 0.010), (hx, hy, zz + 0.010), 0.031, brass_l,
            end=0.031, n=9)
    for zz in (1.010, 1.046, 1.082):
        rod((hx, hy, zz - 0.006), (hx, hy, zz + 0.006), 0.030, "6c4832",
            end=0.030, n=8)
    # long horizontal wooden head
    bez = 1.598
    rod((0.246, hy, bez), (0.550, hy, bez), 0.061, wood, end=0.064, n=10)
    rod((0.244, hy, bez), (0.252, hy, bez), 0.068, wood_l, end=0.068, n=10)
    rod((0.544, hy, bez), (0.556, hy, bez), 0.068, wood_l, end=0.066, n=10)
    # end-grain discs and chamfer rings
    for ex in (0.241, 0.559):
        rod((ex - 0.006, hy, bez), (ex + 0.006, hy, bez), 0.056,
            wood_d if ex < 0.365 else wood_l, n=10)
    for bx in (0.300, 0.500):
        torus((bx, hy, bez), 0.063, 0.010, brass, rot=(0, pi / 2, 0),
              M=16, K=5)
        gem((bx, hy - 0.071, bez), (0.012, 0.010, 0.014), brass_l)
    # brass maker's plate along the top front of head
    box(0.400, hy - 0.060, bez + 0.006, 0.038, 0.007, 0.022, brass_l,
        rot=(0, 0, 0))
    gem((0.400, hy - 0.069, bez + 0.006), (0.018, 0.005, 0.013),
        "2e5a8c")
    # wooden wedge at the joint
    gem((hx, hy - 0.057, 1.552), (0.020, 0.010, 0.032), wood_l)


def prop_pcb():
    """Blaz: a generic green circuit board held at chest height."""
    green, green_l, green_d = "2f6a4f", "3f7c5e", "1f4935"
    gold, gold_l, gold_d = "c9a24c", "e7c878", "9b7832"
    chip, chip_l = "1b1e22", "30353c"
    silver, silver_l = "aeb5b9", "d7dcdf"
    white, blue, copper = "e7e2d4", "5fa9dc", "b06a3d"

    y0, z0 = -0.300, 1.060
    yf = y0 - 0.006
    # Board slab and darker rear layer.
    box(0.0, y0, z0, 0.091, 0.006, 0.056, green)
    box(0.0, y0 + 0.004, z0, 0.093, 0.003, 0.058, green_d)

    # Gold PCB traces.
    for pts in (
        [(-0.075, 1.086), (-0.040, 1.086), (-0.040, 1.071),
         (-0.014, 1.071)],
        [(-0.075, 1.052), (-0.052, 1.052), (-0.052, 1.032),
         (-0.025, 1.032)],
        [(-0.014, 1.086), (0.012, 1.086), (0.012, 1.098),
         (0.043, 1.098)],
        [(0.018, 1.049), (0.038, 1.049), (0.038, 1.030),
         (0.061, 1.030)],
        [(0.060, 1.080), (0.060, 1.058), (0.040, 1.058),
         (0.040, 1.040)],
        [(-0.065, 1.022), (-0.025, 1.022), (-0.025, 1.014),
         (0.010, 1.014)],
    ):
        line([(x, yf - 0.001, z) for x, z in pts], 0.0022, gold, n=4)
    # Edge connector fingers along the bottom.
    for i in range(5):
        box(-0.064 + i * 0.032, yf - 0.002, 1.008, 0.008, 0.003, 0.006,
            gold_l)

    # Main ICs and a smaller controller.
    box(-0.008, yf - 0.004, 1.064, 0.021, 0.004, 0.021, chip)
    box(-0.008, yf - 0.009, 1.064, 0.013, 0.003, 0.014, chip_l)
    box(0.040, yf - 0.003, 1.080, 0.013, 0.003, 0.010, chip)
    box(-0.045, yf - 0.003, 1.066, 0.010, 0.003, 0.008, chip_l)
    # Chip legs.
    for xx in (-0.025, -0.017, -0.009, -0.001, 0.007):
        for zz in (1.048, 1.080):
            box(xx, yf - 0.003, zz, 0.0028, 0.0045, 0.0028, silver)

    # Header strip and gold pins at the top edge.
    box(0.050, yf - 0.003, 1.092, 0.021, 0.007, 0.006, chip)
    for xx in (0.036, 0.043, 0.050, 0.057, 0.064):
        rod((xx, yf + 0.005, 1.092), (xx, yf - 0.016, 1.092),
            0.0025, gold_l, n=4)

    # USB-style port and white connector.
    box(-0.070, yf - 0.007, 1.030, 0.018, 0.009, 0.010, silver)
    box(-0.070, yf - 0.017, 1.030, 0.012, 0.002, 0.006, chip)
    box(0.004, yf - 0.004, 1.098, 0.018, 0.006, 0.004, white)
    for xx in (0.000, 0.008, 0.016):
        box(xx, yf - 0.010, 1.098, 0.003, 0.002, 0.003, gold)
    # Brushed aluminium capacitor cans.
    for xx, zz in ((0.068, 1.054), (0.052, 1.038)):
        rod((xx, yf + 0.001, zz), (xx, yf - 0.014, zz), 0.007,
            silver, end=0.007, n=8)
        ball((xx, yf - 0.016, zz), (0.006, 0.003, 0.006), silver_l, n=6)
    # Small resistors and a blue status LED.
    for xx, zz in ((-0.060, 1.070), (-0.060, 1.056), (0.021, 1.070)):
        box(xx, yf - 0.003, zz, 0.006, 0.003, 0.003, white)
        box(xx - 0.004, yf - 0.004, zz, 0.0015, 0.003, 0.003, gold)
        box(xx + 0.004, yf - 0.004, zz, 0.0015, 0.003, 0.003, gold)
    ball((0.073, yf - 0.004, 1.076), (0.005, 0.004, 0.005), blue, n=6)


def prop_staff_survey():
    """Branko: tall crimson-and-cream levelling staff with sight rule and plumb."""
    sx, sy = 0.405, -0.315
    crimson, crimson_d = "b4362f", "7f221f"
    cream, cream_d = "f0dfbc", "cdb88e"
    brass, brass_l, steel = "d9a23e", "f4cf70", "8b939b"
    z0, z1 = 0.008, 1.752
    segs = 12
    L = (z1 - z0) / segs
    for i in range(segs):
        za = z0 + i * L + 0.0025
        zb = z0 + (i + 1) * L - 0.0025
        cc = crimson if i % 2 == 0 else cream
        rod((sx, sy, za), (sx, sy, zb), 0.0225, cc, n=9)
        # alternating half-block contrast markings on the front
        if i % 2 == 0:
            box(sx, sy - 0.0225, (za + zb) * 0.5, 0.024, 0.007, 0.018, cream)
        else:
            box(sx + 0.020, sy - 0.017, (za + zb) * 0.5, 0.010, 0.007,
                0.020, crimson_d, rot=(0, 0, 0.78))
            box(sx - 0.020, sy - 0.017, (za + zb) * 0.5, 0.010, 0.007,
                0.020, crimson_d, rot=(0, 0, -0.78))
    # brass ferrules at intervals and pointed bottom shoe
    for zz in (0.048, 0.200, 0.492, 0.784, 1.076, 1.368, 1.660, 1.738):
        rod((sx, sy, zz - 0.014), (sx, sy, zz + 0.014), 0.027, brass,
            end=0.025, n=9)
        if zz in (0.048, 1.738):
            rod((sx, sy, zz - 0.019), (sx, sy, zz + 0.019), 0.029, brass_l,
                end=0.027, n=9)
    rod((sx, sy, z0), (sx, sy, z0 + 0.060), 0.021, steel, end=0.010, n=8)
    # top finial
    ball((sx, sy, 1.770), (0.034, 0.034, 0.028), brass_l, n=9)
    gem((sx, sy - 0.024, 1.772), (0.015, 0.009, 0.018), "2f6b4a")
    # brass sighting crossbar at z 1.55
    bz = 1.552
    rod((0.282, sy, bz), (0.560, sy, bz), 0.0135, brass, n=8)
    for ex in (0.288, 0.554):
        gem((ex, sy, bz), (0.018, 0.020, 0.022), brass_l)
    # two upright sight vanes and a central peep ring
    for ex in (0.330, 0.500):
        box(ex, sy - 0.002, bz + 0.043, 0.009, 0.010, 0.040, brass_l)
        box(ex, sy - 0.014, bz + 0.043, 0.004, 0.005, 0.030, "3a2a1c")
    torus((sx, sy - 0.024, bz + 0.012), 0.019, 0.006, brass_l,
          rot=(pi / 2, 0, 0), M=12, K=4)
    # clamp ring connecting crossbar to the staff
    rod((sx, sy, bz - 0.032), (sx, sy, bz + 0.032), 0.029, brass, end=0.029,
        n=9)
    # plumb line hanging from the crossbar's right arm
    px = 0.518
    rod((px, sy - 0.006, bz - 0.010), (px, sy - 0.006, 1.140), 0.0042,
        "3f2c1f", n=5)
    rod((px, sy - 0.006, 1.162), (px, sy - 0.006, 1.108), 0.019, brass_l,
        end=0.026, n=8)
    ball((px, sy - 0.006, 1.098), (0.025, 0.025, 0.019), brass, n=8)
    gem((px, sy - 0.030, 1.140), (0.012, 0.009, 0.020), "2f6b4a")
    # leather grip wrapped where the hand holds it
    rod((sx, sy, 0.996), (sx, sy, 1.108), 0.027, "5a3b27", n=9)
    for zz in (1.000, 1.104):
        rod((sx, sy, zz - 0.007), (sx, sy, zz + 0.007), 0.030, brass_l,
            end=0.029, n=9)


# ---------------------------------------------------------------------------
# Character builders
# ---------------------------------------------------------------------------
def scholar_hair(key, hair, hair2, rows=None):
    def lock(pts, r, c):
        n = len(pts) - 1
        for i in range(n):
            rod(pts[i], pts[i + 1], r, c, r * .82 if i == n - 1 else r, 7)

    def ring(n, zend, r, c1, c2, wave=0, tmax=2.15, zr=1.70):
        for i in range(n):
            t = -tmax + 2 * tmax * i / (n - 1)
            sx, cy = sin(t), cos(t)
            p0 = (.12 * sx, .02 + .10 * cy, zr + .01 * cy)
            p1 = (.18 * sx, .02 + .15 * cy, zr - .06)
            c = c1 if i % 2 else c2
            if zend < 1.51:
                span = 1.50 - zend
                w = wave * (1 if i % 2 else -1)
                lock([p0, p1,
                      (.205 * sx, .02 + .185 * cy, 1.50),
                      (.207 * sx + w, .02 + .19 * cy, 1.50 - span * .33),
                      (.205 * sx - w, .02 + .188 * cy, 1.50 - span * .67),
                      (.202 * sx, .02 + .185 * cy, zend)], r, c)
            else:
                lock([p0, p1,
                      (.205 * sx, .02 + .185 * cy, zend)], r, c)

    def sweep(rows, r, c1, c2, part=.06, d=-1, span=.18, zend=1.62, lift=0, wave=0):
        for i in range(rows):
            y = -.115 + i * .047
            z = 1.70 + i * .006 + lift
            p0 = (part, y, z)
            p1 = (part + d * .065, y - .012, z + .012)
            p2 = (part + d * .12, y + .006, z - .035)
            p3 = (part + d * span * (.78 + .08 * i),
                  y + .035, zend + i * .004 + wave * (1 if i % 2 else -1))
            c = c1 if i % 2 else c2
            lock([p0, p1, p2, p3], r, c)

    if key == "jernej":
        ball((0, .015, 1.69), (.20, .185, .09), hair2, 0, 9)
        ball((0, .075, 1.59), (.20, .155, .155), hair2, 0, 9)
        ball((0, .118, 1.408), (.202, .118, .265), hair, n=12)
        ring(9, 1.19, .031, hair, hair2, .022)
        for d in (-1, 1):
            for j in range(2):
                lock([(.012 * d, -.115 + .03 * j, 1.70 + .006 * j),
                      (.075 * d, -.145 + .025 * j, 1.67 + .006 * j),
                      (.155 * d, -.11 + .03 * j, 1.62 + .005 * j),
                      (.203 * d, -.04 + .035 * j, 1.52),
                      (.19 * d, .00 + .04 * j, 1.40),
                      (.205 * d, .015 + .04 * j, 1.29),
                      (.195 * d, .02 + .04 * j, 1.19)],
                     .029, hair if j else hair2)

    elif key == "aleksandar":
        # short, swept dark hair: rounded cap plus a lifted front wave
        ball((0, .015, 1.680), (.200, .183, .072), hair2, 0, 9)
        ball((0, .065, 1.590), (.197, .150, .148), hair2, 0, 9)
        ball((.012, -.008, 1.716), (.170, .138, .048), hair, .35, 9)
        ring(10, 1.575, .015, hair, hair2, .014)
        sweep(3, .018, hair, hair2, .03, -1, .20, 1.645, wave=.012)
        lock([(.03, -.10, 1.72), (.10, -.125, 1.70), (.16, -.06, 1.64)],
             .022, hair2)
        lock([(-.03, -.08, 1.72), (-.11, -.10, 1.69), (-.17, -.02, 1.62)],
             .021, hair)
        lock([(.02, .00, 1.735), (-.05, .05, 1.71), (-.10, .12, 1.64)],
             .021, hair2)

    elif key == "niki":
        # Short side-parted hair: one clean, close cap with an asymmetric
        # hairline, a short crown and no long side curls.
        make_quiff_cap(rows, hair, "75543a", nt=48, nv=12, front_z=1.580,
                       back_z=1.490, top_z=1.735, dome_z=1.665,
                       top_x=-0.052, top_y=-0.050, off=0.005, part_z=-0.042)

    elif key == "domen":
        ball((0, .015, 1.69), (.20, .183, .088), hair2, 0, 9)
        ball((0, .065, 1.59), (.197, .15, .148), hair2, 0, 9)
        ball((-.015, .01, 1.722), (.17, .135, .05), hair, .22, 9)
        ball((-.055, -.05, 1.70), (.125, .095, .038), hair2, -.25, 9)
        ring(8, 1.57, .022, hair, hair2)
        sweep(4, .027, hair, hair2, .065, -1, .24, 1.61, lift=.004)

    elif key == "blaz":
        ball((0, .015, 1.684), (.197, .180, .082), hair2, 0, 9)
        ball((0, .06, 1.585), (.195, .148, .143), hair2, 0, 9)
        ring(8, 1.600, .011, hair, hair2)
        sweep(2, .013, hair, hair2, .050, -1, .15, 1.680)
        sweep(1, .012, hair2, hair, .045, 1, .13, 1.675)

    elif key == "branko":
        ball((0, .015, 1.68), (.196, .179, .076), hair, 0, 9)
        ball((0, .06, 1.583), (.195, .148, .141), hair, 0, 9)
        ring(9, 1.61, .009, hair, hair2)
        sweep(2, .010, hair, hair2, .04, -1, .14, 1.69)
        sweep(1, .009, hair2, hair, .04, 1, .12, 1.685)

    elif key == "iztok":
        ball((0, .015, 1.685), (.198, .18, .083), hair2, 0, 9)
        ball((0, .06, 1.585), (.195, .148, .143), hair2, 0, 9)
        ring(8, 1.575, .017, hair, hair2)
        sweep(3, .019, hair, hair2, .045, -1, .17, 1.645, wave=.006)
        sweep(2, .017, hair2, hair, .05, 1, .14, 1.64)

    elif key == "matjaz":
        ball((0, .08, 1.59), (.192, .14, .145), hair2, 0, 9)
        ball((0, .075, 1.675), (.172, .128, .075), hair, 0, 9)
        ball((.158, .025, 1.575), (.048, .112, .108), hair2, 0, 9)
        ball((-.158, .025, 1.575), (.048, .112, .108), hair2, 0, 9)
        ring(8, 1.55, .019, hair, hair2, .008, 1.8, 1.66)
        lock([(.12, .03, 1.64), (.18, .09, 1.58), (.16, .15, 1.52)], .018, hair)
        lock([(-.12, .03, 1.64), (-.18, .09, 1.58), (-.16, .15, 1.52)], .018, hair2)
        lock([(0, .02, 1.73), (0, .10, 1.70), (0, .16, 1.62)], .018, hair2)

    elif key == "klen":
        ball((0, .02, 1.69), (.20, .185, .088), hair2, 0, 9)
        ball((0, .07, 1.59), (.198, .15, .148), hair2, 0, 9)
        ring(9, 1.42, .026, hair, hair2, .03, 2.0)
        for j in range(3):
            y = -.125 + .025 * j
            z = 1.70 + .005 * j
            lock([(.075, y, z),
                  (.015, y - .025, z + .012),
                  (-.055, y - .038, z - .018),
                  (-.125, y - .025, z - .04 + .006 * j),
                  (-.175, y + .005, z - .065 + .01 * j),
                  (-.195, y + .055, z - .085 + .012 * j)],
                 .026, hair if j == 1 else hair2)
        lock([(.08, -.05, 1.72), (0, -.08, 1.705),
              (-.09, -.07, 1.66), (-.16, -.02, 1.60)], .025, hair)
        lock([(.06, .02, 1.725), (-.04, 0, 1.72),
              (-.13, .04, 1.65), (-.17, .10, 1.56)], .024, hair2)

    elif key == "nino":
        ball((0, .015, 1.688), (.198, .181, .085), hair2, 0, 9)
        ball((0, .06, 1.585), (.195, .148, .144), hair2, 0, 9)
        ball((.005, .005, 1.715), (.16, .13, .045), hair, .12, 9)
        ring(8, 1.585, .019, hair, hair2)
        sweep(3, .021, hair, hair2, .065, -1, .20, 1.625)
        sweep(2, .019, hair2, hair, .065, 1, .16, 1.63)

    elif key == "peter":
        ball((0, .085, 1.59), (.19, .13, .135), hair2, 0, 9)
        ball((0, .09, 1.66), (.15, .105, .06), hair, 0, 9)
        ball((.16, .03, 1.57), (.042, .105, .10), hair2, 0, 9)
        ball((-.16, .03, 1.57), (.042, .105, .10), hair2, 0, 9)
        ring(8, 1.585, .014, hair, hair2, .005, 1.7, 1.65)
        lock([(.11, .04, 1.62), (.17, .10, 1.57), (.15, .16, 1.52)], .014, hair)
        lock([(-.11, .04, 1.62), (-.17, .10, 1.57), (-.15, .16, 1.52)], .014, hair2)


def build_jernej():
    w, legx, target = 0.180, 0.105, 1.82
    skin, skin_light, skin_shade = "f0b98e", "f8cda8", "c98762"
    hair, hair2 = "2a1f1c", "3b2b27"
    coat, coat_dark, coat_light = "2d3878", "1e2653", "46559b"
    under, trim = "f2dfb7", "f0b64a"
    pants, boot, sole, leather = "27283f", "5a3726", "181418", "5b3524"
    st = 1.0

    body = group("Body")
    make_legs(legx, 0.97, pants, boot, sole, boot_top=0.34, cuff="8a5b36",
              strap="3d241a", buckle=trim, boot_r=0.090, foot_r=0.094)
    zrows = [
        (0.520, 0.272, 0.214),
        (0.790, w + 0.024, 0.173),
        (0.880, w, 0.145),
        (1.080, w + 0.042, 0.178),
        (1.190, w + 0.036, 0.140),
        (1.250, 0.090, 0.090),
    ]
    make_torso(zrows, coat, n=18)
    # layered hem
    band(0.505, 0.279, 0.221, 0.036, trim, n=18)
    band(0.548, 0.268, 0.210, 0.016, trim, n=18)
    band(0.568, 0.263, 0.205, 0.020, coat_light, n=18)
    # cream inner tunic panel
    plastron(zrows, 0.905, 1.205, 0.092, 0.082, under, bulge=0.046, n=12)
    panel_buttons(zrows, [0.965, 1.035, 1.105, 1.170], trim, bulge=0.046,
                  r=0.012)
    # indigo lapels with gold piping
    for s in (-1, 1):
        pts = []
        for x, z in ((0.074, 1.202), (0.128, 1.160), (0.098, 1.030),
                     (0.046, 0.925)):
            pts.append((s * x, front_y(zrows, s * x, z) - 0.010, z))
        line(pts, 0.018, coat_dark, n=6)
        ext = []
        for sx, sy, sz in pts:
            ext.append((sx * 0.90, sy - 0.010, sz))
        line(ext, 0.0055, trim, n=4)
    # belt with gold trims, buckle, pouch and ink horn
    make_belt(0.833, w + 0.032, 0.190, 0.086, leather, trim=trim,
              buckle=trim, buckle_gem=coat_light, buckle_shape="round",
              buckle_r=0.041)
    make_pouch(-0.180, -0.128, 0.792, "6d432b", flap="4c2d1d", buckle=trim,
               s=0.88)
    bottle(0.198, -0.142, 0.816, "24345e", s=0.78)
    # scroll tube slung behind the hip
    rod((-0.238, 0.000, 0.676), (-0.238, 0.000, 0.870), 0.033, "7a4d2f", n=8)
    for zz in (0.688, 0.858):
        rod((-0.238, 0.000, zz - 0.010), (-0.238, 0.000, zz + 0.010), 0.038,
            trim, n=8)
    # neck and high coat collar
    make_neck(skin, r=0.079)
    make_collar(1.182, 0.164, 0.144, 0.060, coat_dark, trim=trim, n=18)
    # arms: +X holds scroll, -X holds quill
    make_arm(1, (w + 0.020, 0.0, 1.145), (0.315, -0.035, 0.942),
             (0.355, -0.332, 1.075), coat, skin, cuff=under, cuff_trim=trim,
             bell=0.020, r=0.96, n=8)
    make_arm(-1, (-(w + 0.020), 0.0, 1.145), (-0.320, -0.035, 0.938),
             (-0.352, -0.295, 1.118), coat, skin, cuff=under, cuff_trim=trim,
             bell=0.020, r=0.96, n=8)
    finish(body)

    # ------------------------- Head -------------------------
    head = group("Head")
    rows = [
        (0, -0.040, 1.286, 0.078, 0.092),
        (0, -0.022, 1.338, 0.145, 0.142),
        (0, 0.000, 1.456, 0.186, 0.182),
        (0, 0.008, 1.588, 0.180, 0.172),
        (0, 0.010, 1.687, 0.098, 0.098),
    ]
    make_face(rows, skin, n=18)
    make_ears(rows, skin, skin_shade, z=1.426, size=(0.041, 0.029, 0.056))
    ex, ez = 0.078, 1.468
    make_eyes(rows, ex, ez, size=(0.049, 0.016, 0.043), iris="8a5a2f",
              gaze=(0.002, 0.0), hl_scale=1.05)
    make_brows(rows, ex, ez + 0.066, 0.052, 0.015, 0.17, hair, n=6,
               tuft_col=hair2)
    make_nose(rows, "straight", skin, skin_light, skin_shade, z=1.416)
    make_mouth(rows, "smirk", z=1.358, width=0.047, asym=0.005,
               lip="78332e", lip_light="b9655a")
    # warm cheek tone
    for s in (-1, 1):
        x = s * 0.126
        ball((x, surf_y(rows, x, 1.404) - 0.003, 1.402),
             (0.034, 0.009, 0.020), "e8a47d", n=6)
    make_glasses_rect(rows, ex, ez, half_w=0.061, half_h=0.043,
                      color="10121b", thick=0.0085, top_thick=0.0115,
                      style="bold", glint=True)
    make_sideburns(rows, hair, z=1.475, h=0.050, w=0.018)
    # dark moustache and pointed goatee
    make_moustache(rows, hair, z=1.396, width=0.074, thick=0.019, droop=0.16)
    make_goatee_pointed(rows, hair, color2=hair2, top_z=1.333, width=0.060,
                        tip_z=1.236)
    scholar_hair("jernej", hair, hair2)
    finish(head)

    prop = group("Prop")
    prop_scroll_and_quill()
    finish(prop)
    return [body, head, prop], head, target


# Registry filled at bottom after all builders are defined
def build_aleksandar():
    w, legx, target = 0.208, 0.105, 1.80
    skin, skin_light, skin_shade = "f7d6bf", "feeade", "dcaf97"
    hair, hair2 = "36271f", "503a2e"
    coat, coat_dark, coat_light = "707883", "474e58", "929aa6"
    shirt, shirt_dark, shirt_light = "a3212b", "7c1720", "c33a43"
    pants, pants_light = "262a33", "383e49"
    shoe, shoe_light, sole = "6f452b", "8d5b39", "2c1d15"
    st = 1.45

    body = group("Body")
    make_suit_legs(legx, st, pants, shoe, sole, shoe_light=shoe_light,
                   n=9)
    zrows = [
        (0.800, 0.202, 0.152),
        (0.880, 0.190, 0.140),
        (0.980, 0.208, 0.158),
        (1.080, 0.226, 0.174),
        (1.190, 0.218, 0.160),
        (1.250, 0.090, 0.090),
    ]
    make_torso(zrows, coat, n=18)
    # clean jacket hem
    band(0.786, 0.204, 0.154, 0.030, coat_dark, n=18)
    # red shirt in the open jacket; it widens toward the waist so it reads
    # as a shirt under a blazer rather than a tie
    plastron(zrows, 0.806, 1.238, 0.076, 0.100, shirt, bulge=0.047, n=12)
    # center back seam / vent so the jacket reads from behind
    line([(0.0, -front_y(zrows, 0.0, z) + 0.004, z)
          for z in (0.802, 0.980, 1.150, 1.238)], 0.004, coat_dark, n=4)
    for s in (-1, 1):
        pts = [(s * 0.070, 1.228), (s * 0.145, 1.170),
               (s * 0.118, 1.050), (s * 0.100, 0.955)]
        line([(x, front_y(zrows, x, z) - 0.010, z) for x, z in pts],
             0.022, coat_dark, n=6)
        # jacket edge below the lapel
        line([(s * 0.100, front_y(zrows, s * 0.100, 0.955) - 0.012, 0.955),
              (s * 0.100, front_y(zrows, s * 0.100, 0.815) - 0.012, 0.815)],
             0.010, coat_dark, n=4)
    # teal pocket square, the one hit of the old merchant palette
    px, pz = 0.163, 1.070
    py = front_y(zrows, px, pz) - 0.016
    box(px, py, pz, 0.034, 0.008, 0.019, "1f8c87")
    box(px, py - 0.005, pz - 0.021, 0.042, 0.010, 0.006, coat_dark)
    # neck and arms; hands clasped loosely in front of the waist
    make_neck(skin, r=0.081)
    make_arm(1, (w + 0.020, 0.0, 1.148), (0.250, -0.160, 0.950),
             (0.062, -0.292, 0.918), coat, skin, cuff=shirt,
             cuff_trim=None, bell=0.0, r=0.66, n=8, hand_r=0.050)
    make_arm(-1, (-(w + 0.020), 0.0, 1.148), (-0.250, -0.160, 0.950),
             (-0.062, -0.292, 0.918), coat, skin, cuff=shirt,
             cuff_trim=None, bell=0.0, r=0.66, n=8, hand_r=0.050)
    # dark teal lanyard with a small faculty badge
    for s in (-1, 1):
        smooth_tube([(s * .060, -.155, 1.215),
                     (s * .038, -.220, 1.135),
                     (s * .010, -.230, 1.088)], .0055, "1f4f56", n=5)
    gem((0, -.232, 1.088), (0.011, 0.006, 0.014), "d7a843")
    box(0, -.235, 1.050, 0.029, 0.006, 0.036, "d7a843")
    box(0, -.240, 1.050, 0.024, 0.004, 0.031, "efe4cc")
    box(0, -.243, 1.070, 0.022, 0.003, 0.006, "1f8c87")
    finish(body)

    head = group("Head")
    rows = [
        (0, -0.038, 1.284, 0.084, 0.096),
        (0, -0.020, 1.340, 0.150, 0.146),
        (0, 0.000, 1.458, 0.190, 0.184),
        (0, 0.008, 1.590, 0.184, 0.174),
        (0, 0.010, 1.690, 0.099, 0.099),
    ]
    fstart = len(vs)
    make_face(rows, skin, n=18)
    # soft short beard painted into the jaw vertex colours (no bead-like parts)
    for i in range(fstart, len(vs)):
        t = max(0.0, min(1.0, (1.425 - vs[i].z) / (1.425 - 1.325)))
        if t > 0.0:
            cs[i] = mix(skin, "4e3529", t)
    # short full beard: chin, jawline and sideburn masses over painted stubble
    make_trimmed_beard(rows, "4e3529")
    make_moustache(rows, "4e3529", z=1.392, width=0.060, thick=0.013,
                   droop=0.08, y_push=0.014)
    make_ears(rows, skin, skin_shade, z=1.424, size=(0.033, 0.024, 0.045))
    ex, ez = 0.076, 1.468
    make_eyes(rows, ex, ez, size=(0.032, 0.011, 0.025), iris="6b4323",
              gaze=(0.002, 0.0), sclera="f7ecd8", hl_scale=1.04)
    make_brows(rows, ex, ez + 0.048, 0.034, 0.009, 0.045, hair, n=6,
               tuft_col=hair2, tuft_len=0.38)
    make_nose(rows, "straight", skin, skin_light, skin_shade, z=1.414)
    make_mouth_smooth(rows, z=1.354, width=0.046, asym=0.002,
                      lip="78332e", lip_light="b9655a", teeth="fff8ea")
    scholar_hair("aleksandar", hair, hair2, rows)
    finish(head)

    return [body, head], head, target


def build_niki_explorer_legacy():
    w, legx, target = 0.178, 0.100, 1.77
    skin, skin_light, skin_shade = "f2bd96", "fbd4b2", "ce906b"
    hair, hair2, hair3 = "6a452b", "8d5f3a", "a97a4a"
    coat, coat_dark, coat_light = "3c7a4c", "285739", "5c9f69"
    under, trim = "f2e3c0", "e0ad4a"
    scarf, scarf_d = "d9a23a", "b17c22"
    leather, leather_d = "6b452c", "49301f"
    pants, boot, sole = "364033", "573925", "1a1513"
    st = 1.12

    body = group("Body")
    make_legs(legx, st, pants, boot, sole, boot_top=0.29, cuff="7d5538",
              strap="3e281b", buckle=trim, boot_r=0.083, foot_r=0.088,
              boot_n=8, foot_n=8)
    zrows = [
        (0.520, 0.242, 0.196),
        (0.795, w + 0.020, 0.162),
        (0.875, w, 0.140),
        (1.060, w + 0.036, 0.166),
        (1.165, w + 0.030, 0.132),
        (1.225, 0.086, 0.083),
    ]
    make_torso(zrows, coat, n=18)
    band(0.505, 0.249, 0.203, 0.030, leather, n=18)
    band(0.535, 0.243, 0.197, 0.014, coat_light, n=18)
    plastron(zrows, 0.890, 1.185, 0.090, 0.078, under, bulge=0.043, n=12)
    # forest-green lapels with pale piping
    for s in (-1, 1):
        pts = []
        for x, z in ((0.070, 1.188), (0.122, 1.140), (0.094, 1.010),
                     (0.044, 0.908)):
            pts.append((s * x, front_y(zrows, s * x, z) - 0.009, z))
        line(pts, 0.019, coat_dark, n=6)
        ext = [(sx * 0.90, sy - 0.010, sz) for sx, sy, sx_z in []]
        # gold-ish piping
        line([(sx * 0.91, sy - 0.010, sz) for sx, sy, sz in pts], 0.005,
             "c8b37a", n=4)
    # leather cross-strap from +X shoulder to -X hip with buckles
    tvec = Vector((-0.280, 0.0, -0.315))
    theta = atan2(tvec.x, tvec.z)
    for i in range(5):
        t = 0.10 + i * 0.20
        xx = 0.130 - 0.280 * t
        zz = 1.172 - 0.315 * t
        yy = front_y(zrows, xx, zz) - 0.022
        box(xx, yy, zz, 0.026, 0.010, 0.084, leather, rot=(0, theta, 0))
    for t in (0.28, 0.66):
        xx = 0.130 - 0.280 * t
        zz = 1.172 - 0.315 * t
        yy = front_y(zrows, xx, zz) - 0.039
        gem((xx, yy, zz), (0.018, 0.008, 0.022), trim)
    # belt, gold buckle and big explorer satchel
    make_belt(0.842, w + 0.030, 0.184, 0.078, leather, trim=trim,
              buckle=trim, buckle_gem=leather_d, buckle_shape="round",
              buckle_r=0.039)
    make_pouch(-0.182, -0.118, 0.795, leather, flap=leather_d, buckle=trim,
               s=1.0)
    # small compass leather case on the other hip
    make_pouch(0.176, -0.128, 0.795, "4f5b3c", flap="35402a", buckle=trim,
               s=0.66)
    # backpack with rolled bedroll on the back
    ball((0, 0.205, 1.035), (0.150, 0.086, 0.155), "4f5b3c", n=12)
    ball((0, 0.240, 1.075), (0.132, 0.060, 0.095), leather, n=10)
    box(0, 0.264, 1.070, 0.100, 0.020, 0.046, leather_d)
    for sx in (-0.068, 0.068):
        gem((sx, 0.288, 1.056), (0.016, 0.008, 0.020), trim)
        rod((sx, 0.105, 1.200), (sx, 0.220, 1.165), 0.013, leather, n=5)
    rod((-0.175, 0.225, 1.245), (0.175, 0.225, 1.245), 0.046, "b48a55",
        n=10)
    for sx in (-0.120, 0.120):
        rod((sx - 0.012, 0.225, 1.245), (sx + 0.012, 0.225, 1.245), 0.051,
            leather_d, n=9)
        gem((sx, 0.225, 1.282), (0.018, 0.016, 0.012), trim)
    # mustard neckerchief with knot and tails
    make_neck(skin, r=0.074, z0=1.155, z1=1.395)
    band(1.185, 0.150, 0.126, 0.052, scarf, n=18)
    band(1.219, 0.154, 0.130, 0.014, scarf_d, n=18)
    ball((0.035, -0.132, 1.180), (0.038, 0.028, 0.033), scarf_d, n=7)
    leaf((0.022, -0.146, 1.140), -0.25, scarf, 0.085, n=5)
    leaf((0.064, -0.140, 1.140), 0.35, "c8932f", 0.075, n=5)
    # arms: +X holds compass, -X grips the cross-strap
    make_arm(1, (w + 0.018, 0.0, 1.135), (0.326, -0.034, 0.946),
             (0.392, -0.310, 1.063), coat, skin, cuff=under, cuff_trim=trim,
             bell=0.016, r=0.90, n=8)
    make_arm(-1, (-(w + 0.018), 0.0, 1.135), (-0.292, -0.058, 0.982),
             (-0.105, -0.208, 1.095), coat, skin, cuff=under, cuff_trim=trim,
             bell=0.016, r=0.90, n=8)
    finish(body)

    head = group("Head")
    rows = [
        (0, -0.036, 1.292, 0.074, 0.088),
        (0, -0.018, 1.342, 0.138, 0.136),
        (0, 0.000, 1.458, 0.177, 0.173),
        (0, 0.008, 1.582, 0.172, 0.164),
        (0, 0.010, 1.678, 0.092, 0.092),
    ]
    make_face(rows, skin, n=18)
    make_ears(rows, skin, skin_shade, z=1.420, size=(0.039, 0.028, 0.052))
    ex, ez = 0.072, 1.464
    make_eyes(rows, ex, ez, size=(0.053, 0.017, 0.047), iris="71863c",
              gaze=(0.002, 0.002), hl_scale=1.14)
    make_brows(rows, ex, ez + 0.068, 0.048, 0.0145, 0.20, hair, n=6,
               tuft_col=hair2)
    make_nose(rows, "button", skin, skin_light, skin_shade, z=1.412)
    make_mouth(rows, "teeth", z=1.352, width=0.052, asym=0.002,
               lip="7c3932", lip_light="bd6b5e", teeth="fff8ea")
    for s in (-1, 1):
        x = s * 0.122
        ball((x, surf_y(rows, x, 1.404) - 0.003, 1.402),
             (0.032, 0.009, 0.020), "eca27d", n=6)
    # freckles across nose and cheeks
    for x, z in ((-0.092, 1.402), (-0.058, 1.410), (-0.032, 1.404),
                 (0.032, 1.404), (0.058, 1.410), (0.092, 1.402),
                 (-0.074, 1.390), (0.074, 1.390)):
        gem((x, surf_y(rows, x, z) - 0.004, z), (0.006, 0.003, 0.006),
            "bb7b55")
    make_sideburns(rows, hair, z=1.480, h=0.052, w=0.017)
    scholar_hair("niki", hair, hair2)
    finish(head)

    prop = group("Prop")
    prop_compass()
    finish(prop)
    return [body, head, prop], head, target


def prop_crystal_staff():
    """Andrej: tall arcane staff crowned with a faceted blue crystal."""
    sx, sy = 0.415, -0.325
    shaft, shaft_d = "342b3f", "211a2b"
    gold, gold_l, gold_d = "d9a53c", "f7d273", "9a6d25"
    cyan, cyan_l, cyan_d = "4fc6dd", "b9f4fb", "2b8fae"
    # dark wooden shaft with turned profile
    rod((sx, sy, 0.035), (sx, sy, 1.720), 0.0225, shaft, n=9)
    rod((sx, sy, 0.035), (sx, sy, 0.060), 0.027, gold_d, end=0.023, n=9)
    # gold collars along the shaft
    for zz, rr in ((0.120, 0.033), (0.480, 0.030), (0.900, 0.032),
                   (1.320, 0.030), (1.630, 0.038)):
        rod((sx, sy, zz - 0.018), (sx, sy, zz + 0.018), rr, gold, end=rr * 0.96,
            n=9)
        rod((sx, sy, zz - 0.007), (sx, sy, zz + 0.007), rr + 0.004, gold_l,
            end=rr + 0.003, n=9)
    # gold spiral inlaid down the lower handle
    turns = 3
    pts = []
    for i in range(25):
        t = i / 24.0
        z = 0.255 + t * 0.590
        a = t * tau * turns
        pts.append((sx + 0.030 * cos(a), sy + 0.030 * sin(a), z))
    line(pts, 0.0105, gold, n=6)
    # bright mana beads along the spiral
    for i in range(6):
        t = i / 5.0
        z = 0.285 + t * 0.525
        a = t * tau * turns
        ball((sx + 0.033 * cos(a), sy + 0.033 * sin(a), z),
             (0.014, 0.014, 0.014), cyan_l if i % 2 else gold_l, n=6)
    # gold claw prongs cradling the crystal
    for k in range(4):
        a = pi / 4 + k * pi / 2
        px = sx + 0.058 * cos(a)
        py = sy + 0.058 * sin(a)
        line([(sx + 0.028 * cos(a), sy + 0.028 * sin(a), 1.700),
              (px, py, 1.770),
              (sx + 0.078 * cos(a), sy + 0.078 * sin(a), 1.864),
              (sx + 0.050 * cos(a), sy + 0.050 * sin(a), 1.986)], 0.014,
             gold, n=6)
        ball((sx + 0.050 * cos(a), sy + 0.050 * sin(a), 1.986),
             (0.018, 0.018, 0.022), gold_l, n=7)
    # circular gold equator and upper cradle at the crystal
    torus((sx, sy, 1.925), 0.096, 0.011, gold, rot=(pi / 2, 0, 0), M=18, K=5)
    torus((sx, sy, 1.760), 0.064, 0.012, gold_d, rot=(pi / 2, 0, 0), M=16,
          K=5)
    # main faceted crystal
    gem((sx, sy, 1.955), (0.083, 0.083, 0.150), cyan)
    gem((sx, sy - 0.030, 1.960), (0.052, 0.042, 0.095), cyan_l)
    gem((sx, sy, 1.992), (0.034, 0.034, 0.070), "e2fcff")
    # bright internal highlight shard
    gem((sx - 0.020, sy - 0.060, 2.020), (0.018, 0.012, 0.036), "ffffff")
    # orbiting crystal shards
    gem((sx + 0.145, sy - 0.012, 2.052), (0.026, 0.020, 0.050), cyan_l,
        rot=(0.15, 0.25, -0.30))
    gem((sx - 0.132, sy - 0.052, 2.004), (0.022, 0.018, 0.044), cyan,
        rot=(-0.18, -0.28, 0.35))
    gem((sx + 0.062, sy - 0.115, 1.822), (0.020, 0.016, 0.040), cyan_l,
        rot=(0.25, 0.15, 0.20))
    # four-point sparkles around the head
    for (px, py, pz, rr, cc, tilt) in (
        (sx + 0.165, sy - 0.070, 1.938, 0.042, cyan_l, 0.35),
        (sx - 0.150, sy - 0.030, 2.094, 0.036, "e9fdff", -0.25),
        (sx + 0.020, sy - 0.085, 2.155, 0.030, gold_l, 0.10),
        (sx - 0.105, sy - 0.100, 1.860, 0.026, cyan_l, -0.40),
    ):
        star4(px, py, pz, rr, cc, tilt=tilt, points=4)
    # leather wrap where the hand holds the staff
    rod((sx, sy, 1.004), (sx, sy, 1.110), 0.028, "4b3222", n=9)
    for zz in (1.010, 1.104):
        rod((sx, sy, zz - 0.006), (sx, sy, zz + 0.006), 0.031, gold_l,
            end=0.031, n=9)


def prop_huge_key():
    """Iztok: an oversized ornate brass key, taller than most arms."""
    sx, sy = 0.370, -0.340
    gold, gold_l, gold_d = "d8a43d", "f5d071", "9b6d25"
    blue, blue_l = "3e8fb5", "a9e0f2"
    # long thick shaft
    rod((sx, sy, 0.430), (sx, sy, 1.460), 0.028, gold, n=10)
    # tapered tip below the shaft
    rod((sx, sy, 0.360), (sx, sy, 0.445), 0.010, gold_d, end=0.030, n=9)
    ball((sx, sy, 0.352), (0.024, 0.024, 0.028), gold_l, n=8)
    # decorative collars
    for zz in (0.500, 0.560, 0.760, 0.900, 1.240, 1.400, 1.462):
        rr = 0.041 if zz in (0.560, 1.400, 1.462) else 0.035
        rod((sx, sy, zz - 0.014), (sx, sy, zz + 0.014), rr, gold_l,
            end=rr * 0.96, n=10)
    # bit plate projecting toward +X
    box(0.448, sy, 0.682, 0.058, 0.015, 0.084, gold)
    box(0.448, sy - 0.008, 0.682, 0.044, 0.013, 0.070, gold_l)
    # stepped key teeth on the outer edge
    box(0.508, sy, 0.632, 0.020, 0.017, 0.026, gold)
    box(0.512, sy, 0.700, 0.024, 0.017, 0.022, gold_l)
    box(0.494, sy, 0.746, 0.016, 0.017, 0.018, gold)
    # cut-out grooves on the bit plate
    for zz, ln in ((0.652, 0.034), (0.682, 0.026), (0.712, 0.038)):
        box(0.440, sy - 0.022, zz, ln, 0.004, 0.006, gold_d)
    gem((0.448, sy - 0.022, 0.682), (0.015, 0.007, 0.015), gold_d)
    # large ring bow with trefoil inner loops
    cz = 1.548
    torus((sx, sy, cz), 0.125, 0.034, gold, rot=(pi / 2, 0, 0), M=20, K=6)
    torus((sx, sy, cz), 0.096, 0.010, gold_l, rot=(pi / 2, 0, 0), M=18, K=4)
    for (dx, dz, rr) in ((0.0, 0.070, 0.028), (-0.060, -0.036, 0.028),
                         (0.060, -0.036, 0.028)):
        torus((sx + dx, sy, cz + dz), rr, 0.014, gold_l,
              rot=(pi / 2, 0, 0), M=14, K=5)
    # central blue gem in a gold bezel
    ball((sx, sy, cz), (0.040, 0.034, 0.040), gold_d, n=9)
    gem((sx, sy - 0.028, cz), (0.028, 0.020, 0.030), blue)
    gem((sx - 0.008, sy - 0.044, cz + 0.012), (0.010, 0.006, 0.010),
        blue_l)
    # raised rim studs around the bow
    for k in range(8):
        a = k * tau / 8 + pi / 8
        gem((sx + 0.125 * sin(a), sy - 0.036, cz + 0.125 * cos(a)),
            (0.015, 0.011, 0.015), gold_l)
    # small collar joining shaft and bow
    ball((sx, sy, 1.452), (0.048, 0.044, 0.036), gold_l, n=9)
    # leather grip wrap
    rod((sx, sy, 1.012), (sx, sy, 1.114), 0.033, "4f3321", n=10)
    for zz in (1.018, 1.108):
        rod((sx, sy, zz - 0.006), (sx, sy, zz + 0.006), 0.036, gold_l,
            end=0.036, n=10)


def prop_telescope():
    """Matjaz: brass-and-wood astronomer's refractor on a folding tripod."""
    wood, wood_d, wood_l = "8a5b33", "5a381f", "b07a48"
    cream, cream_d = "ead9b6", "c9b58f"
    brass, brass_l, brass_d = "d2a13f", "f4d073", "916526"
    glass, glass_l = "63b6d8", "c3f1fb"
    pivot_ = Vector((0.570, -0.270, 1.110))
    feet = [Vector((0.420, -0.140, 0.025)),
            Vector((0.700, -0.180, 0.025)),
            Vector((0.580, -0.460, 0.025))]
    # three legs, brass shoes and top collars
    for i, ft in enumerate(feet):
        top = pivot_ + Vector((0.0, 0.0, -0.035))
        rod(top, ft, 0.0155, wood, end=0.019, n=8)
        ball(ft + Vector((0, 0, 0.014)), (0.026, 0.026, 0.030), brass_d, n=7)
        ball(ft + Vector((0, 0, 0.004)), (0.030, 0.030, 0.024), brass, n=7)
        # upper brass sleeve
        t0 = top + (ft - top) * 0.10
        t1 = top + (ft - top) * 0.18
        rod(t0, t1, 0.020, brass, end=0.021, n=8)
        # lower foot ferrule
        t2 = top + (ft - top) * 0.90
        t3 = top + (ft - top) * 0.96
        rod(t2, t3, 0.021, brass, end=0.022, n=8)
        # brass spike below foot
        rod(ft + Vector((0, 0, 0.012)), ft + Vector((0, 0, -0.018)),
            0.010, brass_d, end=0.003, n=6)
    # mid-height spreader braces
    bra = [pivot_ + (ft - pivot_) * 0.36 for ft in feet]
    for i in range(3):
        line([bra[i], bra[(i + 1) % 3]], 0.009, brass, n=6)
        ball(bra[i], (0.018, 0.018, 0.018), brass_l, n=7)
    # central post and brass tripod head
    rod(pivot_ + Vector((0, 0, -0.100)), pivot_ + Vector((0, 0, 0.060)),
        0.023, wood_d, n=9)
    rod(pivot_ + Vector((0, 0, -0.088)), pivot_ + Vector((0, 0, -0.050)),
        0.028, brass, end=0.028, n=9)
    ball(pivot_ + Vector((0, 0, 0.032)), (0.052, 0.052, 0.050), brass, n=10)
    ball(pivot_ + Vector((0, 0, 0.056)), (0.036, 0.036, 0.030), brass_l, n=8)
    # barrel axis and staged optics
    A = Vector((0.440, -0.245, 1.105))
    B = Vector((0.835, -0.358, 1.445))
    d = B - A
    dirn = d.normalized()
    theta = atan2(d.x, d.z)
    P1 = A + d * 0.24
    P2 = A + d * 0.56
    P3 = A + d * 0.82
    # brass cradle connecting tripod head to the barrel
    rod(pivot_ + Vector((0, 0, 0.050)), A + d * 0.20 + Vector((0, 0, -0.035)),
        0.020, brass, n=8)
    rod(A + d * 0.14, A + d * 0.30, 0.020, brass_d, n=8)
    torus(A + d * 0.22, 0.050, 0.009, brass_l, rot=(0, theta, 0), M=16, K=4)
    # draw tubes
    rod(A, P1, 0.031, wood_d, end=0.038, n=9)
    rod(A + d * 0.04, A + d * 0.10, 0.036, brass, end=0.040, n=9)
    rod(A + d * 0.11, A + d * 0.16, 0.040, brass_l, end=0.044, n=9)
    rod(P1, P2, 0.046, cream, end=0.058, n=10)
    rod(P1 - d * 0.01, P1 + d * 0.02, 0.050, brass, end=0.052, n=10)
    rod(P2 - d * 0.015, P2 + d * 0.025, 0.065, brass, end=0.067, n=10)
    rod(P2, P3, 0.060, wood, end=0.068, n=10)
    rod(P3 - d * 0.015, P3 + d * 0.025, 0.073, brass, end=0.075, n=10)
    rod(P3, B, 0.072, wood_d, end=0.080, n=10)
    # gold bands and dew shield rim
    for pp, RR in ((A + d * 0.18, 0.047), (P2 + d * 0.02, 0.066),
                   (P3 - d * 0.015, 0.071), (B - d * 0.030, 0.081)):
        torus(pp, RR, 0.010, brass, rot=(0, theta, 0), M=12, K=4)
        for k in range(4):
            a = k * tau / 4 + 0.4
            q = pp + Vector((cos(a) * RR * 0.70, -0.004, sin(a) * RR * 0.70))
            gem(q, (0.008, 0.007, 0.008), brass_l)
    torus(B - d * 0.015, 0.084, 0.013, brass_l, rot=(0, theta, 0), M=14, K=4)
    torus(B + d * 0.012, 0.082, 0.013, brass, rot=(0, theta, 0), M=14, K=4)
    # objective lens with specular glint
    lensp = B + dirn * 0.020
    ball(lensp, (0.066, 0.066, 0.017), glass, tilt=theta, n=12)
    ball(lensp + dirn * 0.010, (0.045, 0.045, 0.010), glass_l, tilt=theta,
         n=10)
    gem(lensp + dirn * 0.020, (0.024, 0.024, 0.010), "effdff", rot=(0, theta, 0))
    # inner dark baffle ring
    torus(B - d * 0.020, 0.074, 0.005, "3c2a1c", rot=(0, theta, 0), M=12, K=3)
    # finder scope mounted above the main tube
    fA = P2 + Vector((0.015, -0.020, 0.104))
    fB = fA + dirn * 0.135
    rod(fA, fB, 0.040, "4c3a2b", end=0.049, n=8)
    rod(fA - dirn * 0.008, fA + dirn * 0.014, 0.045, brass, end=0.046, n=8)
    rod(fB - dirn * 0.014, fB + dirn * 0.010, 0.053, brass_l, end=0.054, n=8)
    ball(fB + dirn * 0.012, (0.039, 0.039, 0.011), glass, tilt=theta, n=9)
    gem(fB + dirn * 0.020, (0.012, 0.012, 0.006), "eca24a", rot=(0, theta, 0))
    # bracket posts for the finder
    for tt in (0.018, 0.112):
        q = fA + dirn * tt
        q0 = A + d * (0.56 + 0.13 * (tt / 0.135))
        rod(q, q0 + Vector((0, 0, 0.050)), 0.010, brass_d, n=6)
    # focus knob and tube ring on the near side
    fk = A + d * 0.07 + Vector((0.020, -0.052, 0.010))
    rod(fk, fk + Vector((0.0, -0.055, 0.0)), 0.015, brass, end=0.018, n=8)
    ball(fk + Vector((0.0, -0.062, 0.0)), (0.030, 0.016, 0.030), brass_l, n=8)
    gem(fk + Vector((0.0, -0.078, 0.0)), (0.012, 0.008, 0.012), brass_d)
    # small leather case and lens cloth hanging from the head
    box(0.526, -0.205, 0.958, 0.042, 0.030, 0.055, "6c482b",
        rot=(0, 0, 0.25))
    box(0.526, -0.224, 0.978, 0.037, 0.016, 0.022, "4a2f1b",
        rot=(0, 0, 0.25))
    gem((0.526, -0.244, 0.978), (0.012, 0.006, 0.012), brass_l)
    rod((0.545, -0.200, 1.010), (0.570, -0.238, 1.070), 0.007, "4a2f1b",
        n=5)


def build_andrej():
    """Dr. Andrej Brodnik: active 60s professor, mathematician, flautist."""
    w, legx, target = 0.210, 0.110, 1.80
    skin, skin_light, skin_shade = "f4d1ba", "fde7d5", "d8ac90"
    hair, hair2, hair3 = "8b8175", "9d9285", "5a5148"
    blazer, blazer_l, blazer_d = "767b84", "9196a0", "4d525a"
    shirt, shirt_l, shirt_d = "5a3264", "805087", "3a1f42"
    trousers, trouser_l = "2a2d35", "3d424d"
    shoe, sole = "1a1a1d", "0d0d0f"
    silver, silver_l, silver_d = "b8c2c8", "e8f0f4", "7c878e"
    paper, ink = "f2eee2", "242428"
    st = 1.45

    body = group("Body")
    make_suit_legs(legx, st, trousers, shoe, sole, n=9)

    zrows = [
        (0.720, 0.190, 0.152),
        (0.820, 0.200, 0.160),
        (0.900, 0.208, 0.168),
        (1.065, 0.236, 0.194),
        (1.180, 0.224, 0.158),
        (1.245, 0.100, 0.094),
    ]
    make_torso(zrows, blazer, n=18)
    band(0.720, 0.194, 0.156, 0.028, blazer_d, n=18)
    make_neck(skin, r=0.090, z0=1.160, z1=1.420)

    # Plum shirt in the open front of the grey blazer.
    plastron(zrows, 0.740, 1.238, 0.076, 0.100, shirt, bulge=0.032, n=12)
    line([(0.0, front_y(zrows, 0.0, z) - 0.029, z)
          for z in (0.750, 0.850, 0.950, 1.045, 1.135, 1.180)],
         0.005, shirt_d, n=4)
    for z in (0.850, 0.955, 1.060, 1.150):
        gem((0.0, front_y(zrows, 0.0, z) - 0.036, z),
            (0.008, 0.006, 0.008), shirt_l)

    # Blazer lapels shaped like the approved Aleksandar jacket, then a
    # short straight jacket edge below them.
    for s in (-1, 1):
        pts = [(s * 0.070, 1.228), (s * 0.145, 1.150),
               (s * 0.118, 1.050), (s * 0.100, 0.955)]
        line([(x, front_y(zrows, x, z) - 0.010, z) for x, z in pts],
             0.022, blazer_d, n=6)
        line([(s * 0.100, front_y(zrows, s * 0.100, 0.955) - 0.012, 0.955),
              (s * 0.100, front_y(zrows, s * 0.100, 0.815) - 0.012, 0.815),
              (s * 0.100, front_y(zrows, s * 0.100, 0.740) - 0.012, 0.740)],
             0.010, blazer_d, n=4)
        # welted side pockets
        line([(s * 0.095, front_y(zrows, s * 0.095, 0.905) - 0.010, 0.905),
              (s * 0.158, front_y(zrows, s * 0.158, 0.888) - 0.010, 0.888)],
             0.0045, blazer_d, n=4)
    # Breast pocket and two blazer buttons.
    line([(-0.155, front_y(zrows, -0.155, 1.082) - 0.008, 1.082),
          (-0.094, front_y(zrows, -0.094, 1.082) - 0.009, 1.082)],
         0.004, blazer_d, n=4)
    for z in (0.930, 0.875):
        gem((0.122, front_y(zrows, 0.122, z) - 0.018, z),
            (0.012, 0.008, 0.012), blazer_d)

    # Arms: right hand carries the flute, left hand holds the paper stack.
    make_arm(1, (w + 0.008, 0.0, 1.145), (0.308, -0.025, 0.955),
             (0.180, -0.260, 1.075), blazer, skin, cuff=shirt,
             cuff_trim=None, bell=0.0, r=0.80, n=8,
             shoulder_scale=0.62)
    make_arm(-1, (-(w + 0.008), 0.0, 1.145), (-0.308, -0.025, 0.955),
             (-0.185, -0.265, 1.075), blazer, skin, cuff=shirt,
             cuff_trim=None, bell=0.0, r=0.80, n=8,
             shoulder_scale=0.62)
    finish(body)

    head = group("Head")
    rows = [
        (0.0, -0.034, 1.284, 0.083, 0.096),
        (0.0, -0.016, 1.338, 0.153, 0.147),
        (0.0, 0.000, 1.460, 0.197, 0.188),
        (0.0, 0.008, 1.592, 0.190, 0.178),
        (0.0, 0.010, 1.675, 0.100, 0.098),
    ]
    fstart = len(vs)
    make_face(rows, skin, n=18)
    # Short brown-grey hair painted onto the sides and back.
    for i in range(fstart, len(vs)):
        v = vs[i]
        if v.z > 1.440 and not (v.y < -0.075 and abs(v.x) < 0.155):
            cs[i] = col(hair)
    make_ears(rows, skin, skin_shade, z=1.424, size=(0.036, 0.026, 0.048))
    ex, ez = 0.078, 1.466
    make_eyes(rows, ex, ez, size=(0.026, 0.010, 0.023), iris="4f9ea3",
              gaze=(0.003, 0.001), sclera="f7ecd8", hl_scale=1.04,
              iris_scale=0.54, pupil_scale=0.27)
    make_brows(rows, ex, ez + 0.056, 0.044, 0.012, 0.12, hair2, n=6,
               tuft_col=hair3)
    make_nose(rows, "straight", skin, skin_light, skin_shade, z=1.413)
    # Warm closed smile without chibi teeth.
    smile = []
    for f in (-1.0, -0.72, -0.38, 0.0, 0.38, 0.72, 1.0):
        x = f * 0.050
        z = 1.352 + 0.010 * f * f
        smile.append((x, surf_y(rows, x, z) - 0.012, z))
    smooth_tube(smile, 0.0068, "7a3f35", n=6, end_caps=True)
    # Laugh lines and crow's feet for a friendly 60s face.
    for s in (-1, 1):
        x = s * 0.122
        rod((s * 0.050, surf_y(rows, s * 0.050, 1.386) - 0.006, 1.386),
            (s * 0.064, surf_y(rows, s * 0.064, 1.370) - 0.006, 1.370),
            0.0030, "b67255", n=4)
        for dz in (-0.014, 0.0, 0.014):
            rod((s * 0.140, surf_y(rows, s * 0.140, 1.470 + dz) - 0.004,
                 1.470 + dz),
                (s * 0.162, surf_y(rows, s * 0.162, 1.470 + dz * 1.6) - 0.004,
                 1.470 + dz * 1.6), 0.0028, "b67255", n=4)
    make_sideburns(rows, hair, z=1.484, h=0.050, w=0.018)
    scholar_hair("aleksandar", hair, hair2)
    finish(head)

    prop = group("Prop")
    prop_flute()
    prop_research_papers()
    finish(prop)
    return [body, head, prop], head, target


def build_iztok():
    """Iztok Savnik: heavy 60s database professor, portrait look."""
    w, legx, target = 0.238, 0.118, 1.74
    skin, skin_light, skin_shade = "f6d2bb", "ffead9", "d9ad92"
    hair, hair2, hair3 = "8f8373", "b0a594", "6d6356"
    beard, beard2, beard3 = "7f7463", "9d917e", "5c5246"
    shirt, shirt_l, shirt_d = "1b1c21", "262832", "111216"
    sweat, sweat_hl = "cfe7ed", "f6fdff"
    trousers, trouser_l = "343741", "4b4f5b"
    shoe, sole, shoe_light = "3a2a1f", "19120d", "5b4132"
    st = 1.80

    body = group("Body")
    make_suit_legs(legx, st, trousers, shoe, sole, shoe_light=shoe_light,
                   n=9, ankle=False)

    torso_rows = [
        (0, 0.000, 0.700, 0.206, 0.176),
        (0, -0.004, 0.810, 0.224, 0.196),
        (0, -0.010, 0.920, 0.240, 0.218),
        (0, -0.016, 1.035, 0.248, 0.228),
        (0, -0.008, 1.120, 0.232, 0.202),
        (0, 0.000, 1.195, 0.184, 0.165),
        (0, 0.000, 1.245, 0.104, 0.102),
    ]
    rings(torso_rows, shirt, n=20)
    make_neck(skin, r=0.090, z0=1.16, z1=1.43)
    # plain black crew-neck tee: ribbed collar and bottom hem
    hoop((0, 0, 1.242), 0.112, 0.106, 0.014, shirt_d, M=18, K=5)
    hoop((0, 0, 1.250), 0.109, 0.103, 0.006, shirt_l, M=18, K=4)
    rings([(0, 0, 0.700, 0.212, 0.183),
           (0, 0, 0.718, 0.212, 0.183)],
          shirt_d, n=20, cap=False)

    def torso_front(x, z):
        for i in range(len(torso_rows) - 1):
            a, b = torso_rows[i], torso_rows[i + 1]
            if a[2] <= z <= b[2]:
                t = (z - a[2]) / (b[2] - a[2])
                cy = a[1] + (b[1] - a[1]) * t
                rx = a[3] + (b[3] - a[3]) * t
                ry = a[4] + (b[4] - a[4]) * t
                q = max(0.0, 1.0 - (x / max(rx, 1e-4)) ** 2) ** 0.5
                return cy - ry * q
        return torso_rows[-1][1] - torso_rows[-1][4]

    def tapered_tube(points, radii, c, n=8, end_caps=True):
        """One continuous, tapered tube along a bent path (no joint seams)."""
        P = [Vector(p) for p in points]
        R = list(radii)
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
                q = p + side * (R[i] * cos(a)) + up * (R[i] * sin(a))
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

    def tshirt_arm(side, shoulder, elbow, hand):
        """Elbow-length black tee sleeve; smooth bare forearm, no joint balls."""
        s = side
        A = Vector(shoulder)
        B = Vector(elbow)
        H = Vector(hand)
        r = 0.90
        r_up, r_elb, r_fore, r_wrist = 0.085 * r, 0.076 * r, 0.066 * r, 0.050 * r
        hr = 0.061 * (r ** 0.45)
        direction = (B - A).normalized()
        # A round shoulder cap exactly the sleeve radius; a larger ball or a
        # bare tube end reads as a football pad or a fin.
        ball(A, (r_up, r_up, r_up), shirt, n=8)
        S = A.lerp(B, 0.48)
        rod(A, S, r_up, shirt, end=r_up * 0.96, n=8)
        # Short tee-sleeve hem, then bare upper arm and forearm.
        tapered_tube([S - direction * 0.016, S],
                     [r_up * 1.03, r_up * 1.03], shirt_d,
                     n=8, end_caps=False)
        arm_start = S - direction * 0.035
        tapered_tube(
            [arm_start, S, S.lerp(B, 0.55), B, B.lerp(H, 0.45), H],
            [r_up * 0.82, r_up * 0.82, r_up * 0.83, r_elb,
             r_fore * 0.86, r_wrist],
            skin, n=10, end_caps=True)
        ball(H, (hr, hr * 1.04, hr * 0.96), skin, n=8)
        for i in range(4):
            fp = (H.x - s * hr * 0.26, H.y - hr * 0.75,
                  H.z + hr * 0.36 * (i - 1.5))
            ball(fp, (hr * 0.66, hr * 0.46, hr * 0.27), skin, n=5)
        tp = (H.x - s * hr * 0.67, H.y - hr * 0.28, H.z + hr * 0.53)
        ball(tp, (hr * 0.46, hr * 0.62, hr * 0.46), skin, n=5)

    # Both hands hang down at his sides; the tick is that he never lifts them.
    for s in (-1, 1):
        tshirt_arm(s, (s * (w - 0.010), 0.0, 1.130),
                   (s * 0.335, -0.020, 0.870),
                   (s * 0.330, -0.095, 0.665))
    finish(body)

    head = group("Head")
    # Use the wider old Iztok head shape: it carries the weight and beard
    # better than the narrow default scholar head.
    rows = [
        (0, -0.034, 1.270, 0.095, 0.100),
        (0, -0.020, 1.300, 0.140, 0.135),
        (0, -0.008, 1.345, 0.172, 0.164),
        (0, 0.000, 1.450, 0.206, 0.192),
        (0, 0.008, 1.565, 0.200, 0.184),
        (0, 0.010, 1.655, 0.112, 0.104),
    ]
    fstart = len(vs)
    make_face(rows, skin, n=18)
    # Painted jaw/cheek beard shadow; no separate cheek balls.
    for i in range(fstart, len(vs)):
        t = max(0.0, min(1.0, (1.445 - vs[i].z) / (1.445 - 1.300)))
        if t > 0.0:
            cs[i] = mix(cs[i], beard, 0.88 * t)
    make_moustache(rows, beard, z=1.386, width=0.064, thick=0.014,
                   droop=0.08, y_push=0.018, n=7)
    make_ears(rows, skin, skin_shade, z=1.415, size=(0.045, 0.032, 0.055))

    ex, ez = 0.084, 1.460
    make_eyes(rows, ex, ez, size=(0.036, 0.013, 0.028), iris="627e8c",
              gaze=(0.0, 0.0), sclera="efe3cd", hl_scale=0.85,
              iris_scale=0.70, pupil_scale=0.34)
    make_brows(rows, ex, ez + 0.055, 0.050, 0.017, 0.12, hair3, n=7,
               tuft_col=beard3, tuft_len=0.32)
    make_nose(rows, "bulbous", skin, skin_light, skin_shade, z=1.407)

    # Closed, slightly downturned mouth.
    mouth = []
    for f in (-1.0, -0.70, -0.35, 0.0, 0.35, 0.70, 1.0):
        x = f * 0.046
        z = 1.348 - 0.004 * (abs(f) ** 1.6)
        mouth.append((x, surf_y(rows, x, z) - 0.012, z))
    smooth_tube(mouth, 0.0045, "6f3b34", n=6, end_caps=True)

    def sweat_drop(x, z, r=0.007):
        y = surf_y(rows, x, z) - 0.003
        ball((x, y, z), (r * 0.62, 0.0038, r * 1.15), sweat, n=6)
        ball((x, y - 0.002, z + r * 0.35), (r * 0.20, 0.002, r * 0.35),
             sweat_hl, n=5)

    for x, z, r in ((0.040, 1.550, 0.0105), (-0.082, 1.532, 0.0090),
                    (0.156, 1.492, 0.0085), (-0.118, 1.420, 0.0080)):
        sweat_drop(x, z, r)

    # Fitted short cap that follows this wide head; low crown, no side curls.
    make_quiff_cap(rows, hair, hair2, nt=44, nv=9, front_z=1.600,
                   back_z=1.500, top_z=1.680, dome_z=1.630,
                   top_x=0.0, top_y=-0.020, off=0.008, part_z=-0.020)
    make_sideburns(rows, hair, z=1.495, h=0.045, w=0.012, xfac=0.955,
                   y=-0.030, n=6)
    finish(head)

    return [body, head], head, target


def build_matjaz():
    w, legx, target = 0.195, 0.103, 1.81
    skin, skin_light, skin_shade = "eeb68e", "f9d2ae", "c98b66"
    hair, hair2, hair3 = "332c2b", "4b4240", "8c8580"
    robe, robe_d, robe_l = "ece0c4", "d4c4a2", "f8efd9"
    mantle, mantle_d, mantle_l = "243356", "17223d", "35496e"
    cream, gold, gold_l, gold_d = "f6ecd4", "e2af47", "f7d577", "a1732c"
    leather, leather_d = "65432b", "412a1a"
    pants, boot, sole = "2b2c38", "4b3425", "19171a"
    st = 0.92

    body = group("Body")
    make_legs(legx, st, pants, boot, sole, boot_top=0.36, cuff="7c5b3c",
              strap="32241a", buckle=gold, boot_r=0.091, foot_r=0.095)
    zrows = [
        (0.380, 0.284, 0.220),
        (0.520, 0.272, 0.212),
        (0.800, w + 0.024, 0.176),
        (0.885, w, 0.150),
        (1.080, w + 0.042, 0.180),
        (1.190, w + 0.034, 0.142),
        (1.245, 0.090, 0.088),
    ]
    make_torso(zrows, robe, n=18)
    band(0.378, 0.291, 0.227, 0.030, gold, n=18)
    band(0.406, 0.284, 0.220, 0.015, gold_l, n=18)
    band(0.430, 0.279, 0.215, 0.020, robe_l, n=18)
    # gold stars embroidered on the ivory skirt
    for (xx, zz, rr) in ((-0.170, 0.545, 0.028), (0.162, 0.615, 0.025),
                         (-0.120, 0.700, 0.023), (0.182, 0.470, 0.024),
                         (0.068, 0.585, 0.020), (-0.185, 0.445, 0.020)):
        star4(xx, front_y(zrows, xx, zz) - 0.014, zz, rr, gold,
              tilt=0.18, points=4)
    # cream plastron with gold buttons
    plastron(zrows, 0.895, 1.198, 0.095, 0.084, cream, bulge=0.046, n=14)
    panel_buttons(zrows, [0.930, 0.990, 1.050, 1.112, 1.168], gold,
                  bulge=0.046, r=0.012)
    # ivory lapels with gold piping
    for s in (-1, 1):
        pts = []
        for x, z in ((0.080, 1.196), (0.144, 1.152), (0.112, 1.020),
                     (0.054, 0.908)):
            pts.append((s * x, front_y(zrows, s * x, z) - 0.012, z))
        line(pts, 0.020, robe_d, n=6)
        line([(sx * 0.91, sy - 0.011, sz) for sx, sy, sz in pts], 0.006,
             gold, n=4)
    # brown belt with square gold buckle and scroll case
    make_belt(0.844, w + 0.032, 0.190, 0.080, leather, trim=gold,
              buckle=gold, buckle_gem=leather_d, buckle_shape="square",
              buckle_r=0.040)
    make_pouch(-0.190, -0.132, 0.790, "6d4a31", flap="472e1d", buckle=gold,
               s=0.86)
    # rolled star chart slung at the right hip
    rod((0.160, -0.150, 0.705), (0.198, -0.146, 0.872), 0.036, "d9c8a2",
        n=9)
    for tz in (0.719, 0.860):
        t = (tz - 0.705) / 0.167
        cxx = 0.160 + 0.038 * t
        rod((cxx, -0.150, tz - 0.013), (cxx, -0.150, tz + 0.013), 0.042,
            "6d4a31", n=9)
    gem((0.180, -0.182, 0.790), (0.014, 0.008, 0.018), gold_l)
    # navy shoulder mantle with gold stars and trim
    hoop((0, 0.006, 1.156), 0.234, 0.168, 0.046, mantle, M=20, K=5)
    hoop((0, 0.006, 1.198), 0.194, 0.142, 0.030, mantle_l, M=18, K=4)
    hoop((0, 0.006, 1.124), 0.250, 0.180, 0.010, gold, M=20, K=5)
    ball((0, 0.120, 1.070), (0.202, 0.086, 0.180), mantle, n=12)
    for (sx, sz, rr) in ((-0.168, 1.165, 0.028), (0.168, 1.165, 0.028),
                         (-0.088, 1.170, 0.024), (0.088, 1.170, 0.024)):
        sy = front_y(zrows, sx, 1.12) - 0.055
        star4(sx, -0.170 - abs(sx) * 0.12, sz + 0.005, rr, gold_l,
              points=4, tilt=sx * 3.0)
    # gold star clasp at the throat
    star4(0.0, -0.191, 1.170, 0.042, gold_l, points=8)
    gem((0.0, -0.199, 1.170), (0.019, 0.012, 0.020), gold_d)
    # arms: right hand steadies the telescope, left rests on hip
    make_arm(1, (w + 0.020, 0.0, 1.140), (0.358, -0.050, 0.985),
             (0.505, -0.285, 1.128), robe, skin, cuff=mantle,
             cuff_trim=gold, bell=0.022, r=0.98, n=8)
    make_arm(-1, (-(w + 0.020), 0.0, 1.140), (-0.338, -0.024, 0.982),
             (-0.190, -0.112, 0.874), robe, skin, cuff=mantle,
             cuff_trim=gold, bell=0.022, r=0.98, n=8)
    make_neck(skin)
    finish(body)

    head = group("Head")
    rows = [
        (0, -0.038, 1.286, 0.080, 0.094),
        (0, -0.020, 1.340, 0.147, 0.143),
        (0, 0.000, 1.460, 0.188, 0.182),
        (0, 0.008, 1.592, 0.184, 0.174),
        (0, 0.010, 1.696, 0.101, 0.100),
    ]
    make_face(rows, skin, n=18)
    make_ears(rows, skin, skin_shade, z=1.422, size=(0.042, 0.030, 0.056))
    ex, ez = 0.079, 1.468
    make_eyes(rows, ex, ez, size=(0.047, 0.016, 0.041), iris="805027",
              gaze=(0.002, 0.002), hl_scale=1.10)
    make_brows(rows, ex, ez + 0.067, 0.053, 0.015, 0.23, hair, n=6,
               tuft_col=hair2)
    make_nose(rows, "straight", skin, skin_light, skin_shade, z=1.414)
    make_mouth(rows, "teeth", z=1.351, width=0.062, asym=0.003,
               lip="7d3b31", lip_light="bb6e5e")
    # laugh lines and crow's feet around the big smile
    for s in (-1, 1):
        x = s * 0.126
        ball((x, surf_y(rows, x, 1.402) - 0.003, 1.400),
             (0.034, 0.009, 0.020), "eca27c", n=6)
        p0 = (s * 0.052, surf_y(rows, s * 0.052, 1.392) - 0.006, 1.392)
        p1 = (s * 0.072, surf_y(rows, s * 0.072, 1.366) - 0.006, 1.366)
        rod(p0, p1, 0.0035, "b67255", n=4)
        for dz in (-0.018, 0.0, 0.018):
            q0 = (s * 0.138, surf_y(rows, s * 0.138, 1.470 + dz) - 0.004,
                  1.470 + dz)
            q1 = (s * 0.159, surf_y(rows, s * 0.159, 1.470 + dz * 1.7) - 0.004,
                  1.470 + dz * 1.7)
            rod(q0, q1, 0.0029, "b67255", n=4)
    # thin rectangular gold spectacles
    make_glasses_rect(rows, ex, ez, half_w=0.060, half_h=0.039,
                      color="9a7330", thick=0.0055, top_thick=0.0065,
                      style="thin", glint=True, y_extra=0.0, n=5)
    make_sideburns(rows, hair2, z=1.488, h=0.046, w=0.017)
    scholar_hair("matjaz", hair, hair2)
    finish(head)

    prop = group("Prop")
    prop_telescope()
    finish(prop)
    return [body, head, prop], head, target


def prop_gear():
    """Klen: a heavy toothed brass gear held upright in the right hand."""
    cx, cy, cz = 0.445, -0.378, 1.235
    brass, brass_l, brass_d = "c88a3e", "f0c46c", "8e5c25"
    iron, steel = "4b5058", "9aa1a8"
    teal, teal_l = "3fa8a0", "a6ece3"
    R = 0.145
    # main toothed rim
    torus((cx, cy, cz), R, 0.022, brass, rot=(pi / 2, 0, 0), M=18, K=5)
    # twelve gear teeth
    for i in range(12):
        a = tau * i / 12 + tau / 24
        rr = R + 0.028
        px = cx + rr * cos(a)
        pz = cz + rr * sin(a)
        col_ = brass_l if i % 2 == 0 else brass
        box(px, cy, pz, 0.028, 0.020, 0.033, col_,
            rot=(0, pi / 2 - a, 0))
    # inner reinforcing ring
    torus((cx, cy, cz), 0.083, 0.013, brass_d, rot=(pi / 2, 0, 0), M=14,
          K=4)
    # hub barrel and front cap
    rod((cx, cy - 0.056, cz), (cx, cy + 0.030, cz), 0.045, brass, n=10)
    torus((cx, cy - 0.050, cz), 0.036, 0.010, brass_l, rot=(pi / 2, 0, 0),
          M=14, K=4)
    # five spokes from hub to inner ring
    for i in range(5):
        a = tau * i / 5 + 0.30
        p0 = (cx + 0.044 * cos(a), cy, cz + 0.044 * sin(a))
        p1 = (cx + 0.088 * cos(a), cy, cz + 0.088 * sin(a))
        rod(p0, p1, 0.014, brass_d, n=6)
    # front hub jewel and bolt heads
    gem((cx, cy - 0.078, cz), (0.030, 0.018, 0.030), teal)
    gem((cx - 0.008, cy - 0.092, cz + 0.010), (0.012, 0.008, 0.012),
        teal_l)
    for i in range(5):
        a = tau * i / 5 + 0.30 + tau / 10
        gem((cx + 0.060 * cos(a), cy - 0.055, cz + 0.060 * sin(a)),
            (0.012, 0.007, 0.012), brass_l)
    # small rivets on rim and a bright highlight
    for a in (0.30, 1.85, 3.30, 4.95):
        gem((cx + R * cos(a), cy - 0.027, cz + R * sin(a)),
            (0.012, 0.008, 0.012), brass_d if True else brass_l)
    gem((cx - R * 0.70, cy - 0.020, cz + R * 0.70),
        (0.017, 0.009, 0.017), "fbe6a6")
    # short leather-wrapped grip on the lower-left rim
    a = 3.98
    gpx, gpz = cx + R * cos(a), cz + R * sin(a)
    rod((gpx, cy - 0.030, gpz), (gpx, cy + 0.016, gpz), 0.030, "5a3d2a",
        n=8)
    for dy in (-0.022, 0.006):
        torus((gpx, cy + dy, gpz), 0.031, 0.006, brass_l,
              rot=(pi / 2, 0, 0), M=12, K=3)


def prop_armillary():
    """Nino: a golden open-framework armillary sphere on a short stand."""
    cx, cy, cz = 0.438, -0.368, 1.340
    gold, gold_l, gold_d = "e2af47", "f7d577", "a1732c"
    navy, cream = "263b66", "f4e7c6"
    # handle stem from the hand to the base
    rod((0.425, -0.322, 1.085), (0.433, -0.355, 1.196), 0.018, gold, n=8)
    ball((0.428, -0.333, 1.132), (0.031, 0.031, 0.024), gold_l, n=8)
    torus((0.428, -0.334, 1.155), 0.031, 0.006, gold_d, rot=(pi / 2, 0, 0),
          M=12, K=3)
    # base plate and short pedestal
    rod((cx, cy, 1.188), (cx, cy, 1.214), 0.064, gold_d, n=14)
    torus((cx, cy, 1.214), 0.060, 0.008, gold_l, rot=(pi / 2, 0, 0), M=16,
          K=4)
    rod((cx, cy, 1.214), (cx, cy, 1.302), 0.015, gold, n=8)
    ball((cx, cy, 1.258), (0.025, 0.025, 0.021), gold_l, n=8)
    # four tilted orbital rings
    torus((cx, cy, cz), 0.158, 0.0105, gold, rot=(0.32, 0.0, -0.15), M=20,
          K=4)
    torus((cx, cy, cz), 0.145, 0.0095, gold_l, rot=(1.10, 0.35, 0.45), M=20,
          K=4)
    torus((cx, cy, cz), 0.132, 0.0090, gold, rot=(-0.55, 0.85, 0.30), M=20,
          K=4)
    torus((cx, cy, cz), 0.120, 0.0085, gold_l, rot=(0.45, -0.60, 1.05),
          M=18, K=4)
    # faceted central sun
    ico((cx, cy, cz), 0.050, "e8c25e", rot=(0.35, 0.40, 0.22))
    ico((cx - 0.004, cy - 0.012, cz + 0.006), 0.032, "f7dc8d",
        rot=(0.15, 0.25, 0.65))
    gem((cx - 0.014, cy - 0.052, cz + 0.020), (0.012, 0.008, 0.012),
        "fff3c8")
    # axial pointer rod with arrow tip
    rod((cx - 0.112, cy - 0.004, cz - 0.106),
        (cx + 0.112, cy + 0.004, cz + 0.108), 0.0065, gold_l, n=6)
    gem((cx + 0.126, cy + 0.005, cz + 0.122), (0.018, 0.016, 0.030),
        gold)
    gem((cx - 0.126, cy - 0.005, cz - 0.120), (0.014, 0.014, 0.018),
        gold_d)
    # small faceted planets riding the outer orbit
    rot1 = (0.32, 0.0, -0.15)
    Rorb = 0.158
    for (ang, rr, col_, rrot) in (
        (0.42, 0.024, "58c4dd", (0.2, 0.3, 0.1)),
        (2.36, 0.021, "d86a55", (0.5, 0.1, 0.4)),
        (4.40, 0.020, "f4e7c6", (0.1, 0.6, 0.2)),
        (5.42, 0.017, "bd8be0", (0.4, 0.2, 0.7)),
    ):
        pp = xf((cx, cy, cz), rot1, (Rorb * cos(ang), Rorb * sin(ang), 0.0))
        ico(pp, rr, col_, rot=rrot)
    # top star and floating sparkle stars
    star4(cx, cy - 0.020, cz + 0.178, 0.044, gold_l, points=8)
    gem((cx, cy - 0.036, cz + 0.178), (0.016, 0.010, 0.018), "58c4dd")
    star4(cx - 0.140, cy - 0.058, cz + 0.055, 0.026, gold_l, points=4,
          tilt=0.25)
    star4(cx + 0.128, cy - 0.062, cz - 0.072, 0.023, gold, points=4,
          tilt=-0.30)
    star4(cx + 0.022, cy - 0.070, cz + 0.060, 0.016, "fff3c8", points=4)


def prop_flask():
    """Peter: a silver-trimmed apothecary flask and a flowering herb sprig."""
    fx, fy, fz = 0.432, -0.392, 1.160
    glass, glass_l, glass_d = "6fb6b0", "b7ebe3", "3f8a86"
    liquid, liquid_l, liquid_d = "3f8a5c", "8fd6a1", "286242"
    silver, silver_l, silver_d = "c7ced6", "eef2f6", "8c96a2"
    # round glass body
    ball((fx, fy, fz), (0.092, 0.074, 0.112), glass, n=12)
    # emerald liquid visible through the front
    ball((fx, fy - 0.046, fz - 0.022), (0.074, 0.044, 0.082), liquid,
         n=11)
    ball((fx - 0.018, fy - 0.072, fz - 0.030), (0.042, 0.022, 0.048),
         liquid_l, n=9)
    ball((fx + 0.035, fy - 0.068, fz - 0.056), (0.020, 0.014, 0.022),
         liquid_d, n=7)
    # bubbles rising in the liquid
    for (dx, dy, dz, rr) in (
        (-0.030, -0.082, 0.010, 0.011),
        (0.018, -0.086, -0.010, 0.009),
        (-0.006, -0.088, 0.036, 0.008),
    ):
        ball((fx + dx, fy + dy, fz + dz), (rr, rr * 0.7, rr), glass_l, n=4)
    # glass highlight streak
    ball((fx - 0.052, fy - 0.054, fz + 0.050), (0.014, 0.010, 0.046),
         "effcf8", tilt=-0.32, n=6)
    ball((fx + 0.062, fy - 0.036, fz + 0.030), (0.009, 0.007, 0.026),
         "d8f7f0", tilt=0.26, n=5)
    # neck and flared lip
    rod((fx, fy, fz + 0.086), (fx, fy, fz + 0.166), 0.040, glass,
        end=0.031, n=10)
    rod((fx, fy, fz + 0.150), (fx, fy, fz + 0.174), 0.036, glass_l,
        end=0.034, n=10)
    # silver neck bands and base cup
    for zz, RR in ((fz + 0.098, 0.043), (fz + 0.122, 0.039),
                   (fz + 0.166, 0.036)):
        torus((fx, fy, zz), RR, 0.009, silver, rot=(0, 0, 0), M=12, K=3)
    ball((fx, fy, fz - 0.112), (0.060, 0.054, 0.018), silver_d, n=8)
    # silver filigree bands around the flask
    torus((fx, fy, fz - 0.040), 0.088, 0.0065, silver_l,
          rot=(0.15, 0.0, 0.0), M=12, K=3)
    torus((fx, fy, fz), 0.094, 0.0060, silver, rot=(pi / 2, 0.0, 0.22),
          M=12, K=3)
    # silver curling brackets from collar to shoulders
    for s in (-1, 1):
        line([
            (fx + s * 0.033, fy - 0.036, fz + 0.078),
            (fx + s * 0.060, fy - 0.050, fz + 0.064),
            (fx + s * 0.082, fy - 0.046, fz + 0.036),
            (fx + s * 0.086, fy - 0.048, fz + 0.004),
        ], 0.006, silver_l, n=5)
        ball((fx + s * 0.086, fy - 0.050, fz + 0.002),
             (0.012, 0.009, 0.012), silver, n=6)
    # cork stopper with silver finial
    rod((fx, fy, fz + 0.172), (fx, fy, fz + 0.206), 0.026, "6b4a2e",
        end=0.023, n=8)
    ball((fx, fy, fz + 0.216), (0.026, 0.026, 0.018), silver_l, n=8)
    gem((fx, fy, fz + 0.238), (0.017, 0.017, 0.024), silver)
    # small silver rod-and-serpent emblem on the upper front
    ey = fy - 0.060
    rod((fx, ey, fz + 0.040), (fx + 0.002, ey + 0.006, fz + 0.118),
        0.006, silver_l, n=5)
    ball((fx + 0.002, ey + 0.006, fz + 0.124), (0.011, 0.008, 0.010),
         silver, n=6)
    coil = []
    for i in range(11):
        t = i / 10.0
        a = -pi / 2 + t * tau * 1.45
        coil.append((fx + 0.020 * cos(a) + 0.002 * t,
                     ey - 0.004 + 0.009 * sin(a),
                     fz + 0.046 + t * 0.062))
    line(coil, 0.0046, silver, n=5)
    ball((fx + 0.012, ey - 0.018, fz + 0.116), (0.010, 0.008, 0.008),
         silver_l, n=6)
    # parchment seal tag hanging from the neck
    line([(fx + 0.034, fy - 0.020, fz + 0.150),
          (fx + 0.070, fy - 0.026, fz + 0.128),
          (fx + 0.090, fy - 0.034, fz + 0.102)], 0.0045, "b8a37c", n=4)
    box(fx + 0.098, fy - 0.044, fz + 0.068, 0.028, 0.007, 0.042,
        "eadbb8", rot=(0, 0, 0.35))
    box(fx + 0.098, fy - 0.050, fz + 0.068, 0.021, 0.005, 0.034,
        "f6edd8", rot=(0, 0, 0.35))
    ico((fx + 0.108, fy - 0.056, fz + 0.066), 0.014, "a33b33",
        rot=(0.2, 0.3, 0.1))
    for (dx, dz) in ((-0.010, 0.014), (0.010, 0.012), (-0.012, -0.012)):
        gem((fx + 0.098 + dx, fy - 0.058, fz + 0.068 + dz),
            (0.004, 0.003, 0.004), "9a7d55")

    # flowering herb sprig held in the offhand
    stem_d, green, green_l, green_d = "3f6a3f", "4f7f4a", "78a66a", "315233"
    line([(-0.312, -0.283, 1.035), (-0.307, -0.281, 1.120),
          (-0.301, -0.277, 1.210), (-0.295, -0.273, 1.302)], 0.0075,
         stem_d, n=6)
    for (px, pz, tilt, cc, size) in (
        (-0.305, 1.148, 1.05, green, 0.086),
        (-0.305, 1.168, -1.02, green_l, 0.082),
        (-0.301, 1.205, 0.80, green, 0.078),
        (-0.300, 1.225, -0.84, green_l, 0.074),
        (-0.298, 1.258, 0.58, green, 0.066),
        (-0.297, 1.274, -0.62, green_l, 0.060),
    ):
        leaf((px, -0.278, pz), tilt, cc, size, n=5)
    # small white blossom at the top
    fpos = (-0.294, -0.275, 1.328)
    ball((fpos[0], fpos[1], fpos[2] + 0.006), (0.017, 0.015, 0.017),
         "e7b84d", n=6)
    for k in range(5):
        a = tau * k / 5 + 0.25
        ball((fpos[0] + 0.025 * cos(a), fpos[1] - 0.004,
              fpos[2] + 0.006 + 0.025 * sin(a)),
             (0.015, 0.010, 0.015), "f7f0de", n=5)
    gem((fpos[0], fpos[1] - 0.014, fpos[2] + 0.006),
        (0.008, 0.005, 0.008), "f2d27a")
    # tiny buds and a secondary leaf near the grip
    ball((-0.316, -0.278, 1.115), (0.013, 0.010, 0.018), green_d, n=6)
    leaf((-0.306, -0.279, 1.095), -0.92, green_l, 0.058, n=5)


def build_klen():
    w, legx, target = 0.174, 0.099, 1.80
    skin, skin_light, skin_shade = "edb792", "fad3b3", "c88e6c"
    hair, hair2, hair3 = "7b6a55", "a08d72", "5f5140"
    rust, rust_d, rust_l = "ad6a37", "855026", "c9874d"
    leather, leather_d, leather_l = "5a3d2a", "3a2719", "775339"
    cream, cream_d = "e9dfc8", "d0c3a6"
    brass, brass_l, brass_d = "c88a3e", "f0c46c", "8e5c25"
    pants, boot, sole = "30333a", "46372a", "19181a"
    steel = "8c949c"
    st = 0.96

    body = group("Body")
    make_legs(legx, st, pants, boot, sole, boot_top=0.34, cuff="6d4e32",
              strap="2a1d14", buckle=brass, boot_r=0.085, foot_r=0.089)
    zrows = [
        (0.515, 0.262, 0.200),
        (0.790, w + 0.022, 0.166),
        (0.875, w, 0.142),
        (1.070, w + 0.034, 0.164),
        (1.165, w + 0.028, 0.130),
        (1.222, 0.082, 0.080),
    ]
    make_torso(zrows, rust, n=18)
    band(0.513, 0.270, 0.208, 0.032, leather, n=18)
    band(0.545, 0.268, 0.205, 0.016, brass, n=18)
    band(0.568, 0.264, 0.202, 0.020, rust_l, n=18)
    # cream shirt plastron with leather lacing and brass eyelets
    plastron(zrows, 0.895, 1.196, 0.085, 0.076, cream, bulge=0.044, n=14)
    for zz in (0.968, 1.038, 1.108):
        yy = front_y(zrows, 0.0, zz) - 0.044 * 0.86 - 0.008
        rod((-0.052, yy, zz), (0.052, yy, zz), 0.0055, leather, n=5)
        for s in (-1, 1):
            gem((s * 0.056, yy - 0.002, zz), (0.010, 0.006, 0.010),
                brass_l)
    # rust lapels with brass piping
    for s in (-1, 1):
        pts = []
        for x, z in ((0.068, 1.194), (0.126, 1.150), (0.100, 1.020),
                     (0.050, 0.908)):
            pts.append((s * x, front_y(zrows, s * x, z) - 0.011, z))
        line(pts, 0.020, rust_d, n=6)
        line([(sx * 0.91, sy - 0.011, sz) for sx, sy, sz in pts], 0.0055,
             brass, n=4)
    # leather tool apron below the belt
    plastron(zrows, 0.548, 0.846, 0.098, 0.132, leather, bulge=0.046, n=14)
    ay = front_y(zrows, 0.0, 0.686) - 0.046 * 0.86 - 0.010
    box(0.0, ay, 0.686, 0.082, 0.012, 0.052, leather_d)
    box(0.0, ay - 0.008, 0.730, 0.086, 0.014, 0.014, leather_l)
    gem((-0.070, ay - 0.012, 0.650), (0.006, 0.005, 0.006), brass_l)
    gem((0.070, ay - 0.012, 0.650), (0.006, 0.005, 0.006), brass_l)
    # tools tucked into the apron pocket
    ty = ay - 0.018
    rod((-0.052, ty, 0.718), (-0.050, ty, 0.816), 0.015, "6d4b32", n=7)
    rod((-0.050, ty, 0.812), (-0.048, ty, 0.898), 0.006, steel, n=5)
    gem((-0.047, ty, 0.906), (0.010, 0.008, 0.012), steel)
    rod((0.010, ty, 0.716), (0.012, ty, 0.902), 0.0085, steel, n=6)
    box(0.005, ty, 0.906, 0.026, 0.010, 0.010, steel)
    rod((-0.006, ty, 0.904), (-0.014, ty, 0.928), 0.0065, steel, n=5)
    rod((0.020, ty, 0.904), (0.030, ty, 0.926), 0.0065, steel, n=5)
    rod((0.058, ty + 0.002, 0.716), (0.052, ty + 0.002, 0.894), 0.006,
        brass, n=5)
    rod((0.043, ty + 0.002, 0.894), (0.050, ty + 0.002, 0.926), 0.006,
        brass_l, n=5)
    rod((0.062, ty + 0.002, 0.894), (0.056, ty + 0.002, 0.926), 0.006,
        brass_l, n=5)
    wheel(0.030, ay - 0.030, 0.668, 0.024, brass, teeth=6, tube=0.007,
          tube_n=4, M=10)
    # belt with square brass buckle, pouch and hanging gears
    make_belt(0.848, w + 0.034, 0.190, 0.078, leather, trim=brass,
              buckle=brass, buckle_gem=leather_d, buckle_shape="square",
              buckle_r=0.042)
    make_pouch(-0.198, -0.140, 0.786, "6a4a31", flap=leather_d,
               buckle=brass_l, s=0.82)
    wheel(0.188, -0.164, 0.768, 0.034, brass_l, teeth=8, tube=0.009,
          tube_n=4, M=14)
    torus((0.188, -0.174, 0.768), 0.014, 0.006, brass_d,
          rot=(pi / 2, 0, 0), M=10, K=3)
    wheel(-0.214, -0.132, 0.748, 0.027, brass, teeth=7, tube=0.008,
          tube_n=4, M=12)
    # diagonal leather tool satchel strap across the chest
    tvec = Vector((0.300, 0.0, -0.318))
    theta = atan2(tvec.x, tvec.z)
    for i in range(5):
        t = i / 4.0
        sx = -0.145 + t * 0.300
        sz = 1.190 - t * 0.318
        sy = front_y(zrows, sx, sz) - 0.058
        box(sx, sy, sz, 0.026, 0.012, 0.064, leather,
            rot=(0, theta, 0))
    # brass strap buckle and rivets
    bx, bz = -0.145 + 0.58 * 0.300, 1.190 - 0.58 * 0.318
    by = front_y(zrows, bx, bz) - 0.074
    box(bx, by, bz, 0.034, 0.010, 0.024, brass_l, rot=(0, theta, 0))
    box(bx, by - 0.006, bz, 0.020, 0.008, 0.014, leather_d,
        rot=(0, theta, 0))
    for t in (0.20, 0.82):
        rx = -0.145 + t * 0.300
        rz = 1.190 - t * 0.318
        gem((rx, front_y(zrows, rx, rz) - 0.072, rz),
            (0.008, 0.005, 0.008), brass_l)
    # small cream folded collar with brass clasp
    make_neck(skin, r=0.080, z0=1.15, z1=1.42)
    make_collar(1.190, 0.178, 0.154, 0.058, cream, trim=leather, n=18)
    for s in (-1, 1):
        box(s * 0.060, front_y(zrows, s * 0.060, 1.226) - 0.028, 1.226,
            0.046, 0.014, 0.026, cream_d, rot=(0, s * 0.35, 0))
        gem((s * 0.060, front_y(zrows, s * 0.060, 1.226) - 0.042, 1.226),
            (0.010, 0.007, 0.010), brass_l)
    gem((0.0, front_y(zrows, 0, 1.228) - 0.038, 1.228),
        (0.018, 0.012, 0.020), brass)
    # arms: cream shirt sleeves rolled above leather bracers
    make_arm(1, (w + 0.018, 0.0, 1.138), (0.312, -0.028, 0.955),
             (0.402, -0.310, 1.085), cream, skin, cuff=leather,
             cuff_trim=brass, rolled=True, exposed=True, r=0.93, n=7)
    make_arm(-1, (-(w + 0.018), 0.0, 1.138), (-0.300, -0.025, 0.982),
             (-0.180, -0.108, 0.872), cream, skin, cuff=leather,
             cuff_trim=brass, rolled=True, exposed=True, r=0.93, n=7)
    # small brass gear pauldron on the left shoulder
    wheel(-0.226, -0.070, 1.152, 0.064, brass, teeth=8, tube=0.014,
          tube_n=5, M=14)
    wheel(-0.226, -0.086, 1.152, 0.031, brass_l, teeth=0, tube=0.010,
          tube_n=4, M=12)
    gem((-0.226, -0.100, 1.152), (0.015, 0.009, 0.015), "3fa8a0")
    gem((-0.232, -0.109, 1.160), (0.006, 0.004, 0.006), "a6ece3")
    for k in range(4):
        a = k * tau / 4 + pi / 4
        gem((-0.226 + 0.046 * cos(a), -0.088, 1.152 + 0.046 * sin(a)),
            (0.008, 0.005, 0.008), brass_l)
    finish(body)

    head = group("Head")
    rows = [
        (0, -0.040, 1.288, 0.075, 0.090),
        (0, -0.022, 1.340, 0.138, 0.134),
        (0, 0.000, 1.462, 0.176, 0.172),
        (0, 0.008, 1.596, 0.170, 0.162),
        (0, 0.010, 1.698, 0.093, 0.092),
    ]
    make_face(rows, skin, n=18)
    make_ears(rows, skin, skin_shade, z=1.426, size=(0.042, 0.030, 0.056))
    ex, ez = 0.073, 1.468
    make_eyes(rows, ex, ez, size=(0.046, 0.016, 0.039), iris="617a68",
              gaze=(0.004, 0.001), hl_scale=1.07)
    make_brows(rows, ex, ez + 0.066, 0.050, 0.017, 0.26, hair, n=6,
               tuft_col=hair2, x_shift=0.004)
    make_nose(rows, "straight", skin, skin_light, skin_shade, z=1.412)
    make_mouth(rows, "smirk", z=1.355, width=0.050, asym=0.007,
               lip="82473c", lip_light="b56f60")
    # faint stubble and sideburns
    make_stubble(rows, "c2a58b", dots=8, x_span=0.134, y_push=0.003)
    make_sideburns(rows, hair2, z=1.486, h=0.050, w=0.017)
    # crew-neck skin above the collar
    # round copper spectacles
    make_glasses_round(rows, ex, ez, R=0.058, tube=0.0072, color="a06c34",
                       glint=True, M=16, K=5)
    scholar_hair("klen", hair, hair2)
    finish(head)

    prop = group("Prop")
    prop_gear()
    finish(prop)
    return [body, head, prop], head, target


def build_nino():
    w, legx, target = 0.196, 0.105, 1.80
    skin, skin_light, skin_shade = "cf9f72", "e3b98d", "a87850"
    hair, hair2, hair3 = "2b2320", "3f332e", "57473e"
    plum, plum_d, plum_l = "5b3587", "43246a", "7750a6"
    navy, navy_l = "1f2a52", "33457a"
    cream, cream_d = "efe2c2", "d6c49e"
    gold, gold_l, gold_d = "e2af47", "f7d577", "a1732c"
    leather, leather_d = "5a3a28", "3b2518"
    pants, boot, sole = "24243a", "403026", "19171a"
    st = 0.98

    body = group("Body")
    make_legs(legx, st, pants, boot, sole, boot_top=0.27, cuff=gold,
              strap="2a1c14", buckle=gold, boot_r=0.092, foot_r=0.096)
    zrows = [
        (0.320, 0.300, 0.234),
        (0.520, 0.286, 0.222),
        (0.800, w + 0.024, 0.178),
        (0.885, w, 0.152),
        (1.080, w + 0.042, 0.182),
        (1.190, w + 0.034, 0.142),
        (1.245, 0.090, 0.088),
    ]
    make_torso(zrows, plum, n=20)
    # gold hem bands and cream inner hem
    band(0.318, 0.307, 0.241, 0.030, gold, n=20)
    band(0.346, 0.299, 0.234, 0.015, gold_l, n=20)
    band(0.370, 0.294, 0.230, 0.018, plum_l, n=20)
    # gold constellation lines across the skirt
    cpts = [
        (-0.178, 0.462), (-0.122, 0.566), (-0.166, 0.678), (-0.062, 0.728),
        (0.052, 0.770), (0.142, 0.656), (0.186, 0.520), (0.112, 0.442),
    ]
    p3 = [(x, front_y(zrows, x, z) - 0.012, z) for x, z in cpts]
    for i in range(len(p3) - 1):
        line([p3[i], p3[i + 1]], 0.0046, gold, n=4)
    for i, (px, py, pz) in enumerate(p3):
        rr = 0.026 if i in (0, 2, 4, 6) else 0.020
        star4(px, py - 0.006, pz, rr, gold_l, tilt=0.30 if i % 2 else -0.25,
              points=4)
    # gold crescent moon on the lower left skirt
    ball((-0.172, front_y(zrows, -0.172, 0.704) - 0.016, 0.704),
         (0.036, 0.012, 0.036), gold_l, n=9)
    ball((-0.160, front_y(zrows, -0.160, 0.710) - 0.024, 0.710),
         (0.030, 0.011, 0.030), plum, n=9)
    # cream plastron with gold buttons and geometric trim
    plastron(zrows, 0.895, 1.202, 0.095, 0.084, cream, bulge=0.046, n=14)
    panel_buttons(zrows, [0.935, 0.992, 1.050, 1.108, 1.166], gold,
                  bulge=0.046, r=0.012)
    # navy lapels with gold piping
    for s in (-1, 1):
        pts = []
        for x, z in ((0.082, 1.198), (0.146, 1.150), (0.112, 1.018),
                     (0.054, 0.906)):
            pts.append((s * x, front_y(zrows, s * x, z) - 0.012, z))
        line(pts, 0.021, navy, n=6)
        line([(sx * 0.91, sy - 0.011, sz) for sx, sy, sz in pts], 0.006,
             gold, n=4)
    # belt with square gold buckle, pouch, map rolls and brass dividers
    make_belt(0.844, w + 0.032, 0.190, 0.080, leather, trim=gold,
              buckle=gold, buckle_gem=leather_d, buckle_shape="square",
              buckle_r=0.042)
    make_pouch(-0.196, -0.134, 0.786, "6a4a32", flap=leather_d,
               buckle=gold_l, s=0.86)
    # two rolled star charts on the right hip
    for (dx, tilt, ln, rr) in ((0.0, 0.0, 0.176, 0.034), (0.050, 0.22,
                                                            0.150, 0.030)):
        p0 = (0.158 + dx, -0.148, 0.704)
        p1 = (0.196 + dx + tilt * 0.10, -0.146, 0.704 + ln)
        rod(p0, p1, rr, "dccda8", n=9)
        for t in (0.10, 0.90):
            q = (p0[0] + (p1[0] - p0[0]) * t,
                 p0[1] + (p1[1] - p0[1]) * t,
                 p0[2] + (p1[2] - p0[2]) * t)
            rod((q[0], q[1], q[2] - 0.012), (q[0], q[1], q[2] + 0.012),
                rr + 0.006, gold, n=9)
    # brass dividers tucked into the belt on the left front
    rod((-0.118, -0.202, 0.872), (-0.164, -0.214, 0.690), 0.007, gold, n=6)
    rod((-0.092, -0.202, 0.872), (-0.142, -0.214, 0.706), 0.007, gold_l,
        n=6)
    gem((-0.105, -0.210, 0.876), (0.015, 0.010, 0.015), gold_l)
    # purple shoulder mantle with gold stars and trim
    hoop((0, 0.006, 1.156), 0.238, 0.170, 0.046, plum, M=20, K=5)
    hoop((0, 0.006, 1.198), 0.198, 0.144, 0.030, plum_l, M=18, K=4)
    hoop((0, 0.006, 1.124), 0.254, 0.182, 0.010, gold, M=20, K=5)
    ball((0, 0.122, 1.072), (0.204, 0.086, 0.182), navy, n=12)
    for (sx, sz, rr) in ((-0.166, 1.170, 0.028), (0.166, 1.170, 0.028),
                         (-0.086, 1.176, 0.023), (0.086, 1.176, 0.023)):
        star4(sx, -0.172 - abs(sx) * 0.11, sz, rr, gold_l, points=4,
              tilt=sx * 3.0)
    start_pts = [(-0.160, 1.148), (-0.128, 1.170), (-0.095, 1.150)]
    for i in range(2):
        p0 = (start_pts[i][0], -0.184, start_pts[i][1])
        p1 = (start_pts[i + 1][0], -0.184, start_pts[i + 1][1])
        line([p0, p1], 0.004, gold, n=4)
    # gold compass-rose clasp at the throat
    star4(0.0, -0.195, 1.172, 0.046, gold_l, points=8)
    gem((0.0, -0.204, 1.172), (0.021, 0.014, 0.023), navy_l)
    gem((-0.006, -0.212, 1.180), (0.009, 0.006, 0.010), "9fd0ef")
    # arms: right hand holds the armillary stand, left rests on hip
    make_arm(1, (w + 0.020, 0.0, 1.140), (0.338, -0.035, 0.955),
             (0.425, -0.305, 1.095), plum, skin, cuff=cream,
             cuff_trim=gold, bell=0.028, r=0.96, n=8)
    make_arm(-1, (-(w + 0.020), 0.0, 1.140), (-0.330, -0.026, 0.982),
             (-0.188, -0.112, 0.874), plum, skin, cuff=cream,
             cuff_trim=gold, bell=0.026, r=0.96, n=8)
    make_neck(skin, r=0.088, z0=1.15, z1=1.43)
    make_collar(1.188, 0.184, 0.158, 0.064, cream, trim=gold, n=18)
    finish(body)

    head = group("Head")
    rows = [
        (0, -0.038, 1.286, 0.080, 0.094),
        (0, -0.020, 1.340, 0.148, 0.144),
        (0, 0.000, 1.460, 0.190, 0.183),
        (0, 0.008, 1.592, 0.186, 0.175),
        (0, 0.010, 1.690, 0.099, 0.098),
    ]
    make_face(rows, skin, n=18)
    make_ears(rows, skin, skin_shade, z=1.424, size=(0.043, 0.031, 0.056),
              earring=gold, earring_side=-1)
    ex, ez = 0.079, 1.466
    make_eyes(rows, ex, ez, size=(0.047, 0.016, 0.041), iris="6e4a26",
              gaze=(0.002, 0.002), hl_scale=1.09)
    make_brows(rows, ex, ez + 0.067, 0.052, 0.016, 0.22, hair, n=6,
               tuft_col=hair2)
    make_nose(rows, "straight", skin, skin_light, skin_shade, z=1.413)
    make_mouth(rows, "smile", z=1.354, width=0.056, asym=0.003,
               lip="7a3d32", lip_light="b56c5c")
    # warm dimples and gentle laugh lines
    for s in (-1, 1):
        x = s * 0.074
        ball((x, surf_y(rows, x, 1.360) - 0.002, 1.360),
             (0.014, 0.008, 0.014), skin_shade, n=6)
        x2 = s * 0.128
        ball((x2, surf_y(rows, x2, 1.402) - 0.002, 1.400),
             (0.029, 0.009, 0.018), "bf8762", n=6)
        p0 = (s * 0.046, surf_y(rows, s * 0.046, 1.394) - 0.005, 1.394)
        p1 = (s * 0.064, surf_y(rows, s * 0.064, 1.372) - 0.005, 1.372)
        rod(p0, p1, 0.0032, "9e6d4d", n=4)
    make_sideburns(rows, hair2, z=1.486, h=0.048, w=0.017)
    # dark wavy hair peeking from under the soft cap
    ball((0, 0.094, 1.502), (0.191, 0.116, 0.169), hair, n=10)
    for s in (-1, 1):
        ball((s * 0.170, 0.014, 1.540), (0.046, 0.066, 0.076), hair, n=8)
        leaf((s * 0.168, -0.048, 1.566), s * 0.38, hair2, 0.066, n=5)
        leaf((s * 0.178, 0.032, 1.512), s * 0.20, hair3, 0.058, n=5)
        leaf((s * 0.132, -0.086, 1.608), s * 0.42, hair2, 0.052, n=5)
    leaf((0, 0.126, 1.572), 0.05, hair2, 0.070, n=5)
    # soft plum scholar's cap with rolled brim, gold band and star
    ball((0.012, 0.026, 1.666), (0.206, 0.198, 0.096), plum, tilt=0.13,
         n=12)
    ball((0.120, 0.030, 1.710), (0.098, 0.092, 0.062), plum, tilt=0.42,
         n=9)
    ball((-0.060, 0.042, 1.734), (0.088, 0.082, 0.054), plum_l, tilt=-0.25,
         n=8)
    torus((0, 0.014, 1.610), 0.190, 0.020, plum_d, rot=(0, 0, 0), M=20, K=4)
    torus((0, 0.014, 1.630), 0.194, 0.010, gold, rot=(0, 0, 0), M=20, K=4)
    star4(0.0, -0.168, 1.670, 0.040, gold_l, points=8, tilt=0.10)
    gem((0.0, -0.186, 1.670), (0.017, 0.010, 0.018), gold_d)
    star4(0.126, -0.132, 1.704, 0.024, gold_l, points=4, tilt=0.45)
    gem((0.213, 0.012, 1.690), (0.018, 0.014, 0.018), gold, rot=(0.2, 0.4, 0.0))
    finish(head)

    prop = group("Prop")
    prop_armillary()
    finish(prop)
    return [body, head, prop], head, target


def build_peter():
    w, legx, target = 0.176, 0.101, 1.85
    skin, skin_light, skin_shade = "e7b697", "f6cfb2", "c08d72"
    hair, hair2, hair3 = "6e5a45", "86705a", "a08b73"
    coat, coat_d, coat_l = "22242a", "14151a", "343741"
    silver, silver_l, silver_d = "c7ced6", "eef2f6", "8c96a2"
    cream, cream_d = "d8d3c5", "b8b2a3"
    pants, boot, sole = "1f2028", "1d1c22", "101012"
    leather, leather_d = "2a2b34", "191a20"
    st = 0.96

    body = group("Body")
    make_legs(legx, st, pants, boot, sole, boot_top=0.46, cuff=silver,
              strap="0c0c10", buckle=silver, boot_r=0.090, foot_r=0.094,
              strap_z=[0.17, 0.255, 0.34])
    zrows = [
        (0.360, 0.286, 0.220),
        (0.520, 0.272, 0.208),
        (0.800, w + 0.024, 0.174),
        (0.885, w, 0.146),
        (1.085, w + 0.040, 0.174),
        (1.200, w + 0.032, 0.138),
        (1.255, 0.086, 0.084),
    ]
    make_torso(zrows, coat, n=20)
    # silver hem bands on the long healer's coat
    band(0.360, 0.293, 0.227, 0.028, silver, n=20)
    band(0.388, 0.287, 0.221, 0.014, silver_l, n=20)
    band(0.412, 0.282, 0.216, 0.018, coat_l, n=20)
    # silver front-opening trim down the coat skirt
    for s in (-1, 1):
        pts = []
        for zz in (0.380, 0.500, 0.650, 0.780, 0.856):
            xx = s * (0.050 + 0.010 * (1.0 - zz / 0.86))
            pts.append((xx, front_y(zrows, xx, zz) - 0.010, zz))
        line(pts, 0.009, silver, n=5)
        line([(px + s * 0.017, py - 0.003, pz) for px, py, pz in pts],
             0.0045, silver_l, n=4)
    # three pairs of silver coat buttons on the skirt
    for zz in (0.510, 0.650, 0.770):
        for s in (-1, 1):
            xx = s * 0.094
            gem((xx, front_y(zrows, xx, zz) - 0.014, zz),
                (0.014, 0.008, 0.014), silver_l)
    # cream-grey plastron with silver buttons
    plastron(zrows, 0.895, 1.206, 0.089, 0.081, cream, bulge=0.046, n=14)
    for zz in (0.930, 0.978, 1.166, 1.206):
        xx = 0.054
        gem((xx, front_y(zrows, xx, zz) - 0.046 * 0.86 - 0.007, zz),
            (0.013, 0.008, 0.013), silver_l)
    # silver rod-and-serpent chest emblem
    yemb = front_y(zrows, 0.0, 1.090) - 0.046 * 0.86 - 0.008
    rod((0.0, yemb - 0.004, 1.030), (0.0, yemb, 1.148), 0.0062, silver_l,
        n=6)
    gem((0.0, yemb - 0.004, 1.156), (0.013, 0.009, 0.015), silver)
    gem((0.0, yemb - 0.002, 1.022), (0.011, 0.008, 0.012), silver_d)
    coil = []
    for i in range(11):
        t = i / 10.0
        a = -pi / 2 + t * tau * 1.65
        coil.append((0.021 * cos(a),
                     yemb - 0.006 + 0.010 * sin(a),
                     1.040 + t * 0.098))
    line(coil, 0.0050, silver, n=5)
    ball((0.022, yemb - 0.014, 1.146), (0.013, 0.009, 0.010), silver_l,
         n=7)
    gem((0.026, yemb - 0.022, 1.149), (0.004, 0.003, 0.004), coat_d)
    # black lapels with silver piping
    for s in (-1, 1):
        pts = []
        for x, z in ((0.078, 1.204), (0.142, 1.154), (0.112, 1.018),
                     (0.056, 0.902)):
            pts.append((s * x, front_y(zrows, s * x, z) - 0.013, z))
        line(pts, 0.021, coat_l, n=6)
        line([(sx * 0.91, sy - 0.011, sz) for sx, sy, sz in pts], 0.0055,
             silver, n=4)
    # silver chain swag from shoulder to belt
    chain_pts = []
    for i in range(6):
        t = i / 5.0
        cx = 0.130 - 0.292 * t
        cz = 1.204 - 0.315 * t
        cy = front_y(zrows, cx, cz) - (0.066 + 0.012 * (1.0 - abs(2 * t - 1.0)))
        chain_pts.append((cx, cy, cz))
    line(chain_pts, 0.0048, silver_l, n=4)
    for i in (2, 3, 4):
        px, py, pz = chain_pts[i]
        gem((px, py - 0.006, pz - 0.010), (0.010, 0.006, 0.014), silver)
    # black belt with silver round buckle
    make_belt(0.842, w + 0.036, 0.190, 0.082, leather, trim=silver,
              buckle=silver, buckle_gem=coat_d, buckle_shape="round",
              buckle_r=0.040)
    # satchel on the left hip and medicine vials on the right
    make_pouch(-0.206, -0.148, 0.792, "34343d", flap="202127",
               buckle=silver_l, s=0.92)
    leaf((-0.224, -0.188, 0.858), -0.65, "4f7f4a", 0.054, n=5)
    leaf((-0.236, -0.186, 0.862), -0.30, "78a66a", 0.044, n=5)
    bottle(0.138, -0.206, 0.690, "5c9a84", s=0.44)
    bottle(0.174, -0.206, 0.712, "8a70a8", s=0.36)
    # high black collar with silver trim
    make_neck(skin, r=0.080, z0=1.15, z1=1.44)
    make_collar(1.190, 0.170, 0.148, 0.094, coat, trim=silver, n=18)
    for s in (-1, 1):
        box(s * 0.052, front_y(zrows, s * 0.052, 1.248) - 0.030, 1.252,
            0.048, 0.015, 0.036, coat_l, rot=(0, s * 0.22, 0))
        gem((s * 0.052, front_y(zrows, s * 0.052, 1.248) - 0.046, 1.252),
            (0.010, 0.006, 0.010), silver_l)
    # arms: right hand lifts the flask, left cradles the herb sprig
    make_arm(1, (w + 0.020, 0.0, 1.148), (0.330, -0.042, 0.976),
             (0.420, -0.345, 1.310), coat, skin, cuff=coat_l,
             cuff_trim=silver, r=0.96, n=8)
    make_arm(-1, (-(w + 0.020), 0.0, 1.148), (-0.324, -0.048, 0.976),
             (-0.305, -0.265, 1.160), coat, skin, cuff=coat_l,
             cuff_trim=silver, r=0.96, n=8)
    finish(body)

    head = group("Head")
    rows = [
        (0, -0.044, 1.280, 0.072, 0.090),
        (0, -0.026, 1.336, 0.128, 0.129),
        (0, -0.004, 1.452, 0.164, 0.160),
        (0, 0.006, 1.584, 0.160, 0.152),
        (0, 0.008, 1.702, 0.084, 0.084),
    ]
    make_face(rows, skin, n=18)
    make_ears(rows, skin, skin_shade, z=1.418, size=(0.038, 0.028, 0.062),
              lobe=True, n=8)
    ex, ez = 0.070, 1.462
    make_eyes(rows, ex, ez, size=(0.043, 0.015, 0.037), iris="70808e",
              gaze=(0.001, 0.002), hl_scale=1.07, n_sclera=9)
    make_brows(rows, ex, ez + 0.063, 0.048, 0.014, 0.20, hair2, n=6,
               tuft_col=hair)
    make_nose(rows, "long", skin, skin_light, skin_shade, z=1.406)
    make_mouth(rows, "smile", z=1.346, width=0.046, asym=0.002,
               lip="8a5046", lip_light="bd7d70")
    # gentle smile creases and cheekbone light
    for s in (-1, 1):
        p0 = (s * 0.050, surf_y(rows, s * 0.050, 1.382) - 0.004, 1.382)
        p1 = (s * 0.060, surf_y(rows, s * 0.060, 1.360) - 0.004, 1.360)
        rod(p0, p1, 0.0030, "c99578", n=4)
        x = s * 0.112
        ball((x, surf_y(rows, x, 1.420) - 0.002, 1.420),
             (0.028, 0.008, 0.016), "f2c4a4", n=6)
    scholar_hair("peter", hair, hair2)
    finish(head)

    prop = group("Prop")
    prop_flask()
    finish(prop)
    return [body, head, prop], head, target


def build_domen():
    """Domen Vake: long-haired metalhead professor in a dark hoodie and jeans."""
    w, legx, target = 0.184, 0.105, 1.80
    skin, skin_light, skin_shade = "eecbb3", "fbe3d0", "c89c80"
    hair, hair2, hair3 = "2a1d17", "402d21", "5b402d"
    hoodie, hoodie_d, hoodie_l = "1d1f23", "111216", "30343a"
    jeans, jeans_l, jeans_d = "2b3445", "40506a", "1c222e"
    canvas, canvas_d, rubber, lace = "202226", "141518", "e9e4d8", "f5f0e2"
    patch, stripe = "f0ece0", "202226"
    print_c, print_d = "cfd3d6", "1b1c1f"
    draw, metal = "d8d3c5", "b8c0c6"

    body = group("Body")
    make_allstars_legs(legx, 0.98, jeans, jeans_l, canvas, canvas_d, rubber,
                       lace, patch=patch, stripe=stripe, n=9)

    zrows = [
        (0.800, 0.206, 0.172),
        (0.875, 0.190, 0.150),
        (1.075, 0.218, 0.176),
        (1.185, 0.212, 0.142),
        (1.245, 0.090, 0.088),
    ]
    make_torso(zrows, hoodie, n=18)
    band(0.800, 0.212, 0.176, 0.030, hoodie_d, n=18)
    band(1.195, 0.112, 0.096, 0.028, hoodie_d, n=18)
    make_neck(skin, r=0.078, z0=1.175, z1=1.405)

    # Kangaroo pocket on the front of the hoodie.
    plastron(zrows, 0.835, 0.962, 0.075, 0.086, hoodie_d, bulge=0.025, n=12)
    line([(-0.078, front_y(zrows, -0.078, 0.958) - 0.023, 0.958),
          (-0.035, front_y(zrows, -0.035, 0.958) - 0.027, 0.958),
          (0.0, front_y(zrows, 0.0, 0.958) - 0.029, 0.958),
          (0.035, front_y(zrows, 0.035, 0.958) - 0.027, 0.958),
          (0.078, front_y(zrows, 0.078, 0.958) - 0.023, 0.958)],
         0.004, hoodie_l, n=4)

    # Hood down behind the neck and a soft rim around the collar.
    hoop((0.0, 0.015, 1.216), 0.150, 0.118, 0.034, hoodie_d, M=18, K=5)
    ball((0.0, 0.120, 1.255), (0.172, 0.095, 0.100), hoodie, n=12)
    ball((0.0, 0.105, 1.305), (0.150, 0.100, 0.068), hoodie_d, n=10)

    # Loose hoodie sleeves, hands loosely together in front.
    make_arm(1, (w + 0.020, 0.0, 1.145), (0.315, -0.035, 0.942),
             (0.355, -0.332, 1.075), hoodie, skin, cuff=hoodie_d,
             bell=0.020, r=0.94, n=8)
    make_arm(-1, (-(w + 0.020), 0.0, 1.145), (-0.320, -0.035, 0.938),
             (-0.352, -0.295, 1.118), hoodie, skin, cuff=hoodie_d,
             bell=0.020, r=0.94, n=8)

    # Pale drawstrings with metal tips.
    for s in (-1, 1):
        pts = []
        for z in (1.188, 1.135, 1.075, 1.015, 0.985):
            x = s * 0.036
            pts.append((x, front_y(zrows, x, z) - 0.006, z))
        smooth_tube(pts, 0.006, draw, n=5)
        ball((s * 0.036, front_y(zrows, s * 0.036, 0.985) - 0.010, 0.974),
             (0.012, 0.010, 0.024), metal, n=6)

    # Small grey skull print on the left chest.
    sx, sz = -0.103, 1.035
    sy = front_y(zrows, sx, sz) - 0.006
    ball((sx, sy, sz), (0.031, 0.006, 0.037), print_c, n=9)
    ball((sx, sy - 0.001, sz - 0.030), (0.021, 0.005, 0.022), print_c, n=8)
    for dx in (-0.013, 0.013):
        ball((sx + dx, sy - 0.007, sz + 0.004),
             (0.008, 0.003, 0.010), print_d, n=6)
    ball((sx, sy - 0.008, sz - 0.011), (0.006, 0.003, 0.006), print_d, n=6)
    for dx in (-0.010, 0.0, 0.010):
        rod((sx + dx, sy - 0.008, sz - 0.033),
            (sx + dx, sy - 0.008, sz - 0.044), 0.0025, print_d, n=4)

    finish(body)

    head = group("Head")
    rows = [
        (0.0, -0.038, 1.286, 0.079, 0.093),
        (0.0, -0.020, 1.340, 0.146, 0.142),
        (0.0, 0.000, 1.460, 0.186, 0.180),
        (0.0, 0.008, 1.592, 0.180, 0.170),
        (0.0, 0.010, 1.690, 0.097, 0.097),
    ]
    fstart = len(vs)
    make_face(rows, skin, n=18)
    # Light jaw stubble under the long hair and goatee.
    for i in range(fstart, len(vs)):
        v = vs[i]
        t = max(0.0, min(1.0, (1.405 - v.z) / 0.085))
        if t > 0:
            cs[i] = mix(skin, hair, 0.18 * t)
    make_ears(rows, skin, skin_shade, z=1.424, size=(0.040, 0.029, 0.053))
    ex, ez = 0.078, 1.465
    make_eyes(rows, ex, ez, size=(0.041, 0.013, 0.035), iris="4a2f1f",
              gaze=(0.003, 0.001), sclera="f7ecd8", hl_scale=1.04,
              iris_scale=0.60, pupil_scale=0.27)
    make_brows(rows, ex, ez + 0.064, 0.050, 0.014, 0.17, hair, n=6,
               tuft_col=hair2)
    make_nose(rows, "straight", skin, skin_light, skin_shade, z=1.413)
    # Closed, relaxed smile; the goatee and moustache frame it.
    smile = []
    for f in (-1.0, -0.75, -0.45, -0.15, 0.15, 0.45, 0.75, 1.0):
        x = f * 0.044
        z = 1.352 + 0.009 * f * f
        smile.append((x, surf_y(rows, x, z) - 0.012, z))
    smooth_tube(smile, 0.0072, "74352f", n=6, end_caps=True)
    make_sideburns(rows, hair, z=1.484, h=0.050, w=0.018)

    # Goatee: moustache, soul patch and short rounded chin beard.
    make_moustache(rows, hair, z=1.396, width=0.066, thick=0.016,
                   droop=0.16, y_push=0.016, n=7)
    make_goatee_pointed(rows, hair, color2=hair2, top_z=1.330, width=0.056,
                        tip_z=1.252, y_push=0.016)

    # Long dark hair, based on the approved long-haired professor style,
    # with extra falling strands at the front and down the back.
    scholar_hair("jernej", hair, hair2)
    # Solid side and back hair masses close the gaps between the locks.
    for s in (-1, 1):
        ball((s * 0.168, 0.058, 1.400), (0.052, 0.105, 0.205), hair2, n=10)
        ball((s * 0.160, 0.060, 1.255), (0.046, 0.080, 0.145), hair, n=9)
    ball((0.0, 0.145, 1.310), (0.155, 0.080, 0.230), hair2, n=12)
    for s in (-1, 1):
        main = [
            (s * 0.152, 0.012, 1.455),
            (s * 0.175, -0.025, 1.360),
            (s * 0.183, -0.060, 1.250),
            (s * 0.177, -0.075, 1.135),
            (s * 0.160, -0.060, 1.025),
        ]
        smooth_tube(main, 0.033, hair if s < 0 else hair2, n=7)
    for s in (-1, 0, 1):
        x = s * 0.090
        back = [
            (x, 0.150, 1.330),
            (x * 1.04, 0.205, 1.200),
            (x * 1.02, 0.210, 1.070),
            (x * 0.95, 0.180, 0.940),
        ]
        smooth_tube(back, 0.040, hair2 if s == 0 else hair, n=8)

    finish(head)
    return [body, head], head, target

def build_blaz():
    """Blaz Jerman: tall, skinny, quiet hardware tinkerer."""
    w, legx, target = 0.160, 0.095, 1.92
    skin, skin_light, skin_shade = "f2cfb6", "fbe2cf", "cda083"
    hair, hair2, hair3 = "c8aa72", "dec28f", "a98a57"
    grey, grey_l, grey_d = "7e8085", "9b9ea4", "5c5e63"
    teal, teal_l, teal_d = "4a8586", "66a1a0", "326061"
    jeans, jeans_l, jeans_d = "2b3342", "3e4a5e", "1b212c"
    shoe, shoe_l, shoe_sole = "25272c", "444850", "d4d0c4"
    silver = "b8c0c6"
    st = 0.94

    body = group("Body")
    make_allstars_legs(legx, st, jeans, jeans_l, "2d3036", "1c1e22",
                       "dcd7c8", "ece6d6", patch="2d3036",
                       stripe="1d1f23", toe="2d3036", n=9)

    zrows = [
        (0.780, 0.174, 0.144),
        (0.870, 0.158, 0.126),
        (1.060, 0.184, 0.150),
        (1.175, 0.174, 0.122),
        (1.240, 0.072, 0.072),
    ]
    make_torso(zrows, grey, n=18)
    # Ribbed fleece hem and a sliver of teal shirt underneath.
    band(0.780, 0.180, 0.150, 0.030, grey_d, n=18)

    def torso_at(z):
        if z <= zrows[0][0]:
            return zrows[0][1], zrows[0][2]
        for a, b in zip(zrows, zrows[1:]):
            if a[0] <= z <= b[0]:
                t = (z - a[0]) / (b[0] - a[0]) if b[0] > a[0] else 0.0
                return (a[1] * (1 - t) + b[1] * t,
                        a[2] * (1 - t) + b[2] * t)
        return zrows[-1][1], zrows[-1][2]

    make_neck(skin, r=0.060, z0=1.160, z1=1.430)

    # Teal crew-neck shirt in the open jacket front.
    plastron(zrows, 1.125, 1.205, 0.032, 0.058, teal, bulge=0.003, n=12)
    band(1.198, 0.112, 0.095, 0.032, grey, n=18)
    band(1.203, 0.074, 0.064, 0.022, teal, n=14)

    # Center zipper with metal pull and two side pocket zips.
    line([(0.0, front_y(zrows, 0.0, z) - 0.006, z)
          for z in (0.800, 0.880, 0.960, 1.040, 1.085)],
         0.004, "1a1c1f", n=4)
    gem((0.0, front_y(zrows, 0.0, 1.072) - 0.015, 1.072),
        (0.009, 0.006, 0.019), silver)
    for s in (-1, 1):
        line([(s * 0.046, front_y(zrows, s * 0.046, 0.896) - 0.008, 0.896),
              (s * 0.102, front_y(zrows, s * 0.102, 0.882) - 0.008, 0.882)],
             0.0038, "1a1c1f", n=4)
        gem((s * 0.102, front_y(zrows, s * 0.102, 0.882) - 0.014, 0.882),
            (0.007, 0.005, 0.014), silver)

    # Slim arms holding the circuit board in both hands.
    make_arm(1, (w + 0.004, 0.0, 1.135), (0.220, -0.026, 0.982),
             (0.085, -0.265, 1.034), grey, skin, cuff=grey_d,
             bell=0.010, r=0.60, n=8)
    make_arm(-1, (-(w + 0.004), 0.0, 1.135), (-0.220, -0.026, 0.982),
             (-0.085, -0.265, 1.034), grey, skin, cuff=grey_d,
             bell=0.010, r=0.60, n=8)
    finish(body)

    head = group("Head")
    rows = [
        (0.0, -0.040, 1.286, 0.074, 0.090),
        (0.0, -0.022, 1.340, 0.138, 0.134),
        (0.0, 0.000, 1.462, 0.176, 0.172),
        (0.0, 0.008, 1.596, 0.170, 0.162),
        (0.0, 0.010, 1.698, 0.093, 0.092),
    ]
    fstart = len(vs)
    make_face(rows, skin, n=24)
    for i in range(fstart, len(vs)):
        v = vs[i]
        if v.y > -0.030 and v.z > 1.455:
            cs[i] = mix(skin, hair, 0.90)
    make_ears(rows, skin, skin_shade, z=1.430, size=(0.041, 0.029, 0.056))
    ex, ez = 0.073, 1.468
    make_eyes(rows, ex, ez, size=(0.045, 0.015, 0.038), iris="7794a1",
              gaze=(0.001, 0.0), sclera="f7ecd8", hl_scale=1.05,
              iris_scale=0.62, pupil_scale=0.27)
    make_brows(rows, ex, ez + 0.060, 0.047, 0.015, 0.12, "7b613a", n=6,
               tuft_col="8d7044")
    make_nose(rows, "straight", skin, skin_light, skin_shade, z=1.414)
    # Thin, closed, neutral mouth.
    mouth = []
    for f in (-1.0, -0.70, -0.35, 0.0, 0.35, 0.70, 1.0):
        x = f * 0.039
        z = 1.351 + 0.0015 * f * f
        mouth.append((x, surf_y(rows, x, z) - 0.011, z))
    smooth_tube(mouth, 0.0065, "7a4a42", n=6, end_caps=True)
    make_sideburns(rows, hair, z=1.482, h=0.045, w=0.015)
    scholar_hair("blaz", hair, hair2)
    finish(head)

    prop = group("Prop")
    prop_pcb()
    finish(prop)
    return [body, head, prop], head, target

def build_branko():
    """Branko: fit professor in his 50s, short grey hair, black leather jacket."""
    w, legx, target = 0.205, 0.115, 1.82
    skin, skin_light, skin_shade = "f0ccb3", "fbe3ce", "cda182"
    hair, hair2, hair3 = "4a4643", "79746e", "35322f"
    leather, leather_d, leather_l = "4a3425", "2d1f16", "6d4f36"
    shirt, shirt_l = "111214", "24272c"
    jeans, jeans_l = "3a404a", "545d6a"
    boot, sole = "1b1918", "0e0e0f"
    silver = "b9c2c8"
    st = 0.96

    body = group("Body")
    make_legs(legx, st, jeans, boot, sole, boot_top=0.315, cuff=None,
              boot_r=0.082, foot_r=0.090, n=8, boot_n=8, foot_n=8)
    zrows = [
        (0.780, 0.178, 0.146),
        (0.900, 0.196, 0.160),
        (1.070, 0.230, 0.184),
        (1.180, 0.216, 0.150),
        (1.245, 0.100, 0.094),
    ]
    make_torso(zrows, leather, n=18)
    # Ribbed jacket hem.
    band(0.785, 0.182, 0.150, 0.030, leather_d, n=18)
    # Black shirt at the neck under the zipped jacket.
    band(1.185, 0.110, 0.100, 0.034, shirt, n=16)
    # Compact leather collar.
    make_collar(1.192, 0.176, 0.144, 0.030, leather, trim=leather_l, n=18)
    # Main zipper and pull.
    zip_top = 1.186
    zip_line = []
    for zz in (0.820, 0.900, 0.985, zip_top):
        zip_line.append((0.0, front_y(zrows, 0.0, zz) - 0.014, zz))
    line(zip_line, 0.007, silver, n=5)
    gem((0.0, front_y(zrows, 0.0, 0.965) - 0.027, 0.965),
        (0.011, 0.008, 0.020), silver)
    # Slanted front pockets with silver zips.
    for s in (-1, 1):
        pts = []
        for x, z in ((s * 0.108, 0.985), (s * 0.102, 0.895)):
            pts.append((x, front_y(zrows, x, z) - 0.008, z))
        line(pts, 0.008, leather_d, n=5)
        line([(px, py - 0.007, pz) for px, py, pz in pts], 0.004, silver, n=4)
        gem((pts[-1][0], pts[-1][1] - 0.010, pts[-1][2]),
            (0.008, 0.006, 0.010), silver)
    # Fit neck and collar.
    make_neck(skin, r=0.092, z0=1.16, z1=1.42)
    # Sleeves; right hand relaxed at his side, left hand on hip.
    make_arm(1, (w + 0.010, 0.0, 1.145), (0.310, -0.020, 0.985),
             (0.336, -0.050, 0.825), leather, skin, cuff=leather_d,
             cuff_trim=None, bell=0.0, r=0.80, n=8,
             shoulder_scale=0.65)
    make_arm(-1, (-(w + 0.010), 0.0, 1.145), (-0.302, -0.020, 0.980),
             (-0.205, -0.190, 0.868), leather, skin, cuff=leather_d,
             cuff_trim=None, bell=0.0, r=0.80, n=8,
             shoulder_scale=0.65)
    finish(body)

    head = group("Head")
    rows = [
        (0, -0.040, 1.278, 0.090, 0.100),
        (0, -0.022, 1.338, 0.162, 0.154),
        (0, 0.000, 1.462, 0.205, 0.192),
        (0, 0.008, 1.595, 0.198, 0.182),
        (0, 0.010, 1.692, 0.108, 0.102),
    ]
    fstart = len(vs)
    make_face(rows, skin, n=18)

    def hairline(x):
        a = min(1.0, abs(x) / 0.205)
        return 1.565 + 0.030 * (a ** 1.6)

    for i in range(fstart, len(vs)):
        v = vs[i]
        paint = False
        if v.y > -0.035 and v.z > 1.445:
            paint = True
        elif v.z > hairline(v.x):
            paint = True
        if paint:
            cs[i] = mix(skin, hair, 0.97)
    make_ears(rows, skin, skin_shade, z=1.424, size=(0.045, 0.032, 0.058))
    ex, ez = 0.087, 1.466
    make_eyes(rows, ex, ez, size=(0.039, 0.013, 0.033), iris="5b3d28",
              gaze=(0.0, 0.0), hl_scale=1.04)
    make_brows(rows, ex, ez + 0.050, 0.044, 0.013, 0.10, hair2, n=6,
               tuft_col=hair3)
    make_nose(rows, "small", skin, skin_light, skin_shade, z=1.414)
    mouth = []
    for f in (-1.0, -0.70, -0.35, 0.0, 0.35, 0.70, 1.0):
        x = f * 0.039
        z = 1.349 + 0.005 * (f * f)
        mouth.append((x, surf_y(rows, x, z) - 0.010, z))
    smooth_tube(mouth, 0.0055, "86584e", n=6, end_caps=True)
    finish(head)
    return [body, head], head, target


def build_niki():
    """Niki: the youngest of the faculty; fit climber in a black tee and gear."""
    w, legx, target = 0.184, 0.100, 1.77
    skin, skin_light, skin_shade = "f2bd96", "fbd4b2", "ce906b"
    hair, hair2, hair3 = "6a452b", "8d5f3a", "a97a4a"
    hair_sheen = "7a5230"
    shirt, shirt_d, shirt_l = "202226", "131519", "34383e"
    pants, shoe, shoe_light, sole = "2d3732", "303438", "55625f", "17191b"
    harness, harness_l, harness_d = "2f8a80", "68c8ba", "1d5c56"
    rope, rope_l, rope_d = "d7c49a", "f0e2bd", "9c8761"
    bag, bag_l, chalk = "2c3133", "475053", "f0e7d4"
    metal, metal_o = "ced6d8", "dfa23d"

    body = group("Body")
    make_legs(legx, 1.0, pants, shoe, sole, boot_top=0.285,
              cuff=shoe_light, strap=harness_d, strap_z=[0.240],
              buckle=harness_l, boot_r=0.076, foot_r=0.080, n=9, boot_n=9)

    zrows = [
        (0.780, 0.202, 0.170),
        (0.840, 0.192, 0.150),
        (0.900, 0.188, 0.146),
        (1.060, 0.214, 0.164),
        (1.165, 0.208, 0.132),
        (1.225, 0.086, 0.083),
    ]
    make_torso(zrows, shirt, n=18)
    band(0.780, 0.206, 0.174, 0.018, shirt_d, n=18)
    band(1.195, 0.112, 0.096, 0.028, shirt_d, n=18)
    make_neck(skin, r=0.078, z0=1.175, z1=1.405)

    # Fitted long-sleeve tee with the sleeves pushed up; hands on the hips.
    for s in (-1, 1):
        A = (s * (w + 0.020), 0.0, 1.140)
        B = (s * (w + 0.050), 0.0, 0.940)
        H = (s * (w + 0.070), -0.015, 0.760)
        make_arm(s, A, B, H, shirt, skin, cuff=shirt_d, rolled=True,
                 r=0.82, n=8, hand_r=0.054)

    # Climbing harness: waist belt, leg loops, belay loop.
    make_belt(0.885, 0.216, 0.160, 0.050, harness, trim=harness_l,
              buckle=metal, buckle_gem="768183", buckle_shape="round",
              buckle_r=0.026)
    for s in (-1, 1):
        lx = s * legx * 0.893
        torus((lx, 0.0, 0.680), 0.081, 0.011, harness, M=16, K=4)
        box(lx + s * 0.081, -0.028, 0.680, 0.011, 0.014, 0.020, metal)
    by = front_y(zrows, 0.0, 0.850) - 0.030
    torus((0.0, by, 0.828), 0.025, 0.006, harness_d,
          rot=(pi / 2, 0, 0), M=14, K=4)

    # Cylindrical chalk bag on the right hip, white chalk at the opening.
    rod((0.198, -0.080, 0.762), (0.198, -0.080, 0.836), 0.039, bag,
        end=0.037, n=9)
    ball((0.198, -0.080, 0.756), (0.039, 0.033, 0.025), bag, n=9)
    torus((0.198, -0.080, 0.843), 0.035, 0.007, harness, M=14, K=4)
    ball((0.198, -0.080, 0.848), (0.026, 0.022, 0.010), chalk, n=7)
    rod((0.198, -0.080, 0.844), (0.198, -0.108, 0.876), 0.008,
        harness_d, n=5)

    # Cream rope coil hanging at the left side of the harness.
    cx, cy, cz = -0.216, -0.032, 0.788
    for i, (rr, dz, dy) in enumerate(((0.061, 0.000, 0.000),
                                     (0.072, 0.004, 0.003),
                                     (0.083, 0.008, -0.002))):
        torus((cx, cy + dy, cz + dz), rr, 0.0105, rope,
              rot=(pi / 2, 0.06 * (i - 1), 0.0), M=14, K=4)
    rod((cx - 0.047, cy - 0.006, cz + 0.086),
        (cx + 0.047, cy - 0.006, cz + 0.086), 0.010, rope_d, n=6)
    rod((cx - 0.043, cy - 0.006, cz + 0.078),
        (cx + 0.043, cy - 0.006, cz + 0.078), 0.009, rope_l, n=6)
    hoop((cx, cy - 0.014, cz + 0.100), 0.016, 0.027, 0.004, metal,
         rot=(pi / 2, 0, 0), M=12, K=4)
    smooth_tube([(cx - 0.030, cy - 0.010, cz - 0.070),
                 (cx - 0.045, cy - 0.010, cz - 0.110),
                 (cx - 0.060, cy - 0.020, cz - 0.160)], 0.0105,
                rope, n=5, end_caps=True)
    ball((cx - 0.061, cy - 0.020, cz - 0.165), (0.014, 0.014, 0.018),
         rope_d, n=6)

    # Carabiners clipped to the front gear loops.
    for s, c in ((-1, metal_o), (1, metal)):
        gy = front_y(zrows, s * 0.125, 0.862) - 0.036
        hoop((s * 0.125, gy, 0.832), 0.018, 0.029, 0.004, c,
             rot=(pi / 2, 0, 0), M=12, K=4)
        rod((s * 0.125, gy, 0.861), (s * 0.125, gy, 0.886), 0.007,
            harness_d, n=5)

    finish(body)

    head = group("Head")
    rows = [
        (0.0, -0.036, 1.292, 0.078, 0.090),
        (0.0, -0.018, 1.342, 0.145, 0.138),
        (0.0, 0.0, 1.458, 0.179, 0.174),
        (0.0, 0.008, 1.582, 0.174, 0.165),
        (0.0, 0.010, 1.678, 0.093, 0.093),
    ]
    make_face(rows, skin, n=18)
    make_ears(rows, skin, skin_shade, z=1.420, size=(0.037, 0.027, 0.050))
    ear_x = max(r[3] for r in rows) * 0.985
    torus((ear_x + 0.010, -0.008, 1.420 - 0.050 * 1.02), 0.0125, 0.0031,
          "1b1b1b", rot=(pi / 2, 0, 0), M=12, K=4)
    ex, ez = 0.073, 1.464
    make_eyes(rows, ex, ez, size=(0.042, 0.013, 0.036), iris="71863c",
              gaze=(0.000, 0.001), hl_scale=1.04, iris_scale=0.61,
              pupil_scale=0.27)
    make_brows(rows, ex, ez + 0.060, 0.044, 0.011, 0.13, hair, n=6,
               tuft_col=hair2)
    make_nose(rows, "button", skin, skin_light, skin_shade, z=1.416)
    smile = []
    for f in (-1.0, -0.75, -0.45, -0.15, 0.15, 0.45, 0.75, 1.0):
        x = f * 0.042
        z = 1.352 + 0.010 * f * f
        smile.append((x, surf_y(rows, x, z) - 0.012, z))
    smooth_tube(smile, 0.0075, "7a4038", n=6, end_caps=True)
    make_sideburns(rows, hair, z=1.480, h=0.040, w=0.014)
    make_quiff_cap(rows, hair, hair_sheen, nt=40, nv=9, front_z=1.580,
                   back_z=1.490, top_z=1.735, dome_z=1.665, top_x=0.0,
                   top_y=-0.050, off=0.006, part_z=0.0)
    finish(head)
    return [body, head], head, target


BUILDERS = [
    ("jernej", build_jernej),
    ("aleksandar", build_aleksandar),
    ("niki", build_niki),
    ("domen", build_domen),
    ("blaz", build_blaz),
    ("branko", build_branko),
    ("andrej", build_andrej),
    ("iztok", build_iztok),
    ("matjaz", build_matjaz),
    ("klen", build_klen),
    ("nino", build_nino),
    ("peter", build_peter),
]


# ---------------------------------------------------------------------------
# Scene management, normalisation, export and main
# ---------------------------------------------------------------------------
def clear_scene():
    for o in list(SCENE.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for m in list(bpy.data.meshes):
        if m.users == 0:
            bpy.data.meshes.remove(m)


def finalize(objs, head, target):
    minz = min(v.co.z for ob in objs for v in ob.data.vertices)
    for ob in objs:
        for v in ob.data.vertices:
            v.co.z -= minz
    head_top = max(v.co.z for v in head.data.vertices)
    scale = target / max(head_top, 1e-5)
    for ob in objs:
        for v in ob.data.vertices:
            v.co *= scale
        ob.data.update()
    bpy.context.view_layer.update()


def tri_count(objs):
    total = 0
    for ob in objs:
        for p in ob.data.polygons:
            total += max(0, len(p.vertices) - 2)
    return total


def export_character(key):
    path = OUT_DIR / (key + ".glb")
    result = bpy.ops.export_scene.gltf(
        filepath=str(path),
        export_format="GLB",
        export_vertex_color="ACTIVE",
        export_animations=False,
    )
    if result != {"FINISHED"}:
        raise RuntimeError("glTF export failed for %s: %r" % (key, result))


def main():
    only = None
    if "--only" in sys.argv:
        index = sys.argv.index("--only")
        if index + 1 >= len(sys.argv):
            raise SystemExit("--only needs a scholar key")
        only = sys.argv[index + 1]
        if only not in dict(BUILDERS):
            raise SystemExit("unknown scholar: %s" % only)
    for key, builder in BUILDERS:
        if only and key != only:
            continue
        clear_scene()
        objs, head, target = builder()
        finalize(objs, head, target)
        tris = tri_count(objs)
        print("built %-10s  tris=%5d  height=%.2f  objects=%d" %
              (key, tris, target, len(objs)))
        export_character(key)
        clear_scene()


if __name__ == "__main__":
    main()
