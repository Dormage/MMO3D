import bpy, math
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/art/black_dragon/v2/BlackDragon_v2.blend')
s=bpy.context.scene; s.frame_set(0)
cam=s.camera; bpy.context.view_layer.update()
# camera FOV horizontal/vertical
resx,resy=800,600
sensor=cam.data.sensor_width; lens=cam.data.lens
fovx=2*math.atan(sensor/(2*lens)); fovy=2*math.atan((sensor*resy/resx)/(2*lens))
print('FOV',math.degrees(fovx),math.degrees(fovy))
deps=bpy.context.evaluated_depsgraph_get()
def cast(px,py):
    # py from top to bottom pixel coords, convert to normalized (-1..1), y up
    u=(px/resx)*2-1; v=1-(py/resy)*2
    d=Vector((u*math.tan(fovx/2), v*math.tan(fovy/2), -1.0))
    d=cam.matrix_world.to_3x3()@d; d.normalize()
    hit,loc,norm,idx,obj,mat=s.ray_cast(deps,cam.matrix_world.translation,d)
    print('PIX',px,py,'hit',hit,'obj',obj.name if obj else None,'loc',tuple(round(x,1) for x in loc) if hit else None)
for p in [(100,50),(100,200),(300,50),(400,300),(700,100),(100,400),(50,30),(50,100),(150,20),(200,100)]:
    cast(*p)
