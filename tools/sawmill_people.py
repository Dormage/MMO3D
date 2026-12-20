"""Build the two woodcutters for the sawmill yard.

Both are static, grounded chibi adults facing Blender -Y (Godot +Z) with their
arms reaching forward to the log carriage.  One is tall, narrow and lanky; the
other is short, round and heavy.  They share a material set and a chibi head
language but are built as separate meshes (``woodcutter_skinny`` and
``woodcutter_fat``).
"""

import sys
from math import acos, cos, pi, sin, sqrt, tau
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
from mathutils import Vector

import sawmill_common as sc
from sawmill_common import MeshBuilder


def mirror(v):
    return Vector((-v.x, v.y, v.z))


def front_y(center, radii, x, z, extra=0.0):
    cx, cy, cz = center
    rx, ry, rz = radii
    q = max(0.0, 1.0 - ((x - cx) / rx) ** 2 - ((z - cz) / rz) ** 2)
    return cy - ry * sqrt(q) - extra


def torso_front(profile, x, z, extra=0.0):
    cx, cy, rx, ry = sc.profile_at(profile, z)
    q = max(0.0, 1.0 - ((x - cx) / rx) ** 2)
    return cy - ry * sqrt(q) - extra


def torso_back(profile, x, z, extra=0.0):
    cx, cy, rx, ry = sc.profile_at(profile, z)
    q = max(0.0, 1.0 - ((x - cx) / rx) ** 2)
    return cy + ry * sqrt(q) + extra


# ---------------------------------------------------------------------------
# Hands, arms and boots
# ---------------------------------------------------------------------------
def add_grip_hand(mb, center, scale=1.0, side=1, mat="Skin", cuff="Leather"):
    """A compact chibi hand pressing forward onto the log end.

    The palm is a rounded pad, the four fingers are short forward-curving
    tubes, and the thumb sits on the inside edge.  The forearm enters the back
    of the palm so there is no gap at the wrist.
    """
    c = Vector(center)
    s = float(scale)
    mb.ellipsoid(c + Vector((0.0, 0.010, 0.0)),
                 (0.060 * s, 0.050 * s, 0.070 * s), mat, n=18, m=10)
    # Four fingers.  They curve slightly down over the log edge.
    for off in (-0.046, -0.015, 0.016, 0.047):
        fx = c.x + off * s
        mb.tube([
            Vector((fx, c.y - 0.012 * s, c.z + 0.020 * s)),
            Vector((fx, c.y - 0.044 * s, c.z + 0.012 * s)),
            Vector((fx, c.y - 0.068 * s, c.z - 0.006 * s)),
            Vector((fx, c.y - 0.074 * s, c.z - 0.030 * s)),
        ], [0.0145 * s, 0.0140 * s, 0.0120 * s, 0.0090 * s], mat, n=10)
    # Thumb on the inner edge, angled across the front.
    tx = c.x - side * 0.060 * s
    mb.tube([
        Vector((tx, c.y + 0.010 * s, c.z - 0.008 * s)),
        Vector((tx - side * 0.012 * s, c.y - 0.018 * s, c.z - 0.030 * s)),
        Vector((tx - side * 0.004 * s, c.y - 0.040 * s, c.z - 0.024 * s)),
    ], [0.020 * s, 0.018 * s, 0.012 * s], mat, n=9)
    # Short leather wrist wrap over the sleeve/skin junction.
    mb.tube([
        Vector((c.x, c.y + 0.070 * s, c.z + 0.010 * s)),
        Vector((c.x, c.y + 0.048 * s, c.z + 0.004 * s)),
    ], [0.050 * s, 0.050 * s], cuff, n=14)


def add_arm(mb, shoulder, elbow, wrist, hand, sleeve, arm_mat, sleeve_mat,
            rolled=True, sleeve_scale=1.0, arm_scale=1.0):
    """A plaid rolled sleeve, bare forearm and hand on the log."""
    sh, el, wr, hd = map(Vector, (shoulder, elbow, wrist, hand))
    axis = (el - sh).normalized()
    sleeve_end = sh.lerp(el, 0.66)
    mb.tube([sh, sh.lerp(el, 0.40), sleeve_end],
            [0.082 * sleeve_scale, 0.080 * sleeve_scale, 0.073 * sleeve_scale],
            sleeve_mat, n=16)
    if rolled:
        # Rolled cuff sits proud of the sleeve; the skin arm starts inside it.
        mb.tube([sleeve_end - axis * 0.032, sleeve_end + axis * 0.010],
                [0.079 * sleeve_scale, 0.078 * sleeve_scale],
                sleeve_mat, n=16)
    # Bare arm from just inside the sleeve to the wrist, with a bicep/forearm
    # bulge on the way.
    mb.tube([sleeve_end - axis * 0.005, el, el.lerp(wr, 0.48), wr],
            [0.064 * arm_scale, 0.070 * arm_scale, 0.064 * arm_scale,
             0.046 * arm_scale], arm_mat, n=14)
    # Wrist into the palm.
    mb.tube([wr, wr.lerp(hd, 0.55), hd],
            [0.046 * arm_scale, 0.044 * arm_scale, 0.045 * arm_scale], arm_mat, n=12)
    add_grip_hand(mb, hd, scale=0.95 * arm_scale, side=1 if hd.x >= 0 else -1,
                  mat=arm_mat)


def add_boot(mb, x, y, scale=1.0, mat="Leather", lace_mat="Soot"):
    """A heavy rounded work boot with a bulbous toe."""
    s = float(scale)
    rows = [
        (x, y + 0.060 * s, 0.000, 0.070 * s, 0.145 * s),
        (x, y + 0.048 * s, 0.032, 0.082 * s, 0.156 * s),
        (x, y + 0.008 * s, 0.090, 0.081 * s, 0.136 * s),
        (x, y + 0.020 * s, 0.155, 0.077 * s, 0.110 * s),
        (x, y + 0.036 * s, 0.225, 0.075 * s, 0.086 * s),
        (x, y + 0.036 * s, 0.285, 0.073 * s, 0.078 * s),
        (x, y + 0.036 * s, 0.320, 0.065 * s, 0.068 * s),
    ]
    mb.loft(rows, mat, n=18)
    # Low heel block.
    mb.ellipsoid((x, y + 0.130 * s, 0.070 * s),
                 (0.066 * s, 0.060 * s, 0.060 * s), mat, n=16, m=8)


# ---------------------------------------------------------------------------
# Hair and caps
# ---------------------------------------------------------------------------
def hair_cap(mb, center, radii, mat, front_z, side_z, back_z,
             nt=80, nu=14, clump=0.0045, width=1.02):
    """A close chibi hair cap with a shaped hairline."""
    hcx, hcy, hcz = center
    hrx, hry, hrz = radii
    ox, oy, oz = hrx + 0.010, hry + 0.012, hrz + 0.017
    verts = [Vector((hcx, hcy, hcz + oz))]
    ring_starts = []
    for i in range(nt):
        phi = tau * i / nt
        sy = sin(phi)
        front = max(0.0, -sy)
        z_stop = (side_z
                  + (front_z - side_z) * front
                  - (side_z - back_z) * max(0.0, sy)
                  + 0.018 * cos(phi) * front
                  + 0.010 * cos(3.0 * phi + 0.4) * front
                  + 0.008 * cos(5.0 * phi + 1.2) * front
                  + 0.004 * cos(7.0 * phi + 0.2) * front)
        cos_head = sqrt(max(0.0, 1.0 - ((z_stop - hcz) / hrz) ** 2))
        head_end = Vector((hcx + (hrx * width) * cos_head * cos(phi),
                           hcy + (hry * width) * cos_head * sin(phi), z_stop))
        th_max = acos(max(-1.0, min(1.0, (z_stop - hcz) / oz)))
        outer_end = Vector((hcx + ox * sin(th_max) * cos(phi),
                            hcy + oy * sin(th_max) * sin(phi), z_stop))
        ring_starts.append(len(verts))
        for j in range(1, nu + 1):
            u = j / nu
            th = u * th_max
            outer = Vector((hcx + ox * sin(th) * cos(phi),
                            hcy + oy * sin(th) * sin(phi),
                            hcz + oz * cos(th)))
            radial = (outer - Vector((hcx, hcy, hcz))).normalized()
            cl = (clump * (0.45 * sin(5.0 * phi + 0.7)
                           + 0.35 * sin(9.0 * phi + 2.1)
                           + 0.20 * sin(13.0 * phi + 0.3)) * (sin(pi * u) ** 1.05))
            outer += radial * cl
            verts.append(outer + (head_end - outer_end) * (u * u))
    faces = []
    for i in range(nt):
        i2 = (i + 1) % nt
        faces.append((0, ring_starts[i], ring_starts[i2]))
    for i in range(nt):
        i2 = (i + 1) % nt
        for j in range(nu - 1):
            a = ring_starts[i] + j
            b = ring_starts[i2] + j
            c = ring_starts[i2] + j + 1
            d = ring_starts[i] + j + 1
            faces.append((a, b, c, d))
    center_i = len(verts)
    verts.append(Vector((hcx, hcy, hcz - 0.020)))
    for i in range(nt):
        i2 = (i + 1) % nt
        faces.append((ring_starts[i] + nu - 1, ring_starts[i2] + nu - 1, center_i))
    mb.add(verts, faces, mat, smooth=True)


def add_flat_cap(mb, center, radii, crown_mat="CapOlive", band_mat="CapBand"):
    hcx, hcy, hcz = center
    hrx, hry, hrz = radii
    top = hcz + hrz
    # The crown sits low over the hair; a band circles the head rather than
    # floating at the wide rim.
    band_z = top - 0.085
    q = sqrt(max(0.0, 1.0 - ((band_z - hcz) / hrz) ** 2))
    mb.ellipsoid((hcx, hcy - 0.006, band_z + 0.040),
                 (hrx + 0.012, hry + 0.020, 0.110), crown_mat, n=28, m=12)
    # Short stiff peak just over the forehead.
    mb.ellipsoid((hcx, hcy - hry * q - 0.058, band_z - 0.014),
                 (hrx * 0.82, 0.102, 0.017), crown_mat, n=24, m=8)
    # Dark band hugging the crown of the head.
    sc.add_band(mb, (hcx, hcy, band_z), (0, 0, 1),
                hrx * q + 0.006, hry * q + 0.006, 0.046, 0.012,
                band_mat, seg=32)
    # Small crown button.
    mb.ellipsoid((hcx, hcy - 0.006, band_z + 0.157),
                 (0.020, 0.020, 0.010), band_mat, n=14, m=7)


# ---------------------------------------------------------------------------
# Identity details
# ---------------------------------------------------------------------------
def add_shirt_collar(mb, center, z, rx, ry, mat, band_mat=None):
    sc.add_band(mb, (center[0], center[1], z), (0, 0, 1), rx, ry,
                0.042, 0.012, band_mat or mat, seg=30)


def add_buttons(mb, profile, zs, mat="Brass"):
    for z in zs:
        y = torso_front(profile, 0.0, z, 0.002)
        mb.ellipsoid((0.0, y, z), (0.011, 0.006, 0.011), mat, n=12, m=6)


def add_suspenders(mb, profile, xs=(-0.095, 0.095), top_z=1.34,
                   bottom_z=0.86, mat="Suspender"):
    for x in xs:
        pts = []
        for z in [bottom_z, 0.94, 1.03, 1.12, 1.21, top_z]:
            pts.append(Vector((x, torso_front(profile, x, z, 0.010), z)))
        # Over the shoulder and back down to the belt.
        pts += [
            Vector((x, -0.015, top_z + 0.040)),
            Vector((x, 0.035, top_z + 0.040)),
        ]
        for z in [top_z - 0.04, 1.21, 1.12, 1.03, 0.94, bottom_z]:
            pts.append(Vector((x, torso_back(profile, x, z, 0.010), z)))
        mb.tube(pts, [0.014] * len(pts), mat, n=9)


# ---------------------------------------------------------------------------
# SKINNY
# ---------------------------------------------------------------------------
SKINNY_TORSO = [
    (0.760, 0.0, -0.004, 0.150, 0.100),
    (0.830, 0.0, -0.010, 0.165, 0.108),
    (0.920, 0.0, -0.014, 0.176, 0.115),
    (1.030, 0.0, -0.020, 0.192, 0.124),
    (1.140, 0.0, -0.027, 0.216, 0.134),
    (1.240, 0.0, -0.031, 0.238, 0.140),
    (1.310, 0.0, -0.030, 0.202, 0.126),
    (1.360, 0.0, -0.026, 0.148, 0.104),
]


def build_skinny():
    mb = MeshBuilder()
    # ---- legs, trousers and boots -------------------------------------
    mb.loft([
        (0.0, 0.0, 0.670, 0.145, 0.098),
        (0.0, 0.0, 0.730, 0.164, 0.104),
        (0.0, 0.0, 0.790, 0.166, 0.106),
        (0.0, 0.0, 0.845, 0.158, 0.100),
    ], "Pants", n=24)
    legs = [
        (1, Vector((0.105, 0.000, 0.790)), Vector((0.122, -0.035, 0.455)),
         Vector((0.128, -0.012, 0.215))),
        (-1, Vector((-0.105, 0.000, 0.790)), Vector((-0.126, -0.028, 0.465)),
         Vector((-0.131, -0.008, 0.225))),
    ]
    for side, hip, knee, ankle in legs:
        mb.tube([hip, hip.lerp(knee, 0.58), knee, knee.lerp(ankle, 0.52), ankle],
                [0.090, 0.085, 0.074, 0.064, 0.058], "Pants", n=14)
        sc.add_band(mb, ankle + Vector((0, 0, 0.018)), (0, 0, 1),
                    0.060, 0.060, 0.050, 0.010, "Pants", seg=18)
        add_boot(mb, ankle.x, ankle.y - 0.005, scale=0.92)
    # Simple leather belt.
    brx, bry = 0.0, 0.0
    cx, cy, rx, ry = sc.profile_at(SKINNY_TORSO, 0.845)
    sc.add_band(mb, (cx, cy, 0.845), (0, 0, 1), rx + 0.002, ry + 0.002,
                0.052, 0.012, "Leather", seg=30)
    mb.box((0.0, cy - ry - 0.020, 0.845), (0.075, 0.018, 0.060), "Buckle")

    # ---- plaid shirt torso --------------------------------------------
    mb.loft([(cx, cy, z, rx, ry) for z, cx, cy, rx, ry in SKINNY_TORSO],
            "FlannelRed", n=28)
    # Chest pocket and buttons.
    mb.profile_patch(SKINNY_TORSO, 0.030, 0.115, 1.080, 1.190, "FlannelRed",
                     offset=0.004, thickness=0.008, nx=3, nz=4)
    add_buttons(mb, SKINNY_TORSO, [0.900, 0.990, 1.080, 1.170, 1.255])
    # Rolled crew-neck collar.
    sc.add_band(mb, (0.0, -0.020, 1.360), (0, 0, 1), 0.116, 0.084,
                0.040, 0.012, "FlannelRed", seg=28)
    add_suspenders(mb, SKINNY_TORSO, xs=(-0.105, 0.105), top_z=1.335, bottom_z=0.875)

    # ---- arms reaching to the log -------------------------------------
    for side in (1, -1):
        sh = Vector((side * 0.244, -0.030, 1.275))
        el = Vector((side * 0.325, -0.240, 1.185))
        wr = Vector((side * 0.205, -0.515, 1.110))
        hd = Vector((side * 0.205, -0.610, 1.080))
        add_arm(mb, sh, el, wr, hd, "sleeve", "Skin", "FlannelRed",
                sleeve_scale=0.93, arm_scale=0.88)
    # Small shirt shoulder seam / sleeve cap hints.
    for side in (1, -1):
        mb.ellipsoid((side * 0.235, -0.025, 1.285), (0.086, 0.088, 0.070),
                     "FlannelRed", n=18, m=9)

    # ---- neck and head ------------------------------------------------
    mb.loft([
        (0.0, -0.018, 1.350, 0.082, 0.072),
        (0.0, -0.018, 1.395, 0.082, 0.072),
        (0.0, -0.014, 1.440, 0.086, 0.075),
    ], "Skin", n=18)
    hc = (0.0, -0.012, 1.640)
    hr = (0.205, 0.195, 0.245)
    mb.ellipsoid(hc, hr, "Skin", n=28, m=16)
    # Large ears.
    for s in (-1, 1):
        mb.ellipsoid((s * 0.207, -0.004, 1.650), (0.022, 0.032, 0.060),
                     "Skin", n=16, m=10)
        mb.ellipsoid((s * 0.224, -0.020, 1.650), (0.006, 0.018, 0.036),
                     "EarInner", n=12, m=8)
    # Eyes: large, open and alert; brown irises.
    for s in (-1, 1):
        ex, ez = s * 0.078, 1.665
        ey = front_y(hc, hr, ex, ez) + 0.008
        mb.ellipsoid((ex, ey, ez), (0.031, 0.016, 0.032),
                     "EyeWhite", n=20, m=10)
        mb.ellipsoid((ex, ey - 0.014, ez - 0.002), (0.020, 0.006, 0.021),
                     "Iris", n=18, m=9)
        mb.ellipsoid((ex, ey - 0.019, ez - 0.002), (0.010, 0.004, 0.012),
                     "Ink", n=14, m=7)
        mb.ellipsoid((ex + 0.004, ey - 0.022, ez + 0.006),
                     (0.0032, 0.0032, 0.0032), "EyeWhite", n=8, m=6)
        brow = [(0.044, 1.708), (0.070, 1.716), (0.098, 1.720),
                (0.126, 1.716), (0.151, 1.709)]
        mb.tube([(s * bx, front_y(hc, hr, s * bx, bz, 0.004), bz)
                 for bx, bz in brow],
                [0.0060, 0.0080, 0.0080, 0.0068, 0.0048], "HairBrown", n=9)
    # Long nose, soft tip.
    mb.ellipsoid((0.0, front_y(hc, hr, 0.0, 1.615) - 0.006, 1.615),
                 (0.020, 0.029, 0.050), "Skin", n=16, m=10)
    mb.ellipsoid((0.0, front_y(hc, hr, 0.0, 1.570) - 0.020, 1.570),
                 (0.030, 0.025, 0.024), "Skin", n=18, m=10)
    # A quiet, friendly smile.
    smile = [(-0.060, 1.505), (-0.032, 1.490), (0.000, 1.484),
             (0.034, 1.491), (0.062, 1.508)]
    mb.tube([(x, front_y(hc, hr, x, z, 0.004), z) for x, z in smile],
            [0.0032, 0.0050, 0.0054, 0.0050, 0.0034], "Mouth", n=9)

    # Short dark-brown hair under an olive flat cap.
    hair_cap(mb, hc, hr, "HairBrown", front_z=1.725, side_z=1.695, back_z=1.475)
    for s in (-1, 1):
        mb.ellipsoid((s * 0.198, -0.020, 1.670), (0.018, 0.027, 0.050),
                     "HairBrown", n=14, m=8)
    add_flat_cap(mb, hc, hr, "CapOlive", "CapBand")

    obj = mb.finalize("woodcutter_skinny", ground=False)
    obj["asset_key"] = "woodcutter_skinny"
    print("SAWMILL_SKINNY", mb.stats(), "dims", tuple(round(v, 3) for v in obj.dimensions))
    return obj


# ---------------------------------------------------------------------------
# FAT
# ---------------------------------------------------------------------------
FAT_TORSO = [
    (0.660, 0.0, 0.000, 0.205, 0.145),
    (0.740, 0.0, -0.008, 0.270, 0.195),
    (0.840, 0.0, -0.024, 0.352, 0.255),
    (0.950, 0.0, -0.040, 0.408, 0.306),
    (1.060, 0.0, -0.042, 0.425, 0.315),
    (1.160, 0.0, -0.034, 0.395, 0.284),
    (1.260, 0.0, -0.026, 0.332, 0.232),
    (1.325, 0.0, -0.020, 0.235, 0.172),
    (1.360, 0.0, -0.018, 0.165, 0.122),
]


def build_fat():
    mb = MeshBuilder()
    # ---- short, wide legs and big boots -------------------------------
    mb.loft([
        (0.0, 0.0, 0.620, 0.190, 0.135),
        (0.0, 0.0, 0.690, 0.220, 0.145),
        (0.0, 0.0, 0.760, 0.225, 0.148),
        (0.0, 0.0, 0.820, 0.210, 0.140),
    ], "Pants", n=26)
    legs = [
        (1, Vector((0.155, 0.000, 0.760)), Vector((0.205, -0.030, 0.430)),
         Vector((0.215, -0.010, 0.200))),
        (-1, Vector((-0.155, 0.000, 0.760)), Vector((-0.208, -0.020, 0.440)),
         Vector((-0.218, -0.006, 0.210))),
    ]
    for side, hip, knee, ankle in legs:
        mb.tube([hip, hip.lerp(knee, 0.55), knee, knee.lerp(ankle, 0.52), ankle],
                [0.155, 0.145, 0.122, 0.108, 0.100], "Pants", n=16)
        sc.add_band(mb, ankle + Vector((0, 0, 0.015)), (0, 0, 1),
                    0.105, 0.105, 0.050, 0.012, "Pants", seg=20)
        add_boot(mb, ankle.x, ankle.y - 0.004, scale=1.22)

    # ---- blue plaid shirt over the big belly --------------------------
    mb.loft([(cx, cy, z, rx, ry) for z, cx, cy, rx, ry in FAT_TORSO],
            "FlannelBlue", n=32)
    sc.add_band(mb, (0.0, -0.018, 1.360), (0, 0, 1), 0.148, 0.105,
                0.044, 0.012, "FlannelBlue", seg=30)
    add_buttons(mb, FAT_TORSO, [0.760, 0.840, 1.160, 1.240, 1.310])

    # ---- leather bib apron over the belly -----------------------------
    mb.profile_patch(FAT_TORSO, -0.230, 0.230, 0.735, 1.245, "Leather",
                     offset=0.013, thickness=0.012, nx=8, nz=9)
    mb.profile_patch(FAT_TORSO, -0.105, 0.105, 0.900, 1.030, "Leather",
                     offset=0.021, thickness=0.008, nx=4, nz=3)
    # Neck strap: top bib corners up over the shoulders.
    for s in (-1, 1):
        pts = [
            Vector((s * 0.165, torso_front(FAT_TORSO, s * 0.165, 1.225, 0.020), 1.225)),
            Vector((s * 0.135, torso_front(FAT_TORSO, s * 0.135, 1.300, 0.020), 1.300)),
            Vector((s * 0.105, -0.050, 1.365)),
            Vector((s * 0.110, 0.050, 1.350)),
            Vector((s * 0.120, torso_back(FAT_TORSO, s * 0.120, 1.255, 0.020), 1.255)),
        ]
        mb.tube(pts, [0.013] * len(pts), "Leather", n=9)
    # Waist tie visible at the sides.
    cx, cy, rx, ry = sc.profile_at(FAT_TORSO, 0.820)
    sc.add_band(mb, (cx, cy, 0.820), (0, 0, 1), rx + 0.004, ry + 0.004,
                0.050, 0.012, "Leather", seg=30)

    # ---- heavy arms reaching to the log -------------------------------
    for side in (1, -1):
        sh = Vector((side * 0.375, -0.025, 1.215))
        el = Vector((side * 0.470, -0.220, 1.125))
        wr = Vector((side * 0.315, -0.470, 1.045))
        hd = Vector((side * 0.300, -0.560, 1.020))
        add_arm(mb, sh, el, wr, hd, "sleeve", "Skin", "FlannelBlue",
                sleeve_scale=1.30, arm_scale=1.28)
    # Rounded shoulder caps.
    for side in (1, -1):
        mb.ellipsoid((side * 0.350, -0.028, 1.225), (0.132, 0.128, 0.100),
                     "FlannelBlue", n=20, m=10)

    # ---- neck, head and jowls -----------------------------------------
    mb.loft([
        (0.0, -0.018, 1.270, 0.150, 0.122),
        (0.0, -0.018, 1.330, 0.155, 0.125),
        (0.0, -0.016, 1.390, 0.160, 0.128),
        (0.0, -0.012, 1.430, 0.170, 0.135),
    ], "Skin", n=22)
    # Solid double chin under the head.
    mb.ellipsoid((0.0, -0.095, 1.300), (0.205, 0.120, 0.085), "Skin", n=24, m=10)
    hc = (0.0, -0.012, 1.580)
    hr = (0.270, 0.245, 0.265)
    mb.ellipsoid(hc, hr, "Skin", n=30, m=18)
    # Broad round jaw/cheeks.
    mb.loft([
        (0.0, -0.010, 1.305, 0.135, 0.110),
        (0.0, -0.022, 1.350, 0.195, 0.155),
        (0.0, -0.022, 1.405, 0.245, 0.200),
        (0.0, -0.014, 1.465, 0.265, 0.225),
    ], "Skin", n=26)
    # Ears.
    for s in (-1, 1):
        mb.ellipsoid((s * 0.268, -0.004, 1.590), (0.018, 0.030, 0.050),
                     "Skin", n=16, m=10)
        mb.ellipsoid((s * 0.282, -0.020, 1.590), (0.005, 0.016, 0.030),
                     "EarInner", n=12, m=8)
    # Eyes: rounder and jollier, green-hazel.
    for s in (-1, 1):
        ex, ez = s * 0.104, 1.635
        ey = front_y(hc, hr, ex, ez) + 0.008
        mb.ellipsoid((ex, ey, ez), (0.034, 0.017, 0.033),
                     "EyeWhite", n=20, m=10)
        mb.ellipsoid((ex, ey - 0.014, ez - 0.002), (0.022, 0.006, 0.022),
                     "IrisGreen", n=18, m=9)
        mb.ellipsoid((ex, ey - 0.019, ez - 0.002), (0.011, 0.004, 0.013),
                     "Ink", n=14, m=7)
        mb.ellipsoid((ex + 0.004, ey - 0.022, ez + 0.006),
                     (0.003, 0.003, 0.003), "EyeWhite", n=8, m=6)
        brow = [(0.050, 1.695), (0.084, 1.707), (0.120, 1.712),
                (0.157, 1.705), (0.190, 1.690)]
        mb.tube([(s * bx, front_y(hc, hr, s * bx, bz, 0.004), bz)
                 for bx, bz in brow],
                [0.010, 0.014, 0.014, 0.012, 0.008], "HairGinger", n=10)
    # Big bulbous nose and wide smile.
    mb.ellipsoid((0.0, front_y(hc, hr, 0.0, 1.615) + 0.010, 1.600),
                 (0.026, 0.020, 0.036), "Skin", n=16, m=10)
    mb.ellipsoid((0.0, front_y(hc, hr, 0.0, 1.545) - 0.024, 1.540),
                 (0.052, 0.038, 0.042), "Skin", n=18, m=10)
    smile = [(-0.076, 1.425), (-0.040, 1.407), (0.000, 1.399),
             (0.042, 1.408), (0.078, 1.427)]
    mb.tube([(x, front_y(hc, hr, x, z, 0.004), z) for x, z in smile],
            [0.0046, 0.0070, 0.0075, 0.0070, 0.0048], "Mouth", n=10)

    # Short ginger hair, high forehead, hair at the nape.
    hair_cap(mb, hc, hr, "HairGinger", front_z=1.725, side_z=1.665, back_z=1.425)

    # A clean-shaven, round-jowled face with a big handlebar moustache.
    # A broad curled moustache under the big nose.
    for s in (-1, 1):
        pts = [
            Vector((0.0, front_y(hc, hr, 0.0, 1.488, 0.020), 1.488)),
            Vector((s * 0.040, front_y(hc, hr, s * 0.040, 1.486, 0.020), 1.486)),
            Vector((s * 0.085, front_y(hc, hr, s * 0.085, 1.474, 0.016), 1.474)),
            Vector((s * 0.125, front_y(hc, hr, s * 0.125, 1.452, 0.008), 1.452)),
        ]
        mb.tube(pts, [0.020, 0.025, 0.022, 0.012], "HairGinger", n=10)

    obj = mb.finalize("woodcutter_fat", ground=False)
    obj["asset_key"] = "woodcutter_fat"
    print("SAWMILL_FAT", mb.stats(), "dims", tuple(round(v, 3) for v in obj.dimensions))
    return obj


if __name__ == "__main__":
    import sys
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    key = argv[0] if argv else "woodcutter_skinny"
    builders = {"woodcutter_skinny": build_skinny, "woodcutter_fat": build_fat}
    if key not in builders:
        raise SystemExit("expected one of: " + ", ".join(builders))
    sc.reset_scene()
    builders[key]()
    out, blend, info = sc.export_objects(key, [bpy.data.objects[key + " shell"]])
    print("SAWMILL_PEOPLE", key, info)
