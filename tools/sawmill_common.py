"""Shared material, geometry and export support for the sawmill-yard family.

Geometry helpers come from :mod:`explorer_common`; this module only swaps the
texture directory, output directories, material prefix and material table so
the sawmill remains isolated from the delivered explorer/climber sets.

The family contains several independent assets and one assembled yard.  Multi-
object assets keep the moving saw blade/flywheel and log carriage as separate
objects and use a single multi-slot action so the glTF exporter emits one
``Mechanism`` clip for the whole mill.
"""

from pathlib import Path

import bpy
from mathutils import Vector

import explorer_common as ec

ROOT = Path(__file__).resolve().parents[1]
TEX_DIR = ROOT / "art" / "sawmill" / "textures"
ASSET_DIR = ROOT / "assets" / "models" / "sawmill"
ART_DIR = ROOT / "art" / "sawmill"

MATERIAL_PREFIX = "Sawmill_"

# short material name -> (image stem, normal strength, world tile metres)
TEXTURED = {
    "Skin": ("skin", 0.28, 0.42),
    "HairBrown": ("hair_brown", 1.15, 0.15),
    "HairGinger": ("hair_ginger", 1.15, 0.15),
    "FlannelRed": ("flannel_red", 1.90, 0.38),
    "FlannelBlue": ("flannel_blue", 1.90, 0.38),
    "Pants": ("pants", 2.10, 0.48),
    "Leather": ("leather", 2.20, 0.30),
    "Canvas": ("canvas", 1.80, 0.34),
    "Wood": ("wood", 2.00, 0.58),
    "Bark": ("bark", 2.80, 0.58),
    "CutWood": ("cutwood", 1.70, 0.42),
    "Roof": ("roof", 2.00, 1.30),
    "Sawdust": ("sawdust", 1.40, 0.38),
    "Ground": ("ground", 2.00, 1.65),
}

TEXTURE_ROUGHNESS = {
    "Skin": 0.60,
    "HairBrown": 0.76,
    "HairGinger": 0.76,
    "FlannelRed": 0.90,
    "FlannelBlue": 0.90,
    "Pants": 0.88,
    "Leather": 0.68,
    "Canvas": 0.90,
    "Wood": 0.73,
    "Bark": 0.92,
    "CutWood": 0.74,
    "Roof": 0.93,
    "Sawdust": 0.98,
    "Ground": 0.96,
}

FLAT = dict(ec.FLAT)
FLAT.update({
    "Steel": ("c2c7ca", 0.30, 1.0, 1.0, None, 0.0),
    "Iron": ("2b2e32", 0.56, 0.85, 1.0, None, 0.0),
    "DarkIron": ("181a1c", 0.68, 0.80, 1.0, None, 0.0),
    "Brass": ("b08c4e", 0.40, 0.72, 1.0, None, 0.0),
    "Rust": ("80482b", 0.86, 0.28, 1.0, None, 0.0),
    "Rubber": ("151415", 0.82, 0.0, 1.0, None, 0.0),
    "EyeWhite": ("f3ede0", 0.34, 0.0, 1.0, None, 0.0),
    "Iris": ("69462a", 0.24, 0.0, 1.0, None, 0.0),
    "IrisGreen": ("586f4d", 0.24, 0.0, 1.0, None, 0.0),
    "Ink": ("14110f", 0.35, 0.0, 1.0, None, 0.0),
    "Mouth": ("7b3b33", 0.54, 0.0, 1.0, None, 0.0),
    "EarInner": ("b06e5e", 0.65, 0.0, 1.0, None, 0.0),
    "Teeth": ("e9dfc8", 0.40, 0.0, 1.0, None, 0.0),
    "CapOlive": ("4b4d36", 0.88, 0.0, 1.0, None, 0.0),
    "CapBand": ("2c2d22", 0.85, 0.0, 1.0, None, 0.0),
    "Suspender": ("3a2319", 0.72, 0.0, 1.0, None, 0.0),
    "Stone": ("7d786a", 0.95, 0.0, 1.0, None, 0.0),
    "Grass": ("4e6137", 0.95, 0.0, 1.0, None, 0.0),
    "Soot": ("24221d", 0.94, 0.0, 1.0, None, 0.0),
    "Buckle": ("b9a26a", 0.36, 0.82, 1.0, None, 0.0),
    "EngineGreen": ("3b4b3f", 0.62, 0.55, 1.0, None, 0.0),
    "Charcoal": ("1d1f20", 0.92, 0.0, 1.0, None, 0.0),
    "Soil": ("4d3b28", 0.96, 0.0, 1.0, None, 0.0),
})

EC = ec
_IMAGE_CACHE = {}


def _load_image(filename, data=False):
    """Load and pack a sawmill texture with a charged image name."""
    key = (filename, bool(data))
    if key in _IMAGE_CACHE:
        return _IMAGE_CACHE[key]
    path = TEX_DIR / filename
    if not path.exists():
        raise FileNotFoundError("missing sawmill texture: %s" % path)
    img = bpy.data.images.load(str(path), check_existing=False)
    img.name = (MATERIAL_PREFIX + filename.replace(".png", "")
                .replace("_", " ").title().replace(" ", "_"))
    img.colorspace_settings.name = "Non-Color" if data else "sRGB"
    img.use_fake_user = True
    img.pack()
    _IMAGE_CACHE[key] = img
    return img


def ensure_material(short):
    """Create the sawmill material for a short asset name."""
    name = MATERIAL_PREFIX + short
    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing

    mat = bpy.data.materials.new(name)
    mat.use_fake_user = True
    nt, bsdf = ec._principled(mat)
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
        bsdf.inputs["Roughness"].default_value = TEXTURE_ROUGHNESS[short]
        bsdf.inputs["Metallic"].default_value = 0.0
        mat.diffuse_color = (0.45, 0.42, 0.35, 1.0)
    else:
        hex_color, roughness, metallic, alpha, emission, emission_strength = FLAT[short]
        col = ec.linear_from_hex(hex_color)
        bsdf.inputs["Base Color"].default_value = (*col, 1.0)
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Alpha"].default_value = alpha
        mat.diffuse_color = (*col, alpha)
        if emission is not None:
            em = ec.linear_from_hex(emission)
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
    return mat


# Reconfigure the shared module for this isolated asset family.
ec.TEX_DIR = TEX_DIR
ec.ASSET_DIR = ASSET_DIR
ec.ART_DIR = ART_DIR
ec.MATERIAL_PREFIX = MATERIAL_PREFIX
ec.TEXTURED = TEXTURED
ec.FLAT = FLAT
ec.UNIQUE = {}
ec._load_image = _load_image
ec.ensure_material = ensure_material

MeshBuilder = ec.MeshBuilder
add_text = ec.add_text
reset_scene = ec.reset_scene
profile_at = ec.profile_at
export_asset = ec.export_asset
glb_report = ec.glb_report
glb_json = ec.glb_json


# ---------------------------------------------------------------------------
# General helpers for the yard
# ---------------------------------------------------------------------------
def add_band(mb, center, axis, rx, ry, height, thickness, mat, seg=32):
    """Closed rectangular-section ring around an arbitrary axis."""
    from math import cos, sin, tau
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
        ib, it_, ob, ot = i * 4, i * 4 + 1, i * 4 + 2, i * 4 + 3
        ib2, it2, ob2, ot2 = i2 * 4, i2 * 4 + 1, i2 * 4 + 2, i2 * 4 + 3
        faces.append((ob, ob2, ot2, ot))
        faces.append((ib2, ib, it_, it2))
        faces.append((it_, ot, ot2, it2))
        faces.append((ib, ib2, ob2, ob))
    mb.add(verts, faces, mat, smooth=True)


def set_origin(obj, point):
    """Move an object's origin to a world point without changing its geometry."""
    p = Vector(point)
    for v in obj.data.vertices:
        v.co -= p
    obj.location = p


def make_root(key, children=()):
    """Create an Empty root for a multi-object asset and parent the children."""
    root = bpy.data.objects.new(key, None)
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = 0.35
    bpy.context.scene.collection.objects.link(root)
    for child in children:
        child.parent = root
    return root


def create_mechanism_action(name, entries, frame_start=0, frame_end=60, fps=30):
    """Create one layered action with one object slot per mechanism object.

    ``entries`` is a list of ``(object, slot_name)`` pairs.  The caller then
    keyframes object properties normally; because the action and its matching
    slot are already assigned, every channel lands in this one action.  glTF
    ACTIONS export then emits a single animation clip with all slots' channels.
    """
    scene = bpy.context.scene
    scene.frame_start = frame_start
    scene.frame_end = frame_end
    scene.render.fps = fps
    action = bpy.data.actions.new(name)
    action.use_fake_user = True
    for obj, slot_name in entries:
        slot = action.slots.new(id_type="OBJECT", name=slot_name)
        obj.animation_data_create()
        obj.animation_data.action = action
        obj.animation_data.action_slot = slot
    return action


def action_fcurves(action):
    """Yield every F-curve in a layered action."""
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for fc in bag.fcurves:
                    yield fc


def set_fcurve_interpolation(action, data_path, mode="LINEAR"):
    for fc in action_fcurves(action):
        if fc.data_path == data_path:
            for kp in fc.keyframe_points:
                kp.interpolation = mode


def export_objects(key, objects, animations=False, report=True):
    """Export only ``objects`` as a GLB and save the asset .blend.

    A root Empty, when present, is simply one of the selected objects.  The
    exporter keeps node transforms and animation channels; follow it with the
    raw Godot load check.
    """
    ASSET_DIR.mkdir(parents=True, exist_ok=True)
    ART_DIR.mkdir(parents=True, exist_ok=True)
    out = ASSET_DIR / (key + ".glb")
    blend = ART_DIR / (key + ".blend")
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    kwargs = dict(
        filepath=str(out), export_format="GLB", use_selection=True,
        export_apply=True, export_animations=animations, export_tangents=True,
        export_yup=True, export_cameras=False, export_lights=False,
        export_extras=True, export_materials="EXPORT",
    )
    if animations:
        kwargs.update(
            export_animation_mode="ACTIONS",
            export_force_sampling=True,
            export_frame_range=False,
            export_optimize_animation_size=False,
        )
    bpy.ops.export_scene.gltf(**kwargs)
    bpy.ops.wm.save_as_mainfile(filepath=str(blend))
    info = glb_report(out) if report else {}
    print("SAWMILL_EXPORT key=%s glb=%s bytes=%d %s" % (key, out, out.stat().st_size, info))
    return out, blend, info


print("SAWMILL_COMMON texture_dir=%s asset_dir=%s" % (TEX_DIR, ASSET_DIR))
