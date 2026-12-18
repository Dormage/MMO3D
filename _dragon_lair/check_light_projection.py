import bpy
from bpy_extras.object_utils import world_to_camera_view
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/art/black_dragon/v2/BlackDragon_v2.blend')
s=bpy.context.scene; s.frame_set(0); cam=s.camera
for o in bpy.data.objects:
    if o.type=='LIGHT':
        c=world_to_camera_view(s,cam,o.matrix_world.translation)
        print(o.name,'proj',tuple(round(v,3) for v in c),'loc',tuple(round(v,1) for v in o.location),'vis_cam',o.visible_camera,'hide_render',o.hide_render)
for o in bpy.data.objects:
    if o.type=='MESH':
        c=world_to_camera_view(s,cam,o.matrix_world.translation)
        print('MESH',o.name,'proj',tuple(round(v,3) for v in c),'loc',tuple(round(v,1) for v in o.location),'hide_render',o.hide_render,'vis_cam',o.visible_camera)
