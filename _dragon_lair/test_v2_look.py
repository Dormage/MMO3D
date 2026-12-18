import bpy, sys
from pathlib import Path
ROOT=Path('/home/dormage/code/MMO3D2'); V2=ROOT/'art'/'black_dragon'/'v2'
bpy.ops.wm.open_mainfile(filepath=str(V2/'BlackDragon_v2.blend'))
s=bpy.context.scene
s.render.engine='BLENDER_EEVEE'
try: s.eevee.use_raytracing=False
except Exception: pass
s.eevee.taa_render_samples=16
s.render.resolution_x=800; s.render.resolution_y=600; s.render.resolution_percentage=100
s.camera=bpy.data.objects['BD2_Review_Camera']
s.render.image_settings.file_format='PNG'; s.render.image_settings.color_mode='RGB'
# AgX medium high contrast
s.view_settings.view_transform='AgX'; s.view_settings.look='AgX - Medium High Contrast'; s.view_settings.exposure=0.3
s.render.filepath=str(V2/'renders'/'test_agx_mhc_03.png'); bpy.ops.render.render(write_still=True)
print('DONE',flush=True)
