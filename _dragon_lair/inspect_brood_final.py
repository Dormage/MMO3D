import bpy, json
result={}
result['file']=bpy.data.filepath
result['scenes']=[s.name for s in bpy.data.scenes]
result['active_scene']=bpy.context.window.scene.name if bpy.context.window else None
result['collections']=[c.name for c in bpy.data.collections]
balls=[]
for el in ('Frost','Fire','Thunder'):
    mesh=bpy.data.objects[f'Baby Dragon {el}']
    arm=bpy.data.objects[f'Baby Dragon {el} Rig']
    ad=arm.animation_data
    balls.append({
        'element':el,
        'parent':mesh.parent.name if mesh.parent else None,
        'modifiers':[(m.type,getattr(m,'object',None).name if getattr(m,'object',None) else None) for m in mesh.modifiers],
        'materials':[m.name for m in mesh.data.materials],
        'active_action':ad.action.name if ad and ad.action else None,
        'nla_tracks':[t.name for t in ad.nla_tracks] if ad else [],
        'arm_parent':arm.parent.name if arm.parent else None,
        'location':list(mesh.matrix_world.translation),
        'dims':list(mesh.dimensions),
    })
result['babies']=balls
result['meshes']=[o.name for o in bpy.data.objects if o.type=='MESH']
result['cameras']=[o.name for o in bpy.data.objects if o.type=='CAMERA']
result['images']= {'count':len(bpy.data.images),'packed':sum(1 for i in bpy.data.images if i.packed_file),'unpacked':[i.name for i in bpy.data.images if not i.packed_file]}
result['nla_track_mutes']={arm.name:[(t.name,t.mute) for t in arm.animation_data.nla_tracks] for arm in bpy.data.objects if arm.type=='ARMATURE'}
result['texts']=[t.name for t in bpy.data.texts]
print('@@JSON@@'+json.dumps(result))
