import bpy, math
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/_dragon_lair/sintel_dragon/DRAGO001.blend')
for armname in ['rig','meta_rig','tail_rig']:
    arm=bpy.data.objects.get(armname)
    if not arm: continue
    print('ARMOBJ',armname,'matrix',[[round(x,2) for x in row] for row in arm.matrix_world])
    print('BONES',len(arm.data.bones))
    for b in arm.data.bones:
        nm=b.name
        if any(k in nm.upper() for k in ['HEAD','NECK','TAIL','WING','FOOT','LEG','ARM','HAND','TOE','ROOT','HIP','CHEST']):
            h=arm.matrix_world @ b.head_local; t=arm.matrix_world @ b.tail_local
            print('BONE',armname,nm,'head',tuple(round(x,2) for x in h),'tail',tuple(round(x,2) for x in t),'parent',b.parent.name if b.parent else None)
for name in ['GEO-dragonA_body','GEO-d_a_eyes','GEO-dragonA_teeth_bm']:
    o=bpy.data.objects.get(name)
    if o: print('OBJ',name,'loc',tuple(round(x,2) for x in o.location),'rot',tuple(round(x,2) for x in o.rotation_euler),'scale',tuple(round(x,2) for x in o.scale),'parent',o.parent.name if o.parent else None)
