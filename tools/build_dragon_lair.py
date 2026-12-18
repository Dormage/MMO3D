#!/usr/bin/env python3
"""Build the Black Dragon Lair, the closed boss cave and its portal.

Run headless from the project directory:
    BLENDER_USER_CONFIG=... BLENDER_USER_SCRIPTS=... BLENDER_USER_RESOURCES=... \
      blender -b --factory-startup --python-exit-code 1 -P tools/build_dragon_lair.py

Outputs:
    assets/worlds/dragon_lair/dragon_lair.glb
    art/dragon_lair/DragonLair.blend
    art/dragon_lair/textures/*.png
    art/dragon_lair/build_report.json

The cave is a closed, roofed chamber (about 40 m across) with a 29 m vault.  The
dragon enters in Godot at the origin; the portal sits on the south wall
(Blender -Y, glTF +Z).  Blender's -Y is glTF +Z after the exporter's Y-up
conversion, so the dragon and the player both face the portal at +Z in Godot.

The cave shell uses inward-facing normals and double-sided materials.  The
solid props (boulders, crystals, gold piles, portal frame) are closed meshes and
are recalculated outward; the flat rune and portal surfaces are built upward /
toward the room.
"""
import bpy
import bmesh
import json
import math
import random
import struct
import sys
import zlib
from math import sin, cos, pi, tau, radians, sqrt
from pathlib import Path

import numpy as np
from mathutils import Vector as V
from mathutils import noise as mnoise
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[1]
ASSET_DIR = ROOT / "assets/worlds/dragon_lair"
ART_DIR = ROOT / "art/dragon_lair"
TEX_DIR = ART_DIR / "textures"
GLB_OUT = ASSET_DIR / "dragon_lair.glb"
BLEND_OUT = ART_DIR / "DragonLair.blend"
REPORT_OUT = ART_DIR / "build_report.json"
for p in (ASSET_DIR, ART_DIR, TEX_DIR):
    p.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Scene
# ---------------------------------------------------------------------------
if "--factory-startup" in sys.argv:
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for s in list(bpy.data.scenes):
        if s != bpy.context.scene:
            bpy.data.scenes.remove(s)

scene = bpy.data.scenes.new("Dragon Lair")
bpy.context.window.scene = scene
scene.render.fps = 30
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = 1.0

la_col = bpy.data.collections.new("Dragon Lair")
scene.collection.children.link(la_col)
fx_col = bpy.data.collections.new("FX Anchors")
scene.collection.children.link(fx_col)

# ---------------------------------------------------------------------------
# Dimensions and shared functions
# ---------------------------------------------------------------------------
R_IN = 20.0                 # inner radius along the cardinal axes
SUPER_N = 3.2               # superellipse exponent: rounded-square cavern
H_WALL = 14.8               # mean wall shoulder height
H_PEAK = 29.4               # vault apex
N_ANG = 120
NW = 10                     # wall rings
ND = 14                     # vault rings
DOME_END = 0.94
FLOOR_HALF = 25.0
FLOOR_RUNE_Z = 0.026

PORTAL_Y = -18.70
PORTAL_Z = 4.00
PORTAL_R_OUT = 4.35
PORTAL_R_IN = 3.10
PORTAL_DEPTH = 1.10
PORTAL_FRONT = PORTAL_Y + PORTAL_DEPTH * 0.5


def smoothstep(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)


def cave_radius(theta):
    c, s = abs(cos(theta)), abs(sin(theta))
    r = R_IN / ((c ** SUPER_N + s ** SUPER_N) ** (1.0 / SUPER_N))
    irr = (1.0 + 0.050 * sin(3.0 * theta + 0.7)
           + 0.030 * sin(5.0 * theta + 2.1)
           + 0.020 * sin(9.0 * theta + 0.3)
           + 0.020 * sin(13.0 * theta + 1.0))
    return r * irr


def wall_height(theta):
    return (H_WALL + 1.05 * sin(2.0 * theta + 0.4)
            + 0.55 * sin(4.0 * theta + 1.4))


def wall_radius_at(theta, z):
    r0 = cave_radius(theta)
    hw = wall_height(theta)
    u = max(0.0, min(1.0, (z + 0.8) / (hw + 0.8)))
    r = r0 * (1.0 - 0.12 * u * u)
    s = sin(pi * u)
    if s > 0.0:
        n1 = mnoise.noise(V((cos(theta) * 2.3, sin(theta) * 2.3, u * 3.1 + 5.0)))
        n2 = mnoise.noise(V((cos(theta) * 5.1, sin(theta) * 5.1, u * 5.5 + 17.0)))
        r += (s ** 0.85) * (0.55 * n1 + 0.28 * n2)
        for lu, amp in ((0.28, 0.35), (0.55, 0.30), (0.80, 0.22)):
            r += amp * math.exp(-((u - lu) / 0.06) ** 2) * (0.5 + 0.5 * sin(theta * 5.0 + lu * 17.0))
    return r


def floor_height(x, y):
    # Keep the central arena (and the rune circle) dead flat; only the fringe
    # under the walls gets a little relief so the floor does not read as a plane.
    rr = sqrt(x * x + y * y)
    t = smoothstep(15.5, 20.0, rr)
    return t * (0.09 * sin(x * 0.43 + 0.8) * cos(y * 0.37 - 0.2)
                + 0.05 * sin(y * 0.7 + x * 0.19))


# ---------------------------------------------------------------------------
# Textures (seamless tiling, written as PNG next to the .blend)
# ---------------------------------------------------------------------------
def write_png(path, arr):
    arr = (np.clip(arr, 0.0, 1.0) * 255.0).astype(np.uint8)
    h, w, _ = arr.shape
    raw = b"".join(b"\x00" + arr[y].tobytes() for y in range(h))

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    path.write_bytes(png)


def periodic_noise(n, cells, seed):
    rng = np.random.default_rng(seed)
    g = rng.random((cells, cells))
    yy, xx = np.mgrid[0:n, 0:n]
    u = xx / n * cells
    v = yy / n * cells
    i = np.floor(u).astype(int)
    j = np.floor(v).astype(int)
    fx = u - i
    fy = v - j
    sx = fx * fx * (3.0 - 2.0 * fx)
    sy = fy * fy * (3.0 - 2.0 * fy)

    def G(a, b):
        return g[b % cells, a % cells]

    return ((G(i, j) * (1.0 - sx) + G(i + 1, j) * sx) * (1.0 - sy)
            + (G(i, j + 1) * (1.0 - sx) + G(i + 1, j + 1) * sx) * sy)


def fbm(n, base_cells, octaves, seed):
    total = np.zeros((n, n))
    amp = 1.0
    norm = 0.0
    for o in range(octaves):
        total += periodic_noise(n, base_cells * (2 ** o), seed + o * 101) * amp
        norm += amp
        amp *= 0.5
    return total / norm


def worley(n, cells, seed):
    rng = np.random.default_rng(seed)
    pts = rng.random((cells, cells, 2))
    yy, xx = np.mgrid[0:n, 0:n]
    gx = xx / n * cells
    gy = yy / n * cells
    f1 = np.full((n, n), 99.0)
    f2 = np.full((n, n), 99.0)
    bi = np.floor(gx).astype(int)
    bj = np.floor(gy).astype(int)
    for oy in (-1, 0, 1):
        for ox in (-1, 0, 1):
            ci = bi + ox
            cj = bj + oy
            p = pts[cj % cells, ci % cells]
            px = ci + p[..., 0]
            py = cj + p[..., 1]
            d = np.sqrt((gx - px) ** 2 + (gy - py) ** 2)
            m = d < f1
            f2 = np.where(m, f1, np.minimum(f2, d))
            f1 = np.where(m, d, f1)
    return f1, f2


def sstep_np(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


TEX_N = 1024

# Rock ----------------------------------------------------------------
n1 = fbm(TEX_N, 3, 6, 11)
n2 = fbm(TEX_N, 8, 5, 22)
w1, w2 = worley(TEX_N, 12, 5)
edge = w2 - w1
crack = 1.0 - sstep_np(0.0, 0.12, edge)
plate = sstep_np(0.0, 0.25, edge)
rock = np.zeros((TEX_N, TEX_N, 3))
rock[..., 0] = 0.085 + 0.075 * n1
rock[..., 1] = 0.070 + 0.055 * n2
rock[..., 2] = 0.130 + 0.100 * n1 + 0.040 * n2
rock *= (0.55 + 0.45 * plate)[..., None]
rock *= (1.0 - 0.72 * crack)[..., None]
fleck = sstep_np(0.72, 0.85, n2) * sstep_np(0.30, 0.60, fbm(TEX_N, 22, 3, 99))
rock[..., 0] += fleck * 0.12
rock[..., 1] += fleck * 0.08
rock[..., 2] += fleck * 0.22
rock *= 0.65
rock_path = TEX_DIR / "lair_rock.png"
write_png(rock_path, rock)

# Floor ---------------------------------------------------------------
f1 = fbm(TEX_N, 4, 6, 31)
f2 = fbm(TEX_N, 10, 5, 42)
w1, w2 = worley(TEX_N, 22, 7)
edge = w2 - w1
crack = 1.0 - sstep_np(0.0, 0.10, edge)
plate = sstep_np(0.0, 0.22, edge)
floor = np.zeros((TEX_N, TEX_N, 3))
floor[..., 0] = 0.065 + 0.045 * f1
floor[..., 1] = 0.060 + 0.035 * f2
floor[..., 2] = 0.085 + 0.055 * f1
ash = sstep_np(0.55, 0.80, f2)
floor = floor * (1.0 - 0.25 * ash[..., None]) + np.array([0.10, 0.095, 0.12]) * (0.35 * ash[..., None])
floor *= (0.60 + 0.40 * plate)[..., None]
floor *= (1.0 - 0.55 * crack)[..., None]
vein = sstep_np(0.62, 0.72, fbm(TEX_N, 5, 3, 66)) * (1.0 - sstep_np(0.02, 0.08, edge))
floor[..., 0] += vein * 0.12
floor[..., 1] += vein * 0.03
floor[..., 2] += vein * 0.20
floor *= 0.75
floor_path = TEX_DIR / "lair_floor.png"
write_png(floor_path, floor)

# Portal swirl --------------------------------------------------------
PN = 512
yy, xx = np.mgrid[0:PN, 0:PN]
px = (xx + 0.5) / PN * 2.0 - 1.0
py = (yy + 0.5) / PN * 2.0 - 1.0
rr = np.sqrt(px * px + py * py)
th = np.arctan2(py, px)
sw = np.sin(th * 4.0 + rr * 14.0 + np.sin(rr * 9.0) * 2.0)
sw2 = np.sin(th * 7.0 - rr * 18.0 + 1.3)
core = np.exp(-(rr / 0.55) ** 2)
portal = np.zeros((PN, PN, 3))
portal[..., 0] = 0.45 + 0.35 * sw
portal[..., 1] = 0.20 + 0.30 * core + 0.12 * sw2
portal[..., 2] = 0.95 + 0.05 * sw
portal *= (0.35 + 0.65 * sstep_np(0.15, 0.85, rr))[..., None]
portal *= (1.0 - sstep_np(0.55, 0.97, rr) * 0.95)[..., None]
portal += np.array([0.10, 0.30, 0.50]) * core[..., None] * 0.5
portal *= 0.50
portal_path = TEX_DIR / "lair_portal.png"
write_png(portal_path, portal)


def load_image(path, name):
    img = bpy.data.images.load(str(path), check_existing=False)
    img.name = name
    img.colorspace_settings.name = "sRGB"
    img.pack()
    return img


IMG_ROCK = load_image(rock_path, "T_LairRock")
IMG_FLOOR = load_image(floor_path, "T_LairFloor")
IMG_PORTAL = load_image(portal_path, "T_LairPortal")

# ---------------------------------------------------------------------------
# Materials.  Names deliberately avoid the region-map glow patterns ("rune",
# "prop_glow", "crystal") so the lair's lighting stays controlled here.
# ---------------------------------------------------------------------------
MATS = {}


def make_material(name, base=(0.5, 0.5, 0.5), rough=0.7, metal=0.0, emission=None,
                  emission_strength=0.0, image=None, emit_image=False,
                  double_sided=False, alpha=1.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.use_backface_culling = not double_sided
    mat.blend_method = "OPAQUE"
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (base[0], base[1], base[2], 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if alpha < 1.0:
        bsdf.inputs["Alpha"].default_value = alpha
        mat.blend_method = "BLEND"
    if image is not None:
        tex = mat.node_tree.nodes.new("ShaderNodeTexImage")
        tex.image = image
        tex.interpolation = "Linear"
        mat.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        if emit_image:
            mat.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
    if emission is not None:
        bsdf.inputs["Emission Color"].default_value = (emission[0], emission[1], emission[2], 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    elif emit_image:
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    mat.diffuse_color = (base[0], base[1], base[2], 1.0)
    MATS[name] = mat
    return mat


make_material("Lair_Rock", base=(0.10, 0.08, 0.16), rough=0.86, metal=0.0,
              image=IMG_ROCK, double_sided=True)
make_material("Lair_Floor", base=(0.07, 0.065, 0.09), rough=0.78, metal=0.04,
              image=IMG_FLOOR, double_sided=True)
make_material("Lair_Obsidian", base=(0.022, 0.014, 0.045), rough=0.20, metal=0.35)
make_material("Lair_Gold", base=(0.70, 0.47, 0.14), rough=0.27, metal=0.92)
make_material("Lair_Iron", base=(0.12, 0.11, 0.14), rough=0.46, metal=0.82)
make_material("Lair_Bone", base=(0.58, 0.52, 0.40), rough=0.80, metal=0.0)
make_material("Lair_GlyphViolet", base=(0.08, 0.03, 0.16), rough=0.30, metal=0.0,
              emission=(0.28, 0.06, 1.0), emission_strength=1.1, double_sided=True)
make_material("Lair_GlyphCyan", base=(0.03, 0.10, 0.16), rough=0.30, metal=0.0,
              emission=(0.02, 0.25, 1.0), emission_strength=0.9, double_sided=True)
make_material("Lair_ShardViolet", base=(0.05, 0.015, 0.14), rough=0.24, metal=0.0,
              emission=(0.22, 0.05, 1.0), emission_strength=0.45)
make_material("Lair_ShardBlue", base=(0.01, 0.04, 0.14), rough=0.24, metal=0.0,
              emission=(0.03, 0.12, 1.0), emission_strength=0.40)
make_material("Lair_ShardPale", base=(0.12, 0.09, 0.24), rough=0.20, metal=0.0,
              emission=(0.22, 0.14, 1.0), emission_strength=0.25)
make_material("Lair_PortalSurface", base=(0.18, 0.09, 0.36), rough=0.75, metal=0.0,
              image=IMG_PORTAL, emit_image=True, emission_strength=0.9, double_sided=True)


# ---------------------------------------------------------------------------
# Mesh builder
# ---------------------------------------------------------------------------
class MB:
    """Accumulates faces with per-face materials, then creates one mesh object."""

    def __init__(self, name):
        self.name = name
        self.verts = []
        self.faces = []
        self.fmats = []
        self.smooth = []

    def v(self, x, y, z):
        self.verts.append((float(x), float(y), float(z)))
        return len(self.verts) - 1

    def tri(self, a, b, c, mat, smooth=False):
        self.faces.append((a, b, c))
        self.fmats.append(mat)
        self.smooth.append(smooth)

    def quad(self, a, b, c, d, mat, smooth=False):
        self.faces.append((a, b, c, d))
        self.fmats.append(mat)
        self.smooth.append(smooth)

    def build(self, uv_mode="tri", uv_scale=10.0, recalc=False, target_col=None):
        used = []
        for m in self.fmats:
            if m not in used:
                used.append(m)
        mesh = bpy.data.meshes.new(self.name + "Mesh")
        mesh.from_pydata(self.verts, [], self.faces)
        mesh.update(calc_edges=True)
        for m in used:
            mesh.materials.append(MATS[m])
        midx = {m: i for i, m in enumerate(used)}
        for poly, m, sm in zip(mesh.polygons, self.fmats, self.smooth):
            poly.material_index = midx[m]
            poly.use_smooth = sm

        uv = mesh.uv_layers.new(name="UVMap")
        loops = mesh.loops
        for poly in mesh.polygons:
            nx, ny, nz = abs(poly.normal.x), abs(poly.normal.y), abs(poly.normal.z)
            for li in poly.loop_indices:
                co = mesh.vertices[loops[li].vertex_index].co
                if uv_mode == "floor":
                    u, v = co.x / uv_scale, co.y / uv_scale
                elif uv_mode == "portal":
                    u = 0.5 + co.x / (2.0 * PORTAL_R_IN)
                    v = 0.5 + (co.z - PORTAL_Z) / (2.0 * PORTAL_R_IN)
                else:
                    if nz >= nx and nz >= ny:
                        u, v = co.x / uv_scale, co.y / uv_scale
                    elif nx >= ny:
                        u, v = co.y / uv_scale, co.z / uv_scale
                    else:
                        u, v = co.x / uv_scale, co.z / uv_scale
                uv.data[li].uv = (u, v)

        if recalc:
            bm = bmesh.new()
            bm.from_mesh(mesh)
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            bm.to_mesh(mesh)
            bm.free()
        mesh.update()

        ob = bpy.data.objects.new(self.name, mesh)
        (target_col or la_col).objects.link(ob)
        return ob


# ---------------------------------------------------------------------------
# Floor
# ---------------------------------------------------------------------------
def build_floor():
    mb = MB("SM_Ground")
    n = 64
    vids = []
    for iy in range(n + 1):
        y = -FLOOR_HALF + 2.0 * FLOOR_HALF * iy / n
        row = []
        for ix in range(n + 1):
            x = -FLOOR_HALF + 2.0 * FLOOR_HALF * ix / n
            row.append(mb.v(x, y, floor_height(x, y)))
        vids.append(row)
    for iy in range(n):
        for ix in range(n):
            a = vids[iy][ix]
            b = vids[iy][ix + 1]
            c = vids[iy + 1][ix + 1]
            d = vids[iy + 1][ix]
            mb.quad(a, b, c, d, "Lair_Floor", smooth=True)
    return mb.build(uv_mode="floor", uv_scale=11.0)


# ---------------------------------------------------------------------------
# Cave shell: inward-facing walls and vault
# ---------------------------------------------------------------------------
def build_cave():
    mb = MB("SM_Cave")
    vids = []
    for i in range(N_ANG):
        theta = tau * i / N_ANG
        th = theta
        r0 = cave_radius(th)
        hw = wall_height(th)
        r1 = r0 * 0.88
        col = []
        for j in range(NW + 1):
            u = j / NW
            z = -0.8 + (hw + 0.8) * u
            s = sin(pi * u)
            r = r0 * (1.0 - 0.12 * u * u)
            if s > 0.0:
                n1 = mnoise.noise(V((cos(th) * 2.3, sin(th) * 2.3, u * 3.1 + 5.0)))
                n2 = mnoise.noise(V((cos(th) * 5.1, sin(th) * 5.1, u * 5.5 + 17.0)))
                r += (s ** 0.85) * (0.55 * n1 + 0.28 * n2)
                for lu, amp in ((0.28, 0.35), (0.55, 0.30), (0.80, 0.22)):
                    r += amp * math.exp(-((u - lu) / 0.06) ** 2) * (0.5 + 0.5 * sin(th * 5.0 + lu * 17.0))
            col.append(mb.v(r * cos(th), r * sin(th), z))
        for k in range(1, ND + 1):
            v = k / ND
            phi = v * DOME_END * pi * 0.5
            r = r1 * cos(phi)
            z = hw + (H_PEAK - hw) * sin(phi)
            amp = sin(pi * v)
            if amp > 0.0:
                r *= 1.0 + 0.09 * amp * mnoise.noise(V((cos(th) * 2.6, sin(th) * 2.6, v * 3.5 + 8.0)))
                z += 0.80 * amp * mnoise.noise(V((cos(th) * 3.3, sin(th) * 3.3, v * 4.2 + 21.0)))
            col.append(mb.v(r * cos(th), r * sin(th), z))
        vids.append(col)

    rows = NW + ND + 1
    # Row 0..NW are the wall, NW..NW+ND the vault.  Vertex row NW is the shoulder.
    for i in range(N_ANG):
        ni = (i + 1) % N_ANG
        for j in range(rows - 1):
            a = vids[i][j]
            b = vids[i][j + 1]
            c = vids[ni][j + 1]
            d = vids[ni][j]
            mb.quad(a, b, c, d, "Lair_Rock", smooth=False)
    apex = mb.v(0.0, 0.0, H_PEAK + 0.30)
    for i in range(N_ANG):
        ni = (i + 1) % N_ANG
        mb.tri(vids[i][rows - 1], apex, vids[ni][rows - 1], "Lair_Rock", smooth=False)
    ob = mb.build(uv_mode="tri", uv_scale=16.0)
    return ob


# ---------------------------------------------------------------------------
# Portal frame, plinth and flat portal surface
# ---------------------------------------------------------------------------
def add_ring_profile(mb, y0, z0, r_mid, radial_half, depth_half, mat, seg=96, sides=8):
    prof = []
    for k in range(sides):
        ang = tau * k / sides
        a = math.cos(ang)
        b = math.sin(ang)
        # squarish cross-section, chamfered at 45 degrees
        ra = radial_half * (1.0 if abs(a) > abs(b) else 0.80)
        rb = depth_half * (1.0 if abs(b) > abs(a) else 0.80)
        prof.append((radial_half * (1 if a > 0 else -1) if abs(a) >= abs(b) else ra * (1 if a > 0 else -1),
                     depth_half * (1 if b > 0 else -1) if abs(b) >= abs(a) else rb * (1 if b > 0 else -1)))
    # Simpler, explicit octagonal profile (radial offset, y offset).
    prof = [(-radial_half * 0.80, -depth_half),
            (radial_half * 0.80, -depth_half),
            (radial_half, -depth_half * 0.60),
            (radial_half, depth_half * 0.60),
            (radial_half * 0.80, depth_half),
            (-radial_half * 0.80, depth_half),
            (-radial_half, depth_half * 0.60),
            (-radial_half, -depth_half * 0.60)]
    vids = []
    for i in range(seg):
        th = tau * i / seg
        row = []
        for a, b in prof:
            rr = r_mid + a
            row.append(mb.v(rr * cos(th), y0 + b, z0 + rr * sin(th)))
        vids.append(row)
    for i in range(seg):
        ni = (i + 1) % seg
        for k in range(sides):
            nk = (k + 1) % sides
            mb.quad(vids[i][k], vids[i][nk], vids[ni][nk], vids[ni][k], mat)


def add_oriented_box(mb, center, u, v, w, half_u, half_v, half_w, mat):
    c = V(center)
    u = V(u).normalized() * half_u
    v = V(v).normalized() * half_v
    w = V(w).normalized() * half_w
    pts = []
    for su in (-1, 1):
        for sv in (-1, 1):
            for sw in (-1, 1):
                pts.append(mb.v(*(c + u * su + v * sv + w * sw)))
    # index layout: index = ((su>0)*4 + (sv>0)*2 + (sw>0))
    idx = {(-1, -1, -1): 0, (-1, -1, 1): 1, (-1, 1, -1): 2, (-1, 1, 1): 3,
           (1, -1, -1): 4, (1, -1, 1): 5, (1, 1, -1): 6, (1, 1, 1): 7}
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1),
         (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    for q in f:
        mb.quad(pts[q[0]], pts[q[1]], pts[q[2]], pts[q[3]], mat)


def add_portal_frame():
    mb = MB("SM_Portal")
    add_ring_profile(mb, PORTAL_Y, PORTAL_Z, (PORTAL_R_OUT + PORTAL_R_IN) * 0.5,
                     (PORTAL_R_OUT - PORTAL_R_IN) * 0.5, PORTAL_DEPTH * 0.5,
                     "Lair_Obsidian", seg=96, sides=8)
    # Front rune inlays.  Each glyph is a small angular pattern of glowing
    # bars just proud of the north face of the ring; the bottom third is left
    # for the threshold.
    glyph_patterns = [
        [(-0.05, 0.00, 0.30, 0.055, 0), (0.10, 0.16, 0.20, 0.050, 75),
         (0.10, -0.16, 0.20, 0.050, -75)],
        [(-0.08, 0.00, 0.30, 0.055, 90), (0.06, 0.15, 0.20, 0.050, 35),
         (0.06, -0.15, 0.20, 0.050, -35)],
        [(-0.12, 0.08, 0.28, 0.055, 50), (-0.12, -0.08, 0.28, 0.050, -50),
         (0.14, 0.00, 0.24, 0.050, 0)],
        [(0.00, 0.00, 0.34, 0.050, 0), (0.00, 0.00, 0.34, 0.050, 90)],
        [(0.10, 0.00, 0.24, 0.050, 0), (0.10, 0.00, 0.28, 0.050, 90),
         (-0.06, 0.16, 0.20, 0.045, 45)],
        [(-0.10, 0.15, 0.20, 0.050, 0), (-0.10, -0.15, 0.20, 0.050, 0),
         (0.14, 0.00, 0.26, 0.050, 90), (0.00, 0.00, 0.26, 0.050, 90)],
    ]
    for j, deg in enumerate([0, 30, 60, 90, 120, 150, 180, 210, 330]):
        th = radians(deg)
        radial = V((cos(th), 0.0, sin(th)))
        tangent = V((-sin(th), 0.0, cos(th)))
        mid = V(((PORTAL_R_OUT + PORTAL_R_IN) * 0.5 * cos(th),
                 PORTAL_FRONT + 0.075,
                 PORTAL_Z + (PORTAL_R_OUT + PORTAL_R_IN) * 0.5 * sin(th)))
        mat = "Lair_GlyphViolet" if (deg // 30) % 2 == 0 else "Lair_GlyphCyan"
        for bi, (ro, to, length, width, ang) in enumerate(glyph_patterns[j % len(glyph_patterns)]):
            ca, sa = cos(radians(ang)), sin(radians(ang))
            u = radial * ca + tangent * sa
            v = radial * (-sa) + tangent * ca
            c = mid + radial * ro + tangent * to
            # Embed the bar backs into the ring face and step each bar 8 mm
            # forward.  The old bars floated 4.5 cm proud and overlapped each
            # other coplanar (QA: 59 glyph z-fight pairs).
            c.y = PORTAL_FRONT + 0.008 * bi
            add_oriented_box(mb, c, u, v, V((0, 1, 0)), length, width, 0.030, mat)
    # Low threshold under the ring, slightly into the cave.
    sx, sy, sz = 4.9, 1.0, 0.34
    cy = PORTAL_Y + 0.55
    cz = 0.17
    add_oriented_box(mb, (0, cy, cz), (1, 0, 0), (0, 1, 0), (0, 0, 1), sx, sy, sz, "Lair_Rock")
    # A few obsidian blocks holding the threshold.
    for sx in (-1, 1):
        # Inset in Y from the 2.0 m deep rock slab: matching depths made the
        # front and back faces coplanar (QA: 10 Rock/Obsidian z-fight pairs).
        add_oriented_box(mb, (sx * 3.4, PORTAL_Y + 0.55, 0.55),
                         (1, 0, 0), (0, 1, 0), (0, 0, 1), 0.65, 0.80, 0.35, "Lair_Obsidian")
    ob = mb.build(uv_mode="tri", uv_scale=10.0, recalc=True)

    # Flat swirling portal, filling the inner opening.
    mbp = MB("SM_PortalSurface")
    seg = 64
    c = mbp.v(0.0, PORTAL_Y - 0.05, PORTAL_Z)
    ring = []
    for i in range(seg):
        th = tau * i / seg
        ring.append(mbp.v((PORTAL_R_IN - 0.04) * cos(th), PORTAL_Y - 0.05,
                          PORTAL_Z + (PORTAL_R_IN - 0.04) * sin(th)))
    for i in range(seg):
        ni = (i + 1) % seg
        # +Y-facing (front/north) winding
        mbp.tri(c, ring[ni], ring[i], "Lair_PortalSurface")
    # A thin glowing rim around the vortex, just inside the obsidian ring.
    rim_in, rim_out = PORTAL_R_IN - 0.10, PORTAL_R_IN - 0.01
    for i in range(seg):
        t0, t1 = tau * i / seg, tau * (i + 1) / seg
        i0 = mbp.v(rim_in * cos(t0), PORTAL_Y - 0.065, PORTAL_Z + rim_in * sin(t0))
        i1 = mbp.v(rim_in * cos(t1), PORTAL_Y - 0.065, PORTAL_Z + rim_in * sin(t1))
        o1 = mbp.v(rim_out * cos(t1), PORTAL_Y - 0.065, PORTAL_Z + rim_out * sin(t1))
        o0 = mbp.v(rim_out * cos(t0), PORTAL_Y - 0.065, PORTAL_Z + rim_out * sin(t0))
        mbp.quad(i0, i1, o1, o0, "Lair_GlyphCyan")
    mbp.build(uv_mode="portal", uv_scale=1.0)
    return ob


# ---------------------------------------------------------------------------
# Crystals, rocks, gold and bones
# ---------------------------------------------------------------------------
def add_rock(mb, cx, cy, cz, rx, ry, rz, mat="Lair_Rock", seed=0, sides=8, rings=6, bump=0.18):
    rng = random.Random(seed)
    cols = []
    for k in range(rings - 1):
        lat = -pi * 0.5 + pi * (k + 1) / rings
        c = sin(lat)
        cc = cos(lat)
        row = []
        for i in range(sides):
            ang = tau * i / sides
            fac = 1.0 + bump * (rng.random() - 0.5) * 2.0
            row.append(mb.v(cx + rx * cc * cos(ang) * fac,
                            cy + ry * cc * sin(ang) * fac,
                            cz + rz * c * fac))
        cols.append(row)
    bot = mb.v(cx, cy, cz - rz)
    top = mb.v(cx, cy, cz + rz)
    for i in range(sides):
        ni = (i + 1) % sides
        mb.tri(bot, cols[0][ni], cols[0][i], mat)
        mb.tri(top, cols[-1][i], cols[-1][ni], mat)
    for k in range(len(cols) - 1):
        for i in range(sides):
            ni = (i + 1) % sides
            mb.quad(cols[k][i], cols[k][ni], cols[k + 1][ni], cols[k + 1][i], mat)


def add_spire(mb, bx, by, base_z, height, base_r, tip_r, mat="Lair_Rock", seed=0,
              sides=7, rings=5, direction=1.0, embed=0.35):
    rng = random.Random(seed)
    rows = []
    for k in range(rings + 1):
        u = k / rings
        z = base_z + direction * height * u
        r = base_r + (tip_r - base_r) * (u ** 0.8)
        r *= 1.0 + 0.16 * (rng.random() - 0.5) * (1.0 - u * 0.7)
        ox = rng.uniform(-0.18, 0.18) * base_r * u
        oy = rng.uniform(-0.18, 0.18) * base_r * u
        row = []
        for i in range(sides):
            ang = tau * i / sides + rng.uniform(-0.08, 0.08)
            rr = r * (0.92 + rng.random() * 0.16)
            row.append(mb.v(bx + ox + rr * cos(ang), by + oy + rr * sin(ang), z))
        rows.append(row)
    base_center = mb.v(bx, by, base_z - direction * embed)
    tip_center = mb.v(bx, by, base_z + direction * height)
    # base cap
    for i in range(sides):
        ni = (i + 1) % sides
        mb.tri(base_center, rows[0][ni], rows[0][i], mat)
    for k in range(rings):
        for i in range(sides):
            ni = (i + 1) % sides
            mb.quad(rows[k][i], rows[k][ni], rows[k + 1][ni], rows[k + 1][i], mat)
    for i in range(sides):
        ni = (i + 1) % sides
        mb.tri(rows[-1][i], rows[-1][ni], tip_center, mat)


def add_crystal(mb, base, tip, radius, mat, tipmat, seed=0, sides=6, base_cap=True):
    rng = random.Random(seed)
    b = V(base)
    t = V(tip)
    axis = t - b
    length = axis.length
    if length < 1e-5:
        return
    tdir = axis / length
    # orthonormal basis around the axis
    helper = V((0, 0, 1)) if abs(tdir.z) < 0.9 else V((1, 0, 0))
    u = tdir.cross(helper).normalized()
    v = tdir.cross(u).normalized()
    stops = [0.0, 0.30, 0.62, 0.86]
    radii = [radius * 0.92, radius, radius * 0.72, radius * 0.30]
    rows = []
    for si, (tt, rr) in enumerate(zip(stops, radii)):
        center = b + tdir * length * tt
        row = []
        twist = rng.uniform(0.0, 0.4)
        for i in range(sides):
            ang = tau * i / sides + twist + si * 0.15
            fac = 0.90 + rng.random() * 0.18
            p = center + (u * cos(ang) + v * sin(ang)) * rr * fac
            row.append(mb.v(*p))
        rows.append(row)
    base_c = mb.v(*(b - tdir * 0.18)) if base_cap else None
    tip_c = mb.v(*t)
    if base_cap:
        for i in range(sides):
            ni = (i + 1) % sides
            mb.tri(base_c, rows[0][ni], rows[0][i], mat)
    for k in range(len(rows) - 1):
        for i in range(sides):
            ni = (i + 1) % sides
            m = mat if k < len(rows) - 2 else tipmat
            mb.quad(rows[k][i], rows[k][ni], rows[k + 1][ni], rows[k + 1][i], m)
    for i in range(sides):
        ni = (i + 1) % sides
        mb.tri(rows[-1][i], rows[-1][ni], tip_c, tipmat)


def add_crystal_cluster(mb, cx, cy, base_z, main_mat, seed, anchor_name=None,
                        anchor_color="Violet", anchor_parent=None, count=9, size=1.0):
    rng = random.Random(seed)
    # a low rock plinth of its own
    add_rock(mb, cx, cy, 0.35 * size, 2.3 * size, 2.0 * size, 0.95 * size,
             "Lair_Rock", seed + 1, sides=9, rings=6, bump=0.22)
    z0 = base_z + 0.95 * size
    top = 0.0
    for i in range(count):
        rr = (rng.random() ** 0.65) * 1.9 * size
        aa = rng.uniform(0.0, tau)
        bx = cx + rr * cos(aa)
        by = cy + rr * sin(aa)
        h = rng.uniform(1.6, 5.8) * size
        if rr > 1.2 * size:
            h *= 0.65
        if i == 0:
            h = 6.3 * size
            bx, by = cx + 0.25 * size, cy - 0.15 * size
            rr = 0.4 * size
        r = (0.32 + 0.14 * h / max(1.0, size)) * rng.uniform(0.8, 1.15)
        if h < 2.5:
            r *= 0.8
        out = V((bx - cx, by - cy, 0.0))
        if out.length > 0.01:
            out = out.normalized()
        lean = out * rng.uniform(0.15, 0.65) * size
        tip = (bx + lean.x, by + lean.y, z0 + h)
        mat = main_mat
        if rng.random() < 0.22:
            mat = "Lair_ShardBlue" if main_mat != "Lair_ShardBlue" else "Lair_ShardViolet"
        # The base sits inside the rock plinth; its cap is hidden, and two
        # coincident caps produced a coplanar ShardBlue pair (QA: 1 pair).
        add_crystal(mb, (bx, by, z0 - 0.35 * size), tip, r, mat, "Lair_ShardPale",
                    seed=seed * 1000 + i, sides=6, base_cap=False)
        top = max(top, z0 + h)
    if anchor_name:
        add_empty(anchor_name, (cx, cy, max(2.0, 0.5 * top + 1.0)), anchor_parent)
    return top


def add_gold_pile(mb, cx, cy, rx, ry, height, seed):
    rng = random.Random(seed)
    n = 20
    v0 = len(mb.verts)
    f0 = len(mb.faces)
    rows = []
    for k in range(7):
        u = k / 6.0
        z = -0.15 + height * (u ** 0.85)
        fac = (1.0 - u) ** 0.62
        if k == 6:
            # A zero-radius top ring collapsed 20 caps per pile into 40
            # degenerate faces (and 40 zero-area UV faces).  Keep a tiny ring.
            fac = 0.02
        row = []
        for i in range(n):
            ang = tau * i / n
            bump = 1.0 + 0.12 * (rng.random() - 0.5)
            row.append(mb.v(cx + rx * fac * bump * cos(ang),
                            cy + ry * fac * bump * sin(ang),
                            z + 0.06 * (rng.random() - 0.5)))
        rows.append(row)
    top = mb.v(cx, cy, height)
    base_c = mb.v(cx, cy, -0.35)
    for i in range(n):
        ni = (i + 1) % n
        mb.tri(base_c, rows[0][ni], rows[0][i], "Lair_Gold")
    for k in range(len(rows) - 1):
        for i in range(n):
            ni = (i + 1) % n
            mb.quad(rows[k][i], rows[k][ni], rows[k + 1][ni], rows[k + 1][i], "Lair_Gold")
    for i in range(n):
        ni = (i + 1) % n
        mb.tri(rows[-1][i], rows[-1][ni], top, "Lair_Gold")
    # BVH of this pile only, used to seat the scattered coins on its surface.
    pile_verts = [V(v) for v in mb.verts[v0:]]
    pile_tris = []
    for face in mb.faces[f0:]:
        local = tuple(i - v0 for i in face)
        if len(local) == 3:
            pile_tris.append(local)
        else:
            pile_tris.append((local[0], local[1], local[2]))
            pile_tris.append((local[0], local[2], local[3]))
    return BVHTree.FromPolygons(pile_verts, pile_tris, epsilon=0.0)


def add_coin(mb, x, y, surface_z, r, thick, mat="Lair_Gold", seed=0, sides=7):
    """A tilted gold disc seated on the supplied surface height.

    surface_z is the top of the floor/pile under the coin, not the coin's
    centre.  The lowest local point is sunk 1.5 cm below it so the disc always
    penetrates the supporting mesh (QA: no floating coins) instead of hovering
    at the old random heights.  Random tilt prevents overlapping coins from
    presenting exactly coplanar top faces.
    """
    rng = random.Random(seed)
    tx = rng.uniform(-0.18, 0.18)
    ty = rng.uniform(-0.18, 0.18)
    spin = rng.uniform(0.0, tau)
    csp, ssp = cos(spin), sin(spin)
    ctx, stx = cos(tx), sin(tx)
    cty, sty = cos(ty), sin(ty)

    def local(lx, ly, lz):
        x1 = lx * csp - ly * ssp
        y1 = lx * ssp + ly * csp
        y2 = y1 * ctx - lz * stx
        z2 = y1 * stx + lz * ctx
        x3 = x1 * cty + z2 * sty
        z3 = -x1 * sty + z2 * cty
        return x3, y2, z3

    pts = [local(0, 0, -thick), local(0, 0, thick)]
    for i in range(sides):
        a = tau * i / sides + rng.uniform(0, 0.2)
        rr = r * rng.uniform(0.86, 1.06)
        pts.append(local(rr * cos(a), rr * sin(a), -thick * 0.7))
        pts.append(local(rr * cos(a), rr * sin(a), thick * 0.7))
    zc = surface_z - min(p[2] for p in pts) - 0.015
    ids = [mb.v(x + p[0], y + p[1], zc + p[2]) for p in pts]
    bot_c, top_c = ids[0], ids[1]
    ring = [(ids[2 + i * 2], ids[3 + i * 2]) for i in range(sides)]
    for i in range(sides):
        ni = (i + 1) % sides
        mb.tri(bot_c, ring[ni][0], ring[i][0], mat)
        mb.tri(top_c, ring[i][1], ring[ni][1], mat)
        mb.quad(ring[i][0], ring[ni][0], ring[ni][1], ring[i][1], mat)


def add_sphere(mb, center, r, mat, seed=0, sides=8, rings=5):
    add_rock(mb, center[0], center[1], center[2], r, r, r, mat, seed, sides=sides,
             rings=rings, bump=0.08)


def add_capsule(mb, a, b, r1, r2, mat, sides=6):
    a = V(a)
    b = V(b)
    axis = b - a
    L = axis.length
    if L < 1e-5:
        return
    t = axis / L
    helper = V((0, 0, 1)) if abs(t.z) < 0.9 else V((1, 0, 0))
    u = t.cross(helper).normalized()
    v = t.cross(u).normalized()
    rows = []
    for center, rr in ((a, r1), (b, r2)):
        row = []
        for i in range(sides):
            ang = tau * i / sides
            row.append(mb.v(*(center + (u * cos(ang) + v * sin(ang)) * rr)))
        rows.append(row)
    ca = mb.v(*(a - t * r1 * 0.5))
    cb = mb.v(*(b + t * r2 * 0.5))
    for i in range(sides):
        ni = (i + 1) % sides
        mb.tri(ca, rows[0][ni], rows[0][i], mat)
        mb.tri(cb, rows[1][i], rows[1][ni], mat)
        mb.quad(rows[0][i], rows[0][ni], rows[1][ni], rows[1][i], mat)


def add_bone(mb, a, b, r, mat="Lair_Bone", seed=0):
    add_capsule(mb, a, b, r, r * 0.85, mat, sides=6)
    add_sphere(mb, a, r * 1.5, mat, seed, sides=7, rings=4)
    add_sphere(mb, b, r * 1.35, mat, seed + 1, sides=7, rings=4)


# ---------------------------------------------------------------------------
# Empty anchors
# ---------------------------------------------------------------------------
def add_empty(name, pos, parent_col=None):
    ob = bpy.data.objects.new(name, None)
    ob.empty_display_type = "PLAIN_AXES"
    ob.empty_display_size = 0.45
    (parent_col or fx_col).objects.link(ob)
    ob.location = pos
    return ob


# ---------------------------------------------------------------------------
# Build the floor and shell
# ---------------------------------------------------------------------------
floor_ob = build_floor()
cave_ob = build_cave()
portal_ob = add_portal_frame()

# ---------------------------------------------------------------------------
# Rune floor
# ---------------------------------------------------------------------------
def flat_ring(mb, r0, r1, z, mat, segs=120, a0=0.0, a1=tau):
    for i in range(segs):
        t0 = a0 + (a1 - a0) * i / segs
        t1 = a0 + (a1 - a0) * (i + 1) / segs
        inside0 = mb.v(r0 * cos(t0), r0 * sin(t0), z)
        outside0 = mb.v(r1 * cos(t0), r1 * sin(t0), z)
        outside1 = mb.v(r1 * cos(t1), r1 * sin(t1), z)
        inside1 = mb.v(r0 * cos(t1), r0 * sin(t1), z)
        mb.quad(inside0, outside0, outside1, inside1, mat)


def flat_arc_strip(mb, r0, r1, a0, a1, z, mat, segs=8):
    for i in range(segs):
        t0 = a0 + (a1 - a0) * i / segs
        t1 = a0 + (a1 - a0) * (i + 1) / segs
        a = mb.v(r0 * cos(t0), r0 * sin(t0), z)
        b = mb.v(r1 * cos(t0), r1 * sin(t0), z)
        c = mb.v(r1 * cos(t1), r1 * sin(t1), z)
        d = mb.v(r0 * cos(t1), r0 * sin(t1), z)
        mb.quad(a, b, c, d, mat)


def flat_glyph(mb, theta, r, size, mat, z=FLOOR_RUNE_Z + 0.006):
    # small cluster of bars at an angle, tangent + radial
    radial = V((cos(theta), sin(theta), 0))
    tangent = V((-sin(theta), cos(theta), 0))
    c = radial * r
    def bar(offset_r, offset_t, half_r, half_t):
        ctr = c + radial * offset_r + tangent * offset_t
        p = []
        for sr, st in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            p.append(mb.v(ctr.x + radial.x * half_r * sr + tangent.x * half_t * st,
                          ctr.y + radial.y * half_r * sr + tangent.y * half_t * st, z))
        mb.quad(p[0], p[1], p[2], p[3], mat)
    bar(0.0, 0.0, size * 0.34, size * 0.07)
    bar(-size * 0.08, -size * 0.18, size * 0.20, size * 0.06)
    bar(-size * 0.08, size * 0.18, size * 0.20, size * 0.06)
    if int(theta * 1000) % 3 == 0:
        # Kept clear of the centre bar.  At the old radius 0.24 this bar
        # overlapped it on the same z plane (QA: 10 coplanar glyph pairs).
        bar(size * 0.42, 0.0, size * 0.06, size * 0.22)


rune_mb = MB("SM_Glyphs")
# dark base band under the glowing circles
flat_ring(rune_mb, 13.55, 14.45, 0.015, "Lair_Obsidian")
flat_ring(rune_mb, 8.65, 8.78, 0.016, "Lair_Obsidian")
# glowing rings
flat_ring(rune_mb, 13.72, 13.86, FLOOR_RUNE_Z, "Lair_GlyphViolet")
flat_ring(rune_mb, 14.08, 14.16, FLOOR_RUNE_Z, "Lair_GlyphCyan")
flat_ring(rune_mb, 8.70, 8.76, FLOOR_RUNE_Z, "Lair_GlyphViolet")
# radial ticks and runes
for i in range(48):
    th = tau * i / 48
    flat_arc_strip(rune_mb, 12.95, 13.65, th - 0.006, th + 0.006, FLOOR_RUNE_Z, "Lair_GlyphViolet", segs=1)
for i in range(24):
    th = tau * (i + 0.5) / 24
    mat = "Lair_GlyphViolet" if i % 3 else "Lair_GlyphCyan"
    flat_glyph(rune_mb, th, 12.25, 0.46, mat)
# central ring and a simple eight-point star under the dragon
flat_ring(rune_mb, 3.1, 3.22, FLOOR_RUNE_Z, "Lair_GlyphCyan")
flat_ring(rune_mb, 2.2, 2.27, FLOOR_RUNE_Z, "Lair_GlyphViolet")
for i in range(8):
    th = tau * i / 8
    radial = V((cos(th), sin(th), 0))
    tangent = V((-sin(th), cos(th), 0))
    p = []
    for rr, tt in ((2.35, 0.0), (3.05, 0.14), (3.05, -0.14)):
        q = radial * rr + tangent * tt
        p.append(rune_mb.v(q.x, q.y, FLOOR_RUNE_Z))
    rune_mb.tri(p[0], p[1], p[2], "Lair_GlyphViolet")
rune_mb.build(uv_mode="floor", uv_scale=6.0)


# ---------------------------------------------------------------------------
# Solid rocks, crystal clusters, gold
# ---------------------------------------------------------------------------
rocks_mb = MB("SM_Rocks")
props_mb = MB("SM_Props")

# Boulders around the foot of the wall.
BOULDER_ANGLES = [8, 32, 58, 86, 112, 138, 162, 188, 214, 238, 302, 328, 348]
for k, deg in enumerate(BOULDER_ANGLES):
    th = radians(deg)
    rr = (cave_radius(th) - 1.7) * (0.94 + 0.05 * ((k * 7) % 5) / 4.0)
    bx, by = rr * cos(th), rr * sin(th)
    rng = random.Random(300 + k)
    sx = rng.uniform(1.6, 3.0)
    sy = rng.uniform(1.5, 2.6)
    sz = rng.uniform(0.9, 1.8)
    add_rock(rocks_mb, bx, by, sz * 0.52, sx, sy, sz, "Lair_Rock", 400 + k,
             sides=8, rings=5, bump=0.22)

# Tall spires near the walls.
SPIRES = [(64, 18.0, 7.0, 2.6, 0.55), (116, 18.2, 8.0, 2.7, 0.50),
          (242, 18.3, 6.2, 2.3, 0.50), (298, 18.3, 6.0, 2.3, 0.50)]
for k, (deg, rr, h, br, tr) in enumerate(SPIRES):
    th = radians(deg)
    bx, by = rr * cos(th), rr * sin(th)
    add_spire(rocks_mb, bx, by, -0.4, h, br, tr, "Lair_Rock", 500 + k,
              sides=8, rings=7, direction=1.0, embed=0.4)

# Crystal clusters at the six floor stations.
CLUSTERS = [
    (0, 17.2, "Lair_ShardBlue", "Blue", 9, 1.0),
    (45, 17.2, "Lair_ShardViolet", "Violet", 9, 1.05),
    (135, 17.2, "Lair_ShardViolet", "Violet", 9, 1.05),
    (180, 17.2, "Lair_ShardBlue", "Blue", 9, 1.0),
    (225, 17.2, "Lair_ShardBlue", "Blue", 9, 1.0),
    (315, 17.2, "Lair_ShardViolet", "Violet", 9, 1.0),
]
for k, (deg, rr, mat, color, count, size) in enumerate(CLUSTERS):
    th = radians(deg)
    cx, cy = rr * cos(th), rr * sin(th)
    add_crystal_cluster(rocks_mb, cx, cy, 0.0, mat, 700 + k * 17,
                        anchor_name="FX_Light_%s_%02d" % (color, k + 1),
                        anchor_color=color, count=count, size=size)

# Stalactites hanging from the vault.
for k in range(34):
    rng = random.Random(1200 + k)
    th = rng.uniform(0.0, tau)
    # bias toward the outer half so the middle of the vault stays readable
    frac = (rng.random() ** 0.55) * 0.94 + 0.05
    # sample the dome surface at this fraction using the same profile
    r0 = cave_radius(th)
    hw = wall_height(th)
    r1 = r0 * 0.88
    v = max(0.06, min(0.985, frac))
    phi = v * DOME_END * pi * 0.5
    rr = r1 * cos(phi)
    zz = hw + (H_PEAK - hw) * sin(phi)
    bx, by = rr * cos(th), rr * sin(th)
    r = sqrt(bx * bx + by * by)
    min_tip = 25.0 if r < 12.0 else 20.0
    max_len = max(0.0, zz - min_tip)
    length = min(rng.uniform(1.4, 5.6), max_len)
    if length < 0.5:
        continue
    br = rng.uniform(0.28, 0.95)
    add_spire(props_mb, bx, by, zz + 0.25, length, br, 0.02, "Lair_Rock", 1300 + k,
              sides=6, rings=4, direction=-1.0, embed=0.0)

# Gold hoards flanking the tail.
for k, (deg, rr, seed) in enumerate([(58, 17.0, 1500), (122, 17.0, 1600)]):
    th = radians(deg)
    gx, gy = rr * cos(th), rr * sin(th)
    pile_bvh = add_gold_pile(rocks_mb, gx, gy, 2.9, 2.4, 1.55, seed)
    # Coins spill on the floor around the hoard, not on the pile itself.  Coins
    # seated on the faceted pile faces could be coplanar with them, and randomly
    # overlapping discs shared top faces (QA: 17 Props and 1 Props/Rocks z-fight).
    rng = random.Random(seed + 100)
    placed_here = []
    for i in range(110):
        for attempt in range(40):
            a = rng.uniform(0, tau)
            d = rng.uniform(3.3, 4.4)
            px = gx + d * cos(a)
            py = gy + d * sin(a)
            r = rng.uniform(0.10, 0.22)
            hit = pile_bvh.ray_cast(V((px, py, 6.0)), V((0, 0, -1)))
            if hit[0] is not None:
                continue
            if any((px - qx) ** 2 + (py - qy) ** 2 < (r + qr + .04) ** 2
                   for qx, qy, qr in placed_here):
                continue
            break
        else:
            continue
        thick = rng.uniform(0.025, 0.05)
        surf = floor_height(px, py)
        add_coin(props_mb, px, py, surf, r, thick, "Lair_Gold", seed + 1000 + i)
        placed_here.append((px, py, r))
    # a few bones and gems seated on the hoard.  Both used to take a random
    # height above the pile, so some hovered (QA: a floating 22-vertex gem) and
    # a bone at the pile edge crossed the neighbouring crystal plinth (QA: one
    # Rock/Bone z-fight pair).  Ray-cast both ends onto the gold and skip when
    # they leave the hoard.
    for i in range(7):
        a = rng.uniform(0, tau)
        d = rng.uniform(0.6, 1.8)
        bx = gx + d * cos(a)
        by = gy + d * sin(a)
        ang2 = rng.uniform(0, tau)
        length = rng.uniform(0.5, 1.1)
        ax, ay = bx - cos(ang2) * length * 0.5, by - sin(ang2) * length * 0.5
        bx2, by2 = bx + cos(ang2) * length * 0.5, by + sin(ang2) * length * 0.5
        ha = pile_bvh.ray_cast(V((ax, ay, 6.0)), V((0, 0, -1)))
        hb = pile_bvh.ray_cast(V((bx2, by2, 6.0)), V((0, 0, -1)))
        if ha[0] is None or hb[0] is None:
            continue
        add_bone(props_mb, (ax, ay, ha[0].z + 0.03), (bx2, by2, hb[0].z + 0.03),
                 rng.uniform(0.05, 0.09), "Lair_Bone", seed + 2000 + i)
    for i in range(3):
        a = rng.uniform(0, tau)
        d = rng.uniform(0.3, 1.2)
        px, py = gx + d * cos(a), gy + d * sin(a)
        hit = pile_bvh.ray_cast(V((px, py, 6.0)), V((0, 0, -1)))
        if hit[0] is None:
            continue
        base_z = hit[0].z + 0.02
        add_crystal(props_mb, (px, py, base_z),
                    (px + rng.uniform(-0.3, 0.3), py + rng.uniform(-0.3, 0.3),
                     base_z + rng.uniform(0.8, 1.7)),
                    rng.uniform(0.09, 0.18), "Lair_ShardViolet", "Lair_ShardPale",
                    seed + 3000 + i, sides=5)

# A collapsed kneeling statue's worth of broken iron and bone near the west side.
# (Kept simple and low so the arena stays readable.)

# ---------------------------------------------------------------------------
# Build the solid/decor meshes.
# ---------------------------------------------------------------------------
rocks_ob = rocks_mb.build(uv_mode="tri", uv_scale=14.0, recalc=True)
props_ob = props_mb.build(uv_mode="tri", uv_scale=9.0, recalc=True)

# Portal crystals: emissive growths around the rim of the arch.
portal_props = MB("SM_PortalProps")
for k, deg in enumerate([38, 64, 90, 116, 142]):
    th = radians(deg)
    radial = V((cos(th), 0.0, sin(th)))
    base = V(((PORTAL_R_OUT - 0.16) * cos(th), PORTAL_FRONT + 0.15,
              PORTAL_Z + (PORTAL_R_OUT - 0.16) * sin(th)))
    tip = base + radial * (0.42 + 0.22 * (k % 2)) + V((0, 0, 0.35 + 0.25 * (k % 2)))
    add_crystal(portal_props, base, tip, 0.16 + 0.05 * (k % 3),
                "Lair_ShardViolet" if k % 2 else "Lair_ShardBlue", "Lair_ShardPale",
                1900 + k, sides=5)
portal_props_ob = portal_props.build(uv_mode="tri", uv_scale=6.0, recalc=True)

# ---------------------------------------------------------------------------
# Anchors
# ---------------------------------------------------------------------------
add_empty("FX_Light_Portal", (0.0, PORTAL_FRONT + 0.8, 4.4))
add_empty("FX_Light_Altar", (0.0, 0.0, 0.6))
add_empty("FX_Spawn", (0.0, -12.5, 0.0))
add_empty("FX_Portal", (0.0, PORTAL_Y, 0.0))
add_empty("FX_Target_Dragon", (0.0, 0.0, 6.0))
add_empty("FX_Spot_Key", (0.0, -10.0, 25.0))
add_empty("FX_Spot_Rim", (0.0, 12.0, 22.0))
add_empty("FX_PortalThreshold", (0.0, PORTAL_Y + 0.5, 0.4))


# ---------------------------------------------------------------------------
# Gather stats, export and save
# ---------------------------------------------------------------------------
mesh_objects = [floor_ob, cave_ob, portal_ob, rocks_ob, props_ob, portal_props_ob]
# Include the portal surface object created in add_portal_frame.
portal_surface = bpy.data.objects.get("SM_PortalSurface")
if portal_surface:
    mesh_objects.append(portal_surface)
rune_ob = bpy.data.objects.get("SM_Glyphs")
if rune_ob:
    mesh_objects.append(rune_ob)

# Save all map objects plus anchors as the exported selection.
bpy.ops.object.select_all(action="DESELECT")
for ob in mesh_objects:
    ob.select_set(True)
for ob in fx_col.objects:
    ob.select_set(True)
bpy.context.view_layer.objects.active = cave_ob

stats = {}
for ob in mesh_objects:
    ob.data.calc_loop_triangles()
    stats[ob.name] = {
        "verts": len(ob.data.vertices),
        "tris": len(ob.data.loop_triangles),
        "materials": [m.name for m in ob.data.materials],
    }
total_tris = sum(s["tris"] for s in stats.values())
materials = sorted({m for s in stats.values() for m in s["materials"]})

# Export the GLB with only the map meshes and anchors.
bpy.ops.export_scene.gltf(
    filepath=str(GLB_OUT),
    export_format="GLB",
    use_selection=True,
    export_apply=True,
    export_yup=True,
    export_texcoords=True,
    export_normals=True,
    export_tangents=False,
    export_materials="EXPORT",
    export_image_format="AUTO",
    export_animations=False,
    export_cameras=False,
    export_lights=False,
    export_extras=True,
)

# Collect bounds.
lo = [1e9, 1e9, 1e9]
hi = [-1e9, -1e9, -1e9]
for ob in mesh_objects:
    for v in ob.data.vertices:
        p = ob.matrix_world @ v.co
        for i in range(3):
            lo[i] = min(lo[i], p[i])
            hi[i] = max(hi[i], p[i])

report = {
    "asset": "black dragon lair",
    "blend": str(BLEND_OUT.relative_to(ROOT)),
    "glb": str(GLB_OUT.relative_to(ROOT)),
    "dimensions_m": {"x": round(hi[0] - lo[0], 2), "y": round(hi[1] - lo[1], 2),
                     "z": round(hi[2] - lo[2], 2)},
    "bbox_min": [round(v, 2) for v in lo],
    "bbox_max": [round(v, 2) for v in hi],
    "triangles": total_tris,
    "objects": stats,
    "materials": materials,
    "portal": {"center_y": PORTAL_Y, "center_z": PORTAL_Z,
               "radius_outer": PORTAL_R_OUT, "radius_inner": PORTAL_R_IN,
               "spawn_godot_z": 12.5, "spawn_blender_y": -12.5},
    "glb_bytes": GLB_OUT.stat().st_size,
}
REPORT_OUT.write_text(json.dumps(report, indent=2))
print("@@RESULT " + json.dumps(report))

# Save a clean asset file.  Packed images make it self-contained.
bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_OUT))
print("@@SAVED " + str(BLEND_OUT))
