import bpy
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/_dragon_lair/sintel_dragon/DRAGON_B.blend')
for armname in ['rig','meta_rig','tail_rig']:
    arm=bpy.data.objects.get(armname)
    if not arm: continue
    print('ARMOBJ',armname,'bones',len(arm.data.bones))
    for b in arm.data.bones:
        nm=b.name.upper()
        if any(k in nm for k in ['LEG','THIGH','SHIN','KNEE','FOOT','TOE','HEEL','CLAW','HIP','WING','HAND','ARM','HEAD','NECK','TAIL','SPINE']):
            if any(k in nm for k in ['EYELID','LIP','JAW','EYE']): continue
            h=arm.matrix_world @ b.head_local; t=arm.matrix_world @ b.tail_local
            print('BONE',armname,b.name,'head',tuple(round(x,2) for x in h),'tail',tuple(round(x,2) for x in t))
