import bpy
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/art/black_dragon/v2/BlackDragon_v2.blend')
arm=bpy.data.objects['Black Dragon v2 Rig']
print('ARM loc',tuple(arm.location),'rot',tuple(arm.rotation_euler),'scale',tuple(arm.scale),'parent',arm.parent.name if arm.parent else None)
print('ARM matrix_world scale',tuple(round(x,3) for x in arm.matrix_world.to_scale()))
print('BONES',len(arm.data.bones),'root',[b.name for b in arm.data.bones if b.parent is None])
print('ACTIONS',[(a.name, a.frame_range[:]) for a in bpy.data.actions])
# animation data / NLA
ad=arm.animation_data
print('AD action', ad.action.name if ad and ad.action else None)
if ad:
    print('NLA tracks',[(t.name,[(s.name, s.action.name if s.action else None) for s in t.strips]) for t in ad.nla_tracks])
