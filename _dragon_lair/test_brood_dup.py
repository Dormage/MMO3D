import bpy
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/art/black_dragon/v2/BlackDragon_v2.blend')
scene=bpy.context.scene
# make simple copies
arm=bpy.data.objects['Black Dragon v2 Rig']; mesh=bpy.data.objects['Black Dragon v2']; empty=bpy.data.objects['BD2_DisplayScale_2.5x']
new_empty=bpy.data.objects.new('TEST_Brood_Frost_DisplayScale_0.5x',None); scene.collection.objects.link(new_empty); new_empty.scale=(0.5,0.5,0.5)
new_arm=arm.copy(); new_arm.data=arm.data.copy(); new_arm.name='TEST Frost Rig'; new_arm.data.name='TEST Frost Rig Data'; scene.collection.objects.link(new_arm)
new_arm.parent=new_empty; new_arm.location=(0,0,0); new_arm.rotation_euler=(0,0,0); new_arm.scale=(1,1,1); new_arm.matrix_parent_inverse.identity()
new_mesh=mesh.copy(); new_mesh.data=mesh.data.copy(); new_mesh.name='TEST Frost Mesh'; new_mesh.data.name='TEST Frost Mesh Data'; scene.collection.objects.link(new_mesh)
new_mesh.parent=new_arm; new_mesh.matrix_parent_inverse.identity()
for mod in new_mesh.modifiers:
    if mod.type=='ARMATURE': mod.object=new_arm
print('COPY_AD',new_arm.animation_data is not None, new_arm.animation_data.action.name if new_arm.animation_data and new_arm.animation_data.action else None)
# copy actions
copies={}
for a in list(bpy.data.actions):
    if a.name.startswith('BD2_'):
        na=a.copy(); na.name='TestFrost_'+a.name[4:]
        copies[na.name]=na
        print('NEWACT',na.name,'slots',[s.identifier for s in na.slots])
# assign to ad + NLA
ad=new_arm.animation_data
ad.action=copies['TestFrost_Idle']
ad.action_slot=copies['TestFrost_Idle'].slots[0]
for t in ad.nla_tracks:
    for s in t.strips:
        base=s.action.name[4:] if s.action else None
        if base and 'TestFrost_'+base in copies:
            s.action=copies['TestFrost_'+base]
            s.action_slot=copies['TestFrost_'+base].slots[0]
print('AFTER active',ad.action.name,ad.action_slot.identifier,'nla',[(t.name,t.mute,[(s.action.name,s.action_slot.identifier if s.action_slot else None) for s in t.strips]) for t in ad.nla_tracks])
# dimensions at frame 0
bpy.context.scene.frame_set(0); bpy.context.view_layer.update()
print('DIM',tuple(round(x,3) for x in new_mesh.dimensions),'loc',tuple(round(x,3) for x in new_mesh.matrix_world.translation))
# compare pose of Root? sample bone
for name in ['Root','Head','Wing_Arm_L','Tail7']:
    pb=arm.pose.bones[name]; nb=new_arm.pose.bones[name]
    print('BONE',name,'orig_head',tuple(round(x,3) for x in (arm.matrix_world@pb.head)),'copy_head',tuple(round(x,3) for x in (new_arm.matrix_world@nb.head)))
print('MESH_MAT_SLOTS',[s.material.name for s in new_mesh.material_slots])
print('MOD',[(m.name,m.type,m.object.name if hasattr(m,'object') and m.object else None) for m in new_mesh.modifiers])
