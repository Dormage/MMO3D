import bpy
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/art/black_dragon/v2/BlackDragon_v2.blend')
s=bpy.context.scene
print('FPS',s.render.fps,s.render.fps_base,'frame',s.frame_start,s.frame_end,'current',s.frame_current,'camera',s.camera.name if s.camera else None)
print('engine',s.render.engine,'res',s.render.resolution_x,s.render.resolution_y,s.render.resolution_percentage)
print('view',s.view_settings.view_transform,s.view_settings.look,s.view_settings.exposure)
