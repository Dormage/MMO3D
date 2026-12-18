import bpy, sys, os
from pathlib import Path
ROOT=Path('/home/dormage/code/MMO3D2')
V2=ROOT/'art'/'black_dragon'/'v2'
bpy.ops.wm.open_mainfile(filepath=str(V2/'BlackDragon_v2.blend'))
scene=bpy.context.scene
scene.render.engine='BLENDER_EEVEE'
try: scene.eevee.use_raytracing=False
except Exception: pass
try: scene.eevee.taa_render_samples=64
except Exception: pass
scene.render.image_settings.file_format='PNG'
scene.render.image_settings.color_mode='RGB'
scene.render.resolution_percentage=100
scene.frame_set(0)
render_dir=V2/'renders'; render_dir.mkdir(exist_ok=True)
# full
scene.camera=bpy.data.objects['BD2_Review_Camera']
scene.render.resolution_x=1600; scene.render.resolution_y=1200
scene.render.filepath=str(render_dir/'BD2_test_full.png')
bpy.ops.render.render(write_still=True)
print('FULL_DONE',flush=True)
# head
scene.camera=bpy.data.objects['BD2_Review_Head_Camera']
scene.render.resolution_x=1600; scene.render.resolution_y=1200
scene.render.filepath=str(render_dir/'BD2_test_head.png')
bpy.ops.render.render(write_still=True)
print('HEAD_DONE',flush=True)
