"""Blender 5.3 -b --factory-startup -P tools/build_explorer_camp.py -- <key>

Keys:
  stefan_hartley, camp_tent, camp_crate_supply, camp_crate_specimens,
  camp_crate_tools

Field naturalist Stefan "Croc" Hartley and his active field-study camp.  The
character and camp props are standalone, static, detail-rich assets.  Nothing
in this script edits game scripts, scenes, roster tables or spawn data.
"""

import random
import sys
from math import acos, cos, pi, radians, sin, sqrt, tau
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
from mathutils import Vector
from mathutils.geometry import tessellate_polygon

import explorer_common as ec
from explorer_common import MeshBuilder, add_text


# ---------------------------------------------------------------------------
# Shared profile helpers
# ---------------------------------------------------------------------------
# Chibi NPC proportions, matching the readable silhouette of the existing
# townsfolk and famnit while giving the field naturalist a distinct kit.
SHIRT_PROFILE = [
    (0.82, 0.0, 0.0, 0.180, 0.120),
    (0.92, 0.0, 0.0, 0.195, 0.127),
    (1.05, 0.0, 0.0, 0.218, 0.142),
    (1.18, 0.0, 0.0, 0.235, 0.150),
    (1.26, 0.0, 0.0, 0.235, 0.150),
    (1.31, 0.0, 0.0, 0.175, 0.125),
    (1.34, 0.0, 0.0, 0.105, 0.095),
]


def shirt_y(x, z, extra=0.0):
    cx, cy, rx, ry = ec.profile_at(SHIRT_PROFILE, z)
    q = max(0.0, 1.0 - ((x - cx) / rx) ** 2)
    return cy - ry * sqrt(q) - extra


def shirt_point(x, z, extra=0.0):
    return Vector((x, shirt_y(x, z, extra), z))


HEAD_CENTER = (0.0, -0.005, 1.555)
HEAD_RADII = (0.265, 0.245, 0.275)


def head_y(x, z, extra=0.0):
    y = HEAD_CENTER[1] - HEAD_RADII[1] * sqrt(max(
        0.0, 1.0 - ((x - HEAD_CENTER[0]) / HEAD_RADII[0]) ** 2
        - ((z - HEAD_CENTER[2]) / HEAD_RADII[2]) ** 2))
    return y - extra


# A simple crocodile-head silhouette: back of skull, brow, long snout, open
# lower jaw.  Used for the chest pin and the field-camp banner emblem.
CROC_HEAD_POINTS = [
    (0.000, 0.012), (0.004, 0.032), (0.022, 0.046), (0.052, 0.050),
    (0.078, 0.044), (0.108, 0.038), (0.122, 0.028), (0.116, 0.018),
    (0.090, 0.014), (0.075, 0.011), (0.080, 0.006), (0.108, 0.002),
    (0.110, -0.004), (0.078, -0.008), (0.045, -0.004), (0.022, 0.002),
    (0.008, 0.008),
]


# ---------------------------------------------------------------------------
# Stefan "Croc" Hartley
# ---------------------------------------------------------------------------
def stefan_shorts_and_boots(mb):
    # Cargo-short pelvis and short trouser legs.
    mb.loft([
        (0.0, 0.0, 0.655, 0.182, 0.115),
        (0.0, 0.0, 0.710, 0.208, 0.127),
        (0.0, 0.0, 0.785, 0.192, 0.127),
        (0.0, 0.0, 0.830, 0.178, 0.118),
    ], "Khaki", n=22)
    for side in (-1, 1):
        x = 0.132 * side
        # Shorts leg.  It starts inside the rolled hem band so the leg cap and
        # the hem cap never share a plane.
        mb.loft([
            (x, 0.0, 0.497, 0.094, 0.100),
            (x, 0.0, 0.522, 0.106, 0.110),
            (x, 0.0, 0.620, 0.112, 0.113),
            (x, 0.0, 0.710, 0.105, 0.110),
        ], "Khaki", n=18)
        # Rolled hem band.
        mb.loft([
            (x, 0.0, 0.474, 0.098, 0.104),
            (x, 0.0, 0.508, 0.110, 0.115),
            (x, 0.0, 0.523, 0.111, 0.116),
            (x, 0.0, 0.530, 0.106, 0.110),
        ], "Khaki", n=18)
        # Cargo pocket on the outer thigh, with a flap and a horn button.
        ox = side * 0.225
        mb.box((ox, 0.0, 0.605), (0.036, 0.112, 0.130), "Khaki")
        mb.box((ox + side * 0.011, 0.0, 0.668), (0.030, 0.118, 0.036), "Khaki")
        mb.ellipsoid((ox + side * 0.028, -0.030, 0.667),
                     (0.010, 0.014, 0.014), "Wood", n=12, m=6)
        # Bare lower leg, knit sock, then the leather field boot.
        mb.loft([
            (x, 0.0, 0.310, 0.054, 0.059),
            (x, 0.0, 0.360, 0.060, 0.063),
            (x, 0.0, 0.455, 0.066, 0.070),
            (x, 0.0, 0.520, 0.069, 0.072),
        ], "Skin", n=16)
        mb.loft([
            (x, 0.0, 0.250, 0.070, 0.072),
            (x, 0.0, 0.275, 0.074, 0.076),
            (x, 0.0, 0.330, 0.073, 0.075),
            (x, 0.0, 0.360, 0.069, 0.071),
        ], "Banner", n=16)
        # Boot shaft, foot, rounded toe cap, rubber sole and heel.
        mb.loft([
            (x, 0.008, 0.115, 0.071, 0.074),
            (x, 0.008, 0.175, 0.071, 0.076),
            (x, 0.008, 0.245, 0.070, 0.075),
            (x, 0.008, 0.292, 0.074, 0.078),
        ], "Leather", n=18)
        mb.ellipsoid((x, -0.070, 0.078), (0.080, 0.164, 0.074), "Leather", n=20, m=10)
        mb.ellipsoid((x, -0.183, 0.068), (0.076, 0.064, 0.058), "Leather", n=18, m=8)
        # Rounded oval rubber sole: easier to read as a boot than a flat slab.
        mb.loft([
            (x, -0.067, 0.000, 0.083, 0.166),
            (x, -0.067, 0.010, 0.088, 0.174),
            (x, -0.067, 0.030, 0.088, 0.174),
            (x, -0.067, 0.044, 0.080, 0.164),
        ], "Rubber", n=24)
        # Boot cuff, slightly rolled.
        mb.loft([
            (x, 0.008, 0.280, 0.077, 0.080),
            (x, 0.008, 0.305, 0.081, 0.084),
            (x, 0.008, 0.322, 0.076, 0.079),
        ], "Leather", n=18)
        # Toe seam and a warm leather toe bumper.
        mb.ellipsoid((x, -0.196, 0.084), (0.069, 0.039, 0.031), "Leather", n=16, m=8)
        # Laces: four crossings, curved to hug the cylindrical boot shaft, plus
        # small brass eyelets that sit on that surface rather than floating out.
        def shaft_y(lx, lz, extra=0.0):
            # Shaft rows widen a little toward the top; interpolate on z.
            rr = 0.075 + 0.004 * max(0.0, min(1.0, (lz - 0.115) / 0.205))
            q = max(0.0, 1.0 - (lx / 0.071) ** 2)
            return 0.008 - rr * sqrt(q) - extra

        for k in range(4):
            z = 0.152 + 0.032 * k
            mb.tube([(x - 0.043, shaft_y(-0.043, z, 0.001), z + 0.010),
                     (x, shaft_y(0.0, z, 0.004), z),
                     (x + 0.043, shaft_y(0.043, z, 0.001), z + 0.010)],
                    [0.007, 0.007, 0.007], "Rope", n=6)
            mb.tube([(x - 0.043, shaft_y(-0.043, z, 0.007), z - 0.010),
                     (x, shaft_y(0.0, z, 0.011), z),
                     (x + 0.043, shaft_y(0.043, z, 0.007), z + 0.010)],
                    [0.007, 0.007, 0.007], "Rope", n=6)
            for s in (-1, 1):
                mb.torus((x + s * 0.043, shaft_y(s * 0.043, z, 0.001), z),
                         0.0085, 0.0025, "Brass", normal="Y", major=10, minor=5)
        # A leather pull loop at the back of the boot.
        mb.tube([(x, 0.090, 0.275), (x, 0.107, 0.299), (x, 0.093, 0.320)],
                [0.010, 0.011, 0.008], "Leather", n=8)


def belt_y(x, extra=0.0):
    return -0.140 * sqrt(max(0.0, 1.0 - (x / 0.203) ** 2)) - extra


def stefan_belt_and_belt_kit(mb):
    # Leather belt just over the shirt tuck.
    mb.loft([
        (0.0, 0.0, 0.790, 0.197, 0.135),
        (0.0, 0.0, 0.815, 0.204, 0.141),
        (0.0, 0.0, 0.850, 0.199, 0.137),
        (0.0, 0.0, 0.860, 0.194, 0.133),
    ], "Leather", n=22)
    # Two belt keepers, each hugging the curved leather strap.
    for x in (-0.120, 0.120):
        mb.box((x, belt_y(x, 0.002), 0.825), (0.023, 0.014, 0.072), "Khaki")
    # Buckle frame, leather inset, prong and a small field buckle detail.
    mb.box((0.0, -0.148, 0.825), (0.076, 0.014, 0.060), "Brass")
    mb.box((0.0, -0.156, 0.825), (0.043, 0.006, 0.032), "Leather")
    # (Belt studs are omitted on the rope-coil side to leave the coil clear.)
    # Right-hip leather pouch: body, flap, keeper and horn button.
    px, py, pz = -0.215, -0.015, 0.740
    mb.box((px, py, pz), (0.095, 0.072, 0.128), "Leather")
    mb.box((px, py - 0.006, pz + 0.052), (0.103, 0.080, 0.036), "Leather")
    mb.box((px, py - 0.047, pz + 0.040), (0.095, 0.012, 0.050), "Leather")
    mb.ellipsoid((px, py - 0.056, pz + 0.035), (0.011, 0.006, 0.011), "Brass", n=10, m=6)
    mb.torus((px, py - 0.010, pz + 0.102), 0.021, 0.005, "Brass", normal="Y", major=14, minor=6)
    # Small sample tube in the outer pouch pocket.
    mb.tube([(px - 0.028, py - 0.041, pz + 0.004), (px - 0.030, py - 0.042, pz + 0.095)],
            [0.010, 0.010], "Glass", n=10)
    mb.loft([(px - 0.030, py - 0.042, pz + 0.090, 0.012, 0.012),
             (px - 0.030, py - 0.042, pz + 0.106, 0.013, 0.013)],
            "Brass", n=12)


def stefan_rope_coil(mb):
    # A flat 2.7-turn spiral coil hanging on his left hip, in front of the
    # cargo pocket.  Turns are spaced wider than the rope diameter so the
    # single continuous tube never self-intersects.
    cx, cy, cz = 0.205, -0.105, 0.735
    outer = 0.092
    turns = 2.7
    radial_step = 0.028
    count = 150
    points = []
    for i in range(count):
        s = i / (count - 1)
        ang = s * turns * tau
        r = outer - radial_step * s * turns
        points.append(Vector((cx + r * cos(ang), cy, cz + r * sin(ang))))
    mb.tube(points, [0.012] * len(points), "Rope", n=10)
    top_point = max(points, key=lambda p: p.z)
    # Hanger: a leather belt keeper at the left-front quarter, with a short
    # leather tie reaching down to the top of the coil.  Both ends intersect
    # their parent part so the coil is physically attached to the belt.
    mb.box((0.150, belt_y(0.150, 0.004), 0.825), (0.034, 0.026, 0.082), "Leather")
    mb.tube([(0.150, belt_y(0.150, 0.010), 0.842), (0.178, -0.098, 0.860),
             top_point],
            [0.012, 0.012, 0.011], "Leather", n=8)
    mb.ellipsoid((0.150, belt_y(0.150, 0.017), 0.828), (0.012, 0.007, 0.012),
                 "Brass", n=12, m=6)


def stefan_torso_and_shirt(mb):
    mb.loft([(0.0, 0.0, z, rx, ry) for z, _, __, rx, ry in SHIRT_PROFILE],
            "Khaki", n=24)
    # Front placket, following the chest curve.
    mb.profile_patch(SHIRT_PROFILE, -0.015, 0.015, 0.832, 1.300, "Khaki",
                     offset=0.004, thickness=0.014, nx=2, nz=10)
    # Five horn buttons on the placket.  Their backs sit inside the placket
    # thickness so every button is physically attached to the shirt.
    for z in (0.915, 1.005, 1.095, 1.185, 1.255):
        p = shirt_point(0.0, z, 0.0075)
        mb.ellipsoid(p, (0.011, 0.006, 0.011), "Wood", n=12, m=6)
    # A pair of chest pockets and their buttoned flaps.
    for s in (-1, 1):
        x0 = s * 0.055
        x1 = s * 0.155
        if x0 > x1:
            x0, x1 = x1, x0
        mb.profile_patch(SHIRT_PROFILE, x0, x1, 0.985, 1.115, "Khaki",
                         offset=0.006, thickness=0.014, nx=4, nz=5)
        # Pleat line down the pocket centre.  The panel is deep enough that
        # its back sits inside the shirt, away from the pocket's front face.
        xm = (x0 + x1) / 2
        mb.profile_patch(SHIRT_PROFILE, xm - 0.006, xm + 0.006, 0.990, 1.088, "Khaki",
                         offset=0.008, thickness=0.020, nx=1, nz=4)
        # Flap.  It is 4 mm wider than the pocket on each side so the flap's
        # side walls cannot lie in the same planes as the pocket side walls.
        # Its back is deep in the shirt; its front is 4 mm proud of the pocket.
        mb.profile_patch(SHIRT_PROFILE, x0 - 0.004, x1 + 0.004, 1.092, 1.135, "Khaki",
                         offset=0.010, thickness=0.028, nx=4, nz=2)
        p = shirt_point(xm, 1.120, 0.014)
        mb.ellipsoid(p, (0.010, 0.005, 0.010), "Wood", n=10, m=5)
    # Collar stand and two pointed collar leaves.
    mb.loft([
        (0.0, 0.0, 1.300, 0.130, 0.105),
        (0.0, 0.0, 1.335, 0.123, 0.100),
        (0.0, 0.0, 1.365, 0.102, 0.084),
        (0.0, 0.0, 1.375, 0.088, 0.074),
    ], "Khaki", n=22)
    # (The old flat collar points sat inside the torso and only poked through
    # as jagged slivers.  The stand collar above gives a cleaner neckline.)
    # Crocodile-head badge with an open jaw on his left chest.  It is large
    # enough to read as a croc at gameplay distance, and the eye is a small
    # sphere embedded in the brass.
    badge_scale = 0.56
    badge_pts = [(x * badge_scale, z * badge_scale) for x, z in CROC_HEAD_POINTS]
    badge_x, badge_z = 0.075, 1.197
    mb.polygon_prism(badge_pts, 0.005, "EnamelGreen", side_mat="Brass",
                     origin=(badge_x, shirt_y(badge_x, badge_z, 0.003), badge_z))
    # A small dark eye, slightly embedded in the badge: a sphere rather than a
    # flat disc so its surface never lies parallel to the badge face.  The
    # badge itself overlaps the curved shirt, so no separate pin back is needed.
    mb.ellipsoid((badge_x + 0.034 * badge_scale, shirt_y(badge_x, badge_z, 0.0065),
                  badge_z + 0.030 * badge_scale), (0.0045, 0.0045, 0.0045),
                 "Ink", n=12, m=6)
    # (Shoulder epaulettes are intentionally omitted: they read as military
    # kit, while this is a civilian field naturalist.)
    # Shirt hem band, mostly hidden by the belt.
    mb.loft([
        (0.0, 0.0, 0.818, 0.181, 0.121),
        (0.0, 0.0, 0.838, 0.186, 0.123),
    ], "Khaki", n=22)


def stefan_arms_and_hands(mb):
    # Magnifier geometry is defined up front because the right hand wraps the
    # handle.  The lens sits just below chin height and faces his face/front.
    lens_c = Vector((-0.211, -0.424, 1.244))
    handle_top = Vector((lens_c.x, lens_c.y, lens_c.z - 0.094))
    handle_bottom = Vector((-0.302, -0.344, 0.960))

    # Right arm (character's right, world -X): raised to hold the magnifier.
    right_shoulder = Vector((-0.230, 0.0, 1.250))
    right_elbow = Vector((-0.365, -0.095, 1.085))
    right_wrist = Vector((-0.300, -0.300, 1.000))
    # Left arm: relaxed, hand at the hip / rope coil.
    left_shoulder = Vector((0.230, 0.0, 1.250))
    left_elbow = Vector((0.365, -0.060, 1.070))
    left_wrist = Vector((0.292, -0.160, 0.925))

    for side, sh, el, wr in (
        (-1, right_shoulder, right_elbow, right_wrist),
        (1, left_shoulder, left_elbow, left_wrist),
    ):
        # Bare arm from just inside the sleeve to the wrist.  Keeping the arm
        # out of the shoulder volume avoids skin/cloth surfaces grazing each
        # other inside the shirt.
        arm_start = sh.lerp(el, 0.55)
        mb.tube([arm_start, el, wr], [0.062, 0.060, 0.050], "Skin", n=12)
        # Short sleeve ending above the elbow.
        end = sh.lerp(el, 0.58)
        mb.tube([sh, end], [0.088, 0.081], "Khaki", n=14)
        # Sleeve cuff band.
        cuff0 = sh.lerp(el, 0.545)
        cuff1 = sh.lerp(el, 0.610)
        mb.tube([cuff0, cuff1], [0.086, 0.086], "Khaki", n=14)
        # A rolled seam at the sleeve hem, overlapping the cuff band so the
        # two tube end caps do not share a plane.
        mb.tube([sh.lerp(el, 0.600), sh.lerp(el, 0.625)], [0.088, 0.086], "Khaki", n=14)

    def handle_at_z(z):
        t = max(0.0, min(1.0, (z - handle_bottom.z) / (handle_top.z - handle_bottom.z)))
        return handle_bottom.lerp(handle_top, t)

    # Right hand: palm wraps the handle, four fingers curl over the front and
    # the thumb closes from the inside.
    palm_r = Vector((-0.264, -0.370, 1.012))
    mb.ellipsoid(palm_r, (0.050, 0.040, 0.066), "Skin", n=18, m=10)
    mb.tube([right_wrist, palm_r], [0.050, 0.043], "Skin", n=12)
    for z in (0.984, 1.009, 1.034, 1.059):
        h = handle_at_z(z)
        mb.tube([h + Vector((0.030, 0.024, 0.010)),
                 h + Vector((0.016, 0.002, 0.006)),
                 h + Vector((0.000, -0.020, 0.000)),
                 h + Vector((-0.024, -0.016, -0.005)),
                 h + Vector((-0.034, 0.002, -0.010))],
                [0.014, 0.014, 0.013, 0.011, 0.009], "Skin", n=8)
    h = handle_at_z(1.052)
    mb.tube([h + Vector((0.020, 0.022, -0.004)),
             h + Vector((0.034, 0.008, 0.014)),
             h + Vector((0.020, -0.014, 0.020)),
             h + Vector((-0.004, -0.021, 0.016))],
            [0.016, 0.015, 0.012, 0.009], "Skin", n=8)

    # Left hand resting open on the hip, fingers hanging toward the rope coil.
    palm_l = Vector((0.260, -0.188, 0.885))
    mb.ellipsoid(palm_l, (0.048, 0.036, 0.068), "Skin", n=16, m=10)
    mb.tube([left_wrist, palm_l], [0.049, 0.042], "Skin", n=12)
    mb.tube([(0.224, -0.176, 0.905), (0.207, -0.207, 0.888), (0.205, -0.238, 0.880)],
            [0.016, 0.015, 0.011], "Skin", n=8)
    for k, x in enumerate((0.233, 0.251, 0.269, 0.287)):
        mb.tube([(x, -0.200, 0.866), (x + 0.005, -0.230, 0.835),
                 (x + 0.011, -0.245, 0.802)],
                [0.013, 0.012, 0.010], "Skin", n=8)

    # Magnifying glass: brass rim, glass lens, hardwood handle and brass ferrule.
    mb.torus(lens_c, 0.094, 0.0125, "Brass", normal="Y", major=30, minor=10)
    mb.ellipsoid(lens_c, (0.087, 0.006, 0.087), "Glass", n=30, m=6)
    mb.tube([handle_top, handle_top.lerp(handle_bottom, 0.20),
             handle_top.lerp(handle_bottom, 0.55), handle_bottom],
            [0.017, 0.0185, 0.020, 0.021], "Wood", n=12)
    # Brass ferrule near the rim.
    mb.tube([handle_top.lerp(handle_bottom, 0.02), handle_top.lerp(handle_bottom, 0.11)],
            [0.021, 0.022], "Brass", n=14)
    # End cap.
    mb.tube([handle_top.lerp(handle_bottom, 0.95), handle_top.lerp(handle_bottom, 1.02)],
            [0.021, 0.018], "Brass", n=14)


def stefan_hair_cap(mb):
    """Short, close-fitting hair cap with a shaped hairline.

    The cap is a closed solid: a single outer grid that tapers onto the head at
    the hairline, a top fan, and a hidden inner cone closing the underside.
    Tapering to the head avoids the thick, hat-like rim of a simple ellipsoid
    and keeps the hairline clean from every angle.
    """
    nt, nu = 72, 12
    hcx, hcy, hcz = HEAD_CENTER
    hrx, hry, hrz = HEAD_RADII
    ox, oy, oz = hrx + 0.020, hry + 0.022, hrz + 0.020
    verts = [Vector((hcx, hcy, hcz + oz))]
    ring_starts = []
    for i in range(nt):
        phi = tau * i / nt
        sy = sin(phi)
        # High forehead hairline, lower sides, and a nape-length back.  The
        # small cos term angles the fringe: the part is on his right and the
        # hairline drops toward his left, avoiding a helmet-like bowl cut.
        front = max(0.0, -sy)
        z_stop = (1.58 + 0.14 * front - 0.18 * max(0.0, sy)
                  - 0.012 * cos(phi) * front + 0.009 * cos(3.0 * phi + 0.4) * front)
        cos_head = sqrt(max(0.0, 1.0 - ((z_stop - hcz) / hrz) ** 2))
        head_end = Vector((hcx + (hrx * 1.002) * cos_head * cos(phi),
                           hcy + (hry * 1.002) * cos_head * sin(phi), z_stop))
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
            # Soft radial clumps: low-frequency ridges that die out at the
            # crown and hairline.  They give the cap a tousled, hair-like
            # surface without separate locks or horns.
            clump = (0.007 * (0.60 * sin(5.0 * phi + 0.7) + 0.35 * sin(8.0 * phi + 2.1))
                     * (sin(pi * u) ** 1.2))
            outer += (outer - Vector((hcx, hcy, hcz))).normalized() * clump
            # Blend smoothly into the head at the hairline.
            verts.append(outer + (head_end - outer_end) * (u * u))
    faces = []
    mats = []
    for i in range(nt):
        i2 = (i + 1) % nt
        faces.append((0, ring_starts[i], ring_starts[i2]))
        mats.append("Hair")
    for i in range(nt):
        i2 = (i + 1) % nt
        for j in range(nu - 1):
            a = ring_starts[i] + j
            b = ring_starts[i2] + j
            c = ring_starts[i2] + j + 1
            d = ring_starts[i] + j + 1
            faces.append((a, b, c, d))
            mats.append("Hair")
    # Hidden underside cone.  It closes the shell inside the head volume.
    center = len(verts)
    verts.append(Vector((hcx, hcy, hcz - 0.020)))
    for i in range(nt):
        i2 = (i + 1) % nt
        faces.append((ring_starts[i] + nu - 1, ring_starts[i2] + nu - 1, center))
        mats.append("Hair")
    mb.add_faces(verts, faces, mats, smooth=True)


def add_flat_panel(mb, points_xz, y, mat, smooth=False):
    """Triangulate a flat polygon in a constant-Y plane."""
    verts = [Vector((x, y, z)) for x, z in points_xz]
    tris = tessellate_polygon([[Vector((x, 0.0, z)) for x, z in points_xz]])
    mb.add_faces(verts, [tuple(t) for t in tris], mat, smooth=smooth)


def stefan_head(mb):
    # Neck.
    mb.loft([
        (0.0, 0.0, 1.255, 0.086, 0.085),
        (0.0, 0.0, 1.310, 0.088, 0.086),
        (0.0, 0.0, 1.370, 0.088, 0.086),
        (0.0, 0.0, 1.430, 0.095, 0.090),
    ], "Skin", n=16)
    # Head volume.
    mb.ellipsoid(HEAD_CENTER, HEAD_RADII, "Skin", n=28, m=18)
    # Ears and simple warm inner-ear conchae.
    for s in (-1, 1):
        mb.ellipsoid((s * 0.257, -0.005, 1.532), (0.030, 0.043, 0.063), "Skin", n=16, m=10)
        mb.ellipsoid((s * 0.281, -0.022, 1.532), (0.007, 0.024, 0.041), "EarInner",
                     n=12, m=8)
    # Warm cheeks and a small field of freckles.
    for s in (-1, 1):
        mb.ellipsoid((s * 0.149, head_y(s * 0.149, 1.490) - 0.001, 1.490),
                     (0.030, 0.0045, 0.015), "Blush", n=16, m=8)
    for x, z, r in (
        (-0.112, 1.512, 0.0055), (-0.128, 1.498, 0.0045), (-0.094, 1.496, 0.0042),
        (0.112, 1.512, 0.0055), (0.128, 1.498, 0.0045), (0.094, 1.496, 0.0042),
        (-0.030, 1.487, 0.0040), (0.030, 1.487, 0.0040), (-0.047, 1.518, 0.0035),
        (0.047, 1.518, 0.0035),
    ):
        mb.ellipsoid((x, head_y(x, z) - 0.001, z), (r, 0.0035, r), "Freckle", n=10, m=5)
    # Eyes, irises, pupils and catchlights.
    for s in (-1, 1):
        mb.ellipsoid((s * 0.095, -0.220, 1.590), (0.052, 0.030, 0.058), "EyeWhite",
                     n=22, m=12)
        mb.ellipsoid((s * 0.095, -0.247, 1.588), (0.029, 0.008, 0.035), "Iris",
                     n=20, m=10)
        mb.ellipsoid((s * 0.095, -0.253, 1.588), (0.015, 0.004, 0.021), "Ink",
                     n=16, m=8)
        mb.ellipsoid((s * 0.095 + 0.009, -0.258, 1.602), (0.006, 0.003, 0.006),
                     "EyeWhite", n=10, m=6)
        # Soft, slightly raised brow arcs.  The inner end sits a touch higher
        # than the outer, so the expression is open rather than stern.
        brow = [(0.055, 1.680), (0.078, 1.688), (0.102, 1.690),
                (0.130, 1.684), (0.155, 1.671)]
        mb.tube([(s * bx, head_y(s * bx, bz, 0.004), bz) for bx, bz in brow],
                [0.0045, 0.006, 0.006, 0.005, 0.003], "Hair", n=10)
    # Nose bridge and tip.
    mb.ellipsoid((0.0, -0.235, 1.540), (0.022, 0.030, 0.047), "Skin", n=16, m=10)
    mb.ellipsoid((0.0, -0.258, 1.500), (0.032, 0.034, 0.030), "Skin", n=18, m=10)
    # Nostrils and a tiny bright tip highlight.
    for s in (-1, 1):
        mb.ellipsoid((s * 0.014, -0.286, 1.490), (0.006, 0.004, 0.004), "Freckle",
                     n=8, m=4)
    # A closed, upward-curving smile line.  It is warmer and friendlier than
    # the old open oval, and avoids any dark shapes near the upper lip.
    smile = [(-0.055, 1.435), (-0.032, 1.424), (0.000, 1.419),
             (0.032, 1.424), (0.055, 1.435)]
    mb.tube([(x, head_y(x, z, 0.004), z) for x, z in smile],
            [0.0025, 0.0042, 0.0045, 0.0042, 0.0025], "Mouth", n=9)

    # Close-fitting hair cap and slim sideburns.
    stefan_hair_cap(mb)
    for s in (-1, 1):
        mb.ellipsoid((s * 0.243, -0.025, 1.600), (0.014, 0.030, 0.070), "Hair", n=14, m=8)
    # The cap's front hairline is waved and slightly side-parted; it reads as
    # short tousled hair without separate locks sticking out of the forehead.


def build_stefan():
    mb = MeshBuilder()
    stefan_shorts_and_boots(mb)
    stefan_torso_and_shirt(mb)
    stefan_arms_and_hands(mb)
    stefan_belt_and_belt_kit(mb)
    stefan_rope_coil(mb)
    stefan_head(mb)
    obj = mb.finalize("stefan_hartley")
    print("EXPLORER_BUILD key=stefan_hartley stats=%s dims=%s" % (
        mb.stats(), tuple(round(v, 4) for v in obj.dimensions)))
    return obj


# ---------------------------------------------------------------------------
# Hartley field camp - wall tent
# ---------------------------------------------------------------------------
TENT_HALF_W = 1.40
TENT_HALF_L = 1.80
TENT_WALL = 1.15
TENT_RIDGE = 2.30
TENT_DOOR_HALF = 0.55
TENT_DOOR_TOP = 1.55
TENT_SLOPE = (TENT_RIDGE - TENT_WALL) / TENT_HALF_W


def tent_roof_z(x):
    return TENT_RIDGE - TENT_SLOPE * abs(x)


def tent_shell(mb):
    # Dusty canvas floor, deliberately inside the walls so the door reads as
    # a dark threshold.  Cot and table legs will anchor it to the rest of the
    # interior (and keep the floating-part check happy).
    mb.box((0.0, 0.0, 0.012), (2.66, 3.44, 0.024), "CanvasDark")

    # Side walls: a little inward sag, with a darker bottom skirt.
    ny = 10
    zs = [0.0, 0.16, 0.55, TENT_WALL]
    for s in (-1, 1):
        verts, faces, mats = [], [], []
        for iy in range(ny + 1):
            y = -TENT_HALF_L + 2.0 * TENT_HALF_L * iy / ny
            yn = (y + TENT_HALF_L) / (2.0 * TENT_HALF_L)
            for z in zs:
                sag = 0.020 * sin(pi * z / TENT_WALL) * sin(pi * yn)
                verts.append(Vector((s * (TENT_HALF_W - sag), y, z)))
        for iy in range(ny):
            for iz in range(len(zs) - 1):
                a = iy * len(zs) + iz
                b = (iy + 1) * len(zs) + iz
                faces.append((a, b, b + 1, a + 1))
                mats.append("CanvasDark" if iz == 0 else "Canvas")
        mb.add_faces(verts, faces, mats, smooth=True)

    # Roof panels, from each eave to the ridge, with a soft mid-span sag.
    nt = 4
    ts = [i / nt for i in range(nt + 1)]
    for s in (-1, 1):
        verts, faces = [], []
        for iy in range(ny + 1):
            y = -TENT_HALF_L + 2.0 * TENT_HALF_L * iy / ny
            yn = (y + TENT_HALF_L) / (2.0 * TENT_HALF_L)
            for t in ts:
                x = s * TENT_HALF_W * (1.0 - t)
                z = TENT_WALL + (TENT_RIDGE - TENT_WALL) * t
                z -= 0.018 * sin(pi * t) * sin(pi * yn)
                verts.append(Vector((x, y, z)))
        for iy in range(ny):
            for it in range(nt):
                a = iy * len(ts) + it
                b = (iy + 1) * len(ts) + it
                faces.append((a, b, b + 1, a + 1))
        mb.add_faces(verts, faces, "Canvas", smooth=True)

    # Flat gable walls.  The front is left/right side panels plus a top panel
    # above the door, leaving a 1.10 m x 1.55 m doorway.
    z_shoulder = tent_roof_z(TENT_DOOR_HALF)
    add_flat_panel(mb, [
        (-TENT_HALF_W, 0.0), (-TENT_DOOR_HALF, 0.0),
        (-TENT_DOOR_HALF, z_shoulder), (-TENT_HALF_W, TENT_WALL),
    ], -TENT_HALF_L, "Canvas")
    add_flat_panel(mb, [
        (TENT_DOOR_HALF, 0.0), (TENT_HALF_W, 0.0),
        (TENT_HALF_W, TENT_WALL), (TENT_DOOR_HALF, z_shoulder),
    ], -TENT_HALF_L, "Canvas")
    add_flat_panel(mb, [
        (-TENT_DOOR_HALF, TENT_DOOR_TOP), (TENT_DOOR_HALF, TENT_DOOR_TOP),
        (TENT_DOOR_HALF, z_shoulder), (0.0, TENT_RIDGE),
        (-TENT_DOOR_HALF, z_shoulder),
    ], -TENT_HALF_L, "Canvas")
    add_flat_panel(mb, [
        (-TENT_HALF_W, 0.0), (TENT_HALF_W, 0.0),
        (TENT_HALF_W, TENT_WALL), (0.0, TENT_RIDGE),
        (-TENT_HALF_W, TENT_WALL),
    ], TENT_HALF_L, "Canvas")

    # Sewn seams: ridge, both eaves, and the door surround.
    mb.tube([(0.0, -TENT_HALF_L, TENT_RIDGE + 0.002),
             (0.0, TENT_HALF_L, TENT_RIDGE + 0.002)],
            [0.035, 0.035], "CanvasDark", n=10,
            cap_start=False, cap_end=False)
    for s in (-1, 1):
        mb.tube([(s * (TENT_HALF_W + 0.002), -TENT_HALF_L, TENT_WALL),
                 (s * (TENT_HALF_W + 0.002), TENT_HALF_L, TENT_WALL)],
                [0.018, 0.018], "CanvasDark", n=8,
                cap_start=False, cap_end=False)
        mb.tube([(s * TENT_DOOR_HALF, -TENT_HALF_L, 0.02),
                 (s * TENT_DOOR_HALF, -TENT_HALF_L, TENT_DOOR_TOP)],
                [0.011, 0.011], "CanvasDark", n=8)
    mb.tube([(-TENT_DOOR_HALF, -TENT_HALF_L, TENT_DOOR_TOP),
             (TENT_DOOR_HALF, -TENT_HALF_L, TENT_DOOR_TOP)],
            [0.011, 0.011], "CanvasDark", n=8)

    # Door flaps rolled open and tied with rope.  The rolls sit proud of the
    # front gable and frame the opening; the ties use three turns each.
    for s in (-1, 1):
        x = s * (TENT_DOOR_HALF + 0.06)
        mb.tube([(x, -TENT_HALF_L, 0.04), (x, -TENT_HALF_L, TENT_DOOR_TOP - 0.05)],
                [0.055, 0.050], "CanvasDark", n=16)
        for z in (0.46, 1.08):
            mb.torus((x, -TENT_HALF_L, z), 0.057, 0.007, "Rope",
                     normal="Z", major=18, minor=6)


def tent_frame_and_guys(mb):
    # Exterior timber frame: eave posts, eave purlins, front/back A-frames and
    # the ridge pole.  It leaves the doorway clear while reading as a real,
    # load-bearing tent frame.
    for ys in (-1, 1):
        y = ys * (TENT_HALF_L + 0.045)
        for s in (-1, 1):
            x = s * (TENT_HALF_W + 0.045)
            mb.tube([(x, y, 0.0), (x, y, TENT_WALL + 0.01)],
                    [0.030, 0.027], "Wood", n=10)
            mb.tube([(x, y, TENT_WALL), (0.0, y, TENT_RIDGE + 0.06)],
                    [0.027, 0.023], "Wood", n=10)
    for s in (-1, 1):
        x = s * (TENT_HALF_W + 0.045)
        mb.tube([(x, -TENT_HALF_L - 0.06, TENT_WALL),
                 (x, TENT_HALF_L + 0.06, TENT_WALL)],
                [0.022, 0.022], "Wood", n=8)
    mb.tube([(0.0, -TENT_HALF_L - 0.16, TENT_RIDGE + 0.06),
             (0.0, TENT_HALF_L + 0.16, TENT_RIDGE + 0.06)],
            [0.026, 0.026], "Wood", n=10)

    def peg(px, py):
        mb.tube([(px, py, 0.0), (px, py, 0.27)], [0.016, 0.011],
                "Wood", n=8)

    def guy(start, px, py, sag=0.045):
        start = Vector(start)
        end = Vector((px, py, 0.16))
        mid = (start + end) * 0.5 - Vector((0.0, 0.0, sag))
        mb.tube([start, mid, end], [0.011, 0.012, 0.011], "Rope", n=7)
        peg(px, py)

    # Side, front and back guys.  Each rope starts in an eave purlin and ends
    # through its stake, so every part is visibly attached.
    for s in (-1, 1):
        for y in (-0.95, 0.95):
            guy((s * (TENT_HALF_W + 0.045), y, TENT_WALL + 0.02),
                s * (TENT_HALF_W + 1.25), y + 0.30 * (-1 if y < 0 else 1))
        guy((s * (TENT_HALF_W + 0.045), -TENT_HALF_L - 0.02, TENT_WALL + 0.02),
            s * (TENT_HALF_W + 0.55), -TENT_HALF_L - 1.05)
        guy((s * (TENT_HALF_W + 0.045), TENT_HALF_L + 0.02, TENT_WALL + 0.02),
            s * (TENT_HALF_W + 0.55), TENT_HALF_L + 1.05)


def tent_banner(mb):
    # The banner hangs from a short rod just in front of the front gable.
    # The gable remains visible around it; a green croc emblem and the
    # Hartley surname carry the character's identity into the camp itself.
    banner_c = Vector((0.0, -1.835, 1.725))
    mb.box(banner_c, (0.90, 0.008, 0.30), "Banner")
    mb.tube([(-0.54, -1.844, 1.887), (0.54, -1.844, 1.887)],
            [0.014, 0.014], "Wood", n=10)
    for s in (-1, 1):
        mb.torus((s * 0.40, -1.840, 1.850), 0.012, 0.003, "Brass",
                 normal="Y", major=14, minor=5)
        # Short ties from the rod ends to the gable; both ends visibly touch.
        mb.tube([(s * 0.54, -1.844, 1.887), (s * 0.47, -1.800, 1.887)],
                [0.006, 0.006], "Rope", n=6)
    add_text(mb, "HARTLEY", 0.085, (0.0, -1.839, 1.800), "CanvasDark",
             thickness=0.004, font=ec.FONT_LATO_BOLD)
    add_text(mb, "FIELD STUDIES", 0.041, (0.0, -1.839, 1.716), "CanvasDark",
             thickness=0.004, font=ec.FONT_LATO_SEMI)
    mb.polygon_prism([(x * 1.25, z * 1.25) for x, z in CROC_HEAD_POINTS],
                     0.004, "EnamelGreen", origin=(0.0, -1.839, 1.635),
                     side_mat="CanvasDark")
    mb.ellipsoid((0.034 * 1.25, -1.841, 1.635 + 0.030 * 1.25),
                 (0.0065, 0.003, 0.0065), "Ink", n=14, m=7)


def tent_interior(mb):
    # Cot on the left, campaign desk on the right.  Every leg reaches the
    # canvas floor, and bedding/desk items touch their supporting surfaces.
    cx = -0.78
    # Cot: four solid wooden legs tucked beneath the canvas bed.  The legs
    # top out inside the bed slab, avoiding coplanar intersections with the
    # canvas sides while keeping the whole cot visibly supported.
    for sx in (-1, 1):
        x = cx + sx * 0.24
        for y in (-0.28, 1.38):
            mb.box((x, y, 0.1945), (0.045, 0.045, 0.361), "Wood")
    mb.box((cx, 0.55, 0.395), (0.56, 1.80, 0.045), "Canvas")
    mb.ellipsoid((cx, 1.25, 0.470), (0.190, 0.260, 0.065), "Banner",
                 n=18, m=10)
    mb.tube([(-1.03, -0.25, 0.480), (-0.53, -0.25, 0.480)],
            [0.085, 0.085], "CanvasDark", n=16)
    for x in (-0.92, -0.64):
        mb.torus((x, -0.25, 0.480), 0.087, 0.008, "Leather",
                 normal="X", major=18, minor=6)

    # Campaign table.  The top is a thin wooden slab on four splayed legs.
    tx, ty = 0.75, 0.80
    for sx in (-1, 1):
        for sy in (-1, 1):
            x = tx + sx * 0.32
            y = ty + sy * 0.43
            mb.tube([(x, y, 0.014), (tx + sx * 0.30, ty + sy * 0.41, 0.78)],
                    [0.021, 0.018], "Wood", n=8)
    mb.box((tx, ty, 0.79), (0.70, 0.95, 0.04), "Wood")

    # Hurricane lantern.
    lx, ly = 0.88, 0.55
    mb.tube([(lx, ly, 0.808), (lx, ly, 0.865)], [0.066, 0.072], "Brass", n=16)
    mb.ellipsoid((lx, ly, 0.940), (0.075, 0.075, 0.085), "Glass", n=22, m=12)
    mb.ellipsoid((lx, ly, 0.915), (0.030, 0.030, 0.075), "LanternGlow",
                 n=14, m=8)
    mb.tube([(lx, ly, 1.005), (lx, ly, 1.055)], [0.050, 0.032], "Brass", n=14)
    mb.tube([(lx, ly, 1.050), (lx, ly, 1.075)], [0.032, 0.026], "Brass", n=12)
    handle = [
        (lx - 0.040, ly, 1.035), (lx - 0.035, ly, 1.085),
        (lx, ly, 1.115), (lx + 0.035, ly, 1.085), (lx + 0.040, ly, 1.035),
    ]
    mb.tube(handle, [0.006, 0.006, 0.006, 0.006, 0.006], "Brass", n=8)

    # Specimen jar with a brass lid and a paper label band.
    jx, jy = 0.48, 0.48
    mb.tube([(jx, jy, 0.808), (jx, jy, 0.945)], [0.043, 0.043], "Glass", n=18)
    mb.tube([(jx, jy, 0.938), (jx, jy, 0.968)], [0.049, 0.047], "Brass", n=18)
    mb.tube([(jx, jy, 0.856), (jx, jy, 0.900)], [0.0445, 0.0445],
            "Paper", n=18)

    # Closed leather field journal.  The illustrated open spread is reserved
    # for the specimen crate, so the tent desk carries a strapped, labelled
    # notebook and a separate loose camp map.
    nx, ny = 0.55, 0.98
    # Two cover boards, a page block and a spine make a convincing closed book.
    mb.box((nx, ny, 0.817), (0.25, 0.33, 0.008), "Leather")
    mb.box((nx, ny, 0.827), (0.235, 0.315, 0.018), "Paper")
    mb.box((nx, ny, 0.840), (0.25, 0.33, 0.008), "Leather")
    mb.box((nx - 0.130, ny, 0.8285), (0.010, 0.33, 0.029), "Leather")
    # Paper title label and a leather retaining strap with a brass buckle.
    mb.box((nx + 0.018, ny, 0.847), (0.16, 0.060, 0.010), "Paper")
    add_text(mb, "FIELD NOTES", 0.030, (nx + 0.018, ny, 0.8535),
             "Ink", thickness=0.0, font=ec.FONT_LATO_BOLD,
             rot=(-pi / 2, 0.0, 0.0))
    mb.box((nx - 0.090, ny, 0.847), (0.036, 0.34, 0.010), "Leather")
    mb.box((nx - 0.090, ny - 0.170, 0.854), (0.050, 0.016, 0.014), "Brass")
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.box((nx + sx * 0.106, ny + sy * 0.146, 0.845),
                   (0.022, 0.022, 0.010), "Brass")

    # Loose camp map with a drawn trail, crossing and brass pin.
    mx, my = 0.88, 0.96
    mb.box((mx, my, 0.815), (0.17, 0.23, 0.008), "Paper")
    trail = [(mx - 0.055, my - 0.070, 0.8205),
             (mx - 0.035, my - 0.025, 0.8205),
             (mx - 0.010, my + 0.020, 0.8205),
             (mx + 0.025, my + 0.060, 0.8205),
             (mx + 0.050, my + 0.085, 0.8205)]
    mb.tube(trail, [0.0016] * len(trail), "Ink", n=5)
    mb.ellipsoid((mx - 0.010, my + 0.020, 0.8215), (0.006, 0.006, 0.004),
                 "Brass", n=12, m=6)
    add_text(mb, "HARTLEY CAMP", 0.018, (mx, my - 0.095, 0.8205),
             "Ink", thickness=0.0, font=ec.FONT_LATO_SEMI,
             rot=(-pi / 2, 0.0, 0.0))

    # Pencil lying on the desk between the journal and the map.
    mb.tube([(0.73, 0.65, 0.814), (0.73, 0.85, 0.814)], [0.005, 0.005],
            "Wood", n=8)
    mb.ellipsoid((0.73, 0.65, 0.814), (0.006, 0.008, 0.006), "Ink", n=8, m=5)


def build_camp_tent():
    mb = MeshBuilder()
    tent_shell(mb)
    tent_frame_and_guys(mb)
    tent_banner(mb)
    tent_interior(mb)
    obj = mb.finalize("camp_tent")
    print("EXPLORER_BUILD key=camp_tent stats=%s dims=%s" % (
        mb.stats(), tuple(round(v, 4) for v in obj.dimensions)))
    return obj


# ---------------------------------------------------------------------------
# Field camp crates - shared joinery and hardware
# ---------------------------------------------------------------------------
def crate_planks_front(mb, y, x_span, z0, z1, count, gap=0.004,
                       thickness=0.018, mat="Wood"):
    h = (z1 - z0 - gap * (count - 1)) / count
    for k in range(count):
        zc = z0 + h / 2.0 + k * (h + gap)
        mb.box((0.0, y, zc), (x_span, thickness, h), mat)


def crate_planks_side(mb, x, y_span, z0, z1, count, gap=0.004,
                      thickness=0.018, mat="Wood"):
    h = (z1 - z0 - gap * (count - 1)) / count
    for k in range(count):
        zc = z0 + h / 2.0 + k * (h + gap)
        mb.box((x, 0.0, zc), (thickness, y_span, h), mat)


def crate_posts(mb, post_x, post_y, size, z0, z1):
    zc = (z0 + z1) / 2.0
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.box((sx * post_x, sy * post_y, zc),
                   (size, size, z1 - z0), "Wood")


def crate_skids(mb, x_sep, length, height=0.045, width=0.075):
    for sx in (-1, 1):
        mb.box((sx * x_sep, 0.0, height / 2.0),
               (width, length, height), "Wood")


def add_rope_handle(mb, side, x_side, y_span, z_attach):
    for y in (-y_span, y_span):
        mb.torus((side * (x_side + 0.002), y, z_attach), 0.016, 0.0045,
                 "Brass", normal="X", major=18, minor=6)
    points = [
        (side * (x_side + 0.006), -y_span, z_attach),
        (side * (x_side + 0.032), -y_span * 0.90, z_attach - 0.030),
        (side * (x_side + 0.048), 0.0, z_attach - 0.060),
        (side * (x_side + 0.032), y_span * 0.90, z_attach - 0.030),
        (side * (x_side + 0.006), y_span, z_attach),
    ]
    mb.tube(points, [0.011, 0.012, 0.012, 0.012, 0.011], "Rope", n=8)


def add_leather_handle(mb, side, x_side, y_span, z_attach):
    for y in (-y_span, y_span):
        mb.ellipsoid((side * (x_side + 0.003), y, z_attach),
                     (0.010, 0.012, 0.012), "Brass", n=12, m=7)
    points = [
        (side * (x_side + 0.006), -y_span, z_attach),
        (side * (x_side + 0.032), -y_span * 0.90, z_attach - 0.028),
        (side * (x_side + 0.047), 0.0, z_attach - 0.052),
        (side * (x_side + 0.032), y_span * 0.90, z_attach - 0.028),
        (side * (x_side + 0.006), y_span, z_attach),
    ]
    mb.tube(points, [0.010, 0.011, 0.011, 0.011, 0.010], "Leather", n=8,
            scale_n=1.8, scale_b=0.45)


def add_brass_latch(mb, x, front_y, z):
    mb.box((x, front_y - 0.004, z), (0.060, 0.012, 0.075), "Brass")
    # A low domed catch rather than a torus avoids tangent brass faces.
    mb.ellipsoid((x, front_y - 0.012, z + 0.010), (0.016, 0.007, 0.016),
                 "Brass", n=16, m=8)


def add_brass_hinge(mb, x, back_y, z):
    mb.box((x, back_y + 0.004, z), (0.060, 0.012, 0.055), "Brass")
    mb.tube([(x - 0.024, back_y + 0.012, z),
             (x + 0.024, back_y + 0.012, z)],
            [0.006, 0.006], "Brass", n=7)


def add_brass_stud(mb, x, y, z, r=0.009):
    mb.ellipsoid((x, y, z), (r, 0.004, r), "Brass", n=12, m=6)


# ---------------------------------------------------------------------------
# Supply crate
# ---------------------------------------------------------------------------
def build_camp_crate_supply():
    mb = MeshBuilder()
    crate_skids(mb, 0.25, 0.68, height=0.045, width=0.075)
    # Floor and corner posts.
    mb.box((0.0, 0.0, 0.050), (0.74, 0.54, 0.020), "Wood")
    crate_posts(mb, 0.375, 0.265, 0.050, 0.055, 0.500)

    # Clinker-style horizontal planking, recessed 3 mm behind the stout posts.
    for y in (-0.278, 0.278):
        crate_planks_front(mb, y, 0.72, 0.062, 0.488, 5,
                           gap=0.004, thickness=0.018)
    for x in (-0.378, 0.378):
        crate_planks_side(mb, x, 0.52, 0.062, 0.488, 5,
                          gap=0.004, thickness=0.018)

    # Overhanging lid, two battens, and brass corner scuff plates.
    mb.box((0.0, 0.0, 0.510), (0.86, 0.64, 0.030), "Wood")
    for y in (-0.20, 0.20):
        mb.box((0.0, y, 0.535), (0.84, 0.055, 0.025), "Wood")
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.box((sx * 0.36, sy * 0.26, 0.526),
                   (0.065, 0.065, 0.008), "Brass")

    # Rope carry handles through brass grommets on both ends.
    for side in (-1, 1):
        add_rope_handle(mb, side, 0.387, 0.150, 0.410)

    # Front latches, back hinges and a few brass post studs.
    for x in (-0.24, 0.24):
        add_brass_latch(mb, x, -0.287, 0.455)
        add_brass_hinge(mb, x, 0.287, 0.465)
    for sx in (-1, 1):
        for z in (0.14, 0.27, 0.40):
            add_brass_stud(mb, sx * 0.375, -0.292, z)

    # Stencilled contents and owner's name.
    add_text(mb, "SUPPLIES", 0.105, (0.0, -0.291, 0.295), "Ink",
             thickness=0.005, font=ec.FONT_LATO_BOLD)
    add_text(mb, "HARTLEY", 0.055, (0.0, -0.291, 0.425), "Ink",
             thickness=0.005, font=ec.FONT_LATO_SEMI)
    mb.polygon_prism([(x * 0.55, z * 0.55) for x, z in CROC_HEAD_POINTS],
                     0.004, "EnamelGreen", origin=(0.265, -0.288, 0.150),
                     side_mat="Ink")
    mb.ellipsoid((0.265 + 0.034 * 0.55, -0.2905, 0.150 + 0.030 * 0.55),
                 (0.0045, 0.0025, 0.0045), "Ink", n=12, m=6)

    obj = mb.finalize("camp_crate_supply")
    print("EXPLORER_BUILD key=camp_crate_supply stats=%s dims=%s" % (
        mb.stats(), tuple(round(v, 4) for v in obj.dimensions)))
    return obj


# ---------------------------------------------------------------------------
# Tools crate
# ---------------------------------------------------------------------------
def build_camp_crate_tools():
    mb = MeshBuilder()
    crate_skids(mb, 0.19, 0.56, height=0.045, width=0.065)
    mb.box((0.0, 0.0, 0.050), (0.56, 0.40, 0.020), "Wood")
    crate_posts(mb, 0.295, 0.215, 0.050, 0.055, 0.400)

    for y in (-0.228, 0.228):
        crate_planks_front(mb, y, 0.56, 0.062, 0.388, 4,
                           gap=0.004, thickness=0.018)
    for x in (-0.308, 0.308):
        crate_planks_side(mb, x, 0.40, 0.062, 0.388, 4,
                          gap=0.004, thickness=0.018)

    # Smaller lid with two battens; brass corner protectors and back hinges.
    mb.box((0.0, 0.0, 0.410), (0.68, 0.52, 0.030), "Wood")
    for y in (-0.16, 0.16):
        mb.box((0.0, y, 0.432), (0.66, 0.045, 0.022), "Wood")
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.box((sx * 0.285, sy * 0.205, 0.426),
                   (0.055, 0.055, 0.008), "Brass")
    for side in (-1, 1):
        add_leather_handle(mb, side, 0.317, 0.125, 0.325)
    for x in (-0.17, 0.17):
        add_brass_latch(mb, x, -0.237, 0.355)
        add_brass_hinge(mb, x, 0.237, 0.365)
    for sx in (-1, 1):
        for z in (0.13, 0.25, 0.36):
            add_brass_stud(mb, sx * 0.295, -0.242, z)

    add_text(mb, "TOOLS", 0.090, (0.0, -0.241, 0.235), "Ink",
             thickness=0.005, font=ec.FONT_LATO_BOLD)
    add_text(mb, "HARTLEY", 0.048, (0.0, -0.241, 0.335), "Ink",
             thickness=0.005, font=ec.FONT_LATO_SEMI)
    mb.polygon_prism([(x * 0.46, z * 0.46) for x, z in CROC_HEAD_POINTS],
                     0.004, "EnamelGreen", origin=(0.215, -0.238, 0.125),
                     side_mat="Ink")
    mb.ellipsoid((0.215 + 0.034 * 0.46, -0.2405, 0.125 + 0.030 * 0.46),
                 (0.0040, 0.0025, 0.0040), "Ink", n=12, m=6)

    obj = mb.finalize("camp_crate_tools")
    print("EXPLORER_BUILD key=camp_crate_tools stats=%s dims=%s" % (
        mb.stats(), tuple(round(v, 4) for v in obj.dimensions)))
    return obj

# ---------------------------------------------------------------------------
# Specimen crate contents
# ---------------------------------------------------------------------------
SPECIMEN_JAR_Y = -0.05


def add_specimen_jar(mb, x, label, kind):
    y = SPECIMEN_JAR_Y
    r = 0.048
    # Glass jar, brass screw lid, and a paper label on the front.
    mb.tube([(x, y, 0.118), (x, y, 0.290)], [r, r], "Glass", n=18)
    # A brass-rimmed glass lid lets the jar read as a live observation vessel:
    # the animal or cutting can be seen from above without lifting the lid.
    mb.torus((x, y, 0.291), 0.047, 0.004, "Brass", normal="Z",
             major=18, minor=6)
    mb.ellipsoid((x, y, 0.296), (0.012, 0.012, 0.006), "Brass",
                 n=14, m=7)
    mb.torus((x, y, 0.123), 0.046, 0.003, "Brass", normal="Z",
             major=18, minor=5)
    label_front = y - r - 0.003
    mb.box((x, y - r - 0.001, 0.210), (0.080, 0.004, 0.050), "Paper")
    label_size = {"LEAF": 0.017, "BEETLE": 0.014, "TADPOLE": 0.013}[label]
    # Tiny labels use flat geometry: at this scale extruded text would create
    # near-coincident side walls inside the glyph contours.
    add_text(mb, label, label_size, (x, label_front - 0.0015, 0.210),
             "Ink", thickness=0.0, font=ec.FONT_LATO_SEMI)

    if kind == "leaf":
        # A leafy cutting standing in the jar.
        mb.tube([(x, y + 0.012, 0.121), (x + 0.004, y + 0.004, 0.180),
                 (x + 0.008, y, 0.245)],
                [0.0034, 0.0030, 0.0025], "Wood", n=6)
        mb.ellipsoid((x + 0.010, y, 0.252), (0.019, 0.004, 0.028),
                     "FrogSkin", n=14, m=8)
        mb.ellipsoid((x - 0.006, y, 0.232), (0.012, 0.003, 0.018),
                     "FrogSkin", n=12, m=6)
        # A leaf laid near the top catches the light when viewed from above.
        mb.ellipsoid((x + 0.004, y, 0.275), (0.019, 0.028, 0.003),
                     "FrogSkin", n=14, m=7)
    elif kind == "beetle":
        # A bronze ground beetle climbing a twig, visible above the label.
        mb.tube([(x, y + 0.012, 0.121), (x + 0.002, y + 0.005, 0.190),
                 (x + 0.004, y, 0.262)],
                [0.0040, 0.0035, 0.0030], "Wood", n=6)
        mb.ellipsoid((x + 0.006, y, 0.271), (0.016, 0.010, 0.012),
                     "Mouth", n=14, m=8)
        mb.ellipsoid((x + 0.022, y, 0.271), (0.008, 0.007, 0.007),
                     "Ink", n=12, m=6)
        for side in (-1, 1):
            for zz in (0.266, 0.274):
                mb.tube([(x + 0.006 + side * 0.010, y, 0.271),
                         (x + 0.006 + side * 0.026, y + 0.010, zz - 0.004)],
                        [0.0016, 0.0010], "Ink", n=4)
    else:
        # Tadpole alongside a waterweed stem, with a long tapering tail.
        mb.tube([(x, y + 0.012, 0.121), (x - 0.004, y + 0.005, 0.180),
                 (x - 0.005, y, 0.240)],
                [0.0025, 0.0020, 0.0018], "FrogSkin", n=5)
        mb.ellipsoid((x + 0.005, y, 0.236), (0.014, 0.003, 0.022),
                     "FrogSkin", n=12, m=6)
        # A horizontal leaf near the top keeps the tadpole visible from above.
        mb.ellipsoid((x + 0.006, y, 0.264), (0.018, 0.026, 0.003),
                     "FrogSkin", n=14, m=7)
        mb.ellipsoid((x - 0.010, y, 0.271), (0.016, 0.010, 0.010),
                     "Ink", n=14, m=8)
        mb.tube([(x - 0.023, y, 0.273), (x - 0.039, y + 0.008, 0.281)],
                [0.0060, 0.0012], "Ink", n=6)


def add_binoculars(mb, cx, cy, cz):
    # Compact 8x field glasses lying on the straw, objective end to the front.
    for side in (-1, 1):
        x = cx + side * 0.034
        mb.tube([(x, cy - 0.060, cz), (x, cy + 0.060, cz)],
                [0.032, 0.032], "Rubber", n=18)
        mb.tube([(x, cy - 0.074, cz), (x, cy - 0.060, cz)],
                [0.036, 0.036], "Brass", n=18)
        mb.ellipsoid((x, cy - 0.077, cz), (0.028, 0.003, 0.028),
                     "Glass", n=18, m=8)
        mb.tube([(x, cy + 0.060, cz), (x, cy + 0.078, cz)],
                [0.020, 0.017], "Brass", n=14)
        mb.ellipsoid((x, cy + 0.079, cz), (0.012, 0.003, 0.012),
                     "Glass", n=14, m=6)
    mb.box((cx, cy, cz + 0.020), (0.040, 0.050, 0.022), "Rubber")
    mb.tube([(cx, cy, cz + 0.030), (cx, cy, cz + 0.052)],
            [0.014, 0.014], "Brass", n=12)


def add_tree_frog(mb, ox, oy, oz):
    """A small live green tree frog, perched on the crate rim."""
    # Body sits on the rim; head, eyes and folded limbs build up from there.
    mb.ellipsoid((ox, oy, oz + 0.031), (0.040, 0.032, 0.032),
                 "FrogSkin", n=22, m=12)
    mb.ellipsoid((ox, oy - 0.036, oz + 0.043), (0.032, 0.025, 0.027),
                 "FrogSkin", n=20, m=10)
    for side in (-1, 1):
        mb.ellipsoid((ox + side * 0.022, oy - 0.043, oz + 0.066),
                     (0.012, 0.010, 0.013), "FrogEye", n=16, m=8)
        mb.ellipsoid((ox + side * 0.023, oy - 0.052, oz + 0.068),
                     (0.0045, 0.0035, 0.0055), "Ink", n=12, m=6)
        mb.ellipsoid((ox + side * 0.008, oy - 0.060, oz + 0.052),
                     (0.0025, 0.0020, 0.0025), "Ink", n=8, m=5)
        # Folded front and hind legs with broad climbing pads.
        mb.tube([(ox + side * 0.028, oy - 0.005, oz + 0.032),
                 (ox + side * 0.048, oy - 0.018, oz + 0.015),
                 (ox + side * 0.052, oy - 0.010, oz + 0.004)],
                [0.008, 0.006, 0.0045], "FrogSkin", n=8)
        mb.ellipsoid((ox + side * 0.052, oy - 0.012, oz + 0.002),
                     (0.009, 0.012, 0.004), "FrogBelly", n=12, m=6)
        mb.tube([(ox + side * 0.020, oy + 0.018, oz + 0.026),
                 (ox + side * 0.048, oy + 0.014, oz + 0.012),
                 (ox + side * 0.038, oy - 0.004, oz + 0.004)],
                [0.012, 0.008, 0.005], "FrogSkin", n=8)
        mb.ellipsoid((ox + side * 0.038, oy - 0.006, oz + 0.002),
                     (0.011, 0.015, 0.004), "FrogBelly", n=12, m=6)


# ---------------------------------------------------------------------------
# Specimen crate
# ---------------------------------------------------------------------------
def build_camp_crate_specimens():
    mb = MeshBuilder()
    crate_skids(mb, 0.23, 0.66, height=0.045, width=0.075)
    mb.box((0.0, 0.0, 0.050), (0.72, 0.52, 0.020), "Wood")
    crate_posts(mb, 0.365, 0.265, 0.050, 0.055, 0.360)

    # Open-topped specimen crate: three slats per side, wide enough to read
    # as a slatted field box and let the specimens show through from above.
    for y in (-0.278, 0.278):
        crate_planks_front(mb, y, 0.72, 0.062, 0.345, 3,
                           gap=0.012, thickness=0.018)
    for x in (-0.378, 0.378):
        crate_planks_side(mb, x, 0.52, 0.062, 0.345, 3,
                          gap=0.012, thickness=0.018)

    # Top rails frame the open mouth and give the frog a perch.
    mb.box((0.0, -0.285, 0.350), (0.74, 0.020, 0.030), "Wood")
    mb.box((0.0, 0.285, 0.350), (0.74, 0.020, 0.030), "Wood")
    for side in (-1, 1):
        mb.box((side * 0.383, 0.0, 0.350), (0.020, 0.56, 0.030), "Wood")

    # Rope carry handles, brass studs, and stencilled contents.
    for side in (-1, 1):
        add_rope_handle(mb, side, 0.387, 0.130, 0.295)
    for sx in (-1, 1):
        for z in (0.12, 0.23, 0.33):
            add_brass_stud(mb, sx * 0.365, -0.292, z)
    add_text(mb, "SPECIMENS", 0.055, (0.0, -0.291, 0.300), "Ink",
             thickness=0.005, font=ec.FONT_LATO_BOLD)
    add_text(mb, "HARTLEY", 0.038, (0.0, -0.291, 0.105), "Ink",
             thickness=0.005, font=ec.FONT_LATO_SEMI)

    # Straw bed.  Loose stalks keep the surface from reading as a flat slab.
    mb.box((0.0, 0.0, 0.089), (0.62, 0.42, 0.062), "Straw")
    rng = random.Random(17)
    for _ in range(16):
        x = rng.uniform(-0.29, 0.29)
        y = rng.uniform(-0.19, 0.19)
        ang = rng.uniform(0.0, tau)
        length = rng.uniform(0.07, 0.16)
        dx, dy = cos(ang) * length, sin(ang) * length
        mb.tube([(x, y, 0.1230),
                 (x + dx * 0.50, y + dy * 0.50, 0.1245),
                 (x + dx, y + dy, 0.1230)],
                [0.0022, 0.0026, 0.0020], "Straw", n=5)

    # Observation jars (temporary catch-and-release vessels).
    add_specimen_jar(mb, -0.20, "LEAF", "leaf")
    add_specimen_jar(mb, -0.04, "BEETLE", "beetle")
    add_specimen_jar(mb, 0.12, "TADPOLE", "tadpole")

    # Field glasses and the open illustrated journal.
    add_binoculars(mb, 0.21, 0.14, 0.150)
    nx, ny = -0.17, 0.13
    mb.box((nx, ny, 0.1245), (0.27, 0.18, 0.011), "Leather")
    zpage = 0.1315
    w, h = 0.24, 0.16
    page = [
        Vector((nx - w / 2, ny - h / 2, zpage)),
        Vector((nx + w / 2, ny - h / 2, zpage)),
        Vector((nx + w / 2, ny + h / 2, zpage)),
        Vector((nx - w / 2, ny + h / 2, zpage)),
    ]
    mb.add_faces(page, [(0, 1, 2, 3)], "NotebookPage", smooth=False,
                 uvs=[[(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]])
    # Pencil lying beside the journal.
    mb.tube([(-0.02, 0.20, 0.122), (-0.02, 0.05, 0.122)],
            [0.005, 0.005], "Wood", n=8)
    mb.ellipsoid((-0.02, 0.20, 0.122), (0.005, 0.006, 0.005),
                 "Ink", n=8, m=5)
    add_tree_frog(mb, 0.28, -0.285, 0.365)

    obj = mb.finalize("camp_crate_specimens")
    print("EXPLORER_BUILD key=camp_crate_specimens stats=%s dims=%s" % (
        mb.stats(), tuple(round(v, 4) for v in obj.dimensions)))
    return obj


# ---------------------------------------------------------------------------
# Entry point (camp builders are added below in later passes)
# ---------------------------------------------------------------------------
def main():
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    key = args[-1] if args else "stefan_hartley"
    ec.reset_scene()
    builders = {
        "stefan_hartley": build_stefan,
        "camp_tent": build_camp_tent,
        "camp_crate_supply": build_camp_crate_supply,
        "camp_crate_tools": build_camp_crate_tools,
        "camp_crate_specimens": build_camp_crate_specimens,
    }
    if key not in builders:
        raise SystemExit("explorer camp key not found: %s" % key)
    obj = builders[key]()
    ec.export_asset(key, obj)


if __name__ == "__main__":
    main()
