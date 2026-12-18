import bpy
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/art/black_dragon/v2/BlackDragon_v2.blend')
s=bpy.context.scene; arm=bpy.data.objects['Black Dragon v2 Rig']; mesh=bpy.data.objects['Black Dragon v2']
s.frame_set(0)
# mute NLA tracks for single-action preview
for t in arm.animation_data.nla_tracks: t.mute=True
for act in bpy.data.actions:
    arm.animation_data.action=act
    print('ACTION',act.name,'range',tuple(round(v,1) for v in act.frame_range))
    for fr in [0, act.frame_range[1]*0.25, act.frame_range[1]*0.5, act.frame_range[1]*0.75]:
        s.frame_set(int(round(fr))); bpy.context.view_layer.update()
        deps=bpy.context.evaluated_depsgraph_get(); ev=mesh.evaluated_get(deps); me=ev.to_mesh(); pts=[ev.matrix_world@v.co for v in me.vertices]; ev.to_mesh_clear()
        lo=Vector((min(p.x for p in pts),min(p.y for p in pts),min(p.z for p in pts))); hi=Vector((max(p.x for p in pts),max(p.y for p in pts),max(p.z for p in pts)))
        print(' FRAME',int(round(fr)),'bbox',tuple(round(x,1) for x in lo),tuple(round(x,1) for x in hi),'size',tuple(round(x,1) for x in (hi-lo)))
