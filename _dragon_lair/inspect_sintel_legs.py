import bpy
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/_dragon_lair/sintel_dragon/DRAGO001.blend')
arm=bpy.data.objects.get('rig')
for b in arm.data.bones:
    nm=b.name.upper()
    if any(k in nm for k in ['LEG','THIGH','SHIN','KNEE','FOOT','TOE','HEEL','CLAW','PELVIS','HIP','STERNUM','TAIL']):
        if any(k in nm for k in ['WING','EYELID']): continue
        h=arm.matrix_world @ b.head_local; t=arm.matrix_world @ b.tail_local
        print('BONE',b.name,'head',tuple(round(x,2) for x in h),'tail',tuple(round(x,2) for x in t))
