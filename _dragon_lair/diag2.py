import bpy
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/art/black_dragon/BlackDragon.blend')
sc=bpy.context.scene; rig=bpy.data.objects['Black Dragon Rig']; obj=bpy.data.objects['Black Dragon']
rig.animation_data.use_nla=False
for t in rig.animation_data.nla_tracks: t.mute=True
rig.animation_data.action=None
for pb in rig.pose.bones:
    pb.rotation_euler=(0,0,0); pb.location=(0,0,0)
bpy.context.view_layer.update()
def report(tag):
    dg=bpy.context.evaluated_depsgraph_get(); dg.update()
    ev=obj.evaluated_get(dg); me=ev.to_mesh()
    idx=min(range(len(me.vertices)), key=lambda i: me.vertices[i].co.z)
    co=me.vertices[idx].co.copy()
    groups=[(obj.vertex_groups[g.group].name, round(g.weight,2)) for g in obj.data.vertices[idx].groups]
    print('@@',tag,'minz',round(co.z,3),'at',tuple(round(v,2) for v in co),'groups',groups)
    ev.to_mesh_clear()
report('rest-zero')
for label in ['FootFront.L','FootFront.R','FootHind.L','FootHind.R']:
    pb=rig.pose.bones[label]
    print('@@ resthead',label, tuple(round(v,2) for v in (rig.matrix_world @ pb.head)))
sc.frame_set(30)
a=bpy.data.actions['Idle']; rig.animation_data.action=a
try: rig.animation_data.action_slot=a.slots[0]
except Exception as e: print('slot',e)
report('idle30')
for label in ['FootFront.L','FootFront.R','FootHind.L','FootHind.R']:
    pb=rig.pose.bones[label]
    print('@@ idlehead',label, tuple(round(v,2) for v in (rig.matrix_world @ pb.head)))
# print deformed positions for a few known claw vertices
