"""Build the grip-training climber and his compact wall hangboard.

Key: climber_grip

The character is a strong adult in the project's chibi proportions, hanging
from a compact wooden fingerboard in a two-handed dead-hang.  He faces the
board; the board's back plane is the wall plane.  The harness, carabiners,
chalk bag, rope and wrist tape read as climbing equipment.  The asset is
standalone and static: no game scripts, scenes, rosters, AI or configuration
are touched.
"""

import sys
from math import acos, cos, pi, sin, sqrt, tau
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
from mathutils import Vector

import climber_common as cc
from climber_common import MeshBuilder, add_text


# ---------------------------------------------------------------------------
# Coordinate helpers
# ---------------------------------------------------------------------------
# Local build coordinates put the character's bobbed feet near z=0 and the
# hangboard near z=2.1.  After building, the mesh is shifted so the origin is
# on the wall plane at the centre of the hangboard.  This is a wall-mounted
# asset: the board back is y=0 and the climber hangs on the +Y (room) side.
BOARD_WALL_Y = -0.4700
BOARD_CENTER_Z = 2.1200
BOARD_CENTER_Y = -0.4425
GRIP_Z = 2.0200
GRIP_Y = -0.3350
HAND_X = 0.2150

# Broad, V-tapered athletic torso.  Rows are (z, cx, cy, rx, ry).
SHIRT_PROFILE = [
    (0.800, 0.0, 0.0, 0.198, 0.128),
    (0.860, 0.0, 0.0, 0.212, 0.134),
    (0.980, 0.0, 0.0, 0.248, 0.148),
    (1.120, 0.0, 0.0, 0.281, 0.158),
    (1.220, 0.0, 0.0, 0.290, 0.160),
    (1.290, 0.0, 0.0, 0.245, 0.142),
    (1.340, 0.0, 0.0, 0.150, 0.108),
]

HEAD_CENTER = (0.0, -0.010, 1.580)
HEAD_RADII = (0.255, 0.238, 0.268)

# Joint positions used by the sleeves/arms.  They are deliberately mirrored.
SHOULDER_L = Vector((0.285, 0.0, 1.260))
ELBOW_L = Vector((0.342, -0.150, 1.630))
WRIST_L = Vector((0.232, -0.290, 1.950))
HAND_L = Vector((0.215, -0.305, 2.010))


def mirror(v):
    return Vector((-v.x, v.y, v.z))


def shirt_y(x, z, extra=0.0):
    cx, cy, rx, ry = cc.profile_at(SHIRT_PROFILE, z)
    q = max(0.0, 1.0 - ((x - cx) / rx) ** 2)
    return cy - ry * sqrt(q) - extra


def shirt_back_y(x, z, extra=0.0):
    cx, cy, rx, ry = cc.profile_at(SHIRT_PROFILE, z)
    q = max(0.0, 1.0 - ((x - cx) / rx) ** 2)
    return cy + ry * sqrt(q) + extra


def head_y(x, z, extra=0.0):
    y = HEAD_CENTER[1] - HEAD_RADII[1] * sqrt(max(
        0.0, 1.0 - ((x - HEAD_CENTER[0]) / HEAD_RADII[0]) ** 2
        - ((z - HEAD_CENTER[2]) / HEAD_RADII[2]) ** 2))
    return y - extra


# ---------------------------------------------------------------------------
# Small bespoke soft-goods helpers
# ---------------------------------------------------------------------------
def add_band(mb, center, axis, rx, ry, height, thickness, mat, seg=40):
    """Closed rectangular-section ring around an arbitrary axis.

    Used for the harness waist belt and thigh loops.  rx/ry are the inner
    radii; the band grows outward by `thickness` and runs `height` along the
    axis.  Its inner surface is intentionally inside clothing so it cannot
    read as a floating hoop.
    """
    c = Vector(center)
    a = Vector(axis).normalized()
    if abs(a.z) > 0.9:
        u = Vector((1, 0, 0))
        v = Vector((0, 1, 0))
    else:
        u = a.cross(Vector((0, 0, 1)))
        if u.length < 1e-6:
            u = Vector((1, 0, 0))
        u.normalize()
        v = a.cross(u).normalized()
    verts = []
    for i in range(seg):
        th = tau * i / seg
        di = u * (rx * cos(th)) + v * (ry * sin(th))
        do = u * ((rx + thickness) * cos(th)) + v * ((ry + thickness) * sin(th))
        for radial in (di, do):
            verts.append(c + radial - a * (height / 2.0))
            verts.append(c + radial + a * (height / 2.0))
    faces = []
    for i in range(seg):
        i2 = (i + 1) % seg
        # per angle: inner bottom, inner top, outer bottom, outer top
        ib, it_, ob, ot = i * 4, i * 4 + 1, i * 4 + 2, i * 4 + 3
        ib2, it2, ob2, ot2 = i2 * 4, i2 * 4 + 1, i2 * 4 + 2, i2 * 4 + 3
        faces.append((ob, ob2, ot2, ot))   # outer wall
        faces.append((ib2, ib, it_, it2))  # inner wall
        faces.append((it_, ot, ot2, it2))  # top edge
        faces.append((ib, ib2, ob2, ob))   # bottom edge
    mb.add(verts, faces, mat, smooth=True)


def add_carabiner(mb, center, radius=0.036, mat="Aluminum", gate_side=1):
    """Stylised aluminium carabiner: oval ring plus a gate bar and lock."""
    c = Vector(center)
    mb.torus(c, radius, 0.0055, mat, normal="Y", major=22, minor=7)
    gx = c.x + gate_side * radius * 0.86
    mb.tube([(gx, c.y - 0.002, c.z - radius * 0.62),
             (gx, c.y - 0.002, c.z + radius * 0.62)],
            [0.0045, 0.0045], mat, n=8)
    # A short screw-lock sleeve on the gate, slightly fatter than the gate.
    mb.tube([(gx, c.y - 0.002, c.z - 0.014),
             (gx, c.y - 0.002, c.z + 0.014)],
            [0.008, 0.008], "Aluminum", n=10)
    mb.ellipsoid((gx, c.y - 0.002, c.z + radius * 0.60),
                 (0.0065, 0.0065, 0.0075), "Aluminum", n=10, m=6)


def add_quickdraw(mb, top, bottom, sling="SlingOrange"):
    """Two carabiners linked by a doubled sling; suitable for a harness loop."""
    t = Vector(top)
    b = Vector(bottom)
    add_carabiner(mb, t, 0.034, gate_side=1)
    add_carabiner(mb, b, 0.034, gate_side=-1)
    # Two parallel sling legs read as a flat quickdraw rather than a cord.
    for off in (-0.008, 0.008):
        mb.tube([t + Vector((off, 0.0, -0.035)),
                 t.lerp(b, 0.48) + Vector((off, 0.0, 0.0)),
                 b + Vector((off, 0.0, 0.035))],
                [0.0075, 0.008, 0.0075], sling, n=8)


def add_belay_device(mb, center):
    """Small ATC-style aluminium belay device clipped below the belay loop."""
    c = Vector(center)
    # A solid rounded slab, with two dark rope slots on its face.
    mb.ellipsoid(c, (0.044, 0.016, 0.052), "Aluminum", n=18, m=9)
    for dx in (-0.017, 0.017):
        mb.ellipsoid((c.x + dx, c.y - 0.016, c.z), (0.008, 0.004, 0.034),
                     "Ink", n=12, m=6)
    mb.torus((c.x, c.y, c.z + 0.060), 0.027, 0.0050, "Aluminum",
             normal="Y", major=18, minor=6)


# ---------------------------------------------------------------------------
# Legs, trousers and climbing shoes
# ---------------------------------------------------------------------------
SHOE_ACCENT_ROWS = [
    # z, y centre, rx, ry
    (0.000, -0.070, 0.032, 0.040),
    (0.022, -0.078, 0.050, 0.080),
    (0.070, -0.060, 0.058, 0.100),
    (0.130, -0.025, 0.060, 0.105),
    (0.210, 0.005, 0.056, 0.092),
    (0.285, 0.014, 0.050, 0.072),
]


def add_climber_shoe(mb, x, ankle_z, ankle_y=0.0):
    """A downturned rubber climbing shoe hanging toes-first."""
    z0 = ankle_z - 0.285
    rows = [(x, ankle_y + y, z0 + z, rx, ry) for z, y, rx, ry in SHOE_ACCENT_ROWS]
    # Main rubber upper.
    mb.loft(rows, "Rubber", n=22, cap_start=True, cap_end=True)
    # Rubber toe rand; sits over the lower front of the upper.
    mb.ellipsoid((x, ankle_y - 0.088, z0 + 0.040), (0.050, 0.055, 0.055),
                 "Rubber", n=20, m=10)
    # Teal heel cup and tongue panel, kept as accents rather than full cuffs.
    mb.ellipsoid((x, ankle_y + 0.050, z0 + 0.178), (0.054, 0.050, 0.070),
                 "Rubber", n=18, m=9)
    mb.ellipsoid((x, ankle_y - 0.058, z0 + 0.188), (0.034, 0.036, 0.062),
                 "ShoeAccent", n=16, m=8)
    # Two dark velcro closing straps across the instep.
    for zoff in (0.145, 0.200):
        add_band(mb, (x, ankle_y - 0.010, z0 + zoff), (0, 0, 1),
                 0.048, 0.080, 0.018, 0.025, "WebbingDark", seg=22)


def build_legs(mb):
    # Seat / hips of the stretch climbing trousers.
    mb.loft([
        (0.0, 0.0, 0.700, 0.170, 0.104),
        (0.0, 0.0, 0.760, 0.195, 0.116),
        (0.0, 0.0, 0.830, 0.195, 0.120),
        (0.0, 0.0, 0.865, 0.185, 0.115),
    ], "Pants", n=26)

    # Left leg is nearly straight; right knee is bent forward, lifting the foot.
    legs = [
        (1, Vector((0.135, 0.000, 0.780)), Vector((0.145, -0.025, 0.405)),
         Vector((0.145, 0.012, 0.195)), 0.120, 0.110, 0.100, 0.076, 0.0),
        (-1, Vector((-0.135, 0.000, 0.780)), Vector((-0.155, -0.105, 0.450)),
         Vector((-0.155, 0.030, 0.295)), 0.120, 0.111, 0.100, 0.075, 0.0),
    ]
    for side, hip, knee, ankle, r0, r1, r2, r3, _unused in legs:
        # Thigh, knee and calf as one continuous tapered trouser tube.
        mb.tube([hip, hip.lerp(knee, 0.58), knee, knee.lerp(ankle, 0.48), ankle],
                [r0, r1, r2, r0 * 0.83, r3 * 0.93], "Pants", n=16)
        # Gathered cuff at the ankle, inside the shoe collar.
        add_band(mb, ankle + Vector((0.0, 0.0, -0.005)), (0, 0, 1),
                 r3 * 0.94, r3 * 0.94, 0.045, 0.010, "Pants", seg=18)
        add_climber_shoe(mb, ankle.x, ankle_z=ankle.z + 0.050,
                         ankle_y=ankle.y)

    # Harness leg loops.  Each loop follows the thigh axis so it reads as a
    # climbing harness rather than a flat belt around the leg.
    for side, hip, knee, ankle, *_rest in legs:
        axis = (knee - hip).normalized()
        center = hip.lerp(knee, 0.56)
        add_band(mb, center, axis, 0.102, 0.102, 0.042, 0.018,
                 "Webbing", seg=28)
        # Small orange bar-tack stripe on the outside of each leg loop.
        outx = center.x + side * 0.123
        mb.ellipsoid((outx, center.y, center.z),
                     (0.008, 0.032, 0.014), "SlingOrange", n=12, m=6)


# ---------------------------------------------------------------------------
# Torso and short-sleeve tee
# ---------------------------------------------------------------------------
def build_shirt(mb):
    mb.loft([(0.0, 0.0, z, rx, ry) for z, _, __, rx, ry in SHIRT_PROFILE],
            "Tee", n=28)
    # Crew-neck rib, sitting over the base of the thick neck.
    add_band(mb, (0.0, 0.0, 1.350), (0, 0, 1), 0.104, 0.088, 0.038, 0.012,
             "Tee", seg=30)
    # Left chest pocket, gently raised on the shirt surface.
    mb.profile_patch(SHIRT_PROFILE, 0.055, 0.145, 1.070, 1.175, "Tee",
                     offset=0.003, thickness=0.010, nx=4, nz=5)


# ---------------------------------------------------------------------------
# Shoulders, arms, hands and the grip
# ---------------------------------------------------------------------------
def build_arms_and_hands(mb):
    for side in (1, -1):
        sh = SHOULDER_L if side == 1 else mirror(SHOULDER_L)
        el = ELBOW_L if side == 1 else mirror(ELBOW_L)
        wr = WRIST_L if side == 1 else mirror(WRIST_L)
        hand_c = HAND_L if side == 1 else mirror(HAND_L)

        # Tee sleeve ends high on the upper arm; the bare arm starts inside it.
        sleeve_end = sh.lerp(el, 0.56)
        mb.tube([sh, sh.lerp(el, 0.34), sleeve_end],
                [0.120, 0.117, 0.110], "Tee", n=18)
        # Ribbed sleeve hem, overlapping the sleeve.
        mb.tube([sh.lerp(el, 0.50), sh.lerp(el, 0.58)],
                [0.113, 0.113], "Tee", n=18)
        # Sleeve seam line down the top of the shoulder.
        mb.tube([(side * 0.185, 0.0, 1.330), (side * 0.245, 0.0, 1.305),
                 (side * 0.300, 0.0, 1.255)],
                [0.007, 0.007, 0.007], "Tee", n=8)

        # Muscular arm: bicep bulge, thick forearm, tapered wrist.
        arm_start = sh.lerp(el, 0.36)
        mid_upper = sh.lerp(el, 0.67)
        mid_fore = el.lerp(wr, 0.50)
        mb.tube([arm_start, mid_upper, el, mid_fore, wr],
                [0.088, 0.108, 0.097, 0.095, 0.063], "Skin", n=16)
        # Wrist to palm.
        mb.tube([wr, wr.lerp(hand_c, 0.55), hand_c],
                [0.065, 0.062, 0.058], "Skin", n=14)

        # Palm wrapped around the lower rail of the fingerboard.  The back of
        # the hand sits below the knuckles so the fingers read from the room.
        mb.ellipsoid(hand_c + Vector((0.0, 0.0, -0.035)),
                     (0.062, 0.050, 0.058), "Skin", n=20, m=10)
        # Heel of the palm pads the rail from below.
        mb.ellipsoid(hand_c + Vector((0.0, -0.020, -0.045)),
                     (0.056, 0.043, 0.048), "Skin", n=18, m=8)

        # Four fingers wrap over and down the far side of the rail.  Their tips
        # deliberately intersect the wood so the grip is physically fused.
        for off in (-0.050, -0.017, 0.017, 0.050):
            fx = hand_c.x + off
            mb.tube([
                Vector((fx, -0.290, hand_c.z + 0.030)),
                Vector((fx, -0.315, hand_c.z + 0.045)),
                Vector((fx, -0.350, hand_c.z + 0.032)),
                Vector((fx, -0.363, hand_c.z - 0.005)),
            ], [0.0135, 0.0130, 0.0125, 0.0105], "Skin", n=10)
            # Chalked fingertip pad.
            mb.ellipsoid((fx, -0.362, hand_c.z - 0.005),
                         (0.010, 0.010, 0.0105), "Chalk", n=12, m=6)

        # Thumb wraps the underside of the rail from the inside of the hand.
        tx = hand_c.x - side * 0.060
        mb.tube([
            Vector((tx, -0.287, hand_c.z - 0.005)),
            Vector((tx, -0.315, hand_c.z - 0.028)),
            Vector((tx, -0.350, hand_c.z - 0.025)),
        ], [0.018, 0.017, 0.013], "Skin", n=10)
        mb.ellipsoid((tx, -0.351, hand_c.z - 0.024),
                     (0.014, 0.012, 0.012), "Chalk", n=12, m=6)

        # Plain athletic-tape wrist wrap hides the wrist/hand junction and
        # reads as the kind of tape a climber wears for support.
        wrist_axis = (hand_c - wr).normalized()
        wrap_center = wr.lerp(hand_c, 0.74)
        add_band(mb, wrap_center, wrist_axis, 0.063, 0.063, 0.050, 0.009,
                 "Chalk", seg=24)


# ---------------------------------------------------------------------------
# Head, bright-brown hair, face
# ---------------------------------------------------------------------------
def build_head(mb):
    # Thick neck under the crew neck.
    mb.loft([
        (0.0, -0.008, 1.270, 0.105, 0.092),
        (0.0, -0.008, 1.320, 0.108, 0.094),
        (0.0, -0.008, 1.390, 0.112, 0.096),
        (0.0, -0.008, 1.470, 0.128, 0.108),
    ], "Skin", n=18)
    # Head volume.
    mb.ellipsoid(HEAD_CENTER, HEAD_RADII, "Skin", n=30, m=18)
    # Strong square jaw and chin: a blended lower-face loft that stays behind
    # the mouth line so the lips remain on the face surface.
    mb.loft([
        (0.0, -0.012, 1.302, 0.090, 0.078),
        (0.0, -0.020, 1.332, 0.125, 0.105),
        (0.0, -0.018, 1.368, 0.158, 0.132),
        (0.0, -0.014, 1.410, 0.182, 0.152),
        (0.0, -0.012, 1.452, 0.192, 0.168),
    ], "Skin", n=24)
    # Ears with warm inner conchae, scaled down for a more adult head.
    for s in (-1, 1):
        mb.ellipsoid((s * 0.252, -0.008, 1.560), (0.023, 0.036, 0.054),
                     "Skin", n=16, m=10)
        mb.ellipsoid((s * 0.270, -0.026, 1.560), (0.006, 0.020, 0.034),
                     "EarInner", n=12, m=8)
    # Eyes: smaller and deeper-set than the young explorer's, warm brown and
    # focused on the board, with a single catchlight.
    for s in (-1, 1):
        mb.ellipsoid((s * 0.093, -0.222, 1.610), (0.032, 0.016, 0.031),
                     "EyeWhite", n=22, m=12)
        mb.ellipsoid((s * 0.093, -0.236, 1.608), (0.021, 0.006, 0.021),
                     "Iris", n=20, m=10)
        mb.ellipsoid((s * 0.093, -0.241, 1.608), (0.0100, 0.004, 0.012),
                     "Ink", n=16, m=8)
        mb.ellipsoid((s * 0.093 + 0.005, -0.244, 1.616),
                     (0.003, 0.003, 0.003), "EyeWhite", n=10, m=6)
        # Heavy, level brows: strong rather than surprised.
        brow = [(0.048, 1.655), (0.078, 1.662), (0.110, 1.666),
                (0.142, 1.672), (0.168, 1.670)]
        mb.tube([(s * bx, head_y(s * bx, bz, 0.004), bz) for bx, bz in brow],
                [0.0080, 0.0110, 0.0110, 0.0090, 0.0060], "Hair", n=10)
    # A stronger nose: raised bridge, broad tip and small wings.
    mb.ellipsoid((0.0, -0.226, 1.562), (0.025, 0.029, 0.055),
                 "Skin", n=16, m=10)
    mb.ellipsoid((0.0, -0.241, 1.520), (0.034, 0.024, 0.028),
                 "Skin", n=18, m=10)

    # A relaxed, confident half-smile.
    smile = [(-0.072, 1.463), (-0.040, 1.446), (0.000, 1.438),
             (0.042, 1.443), (0.075, 1.462)]
    mb.tube([(x, head_y(x, z, 0.004), z) for x, z in smile],
            [0.0034, 0.0054, 0.0058, 0.0054, 0.0036], "Mouth", n=9)

    # Short bright-brown crop with a soft side-swept fringe, matching the
    # project's stylised chibi hair language.
    hair_cap(mb)
    for s in (-1, 1):
        # Short sideburns in front of the ears, touching both scalp and cap.
        mb.ellipsoid((s * 0.245, -0.025, 1.665), (0.022, 0.030, 0.060),
                     "Hair", n=14, m=8)

def hair_cap(mb):
    """Short, close-fitting brown crop with a side-swept fringe.

    The hairline sits high on the forehead, above the ears, and tapers at the
    nape.  Low-frequency radial ridges break up the cap; no separate tufts are
    needed.
    """
    nt, nu = 96, 16
    hcx, hcy, hcz = HEAD_CENTER
    hrx, hry, hrz = HEAD_RADII
    ox, oy, oz = hrx + 0.009, hry + 0.011, hrz + 0.016
    verts = [Vector((hcx, hcy, hcz + oz))]
    ring_starts = []
    for i in range(nt):
        phi = tau * i / nt
        sy = sin(phi)
        front = max(0.0, -sy)
        z_stop = (1.665 + 0.040 * front - 0.230 * max(0.0, sy)
                  + 0.025 * cos(phi) * front
                  + 0.013 * cos(3.0 * phi + 0.4) * front
                  + 0.015 * cos(5.0 * phi + 1.2) * front
                  + 0.006 * cos(7.0 * phi + 0.2) * front)
        cos_head = sqrt(max(0.0, 1.0 - ((z_stop - hcz) / hrz) ** 2))
        head_end = Vector((hcx + (hrx * 1.024) * cos_head * cos(phi),
                           hcy + (hry * 1.024) * cos_head * sin(phi), z_stop))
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
            # Low-frequency clumps: soft, short-hair ridges rather than spikes.
            clump = (0.005 * (0.45 * sin(5.0 * phi + 0.7)
                              + 0.35 * sin(9.0 * phi + 2.1)
                              + 0.20 * sin(13.0 * phi + 0.3))
                     * (sin(pi * u) ** 1.05))
            # Swept front quiff: lifts the front crown into one directional wave.
            front = max(0.0, -sin(phi))
            crown = max(0.0, cos(th))
            sweep = 0.0
            outer += radial * (clump + sweep)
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
    # Hidden underside plug inside the head volume.
    center = len(verts)
    verts.append(Vector((hcx, hcy, hcz - 0.020)))
    for i in range(nt):
        i2 = (i + 1) % nt
        faces.append((ring_starts[i] + nu - 1, ring_starts[i2] + nu - 1, center))
    mb.add(verts, faces, "Hair", smooth=True)

# ---------------------------------------------------------------------------
# Harness, rope, chalk bag and other climbing gear
# ---------------------------------------------------------------------------
def build_harness(mb):
    # Waist belt, buckling at the front.
    add_band(mb, (0.0, 0.0, 0.805), (0, 0, 1), 0.175, 0.105, 0.040, 0.028,
             "Webbing", seg=44)
    # Four risers linking the waist belt to the leg loops.
    belt_pts = {
        "front_l": Vector((0.125, -0.118, 0.790)),
        "front_r": Vector((-0.125, -0.118, 0.790)),
        "back_l": Vector((0.125, 0.118, 0.790)),
        "back_r": Vector((-0.125, 0.118, 0.790)),
    }
    loop_pts = {
        "front_l": Vector((0.150, -0.090, 0.575)),
        "front_r": Vector((-0.150, -0.090, 0.575)),
        "back_l": Vector((0.150, 0.090, 0.535)),
        "back_r": Vector((-0.150, 0.090, 0.535)),
    }
    for k in belt_pts:
        mb.tube([belt_pts[k], belt_pts[k].lerp(loop_pts[k], 0.55),
                 loop_pts[k]], [0.009, 0.009, 0.008], "Webbing", n=8)

    # Front buckle: an oval aluminium frame around a dark centre bar.  Using
    # one rounded band avoids the coplanar overlapping bars of a box-built frame.
    bz = 0.795
    by = -0.142
    add_band(mb, (0.0, by, bz), (0, 1, 0), 0.036, 0.021, 0.018, 0.008,
             "Aluminum", seg=28)
    mb.tube([(-0.036, by - 0.001, bz), (0.0, by - 0.001, bz),
             (0.036, by - 0.001, bz)], [0.005, 0.005, 0.005],
            "Aluminum", n=8)
    mb.ellipsoid((0.0, by - 0.008, bz), (0.026, 0.007, 0.012),
                 "WebbingDark", n=14, m=6)
    # Belay loop hanging from the buckle.
    mb.torus((0.0, -0.167, 0.735), 0.038, 0.011, "SlingOrange",
             normal="Y", major=24, minor=8)
    # Locking carabiner and ATC clipped into the belay loop.
    add_carabiner(mb, (0.0, -0.181, 0.685), 0.032, gate_side=1)
    add_belay_device(mb, (0.0, -0.190, 0.630))

    # Gear loops at the sides/rear.
    mb.torus((0.205, 0.035, 0.772), 0.031, 0.0065, "WebbingDark",
             normal="Y", major=18, minor=6)
    mb.torus((-0.205, 0.035, 0.772), 0.031, 0.0065, "WebbingDark",
             normal="Y", major=18, minor=6)
    # Spare carabiner on the left rear loop.
    add_carabiner(mb, (0.205, 0.068, 0.712), 0.033, gate_side=1)
    # A spare screwgate on the right loop.
    add_carabiner(mb, (-0.205, 0.068, 0.712), 0.033, gate_side=-1)
    # Rear haul loop, tucked into the outer face of the waist belt.
    mb.torus((0.0, 0.127, 0.796), 0.026, 0.007, "WebbingDark",
             normal="Y", major=16, minor=6)


def build_chalk_bag(mb):
    # Hangs from the rear-right side of the harness.
    x, y = -0.128, 0.150
    # Webbing hanger from the belt to the bag rim.
    mb.tube([(-0.120, 0.125, 0.795), (-0.128, 0.150, 0.755),
             (-0.128, 0.150, 0.735)], [0.010, 0.010, 0.010],
            "WebbingDark", n=8)
    # Tapered chalk bag, open at the top and chalked white at the mouth.
    mb.loft([
        (x, y, 0.590, 0.050, 0.047),
        (x, y, 0.625, 0.067, 0.060),
        (x, y, 0.685, 0.077, 0.069),
        (x, y, 0.740, 0.078, 0.070),
        (x, y, 0.760, 0.074, 0.066),
    ], "Canvas", n=22)
    # Rolled rim, drawcord and a little chalk heap at the mouth.
    mb.torus((x, y, 0.762), 0.074, 0.010, "WebbingDark", normal="Z",
             major=24, minor=7)
    mb.torus((x, y, 0.752), 0.080, 0.0045, "SlingOrange", normal="Z",
             major=24, minor=5)
    mb.ellipsoid((x, y, 0.764), (0.060, 0.052, 0.014), "Chalk",
                 n=16, m=6)
    # A short brush clipped to the bag.
    mb.tube([(x + 0.055, y + 0.030, 0.745),
             (x + 0.060, y + 0.035, 0.832),
             (x + 0.062, y + 0.036, 0.862)],
            [0.008, 0.009, 0.006], "Wood", n=8)
    mb.ellipsoid((x + 0.063, y + 0.037, 0.878), (0.011, 0.013, 0.021),
                 "Chalk", n=12, m=6)


def build_neck_rope(mb):
    # One loose coil around the neck plus a hanging front bight.
    mb.torus((0.0, -0.008, 1.315), 0.126, 0.014, "Rope", normal="Z",
             major=28, minor=8)
    # A front U-loop draping down the chest.  Points follow the shirt surface.
    front = []
    for x, z in ((0.095, 1.300), (0.082, 1.240), (0.060, 1.180),
                 (0.032, 1.135), (0.000, 1.120), (-0.032, 1.135),
                 (-0.060, 1.180), (-0.082, 1.240), (-0.095, 1.300)):
        front.append(Vector((x, shirt_y(x, z, 0.014), z)))
    mb.tube(front, [0.013] * len(front), "Rope", n=10)
    # A carabiner gathers the coils at the right side of the collar.
    add_carabiner(mb, (0.132, -0.070, 1.300), 0.030, gate_side=1)


# ---------------------------------------------------------------------------
# Compact wooden fingerboard and the grip rail
# ---------------------------------------------------------------------------
def build_board(mb):
    # Backplate: its rear face defines the wall plane.
    mb.box((0.0, BOARD_CENTER_Y, BOARD_CENTER_Z), (0.720, 0.055, 0.220),
           "Wood")
    # A lighter front lip, slightly inset, gives the board a layered ply look.
    mb.box((0.0, -0.410, 2.120), (0.664, 0.018, 0.180), "Wood")
    # Rounded horizontal edge bar that the climber grips.
    mb.tube([(-0.330, GRIP_Y, GRIP_Z), (-0.180, GRIP_Y, GRIP_Z),
             (0.000, GRIP_Y, GRIP_Z), (0.180, GRIP_Y, GRIP_Z),
             (0.330, GRIP_Y, GRIP_Z)],
            [0.017, 0.020, 0.020, 0.020, 0.017], "Wood", n=16)
    # Brackets joining the grip rail to the backplate.
    for x in (-0.315, 0.315):
        mb.box((x, -0.382, 2.024), (0.050, 0.110, 0.060), "Wood")
    # Upper jugs and finger pockets.
    for x in (-0.220, -0.075, 0.075, 0.220):
        mb.ellipsoid((x, -0.404, 2.150), (0.052, 0.034, 0.050),
                     "Wood", n=18, m=8)
        # Dark pocket mouth, slightly proud of the jug face.
        mb.ellipsoid((x, -0.368, 2.140), (0.020, 0.006, 0.016),
                     "BoardRecess", n=14, m=6)
    # Mounting screws at the four corners.
    for x in (-0.320, 0.320):
        for z in (2.035, 2.205):
            mb.ellipsoid((x, -0.396, z), (0.013, 0.006, 0.013),
                         "Aluminum", n=12, m=6)


# ---------------------------------------------------------------------------
# Main assembly
# ---------------------------------------------------------------------------
def build_climber_grip():
    mb = MeshBuilder()
    build_board(mb)
    build_legs(mb)
    build_shirt(mb)
    build_arms_and_hands(mb)
    build_head(mb)
    build_harness(mb)
    build_chalk_bag(mb)
    build_neck_rope(mb)
    # Origin is the wall plane at the centre of the board, not the feet.
    obj = mb.finalize("climber_grip", ground=False)
    dy = -BOARD_WALL_Y
    dz = -BOARD_CENTER_Z
    for v in obj.data.vertices:
        v.co.y += dy
        v.co.z += dz
    obj.data.update()
    print("CLIMBER_BUILD key=climber_grip stats=%s dims=%s" % (
        mb.stats(), tuple(round(v, 4) for v in obj.dimensions)))
    return obj


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    key = args[-1] if args else "climber_grip"
    if key != "climber_grip":
        raise SystemExit("climber key not found: %s" % key)
    cc.reset_scene()
    obj = build_climber_grip()
    cc.export_asset(key, obj)


if __name__ == "__main__":
    main()
