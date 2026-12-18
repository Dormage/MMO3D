import bpy, math
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/art/black_dragon/v2/BlackDragon_v2.blend')
s=bpy.context.scene; s.frame_set(0); cam=s.camera; bpy.context.view_layer.update()
resx,resy=800,600; sensor=cam.data.sensor_width; lens=cam.data.lens
fovx=2*math.atan(sensor/(2*lens)); fovy=2*math.atan((sensor*resy/resx)/(2*lens))
o=cam.matrix_world.translation.copy()
print('CAM',tuple(round(x,2) for x in o))
def cast(px,py):
    u=(px/resx)*2-1; v=1-(py/resy)*2
    d=Vector((u*math.tan(fovx/2), v*math.tan(fovy/2), -1.0)); d=cam.matrix_world.to_3x3()@d; d.normalize()
    # intersect with plane y=60 and y=40
    t60=(60-o.y)/d.y if abs(d.y)>1e-6 else None
    t40=(40-o.y)/d.y if abs(d.y)>1e-6 else None
    print('PIX',px,py,'dir',tuple(round(x,2) for x in d), 'y60', tuple(round(x,1) for x in (o+d*t60)) if t60 else None, 'y40', tuple(round(x,1) for x in (o+d*t40)) if t40 else None)
for p in [(100,50),(50,30),(50,100),(150,20),(200,100),(0,0),(0,300),(100,0),(799,0)]:
    cast(*p)
print('backdrop bbox',[tuple(round(x,1) for x in (min(v.co[i] for v in bpy.data.objects['BD2_Review_Backdrop'].data.vertices),max(v.co[i] for v in bpy.data.objects['BD2_Review_Backdrop'].data.vertices))) for i in range(3)])
