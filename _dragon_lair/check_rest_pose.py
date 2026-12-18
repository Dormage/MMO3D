import bpy
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/art/black_dragon/v2/BlackDragon_v2.blend')
s=bpy.context.scene; arm=bpy.data.objects['Black Dragon v2 Rig']; mesh=bpy.data.objects['Black Dragon v2']
# rest pose: clear action/nla and pose transforms
arm.animation_data.action=None
for t in arm.animation_data.nla_tracks: t.mute=True
for pb in arm.pose.bones:
    pb.matrix_basis.identity()
bpy.context.view_layer.update()
deps=bpy.context.evaluated_depsgraph_get(); ev=mesh.evaluated_get(deps); me=ev.to_mesh(); pts=[ev.matrix_world@v.co for v in me.vertices]; ev.to_mesh_clear()
lo=Vector((min(p.x for p in pts),min(p.y for p in pts),min(p.z for p in pts))); hi=Vector((max(p.x for p in pts),max(p.y for p in pts),max(p.z for p in pts)))
print('REST_BBOX',tuple(round(x,2) for x in lo),tuple(round(x,2) for x in hi),'size',tuple(round(x,2) for x in (hi-lo)))
# bbox in Idle action frame 0 for comparison
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/art/black_dragon/v2/BlackDragon_v2.blend')
s=bpy.context.scene; mesh=bpy.data.objects['Black Dragon v2']; s.frame_set(0); bpy.context.view_layer.update()
deps=bpy.context.evaluated_depsgraph_get(); ev=mesh.evaluated_get(deps); me=ev.to_mesh(); pts=[ev.matrix_world@v.co for v in me.vertices]; ev.to_mesh_clear()
lo=Vector((min(p.x for p in pts),min(p.y for p in pts),min(p.z for p in pts))); hi=Vector((max(p.x for p in pts),max(p.y for p in pts),max(p.z for p in pts)))
print('IDLE_BBOX',tuple(round(x,2) for x in lo),tuple(round(x,2) for x in hi),'size',tuple(round(x,2) for x in (hi-lo)))
print('REST_ACTION',bpy.context.scene.frame_current)
