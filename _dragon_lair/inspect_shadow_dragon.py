import bpy, json
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath='/home/dormage/code/MMO3D2/_dragon_lair/vinish/shadow-dragon.glb')
arm=next(o for o in bpy.data.objects if o.type=='ARMATURE')
mesh=next(o for o in bpy.data.objects if o.type=='MESH' and o.name=='Shadow_Dragon_Body')
print('ARM',arm.name,'bones',len(arm.data.bones),'scale',tuple(round(x,3) for x in arm.scale),'loc',tuple(round(x,3) for x in arm.location))
for b in arm.data.bones:
    print('BONE',b.name,'parent',b.parent.name if b.parent else None,'head',tuple(round(x,3) for x in b.head_local),'tail',tuple(round(x,3) for x in b.tail_local))
print('MESH',mesh.name,'verts',len(mesh.data.vertices),'polys',len(mesh.data.polygons),'tris',sum(len(p.vertices)-2 for p in mesh.data.polygons),'uvs',[u.name for u in mesh.data.uv_layers],'vgroups',len(mesh.vertex_groups))
# weight checks
bad=0; maxinf=0; sums=[]; unweighted=0
for v in mesh.data.vertices:
    ws=[g.weight for g in v.groups if g.weight>1e-6]
    if len(ws)==0: unweighted+=1
    maxinf=max(maxinf,len(ws)); sums.append(sum(ws))
print('WEIGHTS unweighted',unweighted,'maxinf',maxinf,'minsum',min(sums),'maxsum',max(sums),'avgsum',sum(sums)/len(sums))
print('ACTIONS',[(a.name,tuple(a.frame_range),len(a.slots) if hasattr(a,'slots') else None) for a in bpy.data.actions])
for a in bpy.data.actions:
    print('ACT',a.name,'slots',[(s.identifier if hasattr(s,'identifier') else str(s)) for s in a.slots] if hasattr(a,'slots') else None)
print('CONSTRAINTS',[(b.name,[c.type for c in b.constraints]) for b in arm.pose.bones if b.constraints])
print('IK',arm.data.ik_solver,[(b.name) for b in arm.pose.bones if b.constraints])
# custom shape of Icosphere
ico=bpy.data.objects.get('Icosphere')
print('ICO',ico,ico.users_collection if ico else None)
for b in arm.pose.bones:
    if b.custom_shape:
        print('CUSTOMSHAPE',b.name,b.custom_shape.name)
# animation names and summary
for a in bpy.data.animations if hasattr(bpy.data,'animations') else []: print('ANIM',a.name)
