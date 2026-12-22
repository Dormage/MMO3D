"""Presentation render (run by tools/beauty.py):  Blender -b -P tools/blender_beauty.py -- job.json

job: {"models": [{"glb", "offset": [e, n, h]}], "eye", "target", "vfov", "size", "samples", "out"}; local frame, z up.
"""
import json
import math
import os
import sys

import bpy
from mathutils import Vector

job = json.load(open(sys.argv[sys.argv.index("--") + 1]))
SUN_AZ, SUN_EL = math.radians(125), math.radians(38)  # September morning, as in the panoramas

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
zmin = 1e9
for m in job["models"]:
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=m["glb"])
    new = [o for o in bpy.data.objects if o not in before]
    roots = [o for o in new if o.parent is None]
    for o in roots:
        o.location = Vector(o.location) + Vector(m["offset"])
    bpy.context.view_layer.update()
    for o in new:
        if o.type == "MESH" and m.get("kind") == "ground":
            zmin = min(zmin, min((o.matrix_world @ v.co).z for v in o.data.vertices))
if zmin > 1e8:
    zmin = 0.0

# ---------------------------------------------------------------- render settings
scene.render.engine = "CYCLES"
cy = scene.cycles
cy.samples = int(job.get("samples", 512))
cy.use_adaptive_sampling = True
cy.adaptive_threshold = 0.008
cy.use_denoising = True
cy.max_bounces, cy.diffuse_bounces, cy.glossy_bounces = 10, 4, 4
cy.transparent_max_bounces = 48  # leaf and grass cards
cy.sample_clamp_indirect = 8.0
cy.caustics_reflective = cy.caustics_refractive = False
want = os.environ.get("P3D_DEVICE", "").upper()
prefs = bpy.context.preferences.addons["cycles"].preferences
for kind in ([want] if want else ["OPTIX", "CUDA", "METAL", "HIP"]):
    try:
        prefs.compute_device_type = kind
        prefs.get_devices()
    except Exception:
        continue
    if any(d.type == kind for d in prefs.devices):
        for d in prefs.devices:
            d.use = d.type == kind
        cy.device = "GPU"
        if kind == "OPTIX":
            cy.denoiser = "OPTIX"
        print("render device:", kind)
        break
w, h = job["size"]
scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = w, h, 100
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = job.get("look", "AgX - Medium High Contrast")
scene.view_settings.exposure = float(job.get("exposure", 0.0))
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_depth = "16"
scene.render.filepath = job["out"]

# ---------------------------------------------------------------- sky and sun
world = bpy.data.worlds.new("sky")
scene.world = world
world.use_nodes = True
nt = world.node_tree
nt.nodes.clear()
sky = nt.nodes.new("ShaderNodeTexSky")
sky.sky_type = "NISHITA"
sky.sun_disc = False  # the sun lamp gives the direct light, in exactly the photos' direction
sky.sun_elevation = SUN_EL
sky.sun_rotation = math.pi / 2 - SUN_AZ  # only shapes the sky gradient
sky.altitude = 50
sky.air_density, sky.dust_density, sky.ozone_density = 1.0, 0.9, 1.0
bg = nt.nodes.new("ShaderNodeBackground")
bg.inputs[1].default_value = float(job.get("sky_strength", 0.35))
out = nt.nodes.new("ShaderNodeOutputWorld")
nt.links.new(sky.outputs[0], bg.inputs[0])
# the sky as seen (camera rays) and the sky as light are set apart: the photos show a pale bright sky while shaded
# facades stay grey, i.e. less skylight than a sky that bright would give (sky_light_strength, default 0.18)
bgl = nt.nodes.new("ShaderNodeBackground")
bgl.inputs[1].default_value = float(job.get("sky_light_strength", 0.18))
nt.links.new(sky.outputs[0], bgl.inputs[0])
lp = nt.nodes.new("ShaderNodeLightPath")
mix = nt.nodes.new("ShaderNodeMixShader")
nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs[0])
nt.links.new(bgl.outputs[0], mix.inputs[1])
nt.links.new(bg.outputs[0], mix.inputs[2])
nt.links.new(mix.outputs[0], out.inputs[0])

sun = bpy.data.lights.new("sun", "SUN")
sun.energy = float(job.get("sun_energy", 4.2))
sun.angle = math.radians(0.6)
sun.color = (1.0, 0.96, 0.9)
so = bpy.data.objects.new("sun", sun)
scene.collection.objects.link(so)
d = Vector((math.sin(SUN_AZ) * math.cos(SUN_EL), math.cos(SUN_AZ) * math.cos(SUN_EL), math.sin(SUN_EL)))
so.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()

# ---------------------------------------------------------------- high cirrus: a streaky layer at 6 km
bpy.ops.mesh.primitive_plane_add(size=80000, location=(0, 0, 6000))
cl = bpy.context.active_object
cl.name = "cirrus"
cl.visible_shadow = False
cl.visible_diffuse = False
cl.visible_glossy = False
mat = bpy.data.materials.new("cirrus")
mat.use_nodes = True
n = mat.node_tree.nodes
n.clear()
tc = n.new("ShaderNodeTexCoord")
mp = n.new("ShaderNodeMapping")
mp.inputs["Scale"].default_value = (1 / 9000, 1 / 1400, 1.0)  # long streaks
mp.inputs["Rotation"].default_value = (0, 0, math.radians(35))
nz = n.new("ShaderNodeTexNoise")
nz.inputs["Scale"].default_value = 1.0
nz.inputs["Detail"].default_value = 12
nz.inputs["Roughness"].default_value = 0.62
nz.inputs["Distortion"].default_value = 0.35
cr = n.new("ShaderNodeValToRGB")
cr.color_ramp.elements[0].position, cr.color_ramp.elements[1].position = 0.58, 0.82
emi = n.new("ShaderNodeEmission")
emi.inputs["Color"].default_value = (1.0, 0.98, 0.95, 1)
emi.inputs["Strength"].default_value = float(job.get("cloud_strength", 1.8))
tr = n.new("ShaderNodeBsdfTransparent")
mx = n.new("ShaderNodeMixShader")
mo = n.new("ShaderNodeOutputMaterial")
L = mat.node_tree.links
L.new(tc.outputs["Object"], mp.inputs["Vector"])
L.new(mp.outputs["Vector"], nz.inputs["Vector"])
L.new(nz.outputs["Fac"], cr.inputs["Fac"])
L.new(cr.outputs["Color"], mx.inputs["Fac"])
L.new(tr.outputs[0], mx.inputs[1])
L.new(emi.outputs[0], mx.inputs[2])
L.new(mx.outputs[0], mo.inputs[0])
cl.data.materials.append(mat)

# ---------------------------------------------------------------- far ground beyond the model
bpy.ops.mesh.primitive_plane_add(size=8000, location=(0, 0, zmin - 0.15))
fg = bpy.context.active_object
fg.name = "far_ground"
gm = bpy.data.materials.new("far_ground")
gm.use_nodes = True
p = gm.node_tree.nodes["Principled BSDF"]
p.inputs["Base Color"].default_value = (0.16, 0.17, 0.11, 1)
p.inputs["Roughness"].default_value = 1.0
fg.data.materials.append(gm)

# ---------------------------------------------------------------- camera
cam = bpy.data.cameras.new("cam")
co = bpy.data.objects.new("cam", cam)
scene.collection.objects.link(co)
scene.camera = co
eye, target = Vector(job["eye"]), Vector(job["target"])
co.location = eye
co.rotation_euler = (target - eye).to_track_quat("-Z", "Y").to_euler()
cam.sensor_fit = "VERTICAL"
cam.angle = math.radians(job["vfov"])
cam.clip_start, cam.clip_end = 0.2, 100000

bpy.ops.render.render(write_still=True)
print("rendered", job["out"])
