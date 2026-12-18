import bpy
from bpy_extras.object_utils import world_to_camera_view
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/art/black_dragon/v2/BlackDragon_v2.blend')
s=bpy.context.scene; s.frame_set(0)
deps=bpy.context.evaluated_depsgraph_get(); ev=bpy.data.objects['Black Dragon v2'].evaluated_get(deps); me=ev.to_mesh(); pts=[ev.matrix_world@v.co for v in me.vertices]; ev.to_mesh_clear()
cam=bpy.data.objects['BD2_Review_Camera']; s.render.resolution_x=800; s.render.resolution_y=600; s.camera=cam
xs=[]; ys=[]
for p in pts:
    c=world_to_camera_view(s,cam,p); xs.append(c.x); ys.append(c.y)
print('ACTUAL_VIEW',round(min(xs),3),round(max(xs),3),round(min(ys),3),round(max(ys),3))
# how much D can change to fit? camera distance target-cam
import math
target=(min(pts,key=lambda p:p.x).x)  # noop
print('CAM',tuple(round(v,2) for v in cam.location))
