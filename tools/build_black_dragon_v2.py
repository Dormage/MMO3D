#!/usr/bin/env python3
"""Build the Black Dragon v2 review asset.

Base: "Shadow Dragon" by vinish.dev, CC BY 4.0 (see art/black_dragon/v2/CREDITS.txt).
The source GLB is imported, the helper Icosphere is removed, materials are rebuilt
against the upscaled/recoloured PBR texture set, per-material UV tiling density is
adjusted, the existing 55-bone rig is kept, demo clips are given a BD2_ prefix, and
a neutral review studio is created.

Run with:
  blender -b --factory-startup -P tools/build_black_dragon_v2.py
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path("/home/dormage/code/MMO3D2")
sys.path.insert(0, str(ROOT / "tools"))
from dragon_skill_clips import assign_idle, ensure_breath_action, ensure_flight_actions  # noqa: E402
V2 = ROOT / "art" / "black_dragon" / "v2"
TEX = V2 / "textures"
SOURCE_GLB = V2 / "source" / "shadow-dragon.glb"
OUT_BLEND = V2 / "BlackDragon_v2.blend"

# Review display scale. The source rig is authored at 4.27 m height; 2.5x gives
# the ~10.7 m boss scale used for comparison with v1.  It is carried by a parent
# empty so the armature itself stays at unit scale (clean for rig validation and
# later export); the demo actions are unaffected.
DISPLAY_SCALE = 2.5

UV_SCALE = {
    "Scales": 0.30,
    "Plates": 0.25,
    "Horn_Black": 0.30,
    "Membrane_Torn": 0.70,
}

MATERIAL_RENAMES = {
    "Scales": "BD2_Scales",
    "Plates": "BD2_Plates",
    "Membrane_Torn": "BD2_Membrane",
    "Horn_Black": "BD2_Horn",
    "Claw": "BD2_Claw",
    "Tooth": "BD2_Tooth",
    "Tongue": "BD2_Tongue",
    "Eye_Violet": "BD2_Eye",
    "Glow_Violet": "BD2_Glow",
}

REQUIRED_TEXTURES = [
    "BD2_Scales_BaseColor.png",
    "BD2_Scales_Normal.png",
    "BD2_Scales_Roughness.png",
    "BD2_Plates_BaseColor.png",
    "BD2_Plates_Normal.png",
    "BD2_Plates_Roughness.png",
    "BD2_Membrane_BaseColor.png",
    "BD2_Membrane_Normal.png",
    "BD2_Membrane_Roughness.png",
    "BD2_Horn_BaseColor.png",
    "BD2_Horn_Normal.png",
    "BD2_Horn_Roughness.png",
    "BD2_Eye_BaseColor.png",
]


def check_textures() -> None:
    missing = [n for n in REQUIRED_TEXTURES if not (TEX / n).is_file()]
    if missing:
        raise FileNotFoundError(f"Missing v2 textures: {missing}")


def get_only_objects() -> tuple[bpy.types.Object, bpy.types.Object]:
    meshes = [o for o in bpy.data.objects if o.type == "MESH" and o.name != "Icosphere"]
    arms = [o for o in bpy.data.objects if o.type == "ARMATURE"]
    if len(meshes) != 1 or len(arms) != 1:
        raise RuntimeError(f"Expected one dragon mesh and one armature, got {[o.name for o in meshes]} / {[o.name for o in arms]}")
    return meshes[0], arms[0]


def remove_helper() -> None:
    obj = bpy.data.objects.get("Icosphere")
    if obj:
        mesh = obj.data
        bpy.data.objects.remove(obj, do_unlink=True)
        if mesh and mesh.users == 0:
            bpy.data.meshes.remove(mesh)


def load_image(path: Path, colorspace: str) -> bpy.types.Image:
    path = Path(path).resolve()
    existing = bpy.data.images.get(path.name)
    if existing and Path(existing.filepath).resolve() == path:
        img = existing
    else:
        img = bpy.data.images.load(str(path), check_existing=True)
    img.colorspace_settings.name = colorspace
    img.filepath = str(path)
    if not img.packed_file:
        img.pack()
    img.use_fake_user = True
    return img


def add_tex_image(nt: bpy.types.NodeTree, image: bpy.types.Image, label: str, location: tuple[float, float]) -> bpy.types.ShaderNodeTexImage:
    node = nt.nodes.new("ShaderNodeTexImage")
    node.image = image
    node.label = label
    node.interpolation = "Linear"
    node.extension = "REPEAT"
    node.location = location
    return node


def new_principled(mat: bpy.types.Material) -> tuple[bpy.types.NodeTree, bpy.types.ShaderNodeBsdfPrincipled]:
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (520, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (160, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["IOR"].default_value = 1.5
    bsdf.inputs["Specular IOR Level"].default_value = 0.5
    bsdf.inputs["Alpha"].default_value = 1.0
    return nt, bsdf


def set_normal(nt, bsdf, image: bpy.types.Image, strength: float, uv_name: str) -> None:
    tex = add_tex_image(nt, image, "Normal", (-620, -260))
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.location = (-280, -260)
    nm.space = "TANGENT"
    nm.uv_map = uv_name
    nm.inputs["Strength"].default_value = strength
    nt.links.new(tex.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])


def set_roughness(nt, bsdf, image: bpy.types.Image) -> None:
    tex = add_tex_image(nt, image, "Roughness", (-620, -560))
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Roughness"])


def build_textured_material(
    mat: bpy.types.Material,
    base_name: str,
    normal_name: str,
    roughness_name: str,
    uv_name: str,
    *,
    normal_strength: float = 1.0,
    coat: float = 0.0,
    coat_roughness: float = 0.03,
) -> None:
    nt, bsdf = new_principled(mat)
    base_img = load_image(TEX / base_name, "sRGB")
    base = add_tex_image(nt, base_img, "Base Color", (-620, 260))
    nt.links.new(base.outputs["Color"], bsdf.inputs["Base Color"])
    set_normal(nt, bsdf, load_image(TEX / normal_name, "Non-Color"), normal_strength, uv_name)
    set_roughness(nt, bsdf, load_image(TEX / roughness_name, "Non-Color"))
    bsdf.inputs["Coat Weight"].default_value = coat
    bsdf.inputs["Coat Roughness"].default_value = coat_roughness
    mat.use_backface_culling = True
    mat.surface_render_method = "DITHERED"


def build_solid_material(
    mat: bpy.types.Material,
    *,
    base_color: tuple[float, float, float, float],
    roughness: float,
    coat: float = 0.0,
    coat_roughness: float = 0.03,
    emission_color: tuple[float, float, float, float] | None = None,
    emission_strength: float = 0.0,
) -> None:
    nt, bsdf = new_principled(mat)
    bsdf.inputs["Base Color"].default_value = base_color
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Coat Weight"].default_value = coat
    bsdf.inputs["Coat Roughness"].default_value = coat_roughness
    if emission_color is not None:
        bsdf.inputs["Emission Color"].default_value = emission_color
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    mat.use_backface_culling = True
    mat.surface_render_method = "DITHERED"


def build_eye_material(mat: bpy.types.Material) -> None:
    nt, bsdf = new_principled(mat)
    img = load_image(TEX / "BD2_Eye_BaseColor.png", "sRGB")
    tex = add_tex_image(nt, img, "Base Color / Emission", (-620, 260))
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 0.5
    bsdf.inputs["Roughness"].default_value = 0.05
    bsdf.inputs["Coat Weight"].default_value = 1.0
    bsdf.inputs["Coat Roughness"].default_value = 0.02
    mat.use_backface_culling = True
    mat.surface_render_method = "DITHERED"


def rebuild_materials(mesh: bpy.types.Object) -> None:
    uv_name = mesh.data.uv_layers.active.name if mesh.data.uv_layers.active else "UVMap"

    build_textured_material(
        bpy.data.materials["Scales"], "BD2_Scales_BaseColor.png", "BD2_Scales_Normal.png",
        "BD2_Scales_Roughness.png", uv_name, normal_strength=1.1, coat=0.10, coat_roughness=0.25,
    )
    build_textured_material(
        bpy.data.materials["Plates"], "BD2_Plates_BaseColor.png", "BD2_Plates_Normal.png",
        "BD2_Plates_Roughness.png", uv_name, normal_strength=1.15, coat=0.12, coat_roughness=0.22,
    )
    build_textured_material(
        bpy.data.materials["Membrane_Torn"], "BD2_Membrane_BaseColor.png", "BD2_Membrane_Normal.png",
        "BD2_Membrane_Roughness.png", uv_name, normal_strength=1.0, coat=0.03, coat_roughness=0.35,
    )
    build_textured_material(
        bpy.data.materials["Horn_Black"], "BD2_Horn_BaseColor.png", "BD2_Horn_Normal.png",
        "BD2_Horn_Roughness.png", uv_name, normal_strength=1.0, coat=0.04, coat_roughness=0.30,
    )
    build_eye_material(bpy.data.materials["Eye_Violet"])

    build_solid_material(
        bpy.data.materials["Claw"], base_color=(0.012, 0.010, 0.008, 1.0), roughness=0.26,
        coat=0.55, coat_roughness=0.03,
    )
    build_solid_material(
        bpy.data.materials["Tooth"], base_color=(0.72, 0.64, 0.42, 1.0), roughness=0.34,
    )
    build_solid_material(
        bpy.data.materials["Tongue"], base_color=(0.282, 0.032, 0.040, 1.0), roughness=0.30,
        coat=0.10, coat_roughness=0.12,
    )
    build_solid_material(
        bpy.data.materials["Glow_Violet"], base_color=(0.045, 0.014, 0.140, 1.0), roughness=0.38,
        coat=0.04, coat_roughness=0.2,
        emission_color=(0.28, 0.040, 1.0, 1.0), emission_strength=0.8,
    )
    bpy.data.materials["Membrane_Torn"].use_backface_culling = False

    for old, new in MATERIAL_RENAMES.items():
        mat = bpy.data.materials.get(old)
        if mat:
            if old in UV_SCALE:
                mat["uv_tiling_scale"] = UV_SCALE[old]
            mat.name = new


def scale_uvs(mesh: bpy.types.Object) -> None:
    me = mesh.data
    mat_names = [m.name if m else "" for m in me.materials]
    factors = [UV_SCALE.get(n, 1.0) for n in mat_names]
    for uv_layer in me.uv_layers:
        for poly in me.polygons:
            f = factors[poly.material_index] if poly.material_index < len(factors) else 1.0
            if f == 1.0:
                continue
            for li in poly.loop_indices:
                uv_layer.data[li].uv *= f
    me.update()
    print("UV_SCALE_APPLIED", UV_SCALE, flush=True)


def make_bone_collections(arm: bpy.types.Object) -> None:
    ad = arm.data
    groups = {
        "BD2_Root": ["Root"],
        "BD2_Body": ["Hips", "Spine", "Chest"],
        "BD2_Head": ["Neck1", "Neck2", "Neck3", "Neck4", "Head", "Jaw"],
        "BD2_Forelegs": [
            "Fore_Thigh_L", "Fore_Shin_L", "Fore_Ankle_L", "Fore_Foot_L",
            "Fore_Thigh_R", "Fore_Shin_R", "Fore_Ankle_R", "Fore_Foot_R",
        ],
        "BD2_Hindlegs": [
            "Hind_Thigh_L", "Hind_Shin_L", "Hind_Ankle_L", "Hind_Foot_L",
            "Hind_Thigh_R", "Hind_Shin_R", "Hind_Ankle_R", "Hind_Foot_R",
        ],
        "BD2_Wings": [b.name for b in ad.bones if b.name.startswith("Wing_")],
        "BD2_Tail": [f"Tail{i}" for i in range(1, 8)],
    }
    assigned = set()
    for cname, names in groups.items():
        coll = ad.collections.new(cname)
        for n in names:
            bone = ad.bones.get(n)
            if bone:
                coll.assign(bone)
                assigned.add(n)
    missing = [b.name for b in ad.bones if b.name not in assigned]
    if missing:
        raise RuntimeError(f"Unassigned bones: {missing}")
    print("BONE_COLLECTIONS", {k: len(v) for k, v in groups.items()}, "missing", len(missing), flush=True)


def rename_actions(arm: bpy.types.Object) -> None:
    # preserve all five source demo clips, prefixing avoids clashes with v1 actions
    for act in list(bpy.data.actions):
        old = act.name
        if not old.startswith("BD2_"):
            act.name = f"BD2_{old}"
        act.use_fake_user = True
        act["source_clip"] = old
    ad = arm.animation_data or arm.animation_data_create()
    idle = bpy.data.actions.get("BD2_Idle")
    if not idle:
        raise RuntimeError("BD2_Idle action not found")
    ad.action = idle
    if idle.slots:
        ad.action_slot = idle.slots[0]
    bpy.context.scene.frame_set(0)


def evaluate_bbox(mesh_obj: bpy.types.Object) -> tuple[Vector, Vector]:
    deps = bpy.context.evaluated_depsgraph_get()
    ev = mesh_obj.evaluated_get(deps)
    me = ev.to_mesh()
    pts = [ev.matrix_world @ v.co for v in me.vertices]
    ev.to_mesh_clear()
    mn = Vector((min(p[i] for p in pts) for i in range(3)))
    mx = Vector((max(p[i] for p in pts) for i in range(3)))
    return mn, mx


def new_collection(name: str, scene: bpy.types.Scene) -> bpy.types.Collection:
    coll = bpy.data.collections.new(name)
    scene.collection.children.link(coll)
    return coll


def move_to_collection(obj: bpy.types.Object, coll: bpy.types.Collection) -> None:
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    coll.objects.link(obj)


def make_material(name: str, color: tuple[float, float, float, float], roughness: float = 0.7) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Roughness"].default_value = roughness
    return mat


def make_light(
    name: str,
    collection: bpy.types.Collection,
    location: Vector,
    target: Vector,
    energy: float,
    color: tuple[float, float, float],
    size: float,
) -> bpy.types.Object:
    data = bpy.data.lights.new(name, "AREA")
    data.energy = energy
    data.color = color
    data.shape = "DISK"
    data.size = size
    obj = bpy.data.objects.new(name, data)
    collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler = (target - location).to_track_quat("-Z", "Y").to_euler()
    return obj


def make_camera(
    name: str,
    collection: bpy.types.Collection,
    location: Vector,
    target: Vector,
    lens: float,
) -> bpy.types.Object:
    data = bpy.data.cameras.new(name)
    data.lens = lens
    data.sensor_width = 36.0
    data.clip_start = 0.1
    data.clip_end = 1000.0
    cam = bpy.data.objects.new(name, data)
    collection.objects.link(cam)
    cam.location = location
    cam.rotation_euler = (target - location).to_track_quat("-Z", "Y").to_euler()
    return cam


def make_emission_gradient_material(name: str, stops: list[tuple[float, tuple[float, float, float]]]) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (420, 0)
    em = nt.nodes.new("ShaderNodeEmission")
    em.location = (160, 0)
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    tex = nt.nodes.new("ShaderNodeTexCoord")
    tex.location = (-760, 0)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep.location = (-560, 0)
    nt.links.new(tex.outputs["Generated"], sep.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.location = (-360, 0)
    ramp.color_ramp.interpolation = "EASE"
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    # exactly two default stops; add requested intermediate stops
    els = ramp.color_ramp.elements
    while len(els) < len(stops):
        els.new(0.5)
    for el, (pos, color) in zip(els, stops):
        el.position = pos
        el.color = (*color, 1.0)
    nt.links.new(ramp.outputs["Color"], em.inputs["Color"])
    em.inputs["Strength"].default_value = 1.0
    mat.use_backface_culling = False
    return mat


def build_floor(collection: bpy.types.Collection, material: bpy.types.Material) -> bpy.types.Object:
    # A large, simple floor; it receives the contact and cast shadows.
    x0, x1 = -250.0, 250.0
    y0, y1 = -70.0, 90.0
    verts = [(x0, y0, 0.0), (x1, y0, 0.0), (x1, y1, 0.0), (x0, y1, 0.0)]
    me = bpy.data.meshes.new("BD2_Review_Floor")
    me.from_pydata(verts, [], [(0, 1, 2, 3)])
    me.update()
    obj = bpy.data.objects.new("BD2_Review_Floor", me)
    collection.objects.link(obj)
    obj.data.materials.append(material)
    return obj


def build_backdrop(collection: bpy.types.Collection, material: bpy.types.Material) -> bpy.types.Object:
    # Emissive sweep (arc + vertical wall): it gives a neutral, shadow-free
    # background gradient while the lit floor keeps contact shadows.
    xs = (-250.0, 250.0)
    cy = 40.0
    radius = 20.0
    profile: list[tuple[float, float]] = [(cy, 0.0)]
    for i in range(1, 17):
        a = -math.pi / 2.0 + (math.pi / 2.0) * (i / 16.0)
        profile.append((cy + radius * math.cos(a), radius + radius * math.sin(a)))
    profile.append((cy + radius, 85.0))
    verts = []
    for x in xs:
        for y, z in profile:
            verts.append((x, y, z))
    n = len(profile)
    faces = []
    for i in range(n - 1):
        a = i
        b = i + 1
        c = n + i + 1
        d = n + i
        # inward-facing winding
        faces.append((a, d, c, b))
    me = bpy.data.meshes.new("BD2_Review_Backdrop")
    me.from_pydata(verts, [], faces)
    me.update()
    for poly in me.polygons:
        poly.use_smooth = True
    obj = bpy.data.objects.new("BD2_Review_Backdrop", me)
    collection.objects.link(obj)
    obj.data.materials.append(material)
    obj.visible_shadow = False
    return obj


def make_floor_material(name: str, near_color: tuple[float, float, float, float], far_color: tuple[float, float, float, float]) -> bpy.types.Material:
    """Lit floor that fades into the emissive backdrop behind the subject."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (520, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (-140, 160)
    bsdf.inputs["Base Color"].default_value = near_color
    bsdf.inputs["Roughness"].default_value = 0.68
    bsdf.inputs["Specular IOR Level"].default_value = 0.5
    em = nt.nodes.new("ShaderNodeEmission")
    em.location = (-140, -180)
    em.inputs["Color"].default_value = far_color
    em.inputs["Strength"].default_value = 1.0
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.location = (200, 0)
    nt.links.new(bsdf.outputs["BSDF"], mix.inputs[1])
    nt.links.new(em.outputs["Emission"], mix.inputs[2])
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    geo.location = (-760, -360)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep.location = (-560, -360)
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.location = (-360, -360)
    mr.clamp = True
    mr.inputs["From Min"].default_value = 22.0
    mr.inputs["From Max"].default_value = 38.0
    mr.inputs["To Min"].default_value = 0.0
    mr.inputs["To Max"].default_value = 1.0
    nt.links.new(geo.outputs["Position"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Y"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], mix.inputs[0])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    mat.use_backface_culling = False
    return mat


def setup_studio(scene: bpy.types.Scene, center: Vector, size: Vector) -> tuple[bpy.types.Collection, bpy.types.Object]:
    studio = new_collection("BD2 Review Studio", scene)

    floor_mat = make_floor_material(
        "BD2_Review_Floor_Mat",
        (0.045, 0.048, 0.055, 1.0),
        (0.050, 0.054, 0.064, 1.0),
    )
    build_floor(studio, floor_mat)

    backdrop_mat = make_emission_gradient_material(
        "BD2_Review_Backdrop_Mat",
        [
            (0.00, (0.050, 0.054, 0.064)),
            (0.30, (0.024, 0.027, 0.036)),
            (1.00, (0.009, 0.011, 0.016)),
        ],
    )
    build_backdrop(studio, backdrop_mat)

    world = bpy.data.worlds.new("BD2 Review World")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.010, 0.012, 0.018, 1.0)
    bg.inputs[1].default_value = 0.35
    scene.world = world

    D = max(size) * 1.6
    target = center.copy()
    # Consistent 3/4 front-right view (the dragon faces -Y).
    cam_dir = Vector((0.8, -1.0, 0.30)).normalized()
    cam = make_camera("BD2_Review_Camera", studio, target + cam_dir * D, target, lens=50.0)
    scene.camera = cam

    # A head close-up camera, aimed from the head/jaw vertex region.
    head = bpy.data.objects["Black Dragon v2 Rig"].pose.bones.get("Head")
    head_cam = None
    if head is not None:
        head_pts = []
        for vg_name in ("Head", "Jaw"):
            vg = bpy.data.objects["Black Dragon v2"].vertex_groups.get(vg_name)
            if vg is None:
                continue
            for v in bpy.data.objects["Black Dragon v2"].data.vertices:
                if any(ge.group == vg.index and ge.weight > 0.5 for ge in v.groups):
                    head_pts.append(bpy.data.objects["Black Dragon v2"].matrix_world @ v.co)
        if head_pts:
            hmin = Vector((min(p[i] for p in head_pts) for i in range(3)))
            hmax = Vector((max(p[i] for p in head_pts) for i in range(3)))
            head_target = (hmin + hmax) / 2.0 + Vector((0.0, -0.12, -0.05))
            head_dist = max(size) * 0.62
            head_cam = make_camera(
                "BD2_Review_Head_Camera", studio,
                head_target + Vector((0.68, -1.0, 0.16)).normalized() * head_dist,
                head_target, lens=85.0,
            )

    # Neutral 3-point studio with a restrained cool fill and violet rim.
    make_light("BD2_Review_Key", studio, target + Vector((0.7, -0.8, 0.5)) * D, target, 26.0 * D * D, (1.0, 0.97, 0.94), 0.38 * D)
    make_light("BD2_Review_Fill", studio, target + Vector((-0.8, -0.5, 0.2)) * D, target, 6.0 * D * D, (0.82, 0.90, 1.0), 0.55 * D)
    make_light("BD2_Review_Rim", studio, target + Vector((-0.6, 0.55, 0.5)) * D, target, 16.0 * D * D, (0.65, 0.52, 1.0), 0.38 * D)
    make_light("BD2_Review_Top", studio, target + Vector((0.0, 0.02, 0.8)) * D, target, 5.0 * D * D, (0.85, 0.90, 1.0), 0.65 * D)

    print("STUDIO D", round(D, 2), "center", tuple(round(x, 2) for x in center), "size", tuple(round(x, 2) for x in size), flush=True)
    return studio, head_cam


def set_provenance(mesh: bpy.types.Object, arm: bpy.types.Object) -> None:
    credit = '"Shadow Dragon" by vinish.dev (https://vinish.dev/free-3d-models/), CC BY 4.0'
    mods = (
        "4x Real-ESRGAN upscale; obsidian/violet recolour; rebuilt PBR materials with "
        "roughness maps; per-material UV tiling density adjusted; helper removed; "
        "object/action/material naming and bone collections; review studio added. "
        "No base geometry changed."
    )
    mesh["asset"] = "Black Dragon v2 (review)"
    mesh["source"] = credit
    mesh["license"] = "CC BY 4.0"
    mesh["modifications"] = mods
    arm["asset"] = "Black Dragon v2 (review)"
    arm["source"] = credit
    arm["license"] = "CC BY 4.0"
    arm["modifications"] = mods
    arm["review_display_scale"] = DISPLAY_SCALE
    arm["review_display_scale_parent"] = "BD2_DisplayScale_2.5x"
    arm["natural_height_m"] = 4.274
    arm["rig"] = "55-bone FK deform rig from source; demo clips only; final animation set not built"
    mesh["uv_tiling_scale"] = json.dumps(UV_SCALE)
    mesh["texture_set"] = "BD2_* 2K/1K PBR; see docs/black_dragon_v2.md"

    credits = bpy.data.texts.new("CREDITS")
    credits.write((V2 / "CREDITS.txt").read_text())


def set_scene_defaults(scene: bpy.types.Scene) -> None:
    scene.name = "Black Dragon v2 Review"
    scene.frame_start = 0
    scene.frame_end = 96
    scene.frame_current = 0
    scene.render.fps = 24
    scene.render.fps_base = 1.0
    scene.render.engine = "BLENDER_EEVEE"
    try:
        scene.eevee.use_raytracing = False
    except Exception:
        pass
    try:
        scene.eevee.taa_render_samples = 64
    except Exception:
        pass
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 1200
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.3
    scene.display_settings.display_device = "sRGB"


def main() -> None:
    check_textures()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(SOURCE_GLB))
    scene = bpy.context.scene
    mesh, arm = get_only_objects()
    remove_helper()

    # names
    mesh.name = "Black Dragon v2"
    mesh.data.name = "Black Dragon v2 Mesh"
    arm.name = "Black Dragon v2 Rig"
    arm.data.name = "Black Dragon v2 Rig"
    # Keep the armature at unit scale.  A parent empty carries the review scale.
    arm.scale = (1.0, 1.0, 1.0)
    if mesh.parent is not arm:
        # source should already be parented; fail loudly rather than silently doubling scale
        raise RuntimeError(f"Mesh parent is {mesh.parent}; expected armature {arm.name}")

    # asset collection
    asset = new_collection("Black Dragon v2", scene)
    move_to_collection(mesh, asset)
    move_to_collection(arm, asset)

    # Review display scale on a parent empty: armature/mesh stay unit-scale, world
    # size is 2.5x the source (~10.7 m tall), and the source actions keep working.
    if arm.location.length > 1e-6 or any(abs(r) > 1e-6 for r in arm.rotation_euler) or \
            any(abs(s - 1.0) > 1e-6 for s in arm.scale):
        raise RuntimeError("Expected the imported armature at origin with identity transform")
    scale_parent = bpy.data.objects.new("BD2_DisplayScale_2.5x", None)
    scale_parent.empty_display_type = "PLAIN_AXES"
    scale_parent.empty_display_size = 0.6
    scale_parent.location = (0.0, 0.0, 0.0)
    scale_parent.scale = (DISPLAY_SCALE, DISPLAY_SCALE, DISPLAY_SCALE)
    scale_parent["purpose"] = "Review display scale (2.5x); parent of the rig. Safe to remove/apply on export."
    asset.objects.link(scale_parent)
    arm.parent = scale_parent

    # UV density then material rebuild
    scale_uvs(mesh)
    rebuild_materials(mesh)
    make_bone_collections(arm)
    rename_actions(arm)
    assign_idle(arm, "BD2_Idle")
    ensure_breath_action(arm, "BD2_Attack", "BD2_Breath")
    ensure_flight_actions(arm, "BD2_Idle", "BD2_Fly", "BD2_Takeoff", "BD2_Land")
    assign_idle(arm, "BD2_Idle")
    set_provenance(mesh, arm)

    bpy.context.view_layer.update()
    # idle at frame 0 for review
    scene.frame_set(0)
    bpy.context.view_layer.update()
    mn, mx = evaluate_bbox(mesh)
    center = (mn + mx) / 2.0
    size = mx - mn
    print("REVIEW_BBOX", tuple(round(x, 2) for x in mn), tuple(round(x, 2) for x in mx), "size", tuple(round(x, 2) for x in size), "height_m", round(size.z, 2), flush=True)

    studio, head_cam = setup_studio(scene, center, size)
    set_scene_defaults(scene)

    # Remove orphaned source textures / meshes; preserve our actions (fake user set).
    for img in list(bpy.data.images):
        if img.users == 0:
            bpy.data.images.remove(img)
    for me in list(bpy.data.meshes):
        if me.users == 0:
            bpy.data.meshes.remove(me)

    # selection for the saved file
    for o in bpy.context.selected_objects:
        o.select_set(False)
    mesh.select_set(True)
    bpy.context.view_layer.objects.active = mesh

    scene.render.filepath = str(V2 / "renders" / "BD2_review_")
    V2.joinpath("renders").mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND), check_existing=False)
    print("BUILD_OK", str(OUT_BLEND), flush=True)


if __name__ == "__main__":
    main()
