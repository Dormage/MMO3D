"""Build the sawmill yard asset family.

Assets produced (all in the ``sawmill`` family):

* ``sawmill`` - open timber shed, saw table, log carriage and animated
  blade/flywheel rotor.
* ``woodcutter_skinny`` / ``woodcutter_fat`` - grounded static characters.
* ``sawmill_logs_raw`` - stacked decorative raw logs.
* ``sawmill_logs_cut`` - finished sawn timbers plus short cut log rounds.
* ``sawmill_wood_chips`` - a small sawdust patch with scattered chips.
* ``sawmill_leftovers`` - slab/offcut pile with sawdust.
* ``sawmill_yard`` - assembled display/backdrop scene with earth base.

The moving saw blade/flywheel and the log carriage are separate objects in a
single multi-slot action named ``Mechanism``.  Workers are static working
poses.  No game scripts, scenes, rosters or configuration are changed.
"""

import random
import sys
from math import cos, pi, radians, sin, sqrt
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
from mathutils import Euler, Matrix, Vector

import sawmill_common as sc
from sawmill_common import MeshBuilder
import sawmill_people as people

# ---------------------------------------------------------------------------
# Shared layout constants
# ---------------------------------------------------------------------------
BASE_TOP = 0.14
YARD_Z = BASE_TOP - 0.003
LOG_Y = -0.35
LOG_Z = 1.18
LOG_R = 0.21
LOG_LEN = 2.40
BLADE_Y = -0.25
BLADE_Z = 1.50
BLADE_R = 0.50
RAIL_Y_F = -0.63
RAIL_Y_B = -0.07
RAIL_TOP = 0.925
CARRIAGE_ORIGIN = (0.0, LOG_Y, LOG_Z)
ROTOR_ORIGIN = (0.0, BLADE_Y, BLADE_Z)


# ---------------------------------------------------------------------------
# Geometry helpers
# ---------------------------------------------------------------------------
def add_beam(mb, a, b, width, height, mat="Wood", caps=False):
    a = Vector(a)
    b = Vector(b)
    d = b - a
    length = d.length
    if length < 1e-6:
        return
    rot = d.to_track_quat("Z", "Y").to_matrix()
    mb.box((a + b) * 0.5, (width, height, length), mat, rot=rot)
    if caps:
        for sign in (-1, 1):
            c = (a + b) * 0.5 + d.normalized() * sign * (length * 0.5 - 0.002)
            mb.box(c, (width * 0.94, height * 0.94, 0.012), "CutWood", rot=rot)


def add_roof_box(mb, center, size, x_axis, y_axis, mat="Roof"):
    x = Vector(x_axis).normalized()
    y = Vector(y_axis).normalized()
    z = x.cross(y).normalized()
    rot = Matrix((x, y, z)).transposed()
    mb.box(center, size, mat, rot=rot)
    return rot


def add_log(mb, a, b, r0, r1=None, bark="Bark", cut="CutWood", n=18,
            cut_scale=0.86):
    """A closed log along an arbitrary line with proud end-grain discs."""
    a = Vector(a)
    b = Vector(b)
    if r1 is None:
        r1 = r0
    axis = (b - a).normalized()
    mb.tube([a, b], [r0, r1], bark, n=n)
    for end, radius, outward in ((a, r0, -axis), (b, r1, axis)):
        rc = max(0.01, radius * cut_scale)
        mb.tube([end - outward * 0.002, end + outward * 0.004], [rc, rc],
                cut, n=n)


def add_timber(mb, a, b, width, height, mat="Wood", cap_mat="CutWood",
               caps=True, cap_scale=0.94):
    """A rectangular timber/plank with proud end-grain caps."""
    a = Vector(a)
    b = Vector(b)
    d = b - a
    length = d.length
    rot = d.to_track_quat("Z", "Y").to_matrix()
    mb.box((a + b) * 0.5, (width, height, length), mat, rot=rot)
    if caps:
        for sign in (-1, 1):
            c = (a + b) * 0.5 + d.normalized() * sign * (length * 0.5 - 0.002)
            mb.box(c, (width * cap_scale, height * cap_scale, 0.014),
                   cap_mat, rot=rot)


def add_sawdust_pad(mb, center, rx, ry, height, mat="Sawdust", top_scale=0.82):
    cx, cy, z0 = center
    rows = [
        (cx, cy, z0, rx, ry),
        (cx, cy, z0 + height * 0.55, rx * 0.92, ry * 0.92),
        (cx, cy, z0 + height, rx * top_scale, ry * top_scale),
    ]
    mb.loft(rows, mat, n=28)


def add_sawdust_mound(mb, center, rx, ry, height, mat="Sawdust"):
    cx, cy, z0 = center
    rows = [
        (cx, cy, z0, rx, ry),
        (cx, cy, z0 + height * 0.35, rx * 0.86, ry * 0.86),
        (cx, cy, z0 + height * 0.72, rx * 0.58, ry * 0.58),
        (cx, cy, z0 + height, rx * 0.26, ry * 0.26),
    ]
    mb.loft(rows, mat, n=24)


def add_chip(mb, center, sx, sy, yaw, tilt, mat="CutWood", thickness=0.008,
             roll=0.0):
    """A thin irregular wood flake rather than a little rectangular block."""
    outline = [(-0.50, 0.16), (-0.34, 0.50), (0.28, 0.46),
               (0.50, 0.02), (0.20, -0.50), (-0.38, -0.36)]
    pts = [(x * sx, z * sy) for x, z in outline]
    rot = (Matrix.Rotation(yaw, 3, "Z") @ Matrix.Rotation(roll, 3, "Y")
           @ Matrix.Rotation(pi * 0.5 + tilt, 3, "X"))
    mb.polygon_prism(pts, thickness, mat, origin=center, rot=rot)


def add_irregular_patch(mb, center, rx, ry, thickness, mat="Sawdust",
                        seed=0, side_mat=None):
    """A soft-edged sawdust patch with an irregular outline."""
    rng = random.Random(seed)
    pts = []
    n = 20
    phase1 = rng.random() * 6.283
    phase2 = rng.random() * 6.283
    for i in range(n):
        a = 2.0 * pi * i / n
        rr = (1.0 + 0.075 * cos(3.0 * a + phase1) +
              0.045 * cos(5.0 * a + phase2) + rng.uniform(-0.025, 0.025))
        pts.append((cos(a) * rx * rr, sin(a) * ry * rr))
    rot = Matrix.Rotation(pi * 0.5, 3, "X")
    origin = (center[0], center[1], center[2] + thickness * 0.5)
    mb.polygon_prism([(x, -y) for (x, y) in pts], thickness, mat,
                     origin=origin, rot=rot, side_mat=side_mat or mat)


def scatter_chips(mb, seed, center, radius_x, radius_y, count, base_top,
                  scale=1.0, mats=("CutWood", "CutWood", "Wood", "Bark")):
    """Scatter non-overlapping flakes so no coplanar faces can z-fight."""
    rng = random.Random(seed)
    placed = []
    for i in range(count):
        for attempt in range(28):
            ang = rng.random() * pi * 2.0
            rr = sqrt(rng.random())
            x = center[0] + cos(ang) * rr * radius_x
            y = center[1] + sin(ang) * rr * radius_y
            sx = rng.uniform(0.045, 0.140) * scale
            sy = rng.uniform(0.015, 0.042) * scale
            rb = 0.56 * sqrt(sx * sx + sy * sy)
            if any((x - px) ** 2 + (y - py) ** 2 < (rb + prb + 0.004) ** 2
                   for px, py, prb in placed):
                continue
            break
        else:
            continue
        th = rng.uniform(0.006, 0.010) * scale
        embed = rng.uniform(0.002, 0.004) * scale
        z = base_top + th * 0.5 - embed
        add_chip(mb, (x, y, z), sx, sy, rng.random() * pi,
                 rng.uniform(-0.18, 0.18), rng.choice(mats), th,
                 roll=rng.uniform(-0.22, 0.22))
        placed.append((x, y, rb))
    return placed


def add_barrel(mb, center, radius=0.25, height=0.70, mat="Wood"):
    cx, cy, z0 = center
    rows = [
        (cx, cy, z0, radius * 0.82, radius * 0.82),
        (cx, cy, z0 + height * 0.18, radius * 0.94, radius * 0.94),
        (cx, cy, z0 + height * 0.50, radius, radius),
        (cx, cy, z0 + height * 0.82, radius * 0.94, radius * 0.94),
        (cx, cy, z0 + height, radius * 0.82, radius * 0.82),
    ]
    mb.loft(rows, mat, n=20)
    # Iron hoops and a dark top lid.
    for zz, rr in ((z0 + 0.11, radius * 0.88), (z0 + height * 0.45, radius * 0.99),
                   (z0 + height * 0.78, radius * 0.95)):
        sc.add_band(mb, (cx, cy, zz), (0, 0, 1), rr, rr, 0.042, 0.012,
                    "Iron", seg=26)


def add_sack(mb, center, rx, ry, rz, mat="Canvas"):
    """A soft tied sack: flat bottom, lumpy body and a small tied neck."""
    cx, cy, cz = center
    z0 = cz - rz
    h = rz * 2.0
    rows = [
        (cx, cy, z0, rx * 0.80, ry * 0.80),
        (cx, cy, z0 + h * 0.28, rx * 1.00, ry * 1.00),
        (cx, cy, z0 + h * 0.62, rx * 0.96, ry * 0.96),
        (cx, cy, z0 + h * 0.84, rx * 0.62, ry * 0.62),
        (cx, cy, z0 + h * 0.97, rx * 0.30, ry * 0.30),
    ]
    mb.loft(rows, mat, n=22)
    sc.add_band(mb, (cx, cy, z0 + h * 0.83), (0, 0, 1),
                rx * 0.61, ry * 0.61, 0.032, 0.012, "Leather", seg=20)
    # The little gathered ears at the tied mouth.
    mb.ellipsoid((cx - rx * 0.16, cy, z0 + h * 0.94),
                 (rx * 0.22, ry * 0.20, rz * 0.22), mat, n=14, m=8)
    mb.ellipsoid((cx + rx * 0.20, cy + ry * 0.04, z0 + h * 0.92),
                 (rx * 0.16, ry * 0.18, rz * 0.18), mat, n=14, m=8)


def add_crate(mb, center, w, d, h, mat="Wood"):
    """A simple slatted wooden crate with a proud lid."""
    cx, cy, cz = center
    mb.box((cx, cy, cz), (w, d, h), mat)
    # Corner posts, proud of the body so there is no coplanar face.
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.box((cx + sx * (w * 0.5 - 0.045 + 0.006),
                    cy + sy * (d * 0.5 - 0.045 + 0.006), cz),
                   (0.090, 0.090, h + 0.01), mat)
    # Top and bottom rails on front/back faces.
    for sy in (-1, 1):
        for sz in (-1, 1):
            mb.box((cx, cy + sy * (d * 0.5 + 0.012),
                    cz + sz * (h * 0.5 - 0.055)),
                   (w + 0.02, 0.045, 0.070), mat)
    # Proud lid.
    mb.box((cx, cy, cz + h * 0.5 + 0.016), (w + 0.025, d + 0.025, 0.032), mat)
    # Iron nail heads at the four lid corners.
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.ellipsoid((cx + sx * (w * 0.5 - 0.055),
                          cy + sy * (d * 0.5 - 0.055),
                          cz + h * 0.5 + 0.035),
                         (0.018, 0.018, 0.012), "Iron", n=10, m=6)


def add_axe(mb, x, y, z, handle_mat="Wood", head_mat="Iron", length=0.68):
    """A wall-hung felling axe: vertical handle, head at the top."""
    mb.tube([(x, y, z - length * 0.5), (x, y, z + length * 0.5)],
            [0.022, 0.026], handle_mat, n=10)
    mb.box((x + 0.095, y - 0.012, z + length * 0.44),
           (0.22, 0.055, 0.12), head_mat, rot=Euler((0.0, 0.0, 0.0), "XYZ"))
    # Raised bit / cutting edge.
    mb.box((x + 0.205, y - 0.012, z + length * 0.44),
           (0.035, 0.040, 0.15), head_mat, rot=Euler((0.0, 0.0, 0.0), "XYZ"))


def add_cant_hook(mb, foot, top, mat_handle="Wood", mat_hook="Iron"):
    foot = Vector(foot)
    top = Vector(top)
    mb.tube([foot, top], [0.030, 0.024], mat_handle, n=10)
    # A hooked steel head that hangs around the side of a log.
    p0 = top
    p1 = top + Vector((0.10, -0.02, 0.05))
    p2 = top + Vector((0.17, -0.02, -0.03))
    p3 = top + Vector((0.15, -0.02, -0.12))
    mb.tube([p0, p1, p2, p3], [0.024, 0.022, 0.018, 0.012], mat_hook, n=9)


# ---------------------------------------------------------------------------
# Sawmill
# ---------------------------------------------------------------------------
def build_sawmill(animate=True):
    static = MeshBuilder()
    rotor = MeshBuilder()
    carriage = MeshBuilder()

    # ---- raised shed floor -------------------------------------------------
    for i in range(10):
        y = 0.19 + i * 0.285
        static.box((0.0, y, 0.11), (4.52, 0.267, 0.06), "Wood")
    # Longitudinal floor stringers tie every board into the shed frame.
    for x in (-1.85, 1.85):
        static.box((x, 1.50, 0.060), (0.14, 2.92, 0.080), "Wood")

    # ---- heavy timber posts and footings ----------------------------------
    for x in (-2.30, 2.30):
        for y in (0.55, 2.95):
            static.box((x, y, 1.355), (0.19, 0.19, 2.70), "Wood")
            static.box((x, y, 0.075), (0.35, 0.35, 0.15), "Stone")
    # Wall top plates and side plates.
    for y in (0.55, 2.95):
        static.box((0.0, y, 2.77), (4.86, 0.20, 0.16), "Wood")
    for x in (-2.30, 2.30):
        static.box((x, 1.75, 2.77), (0.18, 2.40, 0.16), "Wood")

    # Corner knee braces.
    for x in (-2.30, 2.30):
        for y in (0.55, 2.95):
            inward = -0.62 if x > 0 else 0.62
            add_beam(static, (x, y, 2.08), (x + inward, y, 2.58),
                     0.095, 0.095, "Wood")

    # ---- back wall: vertical boards with girts ----------------------------
    for i in range(15):
        x = -2.24 + i * 0.32
        static.box((x, 2.925, 1.30), (0.300, 0.050, 2.30), "Wood")
    for z in (0.48, 1.28, 2.18):
        static.box((0.0, 2.880, z), (4.58, 0.085, 0.12), "Wood")

    # ---- half-height side walls, open to the front -------------------------
    for side in (-1, 1):
        for i in range(7):
            y = 1.25 + i * 0.255
            static.box((side * 2.335, y, 0.86), (0.046, 0.238, 1.42), "Wood")
        static.box((side * 2.335, 2.15, 1.55), (0.060, 1.86, 0.10), "Wood")

    # ---- roof shell --------------------------------------------------------
    # Ridge at y=1.40, front eave y=-0.55, back eave y=3.35.  Both slopes drop
    # by 0.66 m over a 1.95 m run.
    front_axis = Vector((0.0, -1.95, -0.66)).normalized()
    back_axis = Vector((0.0, 1.95, -0.66)).normalized()
    roof_center_z = 3.25
    add_roof_box(static, (0.0, 0.425, roof_center_z),
                 (5.62, 2.061, 0.10), (-1, 0, 0), front_axis, "Roof")
    add_roof_box(static, (0.0, 2.375, roof_center_z),
                 (5.62, 2.061, 0.10), (1, 0, 0), back_axis, "Roof")
    static.box((0.0, 1.40, 3.63), (5.72, 0.18, 0.10), "Wood")
    # Eave fascias.
    for y in (-0.55, 3.35):
        static.box((0.0, y, 2.90), (5.72, 0.10, 0.15), "Wood")
    # Rafters under both roof slopes.
    for x in (-2.25, -1.15, 0.0, 1.15, 2.25):
        nf = Vector((-1, 0, 0)).cross(front_axis).normalized()
        nb = Vector((1, 0, 0)).cross(back_axis).normalized()
        cf = Vector((x, 0.425, roof_center_z)) + nf * (-0.095)
        cb = Vector((x, 2.375, roof_center_z)) + nb * (-0.095)
        add_roof_box(static, cf, (0.085, 1.92, 0.14), (-1, 0, 0), front_axis, "Wood")
        add_roof_box(static, cb, (0.085, 1.92, 0.14), (1, 0, 0), back_axis, "Wood")

    # ---- saw table ---------------------------------------------------------
    # Split top leaves a slot for the blade at y=-0.25.
    static.box((0.0, -0.625, 0.840), (2.90, 0.65, 0.09), "Wood")
    static.box((0.0, 0.000, 0.840), (2.90, 0.40, 0.09), "Wood")
    # Top frame / apron.
    for y in (-0.90, 0.13):
        static.box((0.0, y, 0.735), (2.80, 0.12, 0.17), "Wood")
    for x in (-1.25, 1.25):
        for y in (-0.82, 0.08):
            static.box((x, y, 0.420), (0.17, 0.17, 0.84), "Wood")
        static.box((x, -0.38, 0.735), (0.15, 1.02, 0.17), "Wood")
    # Lower shelf which also ties the table to its legs.
    static.box((0.0, -0.35, 0.290), (2.60, 1.00, 0.06), "Wood")
    # Iron feed rails.
    for y in (RAIL_Y_F, RAIL_Y_B):
        static.box((0.0, y, 0.900), (4.08, 0.080, 0.050), "Iron")
    # Small rail stops at both ends.
    for x in (-2.00, 2.00):
        for y in (RAIL_Y_F, RAIL_Y_B):
            static.box((x, y, 0.950), (0.075, 0.095, 0.060), "Rust")

    # Arbor pillow block, carried off the table top.
    static.box((0.0, 0.22, 1.500), (0.27, 0.17, 0.27), "Iron")
    static.box((0.0, 0.22, 1.190), (0.19, 0.12, 0.62), "Iron")
    static.box((0.0, 0.22, 0.920), (0.28, 0.20, 0.10), "Iron")

    # ---- under-table billets ----------------------------------------------
    for i in range(3):
        add_log(static, (-0.68, -0.55 + i * 0.245, 0.420),
                (0.68, -0.55 + i * 0.245, 0.420), 0.100, 0.095, n=14)

    # ---- sawdust and chips on the table -----------------------------------
    add_sawdust_pad(static, (0.0, -0.25, 0.885), 0.55, 0.32, 0.035, top_scale=0.90)

    # ---- shed dressing -----------------------------------------------------
    add_barrel(static, (-1.80, 2.64, 0.137), radius=0.255, height=0.72)
    add_crate(static, (1.52, 2.52, 0.387), 0.68, 0.58, 0.50)
    add_crate(static, (1.62, 2.48, 0.849), 0.42, 0.40, 0.36)
    # A long cant hook leaning on the front-left post.
    add_cant_hook(static, (-2.58, -0.08, 0.015), (-2.34, 0.46, 1.70))

    # ------------------------------------------------------------------
    # Rotor: blade, arbor, flywheel and pulley all move together.
    # Final object origin is the blade hub; the whole rotor spins about Y.
    # ------------------------------------------------------------------
    # Blade disc, centred on (0, -0.25, 1.50).
    rotor.tube([(0.0, BLADE_Y - 0.020, BLADE_Z), (0.0, BLADE_Y + 0.020, BLADE_Z)],
               [BLADE_R, BLADE_R], "Steel", n=44)
    # Teeth, each box oriented radially.
    yaxis = Vector((0, 1, 0))
    for i in range(30):
        ang = 2.0 * pi * i / 30.0
        radial = Vector((cos(ang), 0.0, sin(ang)))
        tangent = Vector((-sin(ang), 0.0, cos(ang)))
        rot = Matrix((radial, yaxis, tangent)).transposed()
        center = Vector((0.0, BLADE_Y, BLADE_Z)) + radial * (BLADE_R + 0.020)
        rotor.box(center, (0.072, 0.050, 0.040), "Steel", rot=rot)
    # Blade hub and arbor.
    rotor.tube([(0.0, BLADE_Y - 0.055, BLADE_Z), (0.0, BLADE_Y + 0.055, BLADE_Z)],
               [0.105, 0.105], "Iron", n=20)
    rotor.tube([(0.0, BLADE_Y - 0.25, BLADE_Z), (0.0, BLADE_Y + 0.56, BLADE_Z)],
               [0.045, 0.045], "Iron", n=14)
    # Flywheel behind the blade at world y=0.02.
    fy = 0.02
    rotor.torus((0.0, fy, BLADE_Z), 0.560, 0.040, "Iron", normal="Y",
                major=30, minor=8)
    for i in range(6):
        ang = 2.0 * pi * i / 6.0
        rotor.tube([(cos(ang) * 0.09, fy, BLADE_Z + sin(ang) * 0.09),
                    (cos(ang) * 0.525, fy, BLADE_Z + sin(ang) * 0.525)],
                   [0.026, 0.024], "Iron", n=9)
    rotor.tube([(0.0, fy - 0.045, BLADE_Z), (0.0, fy + 0.045, BLADE_Z)],
               [0.115, 0.115], "Iron", n=20)

    # ------------------------------------------------------------------
    # Carriage: deck, wheels, clamps and the log being sawn.
    # ------------------------------------------------------------------
    # Deck frame.
    for y in (RAIL_Y_F + 0.03, RAIL_Y_B - 0.03):
        carriage.box((0.0, y, 0.865), (2.82, 0.12, 0.09), "Wood")
    for x in (-1.20, 0.0, 1.20):
        carriage.box((x, LOG_Y, 0.930), (0.14, 0.92, 0.08), "Wood")
    # Wheels riding on the static rails.
    for x in (-1.05, 1.05):
        for y in (RAIL_Y_F, RAIL_Y_B):
            carriage.tube([(x, y - 0.035, RAIL_TOP + 0.060),
                           (x, y + 0.035, RAIL_TOP + 0.060)],
                          [0.060, 0.060], "Iron", n=18)
            carriage.tube([(x, y - 0.045, RAIL_TOP + 0.060),
                           (x, y + 0.045, RAIL_TOP + 0.060)],
                          [0.022, 0.022], "Steel", n=10)
            # Timber wheel block joins the wheel to the deck frame.
            carriage.box((x, y, 0.955), (0.10, 0.18, 0.10), "Wood")
    # Two simple iron log dogs.
    for x in (-0.72, 0.72):
        carriage.tube([(x, -0.57, 0.965), (x, -0.57, 1.320),
                       (x, -0.44, 1.370)], [0.020, 0.020, 0.014], "Iron", n=8)
    # The log being cut.
    add_log(carriage, (-LOG_LEN * 0.5, LOG_Y, LOG_Z),
            (LOG_LEN * 0.5, LOG_Y, LOG_Z), LOG_R, LOG_R * 0.97, n=18)

    # ---- finalise objects --------------------------------------------------
    static_obj = static.finalize("sawmill", ground=False)
    rotor_obj = rotor.finalize("sawmill rotor", ground=False)
    carriage_obj = carriage.finalize("sawmill carriage", ground=False)
    sc.set_origin(rotor_obj, ROTOR_ORIGIN)
    sc.set_origin(carriage_obj, CARRIAGE_ORIGIN)

    root = sc.make_root("sawmill", [static_obj, rotor_obj, carriage_obj])
    root["asset_key"] = "sawmill"

    if animate:
        action = sc.create_mechanism_action(
            "Mechanism", [(rotor_obj, "Rotor"), (carriage_obj, "Carriage")],
            frame_start=0, frame_end=60, fps=30)
        scene = bpy.context.scene
        # Rotor: two full turns over two seconds; last frame matches frame 1.
        rotor_obj.rotation_mode = "XYZ"
        for frame, angle in ((0, 0.0), (60, 4.0 * pi)):
            scene.frame_set(frame)
            rotor_obj.rotation_euler = (0.0, angle, 0.0)
            rotor_obj.keyframe_insert("rotation_euler", frame=frame)
        # Carriage: starts centred under the workers, feeds 0.20 m and returns.
        base_loc = Vector(carriage_obj.location)
        for frame, dx in ((0, 0.0), (30, 0.20), (60, 0.0)):
            scene.frame_set(frame)
            carriage_obj.location = (base_loc.x + dx, base_loc.y, base_loc.z)
            carriage_obj.keyframe_insert("location", frame=frame)
        sc.set_fcurve_interpolation(action, "rotation_euler", "LINEAR")
        sc.set_fcurve_interpolation(action, "location", "BEZIER")
        scene.frame_set(0)
        root["mechanism_clip"] = "Mechanism"

    print("SAWMILL_BUILD static", static.stats(), "rotor", rotor.stats(),
          "carriage", carriage.stats())
    return {
        "root": root,
        "static": static_obj,
        "rotor": rotor_obj,
        "carriage": carriage_obj,
    }


# ---------------------------------------------------------------------------
# Standalone props
# ---------------------------------------------------------------------------
def build_raw_logs():
    mb = MeshBuilder()
    # Two timber skids on the ground, then a five-log stack.
    for x in (-0.62, 0.62):
        mb.box((x, 0.0, 0.070), (0.16, 1.35, 0.14), "Wood")
    # Bottom row.
    for x0, (y, r) in zip((-1.14, -1.10, -1.12),
                          ((-0.40, 0.215), (0.0, 0.225), (0.40, 0.210))):
        add_log(mb, (x0, y, 0.11 + r), (1.18, y, 0.11 + r),
                r, r * 0.97, n=18)
    # Top row nestled in the valleys.
    for y, r in ((-0.21, 0.205), (0.21, 0.200)):
        add_log(mb, (-1.05, y, 0.65), (1.12, y, 0.65), r, r * 0.97, n=18)
    obj = mb.finalize("sawmill_logs_raw", ground=False)
    print("SAWMILL_RAW_LOGS", mb.stats(), "dims", tuple(round(v, 3) for v in obj.dimensions))
    return obj


def build_cut_logs():
    mb = MeshBuilder()
    # Low timber skids shared by the sawn stack and the short rounds.
    for x in (-0.72, 0.72):
        mb.box((x, -0.10, 0.060), (0.17, 1.95, 0.12), "Wood")
    # Sawn timber: bottom 4, middle 3, top 2.
    for i in range(4):
        y = -0.42 + i * 0.28
        add_timber(mb, (-1.10, y, 0.20), (1.10, y, 0.20), 0.185, 0.160)
    for i in range(3):
        y = -0.28 + i * 0.28
        add_timber(mb, (-1.04, y, 0.360), (1.04, y, 0.360), 0.185, 0.160)
    for i in range(2):
        y = -0.14 + i * 0.28
        add_timber(mb, (-0.98, y, 0.520), (0.98, y, 0.520), 0.185, 0.160)
    # Two short cut log rounds in front of the timber stack.
    for y in (-0.93, -0.65):
        r = 0.150
        add_log(mb, (-0.78, y, 0.12 + r), (0.78, y, 0.12 + r), r, r * 0.96, n=16)
    obj = mb.finalize("sawmill_logs_cut", ground=False)
    print("SAWMILL_CUT_LOGS", mb.stats(), "dims", tuple(round(v, 3) for v in obj.dimensions))
    return obj


def build_wood_chips():
    mb = MeshBuilder()
    add_irregular_patch(mb, (0.0, 0.0, 0.0), 0.62, 0.48, 0.018,
                        mat="Sawdust", seed=30, side_mat="Soil")
    scatter_chips(mb, 31, (0.0, 0.0), 0.53, 0.40, 64, 0.018, scale=1.0,
                  mats=("CutWood", "CutWood", "Wood", "Bark"))
    obj = mb.finalize("sawmill_wood_chips", ground=False)
    print("SAWMILL_CHIPS", mb.stats(), "dims", tuple(round(v, 3) for v in obj.dimensions))
    return obj


def build_leftovers():
    mb = MeshBuilder()
    # A compact heap of bark-sided slabs and a short log offcut.
    slabs = [
        ((-0.12, -0.04, 0.060), (0.98, 0.40, 0.120), "Bark", 10.0, 0.0),
        ((0.18, 0.16, 0.165), (0.80, 0.32, 0.100), "Bark", -26.0, radians(7.0)),
        ((-0.20, 0.28, 0.230), (0.58, 0.26, 0.080), "Wood", 40.0, radians(-8.0)),
    ]
    for c, size, mat, yaw, tilt in slabs:
        rot = Euler((tilt, 0.0, radians(yaw)), "XYZ").to_matrix()
        mb.box(c, size, mat, rot=rot, mat_top="CutWood", mat_bottom=mat)
    # A short round log offcut resting across the heap.
    add_log(mb, (-0.42, -0.20, 0.250), (0.38, 0.12, 0.300),
            0.110, 0.100, n=16)
    # A long thin board thrown over the top.
    add_timber(mb, (-0.36, -0.28, 0.350), (0.34, 0.17, 0.385),
               0.170, 0.038, mat="Wood")
    obj = mb.finalize("sawmill_leftovers", ground=False)
    print("SAWMILL_LEFTOVERS", mb.stats(), "dims", tuple(round(v, 3) for v in obj.dimensions))
    return obj


# ---------------------------------------------------------------------------
# Assembled yard
# ---------------------------------------------------------------------------
def rounded_rect(cx, cy, half_w, half_d, radius, segments=6):
    """Counter-clockwise rounded rectangle outline in XY."""
    pts = []
    corners = (
        (cx + half_w - radius, cy + half_d - radius, 0.0),
        (cx - half_w + radius, cy + half_d - radius, pi * 0.5),
        (cx - half_w + radius, cy - half_d + radius, pi),
        (cx + half_w - radius, cy - half_d + radius, pi * 1.5),
    )
    for ccx, ccy, start in corners:
        for i in range(segments + 1):
            a = start + (pi * 0.5) * i / segments
            pts.append((ccx + radius * cos(a), ccy + radius * sin(a)))
    return pts


def build_yard():
    # ---- display earth plinth ---------------------------------------------
    base = MeshBuilder()
    outline = rounded_rect(0.0, 0.25, 4.60, 3.80, 0.58)
    # Local XZ plane -> world XY by a +90 degree X rotation.  The slab is
    # 0.14 m thick with its top at z=BASE_TOP and its bottom at z=0.
    prism_rot = Matrix.Rotation(pi * 0.5, 3, "X")
    base.polygon_prism([(x, -y) for (x, y) in outline], 0.14, "Ground",
                       origin=(0.0, 0.0, 0.07), rot=prism_rot, side_mat="Soil")
    # A few small field stones around the perimeter.
    rng = random.Random(71)
    for sx, sy, sr in ((4.20, 1.72, 0.16), (-4.24, 2.75, 0.13),
                       (1.73, 3.72, 0.12), (-3.48, -3.28, 0.11)):
        base.ellipsoid((sx, sy, BASE_TOP + sr * 0.55),
                       (sr, sr * 0.82, sr * 0.66), "Stone", n=12, m=7)
    base_obj = base.finalize("sawmill_yard base", ground=False)
    base_obj.name = "sawmill_yard base"
    base_obj.data.name = "sawmill_yard base"
    yard_root = sc.make_root("sawmill_yard", [base_obj])
    yard_root["asset_key"] = "sawmill_yard"
    yard_root["mechanism_clip"] = "Mechanism"

    # ---- sawmill ----------------------------------------------------------
    mill = build_sawmill(animate=True)
    mill_root = mill["root"]
    mill_root.parent = yard_root
    mill_root.location = (0.0, 0.0, YARD_Z)

    # ---- workers ----------------------------------------------------------
    skinny = people.build_skinny()
    skinny.parent = yard_root
    skinny.location = (-1.80, -0.20, YARD_Z)
    skinny.rotation_euler = (0.0, 0.0, radians(90.0))

    fat = people.build_fat()
    fat.parent = yard_root
    fat.location = (1.84, -0.20, YARD_Z)
    fat.rotation_euler = (0.0, 0.0, radians(-90.0))

    # ---- decorative props -------------------------------------------------
    raw = build_raw_logs()
    raw.parent = yard_root
    raw.location = (-3.02, 1.88, YARD_Z)
    raw.rotation_euler = (0.0, 0.0, radians(12.0))

    leftovers = build_leftovers()
    leftovers.parent = yard_root
    leftovers.location = (3.30, -1.22, YARD_Z)
    leftovers.rotation_euler = (0.0, 0.0, radians(-20.0))

    cut = build_cut_logs()
    cut.parent = yard_root
    cut.location = (0.05, -2.36, YARD_Z)

    # Loose chips and two small sawdust heaps directly on the yard earth.
    # (The standalone sawmill_wood_chips patch stays available as a part,
    # but the assembled yard uses a less regular scatter.)
    chips_mb = MeshBuilder()
    for i, (cx, cy, rx, ry, seed) in enumerate((
            (-2.36, -0.94, 0.58, 0.40, 51),
            (0.16, -0.78, 0.62, 0.38, 53))):
        scatter_chips(chips_mb, seed, (cx, cy), rx, ry, 80, BASE_TOP,
                      scale=1.0, mats=("CutWood", "CutWood", "Wood", "Bark"))
    chips_obj = chips_mb.finalize("sawmill_yard chips", ground=False)
    chips_obj.parent = yard_root
    chips_obj["asset_key"] = "sawmill_yard"

    bpy.context.scene.frame_set(1)
    print("SAWMILL_YARD built", len(bpy.context.scene.collection.all_objects),
          "objects")
    return yard_root


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
ASSET_KEYS = (
    "sawmill",
    "woodcutter_skinny",
    "woodcutter_fat",
    "sawmill_logs_raw",
    "sawmill_logs_cut",
    "sawmill_wood_chips",
    "sawmill_leftovers",
    "sawmill_yard",
)


def build_asset(key):
    sc.reset_scene()
    if key == "sawmill":
        data = build_sawmill(animate=True)
        return [data["root"], data["static"], data["rotor"], data["carriage"]], True
    if key == "woodcutter_skinny":
        return [people.build_skinny()], False
    if key == "woodcutter_fat":
        return [people.build_fat()], False
    if key == "sawmill_logs_raw":
        return [build_raw_logs()], False
    if key == "sawmill_logs_cut":
        return [build_cut_logs()], False
    if key == "sawmill_wood_chips":
        return [build_wood_chips()], False
    if key == "sawmill_leftovers":
        return [build_leftovers()], False
    if key == "sawmill_yard":
        build_yard()
        return list(bpy.context.scene.collection.all_objects), True
    raise SystemExit("unknown sawmill asset key: %s" % key)


def main():
    argv = sys.argv
    args = argv[argv.index("--") + 1:] if "--" in argv else []
    key = args[0] if args else "sawmill"
    if key not in ASSET_KEYS:
        raise SystemExit("usage: blender -b -P tools/build_sawmill.py -- %s" %
                         "|".join(ASSET_KEYS))
    objects, animated = build_asset(key)
    out, blend, info = sc.export_objects(key, objects, animations=animated)
    print("SAWMILL_DONE key=%s objects=%d animated=%s blend=%s" %
          (key, len(objects), animated, blend))


if __name__ == "__main__":
    main()
