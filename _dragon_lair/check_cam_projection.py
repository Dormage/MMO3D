import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/art/black_dragon/v2/BlackDragon_v2.blend')
s=bpy.context.scene; s.frame_set(0)
deps=bpy.context.evaluated_depsgraph_get(); ev=bpy.data.objects['Black Dragon v2'].evaluated_get(deps); me=ev.to_mesh(); pts=[ev.matrix_world@v.co for v in me.vertices]; ev.to_mesh_clear()
mn=Vector((min(p[i] for p in pts) for i in range(3))); mx=Vector((max(p[i] for p in pts) for i in range(3)))
print('bbox',tuple(round(x,1) for x in mn),tuple(round(x,1) for x in mx))
for cn in ['BD2_Review_Camera','BD2_Review_Head_Camera']:
    cam=bpy.data.objects[cn]
    s.render.resolution_x=800; s.render.resolution_y=600
    s.camera=cam
    valid=True
    xs=[]; ys=[]
    for x in [mn.x,mx.x]:
        for y in [mn.y,mx.y]:
            for z in [mn.z,mx.z]:
                c=world_to_camera_view(s,cam,Vector((x,y,z))); xs.append(c.x); ys.append(c.y)
    print(cn,'bbox view x',round(min(xs),2),round(max(xs),2),'y',round(min(ys),2),round(max(ys),2),'z',round(min(xs),2),round(max(xs),2))
    # head/jaw vertex bbox projection
    hp=[]
    for vn in ['Head','Jaw']:
        vg=bpy.data.objects['Black Dragon v2'].vertex_groups.get(vn)
        if not vg: continue
        for v in bpy.data.objects['Black Dragon v2'].data.vertices:
            if any(ge.group==vg.index and ge.weight>0.5 for ge in v.groups):
                hp.append(bpy.data.objects['Black Dragon v2'].matrix_world@v.co)
    if hp:
        hx=[]; hy=[]
        for p in hp:
            c=world_to_camera_view(s,cam,p); hx.append(c.x); hy.append(c.y)
        print('  head view x',round(min(hx),2),round(max(hx),2),'y',round(min(hy),2),round(max(hy),2))
