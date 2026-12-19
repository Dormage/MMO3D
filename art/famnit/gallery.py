"""Run in a fresh background Blender process to make the editable lineup."""
import bpy, runpy
from pathlib import Path
from mathutils import Euler
from math import radians
here = Path(__file__).resolve().parent
assert bpy.app.background
bpy.ops.wm.read_factory_settings(use_empty=True)
art = runpy.run_path(str(here / "build.py"))
for i, (key, build) in enumerate(art["BUILDERS"]):
    objects, head, height = build()
    art["finalize"](objects, head, height)
    group = bpy.data.collections.new(key.title())
    bpy.context.scene.collection.children.link(group)
    for obj in objects:
        obj.name = key.title() + " " + obj.name.split(".")[0]
        obj.location.x += (i % 6 - 2.5) * 1.65
        obj.location.z += 2.35 if i < 6 else 0
        bpy.context.scene.collection.objects.unlink(obj)
        group.objects.link(obj)
for area in bpy.context.screen.areas:
    if area.type == 'VIEW_3D':
        view = area.spaces.active
        view.overlay.show_overlays = False
        view.shading.color_type = 'VERTEX'
        view.region_3d.view_distance = 10
        view.region_3d.view_location = (0, 0, 2.1)
        view.region_3d.view_rotation = Euler((radians(90), 0, 0)).to_quaternion()
        view.region_3d.view_perspective = 'ORTHO'
bpy.ops.wm.save_as_mainfile(filepath=str(here / 'Scholars.blend'), compress=True)
