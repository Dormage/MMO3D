import bpy
from pathlib import Path
ROOT=Path('/home/dormage/code/MMO3D2'); V2=ROOT/'art'/'black_dragon'/'v2'
bpy.ops.wm.open_mainfile(filepath=str(V2/'BlackDragon_v2.blend'))
s=bpy.context.scene
s.render.engine='BLENDER_EEVEE'
try: s.eevee.use_raytracing=False
except Exception: pass
s.eevee.taa_render_samples=16
s.render.resolution_x=800; s.render.resolution_y=600; s.render.resolution_percentage=100
s.render.image_settings.file_format='PNG'; s.render.image_settings.color_mode='RGB'
s.frame_set(0)
s.camera=bpy.data.objects['BD2_Review_Camera']; s.render.filepath=str(V2/'renders'/'test_studio2_full.png'); bpy.ops.render.render(write_still=True); print('FULL_DONE',flush=True)
s.camera=bpy.data.objects['BD2_Review_Head_Camera']; s.render.filepath=str(V2/'renders'/'test_studio2_head.png'); bpy.ops.render.render(write_still=True); print('HEAD_DONE',flush=True)
