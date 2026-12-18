import bpy
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/art/black_dragon/BlackDragon.blend')
for ob in bpy.data.objects:
    print('OBJ',ob.name,ob.type,'verts',len(ob.data.vertices) if ob.type=='MESH' else '','polys',len(ob.data.polygons) if ob.type=='MESH' else '','mats', [m.name if m else None for m in ob.data.materials] if ob.type=='MESH' else '')
    if ob.type=='MESH':
        print('  smooth polys',sum(p.use_smooth for p in ob.data.polygons),'/',len(ob.data.polygons),'vgroups',[g.name for g in ob.vertex_groups])
        # material poly counts
        from collections import Counter
        c=Counter(p.material_index for p in ob.data.polygons)
        print('  mat counts',[(ob.data.materials[i].name if ob.data.materials[i] else str(i),n) for i,n in c.items()])
        print('  modifiers',[(m.name,m.type) for m in ob.modifiers])
    if ob.type=='ARMATURE':
        print('  bones',len(ob.data.bones),'actions', [a.name for a in bpy.data.actions])
print('LIGHTS/CAMS',[(o.name,o.type) for o in bpy.data.objects if o.type in {'LIGHT','CAMERA'}])
