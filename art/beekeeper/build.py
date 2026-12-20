"""Beekeeper Jernej and the colourful European beehive set.

A vertex-painted, texture-free quest NPC built in the Famnit/Townsfolk style.
Dr. Jernej Vičilč keeps his face, long dark hair, rectangular black glasses,
moustache and pointed goatee from art/famnit, but wears a white beekeeping
smock, leather gloves, a wide-brimmed hat with an open-front veil, and a
wide leather belt with a hive tool.  He holds a honeycomb frame and a smoker.

Run (from the project root):
  blender -b --factory-startup --python-exit-code 1 \
    -P art/beekeeper/build.py -- [--no-render]

The generator imports the geometry helpers from art/famnit/build.py so the new
character stays in the same construction language as the existing Scholars.
"""

import bpy
import importlib.util
from pathlib import Path
from math import sin, cos, pi, tau, sqrt, radians, atan2
from mathutils import Vector, Euler, Matrix

ROOT = Path(__file__).resolve().parents[2]
ART = ROOT / "art/beekeeper"
OUT = ROOT / "assets/models/beekeeper"
ART.mkdir(parents=True, exist_ok=True)
OUT.mkdir(parents=True, exist_ok=True)

# Reuse the established Scholars geometry vocabulary and construction helpers.
_spec = importlib.util.spec_from_file_location("famnit_build", ROOT / "art/famnit/build.py")
fam = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fam)
fam.SCENE = bpy.context.scene
SCENE = fam.SCENE

BEEKEEPER_TARGET = 1.84
NECK_PRE = Vector((0.0, 0.0, 1.310))
FRAME_GRIP_PRE = Vector((0.300, -0.402, 1.065))
SMOKER_GRIP_PRE = Vector((-0.325, -0.405, 1.000))


# ---------------------------------------------------------------------------
# Paint material / shared object helpers
# ---------------------------------------------------------------------------
def make_paint_material(name="BeekeeperPaint"):
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.use_fake_user = True
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    for n in list(nt.nodes):
        if n.type == "VERTEX_COLOR":
            nt.nodes.remove(n)
    vc = nt.nodes.new("ShaderNodeVertexColor")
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


def add_bee(center, yaw=0.0, sc=1.0, wing=0.0, color="f0c13e", dark="2d241c",
            wingcol="f4f1e6"):
    """Append one stylised bee (local X forward), then rotate/scale at center."""
    start = len(fam.vs)
    fam.ball((-0.021, 0.0, 0.0), (0.024, 0.019, 0.017), color, n=8)
    fam.ball((0.003, 0.0, 0.0), (0.017, 0.015, 0.014), dark, n=8)
    fam.ball((0.024, 0.0, 0.002), (0.012, 0.012, 0.011), dark, n=7)
    for xx in (-0.026, -0.014):
        fam.torus((xx, 0.0, 0.0), 0.0185, 0.0032, dark, rot=(0, pi / 2, 0),
                  M=12, K=4)
    for s in (-1, 1):
        fam.ball((0.003, s * 0.015, 0.016), (0.022, 0.010, 0.009), wingcol,
                 rot=(0, 0, s * 0.45 + wing), n=8)
        fam.rod((0.006, s * 0.010, -0.004), (0.030, s * 0.015, 0.016),
                0.0018, dark, n=4)
    m = Euler((0, 0, yaw), "XYZ").to_matrix()
    c = Vector(center)
    for i in range(start, len(fam.vs)):
        fam.vs[i] = c + m @ (fam.vs[i] * sc)


def open_band(z, w, d, h, color, n=18):
    """Open-ended elliptical band; avoids coplanar cap faces under overlapping trim."""
    fam.rings([(0, 0, z, w, d), (0, 0, z + h, w, d)], color, n=n, cap=False, smooth=True)


def belt_open(z, w, d, h, leather, trim=None, buckle=None, buckle_gem=None,
              buckle_r=0.041, n=18):
    open_band(z - h / 2, w, d, h, leather, n=n)
    if trim:
        open_band(z - h / 2, w + 0.004, d + 0.004, 0.012, trim, n=n)
        open_band(z + h / 2 - 0.012, w + 0.004, d + 0.004, 0.012, trim, n=n)
    if buckle:
        fam.ball((0.0, -(d + 0.019), z), (buckle_r, 0.023, buckle_r * 1.35),
                 buckle, n=9)


def collar_open(z, w, d, h, color, trim=None, n=18):
    open_band(z, w, d, h, color, n=n)
    if trim:
        open_band(z + h - 0.012, w + 0.003, d + 0.003, 0.012, trim, n=n)
        open_band(z, w + 0.003, d + 0.003, 0.010, trim, n=n)


def glasses_rect_clean(rows, ex, ez, half_w=0.061, half_h=0.043,
                       color="10121b", thick=0.0085, top_thick=0.0115,
                       y_extra=0.004):
    """Rectangular bold glasses whose bars butt at the corners (no z-fighting)."""
    gy = fam.surf_y(rows, 0.0, ez) - 0.025 - y_extra
    tt = top_thick
    ear_x = max(r[3] for r in rows) * 0.985
    for s in (-1, 1):
        cx = s * ex
        fam.box(cx, gy, ez + half_h, half_w + tt, 0.0080, tt, color)
        fam.box(cx, gy, ez - half_h, half_w + thick, 0.0078, thick * 0.85, color)
        ztop = ez + half_h - tt
        zbot = ez - half_h + thick * 0.85
        zc = (ztop + zbot) / 2.0
        hz = (ztop - zbot) / 2.0
        fam.box(cx - half_w, gy, zc, thick, 0.0060, hz, color)
        fam.box(cx + half_w, gy, zc, thick, 0.0060, hz, color)
        fam.rod((s * (ex + half_w), gy + 0.003, ez + half_h * 0.55),
                (s * (ear_x + 0.008), -0.006, ez + 0.024), thick * 0.85,
                color, n=5)
    fam.box(0.0, gy, ez, ex - half_w - thick, 0.0058, tt * 1.05, color)


def build_beekeeper():
    w, legx = 0.180, 0.105
    skin, skin_light, skin_shade = "f0b98e", "f8cda8", "c98762"
    hair, hair2 = "2a1f1c", "3b2b27"
    suit, suit_light, suit_dark = "f1ebdc", "fbf7ec", "d4ccb8"
    trim, trim_dark = "d9a53d", "a77726"
    glove = "c9a56c"
    pants, boot, sole, leather = "e6dfce", "5b3a25", "1c1612", "5b3524"
    steel, steel_l, steel_d = "8b9298", "c0c5c9", "555a5f"

    body = fam.group("Body")
    fam.make_legs(legx, 0.97, pants, boot, sole, boot_top=0.34,
                  strap="3d241a", buckle=trim, boot_r=0.090, foot_r=0.094)
    zrows = [(0.520, 0.272, 0.214), (0.790, w + 0.024, 0.173),
             (0.880, w, 0.145), (1.080, w + 0.042, 0.178),
             (1.190, w + 0.036, 0.140), (1.250, 0.090, 0.090)]
    fam.make_torso(zrows, suit, n=18)
    fam.band(0.505, 0.279, 0.221, 0.036, suit_dark, n=18)
    fam.band(0.548, 0.268, 0.210, 0.016, trim, n=18)
    fam.band(0.568, 0.263, 0.205, 0.020, suit_light, n=18)
    fam.plastron(zrows, 0.905, 1.205, 0.092, 0.082, suit_light, bulge=0.046, n=12)
    fam.make_neck(skin, r=0.079)
    collar_open(1.182, 0.164, 0.144, 0.060, suit_dark, trim=trim, n=18)
    # tool belt
    belt_open(0.833, w + 0.032, 0.190, 0.086, leather, trim=trim, buckle=trim,
              buckle_gem=trim_dark, buckle_r=0.041)
    fam.make_pouch(-0.180, -0.128, 0.792, "6d432b", flap="4c2d1d", buckle=trim, s=0.88)
    # arms: +X holds the honey frame, -X holds the smoker
    fam.make_arm(1, (w + 0.020, 0.0, 1.145), (0.285, -0.090, 0.942),
                 (0.300, -0.402, 1.065), suit, skin, cuff=suit_light,
                 cuff_trim=trim, bell=0.020, r=0.96, n=8, glove=glove,
                 finger_col=glove)
    fam.make_arm(-1, (-(w + 0.020), 0.0, 1.145), (-0.300, -0.080, 0.940),
                 (-0.325, -0.405, 1.000), suit, skin, cuff=suit_light,
                 cuff_trim=trim, bell=0.020, r=0.96, n=8, glove=glove,
                 finger_col=glove)
    fam.finish(body)

    # ------------------------- Head / hat / veil -------------------------
    head = fam.group("Head")
    rows = [(0, -0.040, 1.286, 0.078, 0.092), (0, -0.022, 1.338, 0.145, 0.142),
            (0, 0.000, 1.456, 0.186, 0.182), (0, 0.008, 1.588, 0.180, 0.172),
            (0, 0.010, 1.687, 0.098, 0.098)]
    fam.make_face(rows, skin, n=18)
    fam.make_ears(rows, skin, skin_shade, z=1.426, size=(0.041, 0.029, 0.056))
    ex, ez = 0.078, 1.468
    fam.make_eyes(rows, ex, ez, size=(0.049, 0.016, 0.043), iris="8a5a2f",
                  gaze=(0.002, 0.0), hl_scale=1.05)
    fam.make_brows(rows, ex, ez + 0.066, 0.052, 0.015, 0.17, hair, n=6, tuft_col=hair2)
    fam.make_nose(rows, "straight", skin, skin_light, skin_shade, z=1.416)
    fam.make_mouth(rows, "smirk", z=1.358, width=0.047, asym=0.005,
                   lip="78332e", lip_light="b9655a")
    for s in (-1, 1):
        x = s * 0.126
        fam.ball((x, fam.surf_y(rows, x, 1.404) - 0.003, 1.402),
                 (0.034, 0.009, 0.020), "e8a47d", n=6)
    glasses_rect_clean(rows, ex, ez, half_w=0.061, half_h=0.043,
                       color="10121b", thick=0.0085, top_thick=0.0115,
                       y_extra=0.004)
    fam.make_sideburns(rows, hair, z=1.475, h=0.050, w=0.018)
    fam.make_moustache(rows, hair, z=1.396, width=0.074, thick=0.019, droop=0.16)
    fam.make_goatee_pointed(rows, hair, color2=hair2, top_z=1.333, width=0.060,
                            tip_z=1.236)
    fam.scholar_hair("jernej", hair, hair2)

    hat, hat_light, hat_dark = "e8dec4", "f8f0dc", "c7bb9c"
    veil, veil_l, veil_net = "e5e0d1", "f6f2e6", "a7a08f"
    bandc, bandd = "d6a33e", "9d7328"
    # brim
    fam.rings([(0, 0.012, 1.700, 0.315, 0.300), (0, 0.012, 1.720, 0.315, 0.300)],
              hat, n=28)
    fam.torus((0, 0.012, 1.710), 0.315, 0.017, hat_light, rot=(0, 0, 0), M=32, K=6)
    # crown
    fam.rings([(0, 0.012, 1.710, 0.183, 0.183), (0, 0.012, 1.735, 0.190, 0.190),
               (0, 0.012, 1.805, 0.174, 0.174), (0, 0.012, 1.852, 0.120, 0.120),
               (0, 0.012, 1.875, 0.055, 0.055)], hat, n=24)
    # hatband
    fam.rings([(0, 0.012, 1.722, 0.183, 0.183), (0, 0.012, 1.746, 0.192, 0.192)],
              bandc, n=24)
    fam.torus((0, 0.012, 1.734), 0.193, 0.008, bandd, rot=(0, 0, 0), M=24, K=4)
    # soft veil roll gathered behind the crown
    fam.ball((0.0, 0.205, 1.742), (0.160, 0.048, 0.034), veil, n=12)
    for s in (-1, 1):
        fam.ball((s * 0.220, 0.075, 1.704), (0.030, 0.085, 0.050), veil_l,
                 rot=(0, 0, s * 0.25), n=9)

    # open-front hanging veil
    center = (0.0, 0.020)
    zt, zb = 1.700, 1.395
    rt, rb = 0.248, 0.292
    half_open = radians(60.0)
    start_a = -pi / 2 + half_open
    total_a = radians(360.0) - 2 * half_open
    nseg = 40
    st = len(fam.vs)
    for z in (zb, zt):
        rr = rb + (rt - rb) * (z - zb) / (zt - zb)
        for i in range(nseg + 1):
            a = start_a + total_a * i / nseg
            fam.vs.append(Vector((rr * cos(a), center[1] + rr * sin(a), z)) - fam.pivot)
            fam.cs.append(fam.col(veil))
    for i in range(nseg):
        a = st + i
        b = a + 1
        c = st + (nseg + 1) + i + 1
        d = st + (nseg + 1) + i
        fam.fs.append((a, b, c, d))
        fam.sm.append(True)
    for z in (zb - 0.006,):
        rr = rb + 0.006
        for i in range(nseg):
            a0 = start_a + total_a * i / nseg
            a1 = start_a + total_a * (i + 1) / nseg
            fam.rod((rr * cos(a0), center[1] + rr * sin(a0), z),
                    (rr * cos(a1), center[1] + rr * sin(a1), z),
                    0.006, veil_l, n=5)
    for i in (0, nseg):
        a = start_a + total_a * i / nseg
        fam.rod((rt * cos(a), center[1] + rt * sin(a), zt),
                (rb * cos(a), center[1] + rb * sin(a), zb),
                0.006, veil_l, n=5)
    for z, rr in ((1.47, 0.278), (1.56, 0.266), (1.64, 0.256)):
        for i in range(nseg):
            a0 = start_a + total_a * i / nseg
            a1 = start_a + total_a * (i + 1) / nseg
            fam.rod((rr * cos(a0), center[1] + rr * sin(a0), z),
                    (rr * cos(a1), center[1] + rr * sin(a1), z),
                    0.0024, veil_net, n=4)
    for j in range(1, 12):
        a = start_a + total_a * j / 12
        fam.rod((rt * cos(a), center[1] + rt * sin(a), zt),
                (rb * cos(a), center[1] + rb * sin(a), zb),
                0.0024, veil_net, n=4)
    fam.finish(head)

    # ------------------------- Honey frame -------------------------
    frame = fam.group("HoneyFrame")
    fx, fy, fz = 0.445, -0.360, 1.250
    fw, fh = 0.335, 0.450
    wood, woodl, woodd = "9b6b3e", "b88554", "704a29"
    comb, combd, combl = "d59a32", "9a6420", "f0c658"
    fam.box(fx, fy, fz + fh / 2 - 0.018, fw / 2 - 0.036, 0.018, 0.018, wood)
    fam.box(fx, fy, fz - fh / 2 + 0.018, fw / 2 - 0.036, 0.018, 0.018, wood)
    fam.box(fx - fw / 2 + 0.018, fy, fz, 0.018, 0.018, fh / 2, wood)
    fam.box(fx + fw / 2 - 0.018, fy, fz, 0.018, 0.018, fh / 2, wood)
    for s in (-1, 1):
        fam.box(fx + s * (fw / 2 - 0.035), fy - 0.020, fz, 0.005, 0.004,
                fh / 2 - 0.038, woodd)
    cw, ch = fw - 0.092, fh - 0.094
    fam.box(fx, fy - 0.006, fz, cw / 2, 0.014, ch / 2, comb)
    cols, rows_n = 4, 5
    dx, dz = 0.060, 0.060
    for r in range(rows_n):
        for c in range(cols):
            cx = fx + (c - (cols - 1) / 2) * (dx * 0.91) + (0.030 if r % 2 else 0.0)
            cz = fz + (r - (rows_n - 1) / 2) * dz
            if cx < fx - cw / 2 + 0.035 or cx > fx + cw / 2 - 0.035:
                continue
            fam.torus((cx, fy - 0.022, cz), 0.027, 0.0040, combd,
                      rot=(pi / 2, 0, 0), M=6, K=4)
            if (r * 2 + c) % 5 == 0:
                fam.gem((cx, fy - 0.019, cz), (0.019, 0.003, 0.019), combl)
    for x in (fx - 0.080, fx + 0.010, fx + 0.095):
        fam.ball((x, fy - 0.030, fz - ch / 2 - 0.006), (0.012, 0.010, 0.030),
                 combd, n=7)
    # brass corner caps hide the end grain and make the frame look hand-made
    for s in (-1, 1):
        for zz in (-1, 1):
            fam.ball((fx + s * (fw / 2 - 0.018), fy - 0.002, fz + zz * (fh / 2 - 0.018)),
                     (0.029, 0.022, 0.029), "c9a04a", n=9)
    add_bee((fx + 0.070, fy - 0.040, fz + 0.095), yaw=0.3, sc=0.65, wing=0.2)
    fam.finish(frame)

    # ------------------------- Smoker -------------------------
    smoker = fam.group("Smoker")
    sx, sy, sz = -0.395, -0.345, 0.985
    metal, metal_l = "6e7478", "aeb3b6"
    metal_d, brass = "40454a", "c59a45"
    bel, bel2 = "7a4c2d", "5b3620"
    fam.rings([(sx, sy, sz - 0.085, 0.055, 0.055),
               (sx, sy, sz - 0.065, 0.068, 0.068),
               (sx, sy, sz + 0.065, 0.068, 0.068),
               (sx, sy, sz + 0.085, 0.052, 0.052)], metal, n=14)
    for zz in (sz - 0.060, sz + 0.060):
        fam.torus((sx, sy, zz), 0.069, 0.007, brass, rot=(0, 0, 0), M=18, K=5)
    fam.rings([(sx, sy, sz + 0.085, 0.058, 0.058),
               (sx, sy, sz + 0.118, 0.036, 0.036),
               (sx, sy, sz + 0.145, 0.014, 0.014)], metal_d, n=14)
    fam.rod((sx, sy + 0.020, sz + 0.125), (sx + 0.030, sy - 0.070, sz + 0.180),
            0.018, metal, n=8, end=0.012)
    fam.torus((sx + 0.020, sy - 0.020, sz + 0.135), 0.046, 0.010, metal_d,
              rot=(pi / 2, 0, 0), M=16, K=5)
    fam.ball((sx - 0.102, sy + 0.010, sz + 0.002), (0.034, 0.052, 0.064), bel,
             rot=(0, 0, -0.15), n=10)
    fam.box(sx - 0.088, sy + 0.010, sz - 0.003, 0.012, 0.060, 0.072, bel,
            rot=(0, 0, -0.18))
    fam.box(sx - 0.139, sy + 0.020, sz - 0.003, 0.012, 0.062, 0.075, bel2,
            rot=(0, 0, -0.18))
    fam.rod((sx - 0.107, sy + 0.014, sz + 0.066),
            (sx - 0.122, sy + 0.018, sz + 0.068), 0.006, metal_d, n=5)
    fam.rod((sx - 0.090, sy + 0.010, sz + 0.070),
            (sx - 0.145, sy + 0.020, sz + 0.076), 0.004, brass, n=4)
    fam.rod((sx - 0.100, sy + 0.010, sz - 0.060),
            (sx - 0.140, sy + 0.020, sz - 0.060), 0.005, metal_d, n=5)
    # side grip where the off-hand holds the canister; the cone and spout stay visible
    fam.rod((sx + 0.045, sy - 0.030, sz + 0.015),
            (sx + 0.070, sy - 0.055, sz + 0.015), 0.010, metal_d, n=6)
    fam.rod((sx + 0.070, sy - 0.055, sz - 0.040),
            (sx + 0.070, sy - 0.055, sz + 0.070), 0.015, bel, n=7)
    # a small, readable smoke puff above the spout
    smoke0 = Vector((sx + 0.030, sy - 0.070, sz + 0.180))
    fam.ball((smoke0.x + 0.010, smoke0.y + 0.010, smoke0.z + 0.070),
             (0.040, 0.040, 0.032), "cfd8dc", n=9)
    fam.ball((smoke0.x + 0.045, smoke0.y - 0.010, smoke0.z + 0.115),
             (0.050, 0.045, 0.040), "e6ecee", n=10)
    fam.ball((smoke0.x + 0.010, smoke0.y + 0.005, smoke0.z + 0.160),
             (0.036, 0.036, 0.030), "f3f6f4", n=9)
    fam.rod(smoke0, (smoke0.x + 0.020, smoke0.y, smoke0.z + 0.080), 0.014,
            "cfd8dc", n=6, end=0.024)
    fam.finish(smoker)

    return [body, head, frame, smoker], head


# ---------------------------------------------------------------------------
# Finalise / root / animation pivots
# ---------------------------------------------------------------------------
def finalize_character(objs, head, target):
    minz = min(v.co.z for ob in objs for v in ob.data.vertices)
    head_top = max(v.co.z for v in head.data.vertices)
    scale = target / max(head_top, 1e-5)
    for ob in objs:
        for v in ob.data.vertices:
            v.co.z -= minz
            v.co *= scale
        ob.data.update()
    bpy.context.view_layer.update()
    return minz, scale


def final_point(pre, minz, scale):
    return Vector((pre.x * scale, pre.y * scale, (pre.z - minz) * scale))


def make_beekeeper():
    """Build, finalise, parent, and set animation pivots on the beekeeper."""
    objs, head = build_beekeeper()
    minz, scale = finalize_character(objs, head, BEEKEEPER_TARGET)
    root = bpy.data.objects.new("BeekeeperJernej", None)
    SCENE.collection.objects.link(root)
    root.empty_display_size = 0.18
    body, head, frame, smoker = objs
    # Body keeps its origin at the feet.
    body.name = "BeekeeperJernej_Body"
    head.name = "BeekeeperJernej_Head"
    frame.name = "BeekeeperJernej_HoneyFrame"
    smoker.name = "BeekeeperJernej_Smoker"
    body.parent = root
    body.matrix_parent_inverse.identity()
    for ob, pre, name in ((head, NECK_PRE, "head"), (frame, FRAME_GRIP_PRE, "frame"),
                          (smoker, SMOKER_GRIP_PRE, "smoker")):
        piv = final_point(pre, minz, scale)
        ob.data.transform(Matrix.Translation(-piv))
        ob.data.update()
        ob.location = piv
        ob.parent = root
        ob.matrix_parent_inverse.identity()
    bpy.context.view_layer.update()
    return {"root": root, "body": body, "head": head, "frame": frame,
            "smoker": smoker, "objs": [body, head, frame, smoker], "head_obj": head}


# ---------------------------------------------------------------------------
# Animation: object-level Idle / Inspect clips on the NLA
# ---------------------------------------------------------------------------
ANIMATED_KEYS = ("root", "head", "frame", "smoker")


def reset_anim_pose(rig):
    root = rig["root"]
    root.scale = (1.0, 1.0, 1.0)
    root.location = (0.0, 0.0, 0.0)
    root.rotation_euler = (0.0, 0.0, 0.0)
    for key in ("head", "frame", "smoker"):
        rig[key].rotation_euler = (0.0, 0.0, 0.0)
    bpy.context.view_layer.update()


def pose_idle(rig, f, length):
    a = tau * f / length
    root = rig["root"]
    root.scale = (
        1.0 + 0.0015 * sin(2.0 * a),
        1.0 + 0.0015 * sin(2.0 * a),
        1.0 + 0.0030 * sin(2.0 * a),
    )
    head = rig["head"]
    head.rotation_euler = (
        radians(1.5) * sin(2.0 * a),
        radians(1.0) * sin(a),
        radians(6.0) * sin(a),
    )
    frame = rig["frame"]
    frame.rotation_euler = (
        radians(1.5) * sin(a),
        radians(0.8) * sin(2.0 * a),
        radians(2.0) * sin(a),
    )
    smoker = rig["smoker"]
    smoker.rotation_euler = (
        radians(1.2) * sin(2.0 * a),
        radians(0.8) * sin(a),
        radians(1.4) * sin(a),
    )


def pose_inspect(rig, f, length):
    a = tau * f / length
    look = 0.5 - 0.5 * cos(a)
    root = rig["root"]
    root.scale = (
        1.0 + 0.0015 * sin(2.0 * a),
        1.0 + 0.0015 * sin(2.0 * a),
        1.0 + 0.0030 * sin(2.0 * a),
    )
    head = rig["head"]
    head.rotation_euler = (
        radians(5.0) * look + radians(1.0) * sin(2.0 * a),
        radians(1.8) * look,
        radians(10.0) * look + radians(1.2) * sin(2.0 * a),
    )
    frame = rig["frame"]
    frame.rotation_euler = (
        radians(-9.0) * look + radians(1.0) * sin(2.0 * a),
        radians(-2.0) * look,
        radians(3.0) * look,
    )
    smoker = rig["smoker"]
    smoker.rotation_euler = (
        radians(0.8) * sin(2.0 * a),
        radians(0.5) * sin(a),
        radians(1.2) * sin(a),
    )


def make_clip(rig, name, length, pose_fn, step=2):
    reset_anim_pose(rig)
    frames = list(range(0, length + 1, step))
    if frames[-1] != length:
        frames.append(length)
    for f in frames:
        pose_fn(rig, f, length)
        rig["root"].keyframe_insert("scale", frame=f)
        for key in ("head", "frame", "smoker"):
            rig[key].keyframe_insert("rotation_euler", frame=f)
    for key in ANIMATED_KEYS:
        obj = rig[key]
        anim = obj.animation_data
        if anim is None or anim.action is None:
            continue
        action = anim.action
        action.name = f"{name}_{obj.name}"
        action.use_fake_user = True
        anim.action = None
        track = anim.nla_tracks.new()
        track.name = name
        strip = track.strips.new(name, 0, action)
        strip.name = name
        track.mute = True
    reset_anim_pose(rig)


def build_animations(rig):
    make_clip(rig, "Idle", 120, pose_idle, step=2)
    make_clip(rig, "Inspect", 180, pose_inspect, step=2)
    SCENE.frame_start = 0
    SCENE.frame_end = 180
    SCENE.frame_set(0)
    print("BEEKEEPER CLIPS", ["Idle", "Inspect"])


def solo_clip(rig, clip):
    for key in ANIMATED_KEYS:
        obj = rig[key]
        anim = obj.animation_data
        if anim is None:
            continue
        anim.action = None
        for track in anim.nla_tracks:
            track.mute = (track.name != clip)


def mute_all_tracks(rig):
    for key in ANIMATED_KEYS:
        obj = rig[key]
        anim = obj.animation_data
        if anim is None:
            continue
        for track in anim.nla_tracks:
            track.mute = True
    reset_anim_pose(rig)
    SCENE.frame_set(0)


# ---------------------------------------------------------------------------
# Colourful European beehives and their three bee families
# ---------------------------------------------------------------------------
def tri_prism(yf, yb, hx, zb, za, cf, cb, cs):
    st = len(fam.vs)
    verts = [(-hx, yf, zb), (hx, yf, zb), (0, yf, za),
             (-hx, yb, zb), (hx, yb, zb), (0, yb, za)]
    cols = [cf, cf, cf, cb, cb, cb]
    for p, c in zip(verts, cols):
        fam.vs.append(Vector(p) - fam.pivot)
        fam.cs.append(fam.col(c))
    for f in ((0, 1, 2), (4, 3, 5), (0, 2, 5, 3), (1, 4, 5, 2), (0, 3, 4, 1)):
        fam.fs.append(tuple(st + i for i in f))
        fam.sm.append(False)


def painted_panel(px, y, zc, pw, ph, panel, frame, gold):
    # wood frame slab
    fam.box(px, y, zc, (pw + 0.030) / 2, 0.006, (ph + 0.030) / 2, frame)
    # painted panel face
    fam.box(px, y - 0.010, zc, pw / 2, 0.006, ph / 2, panel)
    # raised gold border just proud of the panel
    yf = y - 0.019
    for s in (-1, 1):
        fam.box(px + s * (pw / 2 - 0.004), yf, zc, 0.0025, 0.003,
                ph / 2 - 0.012, gold)
        fam.box(px, yf, zc + s * (ph / 2 - 0.004), pw / 2 - 0.012, 0.003,
                0.0025, gold)


def motif(kind, cx, y, cz, sc, palette):
    red, gold, green, blue, cream, dark = palette
    if kind == "flower":
        fam.rod((cx, y, cz - 0.075 * sc), (cx, y, cz - 0.020 * sc),
                0.006 * sc, green, n=6)
        for s in (-1, 1):
            fam.ball((cx + s * 0.040 * sc, y, cz - 0.060 * sc),
                     (0.050 * sc, 0.004, 0.016 * sc), green,
                     rot=(0, s * 0.5, 0), n=7)
        for i in range(8):
            a = tau * i / 8
            fam.ball((cx + 0.047 * sc * cos(a), y, cz + 0.014 * sc + 0.047 * sc * sin(a)),
                     (0.030 * sc, 0.004, 0.022 * sc),
                     cream if i % 2 else red, rot=(0, -a, 0), n=7)
        fam.ball((cx, y - 0.004, cz + 0.014 * sc),
                 (0.036 * sc, 0.007, 0.036 * sc), gold, n=9)
        fam.ball((cx, y - 0.010, cz + 0.014 * sc),
                 (0.017 * sc, 0.003, 0.017 * sc), dark, n=7)
    elif kind == "heart":
        fam.ball((cx - 0.036 * sc, y, cz + 0.020 * sc),
                 (0.043 * sc, 0.005, 0.043 * sc), red, n=8)
        fam.ball((cx + 0.036 * sc, y, cz + 0.020 * sc),
                 (0.043 * sc, 0.005, 0.043 * sc), red, n=8)
        fam.gem((cx, y, cz - 0.022 * sc), (0.066 * sc, 0.005, 0.066 * sc),
                red, rot=(0, 0, pi / 4))
        fam.ball((cx - 0.030 * sc, y - 0.003, cz + 0.040 * sc),
                 (0.016 * sc, 0.003, 0.012 * sc), cream, n=7)
        for sx in (-1, 1):
            fam.ball((cx + sx * 0.095 * sc, y, cz + 0.070 * sc),
                     (0.009 * sc, 0.003, 0.009 * sc), gold, n=6)
    elif kind == "sun":
        fam.ball((cx, y, cz + 0.010 * sc), (0.045 * sc, 0.006, 0.045 * sc),
                 gold, n=10)
        for i in range(12):
            a = tau * i / 12
            fam.ball((cx + 0.078 * sc * cos(a), y,
                      cz + 0.010 * sc + 0.078 * sc * sin(a)),
                     (0.036 * sc, 0.004, 0.008 * sc),
                     red if i % 2 else gold, rot=(0, -a, 0), n=6)
        fam.ball((cx, y - 0.008, cz + 0.010 * sc),
                 (0.020 * sc, 0.003, 0.020 * sc), cream, n=7)
    elif kind == "diamond":
        fam.gem((cx, y, cz + 0.012 * sc), (0.070 * sc, 0.005, 0.090 * sc), red)
        fam.gem((cx, y - 0.008, cz + 0.012 * sc),
                (0.045 * sc, 0.005, 0.060 * sc), gold)
        fam.gem((cx, y - 0.014, cz + 0.012 * sc),
                (0.020 * sc, 0.004, 0.027 * sc), dark)
    # small corner dots, nested into the panel face
    for sx in (-1, 1):
        for sz in (-1, 1):
            fam.ball((cx + sx * 0.135 * sc, y + 0.002, cz + sz * 0.078 * sc),
                     (0.006 * sc, 0.002, 0.006 * sc), gold, n=5)


def build_hive_stack(name, body, panel, roof, wood, wood_d, accent, spark,
                     palette, motifs):
    W, D, BH = 0.42, 0.48, 0.27
    nbox = 3
    stand_top = 0.30
    eave = stand_top + nbox * BH
    g = fam.group(name)
    # Stand platform and legs.
    fam.box(0, 0, stand_top - 0.020, W / 2 + 0.045, D / 2 + 0.045, 0.020, wood)
    fam.box(0, 0, stand_top - 0.050, W / 2 + 0.025, D / 2 + 0.025, 0.012, wood_d)
    for sx in (-1, 1):
        for sy in (-1, 1):
            x = sx * (W / 2 - 0.020)
            y = sy * (D / 2 - 0.020)
            fam.box(x, y, 0.133, 0.022, 0.022, 0.117, wood_d)
            fam.box(x, y, 0.012, 0.026, 0.026, 0.012, wood)
    for sy in (-1, 1):
        fam.box(0, sy * (D / 2 - 0.020), 0.110, W / 2 - 0.010, 0.015, 0.018, wood_d)
    for sx in (-1, 1):
        fam.box(sx * (W / 2 - 0.020), 0, 0.110, 0.015, D / 2 - 0.010, 0.018, wood_d)
    # Four continuous corner posts running the whole stack.
    for sx in (-1, 1):
        for sy in (-1, 1):
            fam.box(sx * (W / 2 + 0.002), sy * (D / 2 + 0.002),
                    (stand_top + eave) / 2, 0.014, 0.014,
                    (eave - stand_top) / 2 - 0.006, wood)
    # Stacked hive boxes with rails, panels, folk motifs and side diamonds.
    for i in range(nbox):
        z0 = stand_top + i * BH
        zc = z0 + BH / 2
        fam.box(0, 0, zc, W / 2, D / 2, BH / 2, body)
        for zz in (z0 + 0.008, z0 + BH - 0.008):
            fam.box(0, 0, zz, W / 2 + 0.008, D / 2 + 0.008, 0.005, wood_d)
        if i == 0:
            ph, pz, msc = 0.135, zc + 0.023, 0.60
        else:
            ph, pz, msc = 0.165, zc, 0.68
        y = -D / 2
        painted_panel(0, y, pz, W - 0.10, ph, panel, wood_d, accent)
        motif(motifs[i], 0, y - 0.017, pz, msc, palette)
        # side diamonds, embedded in the box side and in each other
        for sx in (-1, 1):
            fam.gem((sx * (W / 2 - 0.001), 0, zc),
                    (0.004, 0.062, 0.075), spark, rot=(0, 0, pi / 4))
        # Entrance on the bottom box: a dark opening with a landing board.
        if i == 0:
            fam.box(0, -D / 2 - 0.004, z0 + 0.045, 0.052, 0.008, 0.017, "201711")
            fam.box(0, -D / 2 - 0.001, z0 + 0.045, 0.070, 0.008, 0.026, wood_d)
            fam.box(0, -D / 2 - 0.035, z0 + 0.030, 0.085, 0.035, 0.008, wood)
    # Roof: two slopes with battens, ridge, eaves, gables and fascia.
    ridge = eave + 0.245
    half_w = W / 2 + 0.060
    depth = D + 0.12
    theta = atan2(ridge - eave, half_w)
    slope = sqrt(half_w * half_w + (ridge - eave) ** 2)
    for s in (-1, 1):
        fam.box(s * half_w / 2, 0, (ridge + eave) / 2, slope / 2, depth / 2,
                0.016, roof, rot=(0, s * theta, 0))
        for yy in (-0.18, 0.0, 0.18):
            off = 0.020
            fam.box(s * (half_w / 2 + off * sin(theta)), yy,
                    (ridge + eave) / 2 + off * cos(theta), slope / 2, 0.010,
                    0.004, wood_d, rot=(0, s * theta, 0))
    fam.rod((0, -depth / 2 - 0.012, ridge + 0.017),
            (0, depth / 2 + 0.012, ridge + 0.017), 0.018, wood_d, n=8)
    tri_prism(-depth / 2 + 0.004, -depth / 2 + 0.030, half_w - 0.020,
              eave - 0.005, ridge - 0.020, panel, wood, wood_d)
    motif("sun", 0, -depth / 2 + 0.002, eave + 0.085, 0.38, palette)
    fam.box(0, -depth / 2 - 0.005, eave - 0.012, W / 2 + 0.055, 0.012, 0.020, wood_d)
    fam.finish(g)
    return g


def add_family_bees(prefix):
    g = fam.group(prefix)
    for (x, y, z, yaw, sc, wing) in (
            (-0.17, -0.43, 0.84, 0.3, 0.95, 0.1),
            (0.12, -0.51, 1.02, -0.4, 1.0, 0.2),
            (0.25, -0.38, 0.69, 0.8, 0.9, 0.0),
            (-0.06, -0.36, 0.35, 0.0, 0.8, 0.2),
            (0.03, -0.43, 1.30, -0.2, 0.85, 0.1),
            (0.16, -0.30, 0.50, 0.5, 0.75, 0.0)):
        add_bee((x, y, z), yaw=yaw, sc=sc, wing=wing)
    fam.finish(g)
    return g


HIVE_STYLES = {
    "A": dict(body="b43a2e", panel="f3e3c2", roof="3d6848", accent="e4b13e",
              spark="f6e7c7", palette=("b43a2e", "e4b13e", "3d6848", "2f4f86",
                                       "f6e7c7", "4b2b22"),
              motifs=("flower", "heart", "sun")),
    "B": dict(body="2f4f8a", panel="f4df9f", roof="2e5c63", accent="e6b543",
              spark="fff4dc", palette=("2f4f8a", "e6b543", "587e5b", "b63a2e",
                                       "fff4dc", "3a2a24"),
              motifs=("sun", "flower", "heart")),
    "C": dict(body="c08b2f", panel="d4e5d8", roof="8e3b31", accent="4a4b93",
              spark="f7e9cd", palette=("c08b2f", "e1ae3d", "4c7d5d", "4a4b93",
                                       "f7e9cd", "3e2b24"),
              motifs=("heart", "sun", "flower")),
}


def make_hive_family(letter):
    style = HIVE_STYLES[letter]
    root = bpy.data.objects.new(f"BeeFamily_{letter}", None)
    SCENE.collection.objects.link(root)
    root.empty_display_size = 0.20
    hive = build_hive_stack(f"BeeFamily_{letter}_Hive",
                            style["body"], style["panel"], style["roof"],
                            "7d4c2c", "59371f", style["accent"], style["spark"],
                            style["palette"], style["motifs"])
    bees = add_family_bees(f"BeeFamily_{letter}_Bees")
    for ob in (hive, bees):
        ob.parent = root
        ob.matrix_parent_inverse.identity()
    return {"root": root, "hive": hive, "bees": bees, "style": style}


def build_hive_families():
    return {letter: make_hive_family(letter) for letter in ("A", "B", "C")}


# ---------------------------------------------------------------------------
# Selection / export
# ---------------------------------------------------------------------------
def select_tree(root):
    for obj in bpy.context.view_layer.objects:
        obj.select_set(False)
    objects = [root] + list(root.children_recursive)
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = root
    return objects


def export_selected(path, roots, animations=False):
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
        export_animations=animations,
        export_animation_mode="NLA_TRACKS" if animations else "ACTIONS",
        export_vertex_color="ACTIVE",
        export_force_sampling=True,
        export_optimize_animation_size=False,
        export_optimize_animation_keep_anim_object=True,
    )
    print("exported", path)


# ---------------------------------------------------------------------------
# Simple studio + render (kept minimal until the hive set is assembled)
# ---------------------------------------------------------------------------
def flat_material(name, color, rough=0.8):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    return mat


def setup_studio():
    studio = bpy.data.collections.new("BeekeeperStudio")
    SCENE.collection.children.link(studio)
    # Floor and backdrop.
    mesh = bpy.data.meshes.new("StudioFloor")
    floor = bpy.data.objects.new("StudioFloor", mesh)
    studio.objects.link(floor)
    mesh.from_pydata([(-12, -12, 0), (12, -12, 0), (12, 12, 0), (-12, 12, 0)],
                     [], [(0, 1, 2, 3)])
    mesh.materials.append(flat_material("StudioFloorMat", (0.105, 0.078, 0.052), 0.85))
    mesh = bpy.data.meshes.new("StudioBackdrop")
    back = bpy.data.objects.new("StudioBackdrop", mesh)
    studio.objects.link(back)
    mesh.from_pydata([(-15, 4, 0), (15, 4, 0), (15, 4, 11), (-15, 4, 11)],
                     [], [(0, 1, 2, 3)])
    mesh.materials.append(flat_material("StudioBackdropMat", (0.032, 0.065, 0.055), 0.9))
    # World.
    world = bpy.data.worlds.new("BeekeeperStudioWorld")
    world.use_nodes = True
    SCENE.world = world
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.030, 0.060, 0.050, 1.0)
    bg.inputs["Strength"].default_value = 0.55

    def area(name, location, energy, color, size, target):
        data = bpy.data.lights.new(name, "AREA")
        data.energy = energy
        data.color = color
        data.shape = "DISK"
        data.size = size
        obj = bpy.data.objects.new(name, data)
        studio.objects.link(obj)
        obj.location = location
        obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()
        return obj

    area("BeekeeperKey", (-2.5, -3.8, 4.0), 800.0, (1.0, 0.85, 0.67), 3.5, (0, 0, 1.0))
    area("BeekeeperFill", (2.8, -2.6, 2.0), 220.0, (0.68, 0.82, 1.0), 3.5, (0, 0, 1.0))
    area("BeekeeperRim", (1.8, 1.8, 3.0), 500.0, (1.0, 0.75, 0.55), 2.5, (0, 0, 1.0))
    cam_data = bpy.data.cameras.new("PreviewCamera")
    cam = bpy.data.objects.new("PreviewCamera", cam_data)
    studio.objects.link(cam)
    cam.location = (1.75, -4.4, 1.66)
    target = Vector((0.02, -0.12, 1.04))
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam_data.lens = 70.0
    SCENE.camera = cam
    SCENE.render.engine = "CYCLES"
    SCENE.cycles.device = "CPU"
    SCENE.cycles.samples = 32
    SCENE.cycles.use_denoising = True
    SCENE.render.resolution_x = 900
    SCENE.render.resolution_y = 1100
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


def set_tree_hide_render(root, hide):
    for obj in [root] + list(root.children_recursive):
        obj.hide_render = hide


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    global SCENE
    args = set(__import__("sys").argv)
    fam.clear_scene()
    SCENE = fam.SCENE
    SCENE.render.fps = 30
    fam.MAT = make_paint_material("BeekeeperPaint")

    # --- Beekeeper alone ---------------------------------------------------
    rig = make_beekeeper()
    build_animations(rig)
    export_selected(OUT / "beekeeper_jernej.glb", [rig["root"]], animations=True)
    mute_all_tracks(rig)
    setup_studio()

    if "--no-render" not in args:
        # Full-body rest preview.
        set_camera((1.75, -4.4, 1.66), (0.02, -0.12, 1.04), 70.0)
        SCENE.render.resolution_x, SCENE.render.resolution_y = 900, 1100
        SCENE.cycles.samples = 32
        render_still(ART / "beekeeper_preview.png")
        # Face / hat / veil close-up.
        set_camera((0.72, -2.05, 1.66), (0.0, 0.0, 1.52), 82.0)
        SCENE.render.resolution_x, SCENE.render.resolution_y = 900, 900
        render_still(ART / "beekeeper_face.png")
        # Inspect-frame animation still.
        solo_clip(rig, "Inspect")
        SCENE.frame_set(90)
        set_camera((1.75, -4.4, 1.66), (0.02, -0.12, 1.04), 70.0)
        SCENE.render.resolution_x, SCENE.render.resolution_y = 900, 1100
        render_still(ART / "beekeeper_inspect.png")
        mute_all_tracks(rig)

    # --- Three hives, three bee families ----------------------------------
    families = build_hive_families()
    # The red stack is also exported by itself, at the origin.
    export_selected(OUT / "beehive_stack.glb", [families["A"]["root"]], animations=False)

    trio_root = bpy.data.objects.new("BeehiveTrio", None)
    SCENE.collection.objects.link(trio_root)
    trio_root.empty_display_size = 0.25
    for index, letter in enumerate(("A", "B", "C")):
        root = families[letter]["root"]
        root.parent = trio_root
        root.matrix_parent_inverse.identity()
        root.location = ((index - 1) * 0.68, 0.0, 0.0)
    export_selected(OUT / "beehive_trio.glb", [trio_root], animations=False)

    if "--no-render" not in args:
        # Hive set alone.
        set_tree_hide_render(rig["root"], True)
        set_camera((2.4, -4.8, 2.15), (0.0, 0.0, 0.75), 62.0)
        SCENE.render.resolution_x, SCENE.render.resolution_y = 1300, 950
        SCENE.cycles.samples = 36
        SCENE.frame_set(0)
        render_still(ART / "beehive_trio.png")
        set_tree_hide_render(rig["root"], False)

    # --- Staged quest-yard hero -------------------------------------------
    rig["root"].location = (-1.65, 0.10, 0.0)
    rig["root"].rotation_euler = (0.0, 0.0, radians(5.0))
    for letter, pos, rz in (
            ("A", (-0.35, 0.40, 0.0), radians(4.0)),
            ("B", (0.37, 0.60, 0.0), 0.0),
            ("C", (1.09, 0.40, 0.0), radians(-4.0))):
        root = families[letter]["root"]
        root.location = pos
        root.rotation_euler = (0.0, 0.0, rz)

    beeyard_root = bpy.data.objects.new("Beeyard", None)
    SCENE.collection.objects.link(beeyard_root)
    beeyard_root.empty_display_size = 0.30
    rig["root"].parent = beeyard_root
    rig["root"].matrix_parent_inverse.identity()
    trio_root.parent = beeyard_root
    trio_root.matrix_parent_inverse.identity()

    export_selected(OUT / "beeyard.glb", [beeyard_root], animations=True)
    mute_all_tracks(rig)
    # NLA evaluation during export can drop object-level transforms; restore the
    # staged placement before rendering/saving the final scene.
    rig["root"].location = (-1.65, 0.10, 0.0)
    rig["root"].rotation_euler = (0.0, 0.0, radians(5.0))

    if "--no-render" not in args:
        solo_clip(rig, "Inspect")
        SCENE.frame_set(90)
        set_camera((2.35, -5.70, 2.35), (-0.30, 0.25, 0.90), 56.0)
        SCENE.render.resolution_x, SCENE.render.resolution_y = 1600, 1050
        SCENE.cycles.samples = 40
        render_still(ART / "beekeeper_hero.png")
        mute_all_tracks(rig)

    # Save the hero staging at rest with all NLA tracks muted.
    rig["root"].location = (-1.65, 0.10, 0.0)
    rig["root"].rotation_euler = (0.0, 0.0, radians(5.0))
    SCENE.frame_set(0)
    bpy.ops.wm.save_as_mainfile(filepath=str(ART / "Beekeeper.blend"))

    print("BEEKEEPER OBJECTS", [(o.name, len(o.data.vertices)) for o in rig["objs"]])
    print("BEEKEEPER TRIS", sum(max(0, len(p.vertices) - 2) for o in rig["objs"] for p in o.data.polygons))
    for letter in ("A", "B", "C"):
        h, b = families[letter]["hive"], families[letter]["bees"]
        print(f"HIVE {letter} objects", len([o for o in [h, b] if o]), "tris",
              sum(max(0, len(p.vertices) - 2) for o in (h, b) for p in o.data.polygons))
    print("BEEYARD ROOT", beeyard_root.name)
    print("BEEHIVE TRIO", trio_root.name)


if __name__ == "__main__":
    main()
