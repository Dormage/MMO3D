"""Render a GLB from given cameras. Run:  Blender -b -P tools/blender_render.py -- model.glb shots.json outdir [--part i/n]

--part i/n renders every n-th shot starting at i (tools.common.render_shots runs n Blenders side by side).
Environment: P3D_DEVICE = OPTIX | CUDA | METAL | CPU (default: the first GPU kind found), P3D_THREADS = CPU
threads for this process (default: all).

shots.json: [{"name": ..., "eye": [x, y, z], "target": [x, y, z], "fov_deg": 70, "size": [w, h]}], local frame, Z up.
"""
import json
import math
import os
import sys

import bpy
from mathutils import Vector

glb, shots_path, outdir = sys.argv[sys.argv.index("--") + 1:][:3]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = int(os.environ.get("P3D_SAMPLES", 48))
scene.cycles.use_denoising = True
def use_gpu():
    want = os.environ.get("P3D_DEVICE", "").upper()
    if want == "CPU":
        return None
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ([want] if want else ["OPTIX", "CUDA", "METAL", "HIP", "ONEAPI"]):
        try:
            prefs.compute_device_type = kind
            prefs.get_devices()
        except Exception:
            continue
        gpus = [d for d in prefs.devices if d.type == kind]
        if gpus:
            for d in prefs.devices:
                d.use = d.type == kind
            scene.cycles.device = "GPU"
            return kind
    return None


try:
    print("render device:", use_gpu() or "CPU")
except Exception as exc:  # CPU works too, only slower
    print("GPU not used:", exc)
if os.environ.get("P3D_THREADS"):
    scene.render.threads_mode = "FIXED"
    scene.render.threads = int(os.environ["P3D_THREADS"])
world = bpy.data.worlds.new("w")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs[0].default_value = (0.74, 0.81, 0.93, 1.0)
bg.inputs[1].default_value = 1.0
sun = bpy.data.lights.new("sun", "SUN")
sun.energy = 4.0
sun.angle = math.radians(1.5)
so = bpy.data.objects.new("sun", sun)
scene.collection.objects.link(so)
az, el = math.radians(125), math.radians(38)  # morning sun from the south-east, as in the September panoramas
to_scene = -Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))
so.rotation_euler = to_scene.to_track_quat("-Z", "Y").to_euler()
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
# a ground plane under the model, unless the file brings its own terrain
zmin = min((o.matrix_world @ v.co).z for o in scene.objects if o.type == "MESH" for v in o.data.vertices)
if "--no-ground-plane" not in sys.argv and not any("terrain" in o.name.lower() or "ground" in o.name.lower() for o in scene.objects):
    bpy.ops.mesh.primitive_plane_add(size=600, location=(0, 0, zmin + 0.29))
    plane = bpy.context.active_object
    mat = bpy.data.materials.new("render_ground")
    mat.use_nodes = True
    mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.2, 0.21, 0.19, 1)
    plane.data.materials.append(mat)
cam = bpy.data.cameras.new("cam")
co = bpy.data.objects.new("cam", cam)
scene.collection.objects.link(co)
scene.camera = co
cam.clip_start, cam.clip_end = 0.3, 2000
shots = json.load(open(shots_path))
if "--part" in sys.argv:
    i, n = map(int, sys.argv[sys.argv.index("--part") + 1].split("/"))
    shots = shots[i::n]
# Diagnostic lighting changes only for the explicit LOD0 review shots.
lights = { # azimuth, elevation, energy, ambient, colour
    "day": (125, 38, 4, 1, (1, 1, 1)),
    "morning": (95, 14, 3.2, .65, (1, .84, .64)),
    "golden": (255, 9, 3.6, .48, (1, .62, .32)),
    "overcast": (125, 38, 0, 1.25, (1, 1, 1)),
    "night": (185, 26, .12, .035, (.44, .60, 1)),
    "clay": (125, 38, 4, 1, (1, 1, 1)),
}
clay = bpy.data.materials.new("Review clay")
clay.diffuse_color = (.56,.56,.56,1)
for shot in shots:
    if "lighting" in shot:
        key = shot["lighting"]
        az, el, sun.energy, bg.inputs[1].default_value, sun.color = lights[key]
        az, el = math.radians(az), math.radians(el)
        direction = -Vector((math.sin(az)*math.cos(el),math.cos(az)*math.cos(el),math.sin(el)))
        so.rotation_euler = direction.to_track_quat("-Z","Y").to_euler()
        bpy.context.view_layer.material_override = clay if key == "clay" else None
    eye, target = Vector(shot["eye"]), Vector(shot["target"])
    co.location = eye
    co.rotation_euler = (target - eye).to_track_quat("-Z", "Y").to_euler()
    w, h = shot.get("size", [1600, 1000])
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = w, h, 100
    cam.sensor_fit = "HORIZONTAL"
    if "ortho_scale" in shot:  # top-down views to lay over the orthophoto
        cam.type = "ORTHO"
        cam.ortho_scale = shot["ortho_scale"]
        co.rotation_euler = (0.0, 0.0, math.radians(shot.get("roll_deg", 0.0)))
    else:
        cam.type = "PERSP"
        cam.angle = math.radians(shot.get("fov_deg", 60))
    scene.render.filepath = f"{outdir}/{shot['name']}.png"
    bpy.ops.render.render(write_still=True)
    print("rendered", shot["name"])
