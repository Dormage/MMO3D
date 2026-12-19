#!/usr/bin/env python3
"""Build the elemental baby-dragon review asset.

Three whelps are cloned from the approved-shape Black Dragon v2 mesh/rig.  The
body is kept identical; only scale, materials, glow and miniature display
presentation change.  Each whelp gets its own mesh/armature/action datablocks
so it can later be animated or exported independently.

Run:
  blender -b --factory-startup -P tools/build_black_dragon_brood.py
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
V2_DIR = ROOT / "art" / "black_dragon" / "v2"
V2_BLEND = V2_DIR / "BlackDragon_v2.blend"
BROOD_DIR = ROOT / "art" / "black_dragon" / "brood"
TEX = BROOD_DIR / "textures"
OUT_BLEND = BROOD_DIR / "BlackDragonBrood.blend"
RENDERS = BROOD_DIR / "renders"

# Uniform display scale relative to the source natural (1x) size.
# Adult review scale is 2.5x; 0.5x source gives a ~2.14 m tall whelp and the
# same 1:1 source proportions.  Measured with the source's Idle pose at frame 0:
# 3.79 m across the wings, 4.23 m nose-to-tail.
BABY_SCALE = 0.5
ELEMENTS = [
    ("Frost", -3.3, 2.0),
    ("Fire", 0.0, -0.8),
    ("Thunder", 3.3, 2.0),
]
SOURCE_CREDIT = '"Shadow Dragon" by vinish.dev (https://vinish.dev/free-3d-models/), CC BY 4.0'
MODIFICATIONS = (
    "Uniformly scaled to 0.5x source size on a parent empty; preserved source mesh, UVs, "
    "55-bone FK skeleton, weights, bone collections and all five demo clips; authored "
    "frost/fire/thunder base-colour, roughness, eye and solid-colour palettes; added optional "
    "element-coloured scale and membrane emission maps derived from the sculpted normals "
    "(parked for future VFX tuning); rebuilt review studio, lighting and per-element cameras. "
    "No base geometry changed."
)

COAT = {
    "Frost": {
        "Scales": (0.24, 0.12),
        "Membrane": (0.06, 0.25),
        "Plates": (0.18, 0.15),
        "Horn": (0.20, 0.12),
    },
    "Fire": {
        "Scales": (0.04, 0.50),
        "Membrane": (0.015, 0.45),
        "Plates": (0.05, 0.45),
        "Horn": (0.03, 0.40),
    },
    "Thunder": {
        "Scales": (0.14, 0.18),
        "Membrane": (0.02, 0.30),
        "Plates": (0.10, 0.20),
        "Horn": (0.08, 0.25),
    },
}

EMISSION_STRENGTH = {
    "Frost": {"Glow": 1.40, "Eye": 0.80},
    "Fire": {"Glow": 1.80, "Eye": 1.00},
    "Thunder": {"Glow": 1.60, "Eye": 1.00},
}

# Linear RGB values for the Principled inputs.  The eyeballs are texture-driven.
SOLID_BASE = {
    "Frost": {
        "Claw": (0.012, 0.025, 0.036, 1.0),
        "Tooth": (0.68, 0.75, 0.78, 1.0),
        "Tongue": (0.20, 0.050, 0.070, 1.0),
        "Glow": (0.018, 0.030, 0.045, 1.0),
    },
    "Fire": {
        "Claw": (0.018, 0.007, 0.005, 1.0),
        "Tooth": (0.76, 0.64, 0.44, 1.0),
        "Tongue": (0.32, 0.040, 0.045, 1.0),
        "Glow": (0.032, 0.010, 0.004, 1.0),
    },
    "Thunder": {
        "Claw": (0.012, 0.012, 0.016, 1.0),
        "Tooth": (0.74, 0.70, 0.52, 1.0),
        "Tongue": (0.24, 0.042, 0.045, 1.0),
        "Glow": (0.025, 0.022, 0.006, 1.0),
    },
}

GLOW_COLOR = {
    "Frost": (0.45, 0.80, 1.00, 1.0),
    "Fire": (1.00, 0.32, 0.040, 1.0),
    "Thunder": (1.00, 0.82, 0.25, 1.0),
}


def load_image(path: Path, colorspace: str, cache: dict[str, bpy.types.Image]) -> bpy.types.Image:
    key = str(path)
    if key in cache:
        return cache[key]
    img = bpy.data.images.load(key, check_existing=False)
    img.colorspace_settings.name = colorspace
    try:
        img.pack()
    except Exception:
        pass
    cache[key] = img
    return img


def bsdf_of(mat: bpy.types.Material) -> bpy.types.ShaderNodeBsdfPrincipled:
    node = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if node is None:
        raise RuntimeError(f"No Principled BSDF in {mat.name}")
    return node


def upstream_image_node(socket: bpy.types.NodeSocket) -> bpy.types.ShaderNodeTexImage | None:
    """Find the image node feeding a socket, including through a Normal Map."""
    seen: set[bpy.types.Node] = set()
    stack = [socket]
    while stack:
        sock = stack.pop()
        for link in sock.links:
            node = link.from_node
            if node in seen:
                continue
            seen.add(node)
            if node.type == "TEX_IMAGE":
                return node
            for inp in node.inputs:
                if inp.is_linked:
                    stack.append(inp)
    return None


def make_textured_mat(
    adult_mat: bpy.types.Material,
    name: str,
    base_img: bpy.types.Image,
    normal_img: bpy.types.Image,
    roughness_img: bpy.types.Image,
    emission_img: bpy.types.Image | None,
    emission_strength: float,
    coat: tuple[float, float],
) -> bpy.types.Material:
    mat = adult_mat.copy()
    mat.name = name
    bsdf = bsdf_of(mat)

    base_node = upstream_image_node(bsdf.inputs["Base Color"])
    normal_node = upstream_image_node(bsdf.inputs["Normal"])
    rough_node = upstream_image_node(bsdf.inputs["Roughness"])
    if base_node is None or normal_node is None or rough_node is None:
        raise RuntimeError(f"Could not locate texture nodes in {adult_mat.name}")
    base_node.image = base_img
    normal_node.image = normal_img
    rough_node.image = roughness_img

    if emission_img is not None:
        for link in list(bsdf.inputs["Emission Color"].links):
            mat.node_tree.links.remove(link)
        em_node = mat.node_tree.nodes.new("ShaderNodeTexImage")
        em_node.image = emission_img
        em_node.label = "Elemental emission"
        em_node.location = (-650, -260)
        mat.node_tree.links.new(em_node.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emission_strength

    bsdf.inputs["Coat Weight"].default_value = coat[0]
    bsdf.inputs["Coat Roughness"].default_value = coat[1]
    return mat


def make_eye_mat(
    adult_mat: bpy.types.Material,
    name: str,
    eye_img: bpy.types.Image,
    emission_strength: float,
) -> bpy.types.Material:
    mat = adult_mat.copy()
    mat.name = name
    bsdf = bsdf_of(mat)
    base_node = upstream_image_node(bsdf.inputs["Base Color"])
    if base_node is None:
        raise RuntimeError(f"Could not locate eye base node in {adult_mat.name}")
    base_node.image = eye_img
    # The eye's Emission Color is already linked to the same image node, so it
    # follows the new coloured eye automatically.
    bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def make_solid_mat(
    adult_mat: bpy.types.Material,
    name: str,
    base_color: tuple[float, float, float, float],
    glow_color: tuple[float, float, float, float] | None = None,
    emission_strength: float = 0.0,
) -> bpy.types.Material:
    mat = adult_mat.copy()
    mat.name = name
    bsdf = bsdf_of(mat)
    bsdf.inputs["Base Color"].default_value = base_color
    if glow_color is not None:
        bsdf.inputs["Emission Color"].default_value = glow_color
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def make_action_copies(element: str) -> dict[str, bpy.types.Action]:
    copies: dict[str, bpy.types.Action] = {}
    for action in list(bpy.data.actions):
        if not action.name.startswith("BD2_"):
            continue
        base = action.name[4:]
        copy = action.copy()
        copy.name = f"Baby{element}_{base}"
        copy.use_fake_user = True
        copy["source_clip"] = action.name
        copy["element"] = element
        copies[base] = copy
    if "Idle" not in copies:
        raise RuntimeError("BD2_Idle not found among source actions")
    return copies


def assign_actions(arm: bpy.types.Object, copies: dict[str, bpy.types.Action], element: str) -> None:
    ad = arm.animation_data
    if ad is None:
        ad = arm.animation_data_create()
    idle = copies["Idle"]
    ad.action = idle
    if idle.slots:
        ad.action_slot = idle.slots[0]
    for track in ad.nla_tracks:
        for strip in track.strips:
            if strip.action is None:
                continue
            base = strip.action.name[4:] if strip.action.name.startswith("BD2_") else strip.action.name
            if base not in copies:
                continue
            strip.action = copies[base]
            if copies[base].slots:
                strip.action_slot = copies[base].slots[0]


def evaluate_bbox(mesh_obj: bpy.types.Object) -> tuple[Vector, Vector]:
    deps = bpy.context.evaluated_depsgraph_get()
    ev = mesh_obj.evaluated_get(deps)
    me = ev.to_mesh()
    pts = [ev.matrix_world @ v.co for v in me.vertices]
    ev.to_mesh_clear()
    mn = Vector((min(p[i] for p in pts) for i in range(3)))
    mx = Vector((max(p[i] for p in pts) for i in range(3)))
    return mn, mx


def set_provenance(mesh: bpy.types.Object, arm: bpy.types.Object, element: str, dims: Vector) -> None:
    mesh["asset"] = f"Baby Dragon {element} (review)"
    mesh["element"] = element
    mesh["source"] = SOURCE_CREDIT
    mesh["license"] = "CC BY 4.0"
    mesh["modifications"] = MODIFICATIONS
    mesh["scale_factor_from_source"] = BABY_SCALE
    mesh["review_dimensions_m"] = json.dumps([round(v, 3) for v in dims])
    mesh["texture_set"] = f"BM_{element}_* plus BM_Shared_*; see docs/black_dragon_brood.md"
    mesh["note"] = "Geometry, UVs, weights and rig are the adult v2 source at 0.5x; only materials differ."

    arm["asset"] = f"Baby Dragon {element} Rig (review)"
    arm["element"] = element
    arm["source"] = SOURCE_CREDIT
    arm["license"] = "CC BY 4.0"
    arm["modifications"] = MODIFICATIONS
    arm["review_display_scale"] = BABY_SCALE
    arm["natural_height_m"] = 4.274
    arm["rig"] = "55-bone FK deform rig from source; inherited demo clips only; final animation set not built"


# ---------------------------------------------------------------------------
# Review studio (derived from the adult v2 look-dev helpers)


def make_material(name: str, color: tuple[float, float, float, float], roughness: float = 0.7) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = bsdf_of(mat)
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Roughness"].default_value = roughness
    return mat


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


def make_floor_material(name: str, near_color: tuple[float, float, float, float], far_color: tuple[float, float, float, float]) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (520, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (-140, 160)
    bsdf.inputs["Base Color"].default_value = near_color
    bsdf.inputs["Roughness"].default_value = 0.80
    bsdf.inputs["Specular IOR Level"].default_value = 0.35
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
    mr.inputs["From Min"].default_value = 7.0
    mr.inputs["From Max"].default_value = 16.0
    mr.inputs["To Min"].default_value = 0.0
    mr.inputs["To Max"].default_value = 1.0
    nt.links.new(geo.outputs["Position"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Y"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], mix.inputs[0])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    mat.use_backface_culling = False
    return mat


def build_floor(collection: bpy.types.Collection, material: bpy.types.Material) -> bpy.types.Object:
    x0, x1 = -250.0, 250.0
    y0, y1 = -70.0, 90.0
    me = bpy.data.meshes.new("Brood_Review_Floor")
    me.from_pydata([(x0, y0, 0.0), (x1, y0, 0.0), (x1, y1, 0.0), (x0, y1, 0.0)], [], [(0, 1, 2, 3)])
    me.update()
    obj = bpy.data.objects.new("Brood_Review_Floor", me)
    collection.objects.link(obj)
    obj.data.materials.append(material)
    return obj


def build_backdrop(collection: bpy.types.Collection, material: bpy.types.Material) -> bpy.types.Object:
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
        faces.append((a, d, c, b))
    me = bpy.data.meshes.new("Brood_Review_Backdrop")
    me.from_pydata(verts, [], faces)
    me.update()
    for poly in me.polygons:
        poly.use_smooth = True
    obj = bpy.data.objects.new("Brood_Review_Backdrop", me)
    collection.objects.link(obj)
    obj.data.materials.append(material)
    obj.visible_shadow = False
    return obj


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


def setup_studio(
    scene: bpy.types.Scene,
    center: Vector,
    size: Vector,
    individual: list[tuple[Vector, Vector, str]],
) -> bpy.types.Collection:
    studio = bpy.data.collections.new("Brood Review Studio")
    scene.collection.children.link(studio)

    floor_mat = make_floor_material(
        "Brood_Review_Floor_Mat",
        (0.010, 0.011, 0.014, 1.0),
        (0.006, 0.007, 0.009, 1.0),
    )
    build_floor(studio, floor_mat)

    backdrop_mat = make_emission_gradient_material(
        "Brood_Review_Backdrop_Mat",
        [
            (0.00, (0.006, 0.007, 0.009)),
            (0.30, (0.004, 0.005, 0.007)),
            (1.00, (0.002, 0.003, 0.005)),
        ],
    )
    build_backdrop(studio, backdrop_mat)

    world = bpy.data.worlds.new("Brood Review World")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.004, 0.005, 0.008, 1.0)
    bg.inputs[1].default_value = 0.20
    scene.world = world

    D = max(size) * 1.6
    target = center.copy()
    cam_dir = Vector((0.15, -1.0, 0.29)).normalized()
    # Keep the light rig at the 1.6x working distance but bring the group camera
    # a little closer so the three whelps fill the 16:9 review frame.
    group_cam_dist = max(size) * 1.38
    group_cam = make_camera("Brood_Group_Camera", studio, target + cam_dir * group_cam_dist, target, lens=50.0)
    scene.camera = group_cam

    for element, bbox_min, bbox_max in individual:
        single_target = (bbox_min + bbox_max) / 2.0
        single_size = bbox_max - bbox_min
        single_d = max(single_size) * 1.6
        single_dir = Vector((0.66, -1.0, 0.26)).normalized()
        make_camera(
            f"Brood_{element}_Camera",
            studio,
            single_target + single_dir * single_d,
            single_target,
            lens=50.0,
        )

    # Neutral soft key, cool fill, restrained cool rim and top.  The elemental
    # identity is in the asset; the lighting stays comparable across all three.
    make_light("Brood_Key", studio, target + Vector((0.7, -0.8, 0.5)) * D, target, 26.0 * D * D, (1.0, 0.97, 0.94), 0.38 * D)
    make_light("Brood_Fill", studio, target + Vector((-0.8, -0.5, 0.2)) * D, target, 6.0 * D * D, (0.82, 0.90, 1.0), 0.55 * D)
    make_light("Brood_Rim", studio, target + Vector((-0.6, 0.55, 0.5)) * D, target, 16.0 * D * D, (0.70, 0.78, 1.0), 0.38 * D)
    make_light("Brood_Top", studio, target + Vector((0.0, 0.02, 0.8)) * D, target, 5.0 * D * D, (0.86, 0.90, 1.0), 0.65 * D)

    print("STUDIO D", round(D, 2), "center", tuple(round(x, 2) for x in center), "size", tuple(round(x, 2) for x in size), flush=True)
    return studio


def set_scene_defaults(scene: bpy.types.Scene) -> None:
    scene.name = "Elemental Brood Review"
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
    scene.render.resolution_y = 900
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
    if not V2_BLEND.exists():
        raise FileNotFoundError(V2_BLEND)
    if not (TEX / "BM_Frost_Scales_BaseColor.png").exists():
        raise FileNotFoundError("Brood textures missing; run tools/prepare_black_dragon_brood_textures.py first")

    bpy.ops.wm.open_mainfile(filepath=str(V2_BLEND))
    adult_scene = bpy.context.scene
    adult_mesh = bpy.data.objects["Black Dragon v2"]
    adult_arm = bpy.data.objects["Black Dragon v2 Rig"]
    adult_actions = [a for a in bpy.data.actions if a.name.startswith("BD2_") and a.name[4:] in {"Attack", "Breath", "Fly", "Idle", "Land", "Roar", "Takeoff", "Walk"}]
    if len(adult_actions) != 8:
        raise RuntimeError(f"Expected 8 adult actions, found {[a.name for a in adult_actions]}")

    brood_scene = bpy.data.scenes.new("Elemental Brood Review")
    bpy.context.window.scene = brood_scene
    brood_scene.unit_settings.system = "METRIC"
    brood_scene.unit_settings.scale_length = 1.0

    root_coll = bpy.data.collections.new("Black Dragon Brood")
    brood_scene.collection.children.link(root_coll)

    # Load every image once and share images across materials/variants.
    images: dict[str, bpy.types.Image] = {}
    for element, _x, _y in ELEMENTS:
        imgs = {
            "Scales_BaseColor": (TEX / f"BM_{element}_Scales_BaseColor.png", "sRGB"),
            "Scales_Roughness": (TEX / f"BM_{element}_Scales_Roughness.png", "Non-Color"),
            "Membrane_BaseColor": (TEX / f"BM_{element}_Membrane_BaseColor.png", "sRGB"),
            "Membrane_Roughness": (TEX / f"BM_{element}_Membrane_Roughness.png", "Non-Color"),
            "Plates_BaseColor": (TEX / f"BM_{element}_Plates_BaseColor.png", "sRGB"),
            "Horn_BaseColor": (TEX / f"BM_{element}_Horn_BaseColor.png", "sRGB"),
            "Eye_BaseColor": (TEX / f"BM_{element}_Eye_BaseColor.png", "sRGB"),
        }
        for key, (path, cs) in imgs.items():
            images[f"{element}_{key}"] = load_image(path, cs, images)
    for mat in ("Scales", "Membrane", "Plates", "Horn"):
        images[f"Shared_{mat}_Normal"] = load_image(TEX / f"BM_Shared_{mat}_Normal.png", "Non-Color", images)
    for mat in ("Plates", "Horn"):
        images[f"Shared_{mat}_Roughness"] = load_image(TEX / f"BM_Shared_{mat}_Roughness.png", "Non-Color", images)

    adult_mats = {m.name: m for m in bpy.data.materials if m.name.startswith("BD2_")}
    variants: list[dict] = []

    for element, x, y in ELEMENTS:
        sub = bpy.data.collections.new(f"Brood_{element}")
        root_coll.children.link(sub)

        empty = bpy.data.objects.new(f"Brood{element}_DisplayScale_0.5x", None)
        empty.empty_display_type = "PLAIN_AXES"
        empty.empty_display_size = 0.35
        empty.location = (x, y, 0.0)
        empty.scale = (BABY_SCALE, BABY_SCALE, BABY_SCALE)
        empty["purpose"] = "Baby display scale (0.5x source) and horizontal placement; parent of the rig. Safe to remove/apply on export."
        sub.objects.link(empty)

        arm = adult_arm.copy()
        arm.data = adult_arm.data.copy()
        arm.name = f"Baby Dragon {element} Rig"
        arm.data.name = f"BabyDragon{element}_Rig"
        sub.objects.link(arm)
        arm.parent = empty
        arm.matrix_parent_inverse.identity()
        arm.location = (0.0, 0.0, 0.0)
        arm.rotation_euler = (0.0, 0.0, 0.0)
        arm.scale = (1.0, 1.0, 1.0)

        mesh = adult_mesh.copy()
        mesh.data = adult_mesh.data.copy()
        mesh.name = f"Baby Dragon {element}"
        mesh.data.name = f"BabyDragon{element}_Mesh"
        sub.objects.link(mesh)
        mesh.parent = arm
        mesh.matrix_parent_inverse.identity()

        for mod in mesh.modifiers:
            if mod.type == "ARMATURE":
                mod.object = arm

        # Material set: copy every adult material and relink the relevant maps.
        mat_map: dict[str, bpy.types.Material] = {}
        mat_map["Scales"] = make_textured_mat(
            adult_mats["BD2_Scales"], f"BM_{element}_Scales",
            images[f"{element}_Scales_BaseColor"], images["Shared_Scales_Normal"],
            images[f"{element}_Scales_Roughness"], None,
            0.0, COAT[element]["Scales"],
        )
        mat_map["Plates"] = make_textured_mat(
            adult_mats["BD2_Plates"], f"BM_{element}_Plates",
            images[f"{element}_Plates_BaseColor"], images["Shared_Plates_Normal"],
            images["Shared_Plates_Roughness"], None, 0.0, COAT[element]["Plates"],
        )
        mat_map["Membrane"] = make_textured_mat(
            adult_mats["BD2_Membrane"], f"BM_{element}_Membrane",
            images[f"{element}_Membrane_BaseColor"], images["Shared_Membrane_Normal"],
            images[f"{element}_Membrane_Roughness"], None,
            0.0, COAT[element]["Membrane"],
        )
        mat_map["Horn"] = make_textured_mat(
            adult_mats["BD2_Horn"], f"BM_{element}_Horn",
            images[f"{element}_Horn_BaseColor"], images["Shared_Horn_Normal"],
            images["Shared_Horn_Roughness"], None, 0.0, COAT[element]["Horn"],
        )
        mat_map["Eye"] = make_eye_mat(
            adult_mats["BD2_Eye"], f"BM_{element}_Eye",
            images[f"{element}_Eye_BaseColor"], EMISSION_STRENGTH[element]["Eye"],
        )
        for key in ("Claw", "Tooth", "Tongue"):
            mat_map[key] = make_solid_mat(
                adult_mats[f"BD2_{key}"], f"BM_{element}_{key}",
                SOLID_BASE[element][key],
            )
        mat_map["Glow"] = make_solid_mat(
            adult_mats["BD2_Glow"], f"BM_{element}_Glow",
            SOLID_BASE[element]["Glow"],
            glow_color=GLOW_COLOR[element],
            emission_strength=EMISSION_STRENGTH[element]["Glow"],
        )
        for slot in mesh.material_slots:
            adult_name = slot.material.name if slot.material else None
            short = adult_name[4:] if adult_name and adult_name.startswith("BD2_") else None
            if short not in mat_map:
                raise RuntimeError(f"Unexpected material slot {adult_name} on adult mesh")
            slot.material = mat_map[short]

        action_copies = make_action_copies(element)
        assign_actions(arm, action_copies, element)

        variants.append({
            "element": element,
            "arm": arm,
            "mesh": mesh,
            "empty": empty,
            "materials": mat_map,
            "actions": action_copies,
            "collection": sub,
        })

    bpy.context.window.scene = brood_scene
    brood_scene.frame_set(0)
    bpy.context.view_layer.update()

    individual = []
    group_min: Vector | None = None
    group_max: Vector | None = None
    for variant in variants:
        element = variant["element"]
        mesh = variant["mesh"]
        mn, mx = evaluate_bbox(mesh)
        dims = mx - mn
        variant["bbox"] = (mn, mx)
        individual.append((element, mn, mx))
        group_min = mn.copy() if group_min is None else Vector((min(group_min[i], mn[i]) for i in range(3)))
        group_max = mx.copy() if group_max is None else Vector((max(group_max[i], mx[i]) for i in range(3)))
        set_provenance(mesh, variant["arm"], element, dims)

        # Report each variant's numbers, including the source-level action/rig state.
        ad = variant["arm"].animation_data
        print(
            "BABY",
            element,
            "dims", tuple(round(v, 3) for v in dims),
            "min", tuple(round(v, 3) for v in mn),
            "tris", len(mesh.data.loop_triangles) if mesh.data.loop_triangles else "n/a",
            "verts", len(mesh.data.vertices),
            "mats", len(mesh.material_slots),
            "active", ad.action.name if ad and ad.action else None,
            "slot", ad.action_slot.identifier if ad and ad.action_slot else None,
            flush=True,
        )

    assert group_min is not None and group_max is not None
    center = (group_min + group_max) / 2.0
    size = group_max - group_min
    print("GROUP_BBOX", tuple(round(v, 2) for v in group_min), tuple(round(v, 2) for v in group_max), "size", tuple(round(v, 2) for v in size), flush=True)

    setup_studio(brood_scene, center, size, individual)
    set_scene_defaults(brood_scene)

    credits = bpy.data.texts.new("CREDITS_BROOD")
    credits.write((BROOD_DIR / "CREDITS.txt").read_text())

    for variant in variants:
        print(
            "ACTION_SET",
            variant["element"],
            sorted(variant["actions"].keys()),
            flush=True,
        )

    # Save the new file.  The adult v2 scene remains in this family file as a
    # reference; the brood scene is active.  No original .blend is overwritten.
    brood_scene.render.filepath = str(RENDERS / "Brood_")
    RENDERS.mkdir(parents=True, exist_ok=True)
    for obj in bpy.context.selected_objects:
        obj.select_set(False)
    for variant in variants:
        variant["mesh"].select_set(True)
    bpy.context.view_layer.objects.active = variants[0]["mesh"]
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND), check_existing=False)
    print("BUILD_OK", OUT_BLEND, "scene", bpy.context.scene.name, flush=True)


if __name__ == "__main__":
    main()
