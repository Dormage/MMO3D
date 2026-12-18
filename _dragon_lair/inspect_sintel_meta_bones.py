import bpy
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/_dragon_lair/sintel_dragon/DRAGO001.blend')
arm=bpy.data.objects.get('rig')
for b in arm.data.bones:
    nm=b.name
    if any(k in nm.upper() for k in ['THIGH','SHIN','FOOT','TOE','HEAD','NECK','TAIL','SPINE','JAW','EYE']):
        h=arm.matrix_world @ b.head_local; t=arm.matrix_world @ b.tail_local
        print('BONE',nm,'head',tuple(round(x,2) for x in h),'tail',tuple(round(x,2) for x in t))
