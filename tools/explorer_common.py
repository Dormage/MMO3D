"""Shared Blender helpers for the explorer camp asset set.

Only this asset family imports this module.  Geometry is accumulated in plain
Python lists, then written to one Blender mesh with a deterministic material
order, box-projected UVs and explicit UV overrides where a unique image (the
field notebook) needs to map cleanly.  Materials use packed sRGB albedo images
and Non-Color OpenGL normal maps so the GLBs are self-contained.
"""

import json
import math
import struct
from math import cos, pi, radians, sin, sqrt, tau
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector
from mathutils.geometry import tessellate_polygon

ROOT = Path(__file__).resolve().parents[1]
TEX_DIR = ROOT / "art" / "explorer_camp" / "textures"
ASSET_DIR = ROOT / "assets" / "models" / "explorer_camp"
ART_DIR = ROOT / "art" / "explorer_camp"

FONT_LATO_BOLD = "/usr/share/fonts/truetype/lato/Lato-Bold.ttf"
FONT_LATO_SEMI = "/usr/share/fonts/truetype/lato/Lato-Semibold.ttf"
FONT_SCRIPT = "/usr/share/fonts/opentype/urw-base35/Z003-MediumItalic.otf"

# short material name -> (base image stem, normal strength, world tile metres)
TEXTURED = {
    "Skin": ("skin", 0.16, 0.45),
    "Hair": ("hair", 0.42, 0.16),
    "Khaki": ("khaki", 0.70, 0.62),
    "Canvas": ("canvas", 0.85, 0.85),
    "CanvasDark": ("canvas_dark", 0.85, 0.85),
    "Wood": ("wood", 0.80, 0.90),
    "Leather": ("leather", 0.80, 0.36),
    "Rope": ("rope", 0.90, 0.28),
    "Paper": ("paper", 0.45, 0.42),
    "Banner": ("banner", 0.70, 0.60),
    "FrogSkin": ("frogskin", 0.80, 0.16),
}

# short material name -> (sRGB hex, roughness, metallic, alpha, emission hex,
#                          emission strength)
FLAT = {
    "HairLight": ("60452f", 0.64, 0.0, 1.0, None, 0.0),
    "Mouth": ("5a3024", 0.58, 0.0, 1.0, None, 0.0),
    "EnamelGreen": ("3f6a35", 0.32, 0.0, 1.0, None, 0.0),
    "EyeWhite": ("f5f0e4", 0.18, 0.0, 1.0, None, 0.0),
    "Iris": ("6f893d", 0.20, 0.0, 1.0, None, 0.0),
    "Teeth": ("f0e6d1", 0.36, 0.0, 1.0, None, 0.0),
    "Ink": ("1b1914", 0.55, 0.0, 1.0, None, 0.0),
    "Rubber": ("201d18", 0.72, 0.0, 1.0, None, 0.0),
    "Blush": ("d58e79", 0.80, 0.0, 1.0, None, 0.0),
    "Freckle": ("7d5038", 0.80, 0.0, 1.0, None, 0.0),
    "EarInner": ("b98064", 0.72, 0.0, 1.0, None, 0.0),
    "FrogBelly": ("c6c58f", 0.55, 0.0, 1.0, None, 0.0),
    "FrogEye": ("c99931", 0.20, 0.0, 1.0, None, 0.0),
    "Straw": ("c9ad67", 0.90, 0.0, 1.0, None, 0.0),
    "PaintCream": ("eadbb4", 0.85, 0.0, 1.0, None, 0.0),
    "Brass": ("b88a3a", 0.27, 1.0, 1.0, None, 0.0),
    "Glass": ("a9d0c6", 0.06, 0.0, 0.30, None, 0.0),
    "LanternGlow": ("ffd88a", 0.30, 0.0, 1.0, "ffb954", 3.0),
}

UNIQUE = {
    "NotebookPage": ("notebook_spread.png", 0.0, "UV"),
}

MATERIAL_PREFIX = "Hartley_"


def srgb_to_linear_channel(value):
    value = value / 255.0
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def linear_from_hex(value):
    value = value.lstrip("#")
    return tuple(srgb_to_linear_channel(int(value[i:i + 2], 16)) for i in (0, 2, 4))


def full_material_name(short):
    return MATERIAL_PREFIX + short


_IMAGE_CACHE = {}


def _load_image(filename, data=False):
    key = (filename, data)
    if key in _IMAGE_CACHE:
        return _IMAGE_CACHE[key]
    path = TEX_DIR / filename
    if not path.exists():
        raise FileNotFoundError(f"missing texture: {path}")
    img = bpy.data.images.load(str(path), check_existing=False)
    img.name = "Hartley_" + filename.replace(".png", "").replace("_", " ").title().replace(" ", "_")
    img.colorspace_settings.name = "Non-Color" if data else "sRGB"
    img.use_fake_user = True
    img.pack()
    _IMAGE_CACHE[key] = img
    return img


def _principled(mat):
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
        if out is None:
            out = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return nt, bsdf


def ensure_material(short):
    """Create and return the Hartley material for a short asset material name."""
    name = full_material_name(short)
    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing
    mat = bpy.data.materials.new(name)
    mat.use_fake_user = True
    nt, bsdf = _principled(mat)
    bsdf.inputs["IOR"].default_value = 1.5
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.5

    if short in TEXTURED:
        stem, normal_strength, _tile = TEXTURED[short]
        albedo = _load_image(stem + ".png")
        normal = _load_image(stem + "_normal.png", data=True)
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.name = "Albedo"
        tex.label = short + " albedo"
        tex.image = albedo
        tex.extension = "REPEAT"
        tex.interpolation = "Linear"
        tex.location = (-450, 260)
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        ntex = nt.nodes.new("ShaderNodeTexImage")
        ntex.name = "Normal"
        ntex.label = short + " normal"
        ntex.image = normal
        ntex.extension = "REPEAT"
        ntex.location = (-450, -40)
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.name = "NormalMap"
        nmap.space = "TANGENT"
        nmap.inputs["Strength"].default_value = normal_strength
        nmap.location = (-160, -40)
        nt.links.new(ntex.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
        roughness = {"Skin": 0.58, "Hair": 0.74, "Khaki": 0.82, "Canvas": 0.86,
                     "CanvasDark": 0.88, "Wood": 0.72, "Leather": 0.56, "Rope": 0.84,
                     "Paper": 0.90, "Banner": 0.86, "FrogSkin": 0.50}[short]
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = 0.0
        mat.diffuse_color = (0.5, 0.42, 0.30, 1.0)
    elif short in UNIQUE:
        filename, _normal_strength, _mode = UNIQUE[short]
        image = _load_image(filename)
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.name = "Image"
        tex.label = short
        tex.image = image
        tex.extension = "CLIP"
        tex.interpolation = "Linear"
        tex.location = (-430, 240)
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 0.88
        bsdf.inputs["Metallic"].default_value = 0.0
        mat.diffuse_color = (0.72, 0.64, 0.48, 1.0)
    else:
        hex_color, roughness, metallic, alpha, emission, emission_strength = FLAT[short]
        col = linear_from_hex(hex_color)
        bsdf.inputs["Base Color"].default_value = (*col, 1.0)
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Alpha"].default_value = alpha
        mat.diffuse_color = (*col, alpha)
        if emission is not None:
            em = linear_from_hex(emission)
            bsdf.inputs["Emission Color"].default_value = (*em, 1.0)
            bsdf.inputs["Emission Strength"].default_value = emission_strength
        if alpha < 1.0:
            try:
                mat.surface_render_method = "BLENDED"
            except Exception:
                pass
            try:
                mat.use_backface_culling = False
            except Exception:
                pass
        elif short in ("Hair", "HairLight", "Ink", "Rubber", "Freckle", "Blush", "FrogBelly"):
            # Organic/flat parts benefit from soft shading in the viewport only.
            pass
    return mat


def reset_scene(empty=True):
    bpy.ops.wm.read_factory_settings(use_empty=empty)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    try:
        scene.render.engine = "BLENDER_EEVEE"
    except Exception:
        pass
    try:
        scene.view_settings.view_transform = "AgX"
    except Exception:
        pass
    return scene


def profile_at(profile, z):
    """Interpolate a list of (z, cx, cy, rx, ry) rows at a given height."""
    if z <= profile[0][0]:
        return profile[0][1:]
    if z >= profile[-1][0]:
        return profile[-1][1:]
    for a, b in zip(profile, profile[1:]):
        if a[0] <= z <= b[0]:
            t = (z - a[0]) / max(b[0] - a[0], 1e-9)
            return tuple(a[i] * (1 - t) + b[i] * t for i in range(1, 5))
    return profile[-1][1:]


class MeshBuilder:
    def __init__(self):
        self.verts = []
        self.faces = []
        self.face_materials = []
        self.face_smooth = []
        self.face_uv = {}
        self.material_order = []

    def _add_material(self, mat):
        if mat not in self.material_order:
            self.material_order.append(mat)

    def add_faces(self, verts, faces, mats, smooth=False, uvs=None):
        """Add one connected vertex set with per-face materials and UVs."""
        if isinstance(mats, str):
            mats = [mats] * len(faces)
        if isinstance(smooth, bool):
            smooth = [smooth] * len(faces)
        for mat in mats:
            self._add_material(mat)
        base = len(self.verts)
        for v in verts:
            self.verts.append((float(v[0]), float(v[1]), float(v[2])))
        for i, face in enumerate(faces):
            self.faces.append(tuple(base + int(j) for j in face))
            self.face_materials.append(mats[i])
            self.face_smooth.append(bool(smooth[i]))
            if uvs is not None and i < len(uvs) and uvs[i] is not None:
                self.face_uv[len(self.faces) - 1] = uvs[i]

    def add(self, verts, faces, mat, smooth=False, uv=None):
        uvs = uv
        if uvs is not None:
            uvs = [uvs[i] if i < len(uvs) else None for i in range(len(faces))]
        self.add_faces(verts, faces, mat, smooth, uvs)

    # ------------------------------------------------------------------
    # Primitive helpers
    # ------------------------------------------------------------------
    def ellipsoid(self, center, radii, mat, n=20, m=12, rot=None, smooth=True):
        cx, cy, cz = center
        rx, ry, rz = radii
        if rot is None:
            rotm = Matrix.Identity(3)
        elif isinstance(rot, Matrix):
            rotm = rot.to_3x3()
        else:
            rotm = Euler(rot, "XYZ").to_matrix()
        verts = []
        faces = []
        # bottom pole, then rings from south to north, then top pole
        verts.append(rotm @ Vector((0, 0, -rz)) + Vector(center))
        for j in range(1, m):
            phi = -pi / 2 + pi * j / m
            z = rz * sin(phi)
            r = cos(phi)
            for i in range(n):
                th = tau * i / n
                p = Vector((rx * r * cos(th), ry * r * sin(th), z))
                verts.append(rotm @ p + Vector(center))
        verts.append(rotm @ Vector((0, 0, rz)) + Vector(center))
        top_index = len(verts) - 1
        # bottom fan
        for i in range(n):
            faces.append((0, 1 + (i + 1) % n, 1 + i))
        # rings
        for j in range(m - 2):
            r0 = 1 + j * n
            r1 = r0 + n
            for i in range(n):
                a = r0 + i
                b = r0 + (i + 1) % n
                c = r1 + (i + 1) % n
                d = r1 + i
                faces.append((a, b, c, d))
        # top fan
        last = 1 + (m - 2) * n
        for i in range(n):
            faces.append((top_index, last + i, last + (i + 1) % n))
        self.add(verts, faces, mat, smooth=smooth)

    def loft(self, rows, mat, n=18, smooth=True, cap_start=True, cap_end=True):
        """Rows are (cx, cy, z, rx, ry), ordered from low to high."""
        verts = []
        for cx, cy, z, rx, ry in rows:
            for i in range(n):
                th = tau * i / n
                verts.append((cx + rx * cos(th), cy + ry * sin(th), z))
        faces = []
        for j in range(len(rows) - 1):
            r0 = j * n
            r1 = r0 + n
            for i in range(n):
                a = r0 + i
                b = r0 + (i + 1) % n
                c = r1 + (i + 1) % n
                d = r1 + i
                faces.append((a, b, c, d))
        if cap_start:
            c0 = len(verts)
            cx, cy, z, _rx, _ry = rows[0]
            verts.append((cx, cy, z))
            for i in range(n):
                faces.append((c0, (i + 1) % n, i))
        if cap_end:
            c1 = len(verts)
            cx, cy, z, _rx, _ry = rows[-1]
            verts.append((cx, cy, z))
            base = (len(rows) - 1) * n
            for i in range(n):
                faces.append((c1, base + i, base + (i + 1) % n))
        self.add(verts, faces, mat, smooth=smooth)

    @staticmethod
    def frames(points):
        pts = [Vector(p) for p in points]
        n = len(pts)
        tangents = []
        for i in range(n):
            if i == 0:
                t = pts[1] - pts[0]
            elif i == n - 1:
                t = pts[-1] - pts[-2]
            else:
                t = pts[i + 1] - pts[i - 1]
            if t.length < 1e-9:
                t = Vector((0, 0, 1))
            tangents.append(t.normalized())
        # Strip prefix so a segment gets a stable, continuous frame.
        t0 = tangents[0]
        ref = Vector((0, 0, 1))
        if abs(ref.dot(t0)) > 0.9:
            ref = Vector((1, 0, 0))
        nrm = (ref - t0 * ref.dot(t0)).normalized()
        frames = []
        for i, t in enumerate(tangents):
            nrm = nrm - t * nrm.dot(t)
            if nrm.length < 1e-7:
                ref = Vector((1, 0, 0)) if abs(t.x) < 0.9 else Vector((0, 1, 0))
                nrm = ref - t * ref.dot(t)
            nrm.normalize()
            binorm = t.cross(nrm).normalized()
            frames.append((t, nrm, binorm))
        return pts, frames

    def tube(self, points, radii, mat, n=8, smooth=True, cap_start=True, cap_end=True,
             scale_n=1.0, scale_b=1.0):
        pts, frames = self.frames(points)
        if isinstance(radii, (int, float)):
            radii = [float(radii)] * len(pts)
        verts = []
        for p, (t, nrm, binorm), r in zip(pts, frames, radii):
            for i in range(n):
                th = tau * i / n
                verts.append(p + nrm * (r * scale_n * cos(th)) + binorm * (r * scale_b * sin(th)))
        faces = []
        for j in range(len(pts) - 1):
            r0 = j * n
            r1 = r0 + n
            for i in range(n):
                a = r0 + i
                b = r0 + (i + 1) % n
                c = r1 + (i + 1) % n
                d = r1 + i
                faces.append((a, b, c, d))
        if cap_start:
            c0 = len(verts)
            verts.append(pts[0])
            for i in range(n):
                faces.append((c0, (i + 1) % n, i))
        if cap_end:
            c1 = len(verts)
            verts.append(pts[-1])
            base = (len(pts) - 1) * n
            for i in range(n):
                faces.append((c1, base + i, base + (i + 1) % n))
        self.add(verts, faces, mat, smooth=smooth)

    def rod(self, a, b, r, mat, n=8, smooth=True, r2=None):
        rr = r if r2 is None else r2
        self.tube([Vector(a), Vector(b)], [r, rr], mat, n=n, smooth=smooth)

    def torus(self, center, R, r, mat, normal="Y", major=24, minor=8, smooth=True):
        c = Vector(center)
        if normal == "Y":
            u, v, w = Vector((1, 0, 0)), Vector((0, 0, 1)), Vector((0, 1, 0))
        elif normal == "X":
            u, v, w = Vector((0, 1, 0)), Vector((0, 0, 1)), Vector((1, 0, 0))
        else:
            u, v, w = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
        verts = []
        for i in range(major):
            a = tau * i / major
            radial = u * cos(a) + v * sin(a)
            ring_c = c + radial * R
            for j in range(minor):
                b = tau * j / minor
                verts.append(ring_c + radial * (r * cos(b)) + w * (r * sin(b)))
        faces = []
        for i in range(major):
            i1 = (i + 1) % major
            for j in range(minor):
                j1 = (j + 1) % minor
                faces.append((i * minor + j, i1 * minor + j,
                              i1 * minor + j1, i * minor + j1))
        self.add(verts, faces, mat, smooth=smooth)

    def box(self, center, size, mat, rot=None, smooth=False, mat_top=None,
            mat_bottom=None, uv_top=None):
        cx, cy, cz = center
        hx, hy, hz = (size[0] / 2, size[1] / 2, size[2] / 2)
        if rot is None:
            R = Matrix.Identity(3)
        elif isinstance(rot, Matrix):
            R = rot.to_3x3()
        else:
            R = Euler(rot, "XYZ").to_matrix()
        base = [(-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz),
                (-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)]
        verts = [R @ Vector(p) + Vector(center) for p in base]
        faces = [
            (0, 3, 2, 1),  # bottom
            (4, 5, 6, 7),  # top
            (0, 1, 5, 4),  # front (-Y)
            (2, 3, 7, 6),  # back (+Y)
            (3, 0, 4, 7),  # left (-X)
            (1, 2, 6, 5),  # right (+X)
        ]
        mats = [mat_bottom or mat, mat_top or mat, mat, mat, mat, mat]
        uvs = [None, uv_top, None, None, None, None]
        self.add_faces(verts, faces, mats, smooth=smooth, uvs=uvs)

    def polygon_prism(self, points, thickness, mat, origin=(0, 0, 0),
                      rot=None, smooth=False, side_mat=None):
        """Extrude a simple 2D outline given in the local XZ plane along Y."""
        pts2 = [Vector((p[0], p[1], 0.0)) for p in points]
        tris = tessellate_polygon([pts2])
        if rot is None:
            R = Matrix.Identity(3)
        elif isinstance(rot, Matrix):
            R = rot.to_3x3()
        else:
            R = Euler(rot, "XYZ").to_matrix()
        o = Vector(origin)
        t = thickness / 2.0
        verts = []
        for x, z in points:
            verts.append(R @ Vector((x, -t, z)) + o)
        for x, z in points:
            verts.append(R @ Vector((x, t, z)) + o)
        n = len(points)
        faces = []
        mats = []
        for tri in tris:
            faces.append((tri[0], tri[1], tri[2]))
            mats.append(mat)
            faces.append((n + tri[0], n + tri[2], n + tri[1]))
            mats.append(mat)
        for i in range(n):
            j = (i + 1) % n
            faces.append((i, j, n + j, n + i))
            mats.append(side_mat or mat)
        self.add_faces(verts, faces, mats, smooth=smooth)

    def profile_patch(self, profile, x0, x1, z0, z1, mat, offset=0.004,
                      thickness=0.006, nx=6, nz=8, mat_front=None, mat_back=None,
                      mat_side=None, uv_front=None):
        """A thin curved garment panel following an elliptical torso profile.

        uv_front, when supplied, is a (nx+1, nz+1) array of (u, v) pairs for the
        outward faces; this is used for the illustrated field notebook spread.
        """
        fronty = []
        backy = []
        xs = [x0 + (x1 - x0) * i / nx for i in range(nx + 1)]
        zs = [z0 + (z1 - z0) * j / nz for j in range(nz + 1)]
        for j, z in enumerate(zs):
            cx, cy, rx, ry = profile_at(profile, z)
            rowf = []
            rowb = []
            for x in xs:
                q = max(0.0, 1.0 - ((x - cx) / rx) ** 2)
                y = cy - ry * sqrt(q)
                rowf.append((x, y - offset, z))
                rowb.append((x, y - offset + thickness, z))
            fronty.append(rowf)
            backy.append(rowb)
        vf = []
        for row in fronty:
            vf.extend(row)
        vb = []
        for row in backy:
            vb.extend(row)
        nfront = len(vf)
        verts = vf + vb
        faces = []
        mats = []
        smooths = []
        uvs = []
        # Front grid
        for j in range(nz):
            for i in range(nx):
                a = j * (nx + 1) + i
                b = a + 1
                c = a + nx + 2
                d = a + nx + 1
                faces.append((a, b, c, d))
                mats.append(mat_front or mat)
                smooths.append(True)
                if uv_front is not None:
                    uvs.append([uv_front[j][i], uv_front[j][i + 1],
                                uv_front[j + 1][i + 1], uv_front[j + 1][i]])
                else:
                    uvs.append(None)
        # Back grid (reversed winding)
        for j in range(nz):
            for i in range(nx):
                a = nfront + j * (nx + 1) + i
                b = a + 1
                c = a + nx + 2
                d = a + nx + 1
                faces.append((d, c, b, a))
                mats.append(mat_back or mat)
                smooths.append(True)
                uvs.append(None)
        # Border walls: use the same front/back vertices.
        for i in range(nx):
            f0, f1 = i, i + 1
            b0, b1 = nfront + i, nfront + i + 1
            faces.append((f0, f1, b1, b0))  # bottom edge
            mats.append(mat_side or mat); smooths.append(False); uvs.append(None)
            fz0, fz1 = nz * (nx + 1) + i, nz * (nx + 1) + i + 1
            bz0, bz1 = nfront + fz0, nfront + fz1
            faces.append((fz1, fz0, bz0, bz1))  # top edge
            mats.append(mat_side or mat); smooths.append(False); uvs.append(None)
        for j in range(nz):
            f0, f1 = j * (nx + 1), (j + 1) * (nx + 1)
            b0, b1 = nfront + f0, nfront + f1
            faces.append((f0, b0, b1, f1))  # left edge
            mats.append(mat_side or mat); smooths.append(False); uvs.append(None)
            f0, f1 = j * (nx + 1) + nx, (j + 1) * (nx + 1) + nx
            b0, b1 = nfront + f0, nfront + f1
            faces.append((f1, b1, b0, f0))  # right edge
            mats.append(mat_side or mat); smooths.append(False); uvs.append(None)
        self.add_faces(verts, faces, mats, smooth=smooths, uvs=uvs)

    # ------------------------------------------------------------------
    # Finalisation
    # ------------------------------------------------------------------
    def finalize(self, key, ground=True):
        mesh = bpy.data.meshes.new(key + " shell")
        mesh.from_pydata(self.verts, [], self.faces)
        mesh.update(calc_edges=True)
        for short in self.material_order:
            mesh.materials.append(ensure_material(short))
        mat_index = {short: i for i, short in enumerate(self.material_order)}
        for i, poly in enumerate(mesh.polygons):
            poly.material_index = mat_index[self.face_materials[i]]
            poly.use_smooth = self.face_smooth[i]
        uv = mesh.uv_layers.new(name="UVMap")
        flat = []
        for i, poly in enumerate(mesh.polygons):
            if i in self.face_uv:
                uvs = self.face_uv[i]
                if len(uvs) != poly.loop_total:
                    raise ValueError(f"UV override mismatch on face {i}")
                for u, v in uvs:
                    flat.extend((u, v))
                continue
            # A face normal from its own winding is enough to pick the dominant
            # axis; normals are recalculated afterwards with bmesh.
            vs = [Vector(mesh.vertices[vi].co) for vi in poly.vertices]
            n = (vs[1] - vs[0]).cross(vs[2] - vs[0])
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            short = self.face_materials[i]
            tile = TEXTURED.get(short, ("", 1.0, 1.0))[2]
            for vi in poly.vertices:
                co = mesh.vertices[vi].co
                if az >= ax and az >= ay:
                    u, v = co.x / tile, co.y / tile
                elif ax >= ay:
                    u, v = co.y / tile, co.z / tile
                else:
                    u, v = co.x / tile, co.z / tile
                flat.extend((u, v))
        uv.data.foreach_set("uv", flat)
        mesh.validate(verbose=False, clean_customdata=False)
        mesh.update()
        # Consistent outward normals for every closed shell.
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
        if ground:
            zmin = min((v.co.z for v in mesh.vertices), default=0.0)
            if abs(zmin) > 1e-5:
                for v in mesh.vertices:
                    v.co.z -= zmin
                mesh.update()
        obj = bpy.data.objects.new(key + " shell", mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj["asset_key"] = key
        return obj

    def stats(self):
        return {
            "verts": len(self.verts),
            "faces": len(self.faces),
            "materials": len(self.material_order),
            "material_names": [full_material_name(m) for m in self.material_order],
        }


# ---------------------------------------------------------------------------
# Text: Blender FONT curve evaluated to triangles, faced toward Blender -Y.
# ---------------------------------------------------------------------------
_FONT_CACHE = {}


def _font(path):
    if path not in _FONT_CACHE:
        _FONT_CACHE[path] = bpy.data.fonts.load(path)
    return _FONT_CACHE[path]


def add_text(mb, body, size, loc, mat="Ink", thickness=0.0012,
             font=FONT_LATO_BOLD, align_x="CENTER", align_y="CENTER",
             resolution=2, spacing=1.0, rot=None):
    """Append an extruded text label whose readable face looks toward -Y."""
    curve = bpy.data.curves.new("tmp_hartley_text", "FONT")
    curve.body = body
    curve.font = _font(font)
    curve.size = float(size)
    curve.align_x = align_x
    curve.align_y = align_y
    curve.extrude = thickness / 2.0
    curve.resolution_u = resolution
    curve.space_character = spacing
    curve.fill_mode = "BOTH"
    obj = bpy.data.objects.new("tmp_hartley_text", curve)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    me = ev.to_mesh()
    me.calc_loop_triangles()
    R = Matrix.Identity(3)
    if rot is not None:
        R = rot.to_3x3() if isinstance(rot, Matrix) else Euler(rot, "XYZ").to_matrix()
    base = Vector(loc)
    verts = []
    for v in me.vertices:
        p = R @ Vector((v.co.x, -v.co.z, v.co.y)) + base
        verts.append(p)
    faces = [tuple(t.vertices) for t in me.loop_triangles]
    if faces:
        mb.add(verts, faces, mat, smooth=False)
    ev.to_mesh_clear()
    bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.curves.remove(curve)


# ---------------------------------------------------------------------------
# GLB verification
# ---------------------------------------------------------------------------
def glb_json(path):
    with open(path, "rb") as fh:
        magic, version, _length = struct.unpack("<4sII", fh.read(12))
        if magic != b"glTF":
            raise ValueError("not a GLB: " + str(path))
        chunk_len, chunk_type = struct.unpack("<II", fh.read(8))
        if chunk_type != 0x4E4F534A:
            raise ValueError("first GLB chunk is not JSON")
        return json.loads(fh.read(chunk_len))


def glb_report(path):
    j = glb_json(path)
    # Tangents are only known by the primitive attributes; report at primitive level.
    prims = [p for m in j.get("meshes", []) for p in m.get("primitives", [])]
    tangents = any("TANGENT" in p.get("attributes", {}) for p in prims)
    normal_maps = sum(1 for m in j.get("materials", []) if "normalTexture" in m)
    emissive = sum(1 for m in j.get("materials", []) if m.get("emissiveFactor") or m.get("extensions", {}).get("KHR_materials_emissive_strength"))
    return {
        "nodes": len(j.get("nodes", [])),
        "meshes": len(j.get("meshes", [])),
        "primitives": len(prims),
        "materials": len(j.get("materials", [])),
        "images": len(j.get("images", [])),
        "textures": len(j.get("textures", [])),
        "skins": len(j.get("skins", [])),
        "animations": len(j.get("animations", [])),
        "tangents": tangents,
        "normal_mapped_materials": normal_maps,
        "emissive_materials": emissive,
        "extensionsUsed": j.get("extensionsUsed", []),
        "byte_size": Path(path).stat().st_size,
    }


def export_asset(key, obj, report=True):
    ASSET_DIR.mkdir(parents=True, exist_ok=True)
    ART_DIR.mkdir(parents=True, exist_ok=True)
    out = ASSET_DIR / (key + ".glb")
    blend = ART_DIR / (key + ".blend")
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.gltf(
        filepath=str(out), export_format="GLB", use_selection=True,
        export_apply=True, export_animations=False, export_tangents=True,
        export_yup=True, export_cameras=False, export_lights=False,
        export_extras=True, export_materials="EXPORT",
    )
    bpy.ops.wm.save_as_mainfile(filepath=str(blend))
    info = glb_report(out) if report else {}
    print("EXPLORER_EXPORT key=%s glb=%s bytes=%d %s" % (key, out, out.stat().st_size, json.dumps(info, sort_keys=True)))
    return out, blend, info
