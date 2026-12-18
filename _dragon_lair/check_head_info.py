import bpy
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath='/home/dormage/code/MMO3D2/art/black_dragon/v2/source/shadow-dragon.glb')
arm=bpy.data.objects['Armature']; mesh=bpy.data.objects['Shadow_Dragon_Body']; arm.scale=(2.5,2.5,2.5)
bpy.context.scene.frame_set(0); bpy.context.view_layer.update()
for n in ['Neck4','Head','Jaw']:
    b=arm.pose.bones[n]; h=arm.matrix_world@b.head; t=arm.matrix_world@b.tail
    print('BONE',n,'head',tuple(round(x,2) for x in h),'tail',tuple(round(x,2) for x in t))
# vertex groups head/jaw center and bbox of vertices weighted most to head/jaw
vg=mesh.vertex_groups
for gn in ['Head','Jaw','Neck4','Tongue']:
    g=vg.get(gn)
    if not g: print('NO VG',gn); continue
    pts=[]
    for v in mesh.data.vertices:
        for ge in v.groups:
            if ge.group==g.index and ge.weight>0.5:
                pts.append(mesh.matrix_world@v.co); break
    if not pts: print('NO PTS',gn); continue
    mn=Vector((min(p[i] for p in pts) for i in range(3))); mx=Vector((max(p[i] for p in pts) for i in range(3)))
    print('VG',gn,'n',len(pts),'center',tuple(round(x,2) for x in (mn+mx)/2),'min',tuple(round(x,2) for x in mn),'max',tuple(round(x,2) for x in mx))
