import bpy
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/art/black_dragon/v2/BlackDragon_v2.blend')
arm=bpy.data.objects['Black Dragon v2 Rig']
for b in arm.data.bones:
    if b.name.startswith('Wing_'):
        print('BONE',b.name,'parent',b.parent.name if b.parent else None,'head',tuple(round(x,2) for x in b.head_local),'tail',tuple(round(x,2) for x in b.tail_local),'len',round(b.length,3),'deform',b.use_deform)
