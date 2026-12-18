import bpy, sys
paths = [
 ('vorrakh','art/vorrakh/Vorrakh.blend'),
 ('eclipse_seraph','art/eclipse_seraph/EclipseSeraph.blend'),
 ('prismarch','art/prismarch/Prismarch.blend'),
 ('dune_reaver','art/dune_reaver/DuneReaver.blend'),
 ('rimefang','art/rimefang/Rimefang.blend'),
 ('azure_dragon','art/azure_dragon/AzureDragon.blend'),
]
for label,path in paths:
    bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/'+path)
    meshes=[o for o in bpy.data.objects if o.type=='MESH']
    arms=[o for o in bpy.data.objects if o.type=='ARMATURE']
    print('===',label,path)
    for o in meshes:
        tris=len(o.data.loop_triangles)
        print('MESH',o.name,'verts',len(o.data.vertices),'tris',tris,'mats',len(o.data.materials),'uv',len(o.data.uv_layers))
    for a in arms:
        print('ARM',a.name,'bones',len(a.data.bones),'names',[b.name for b in a.data.bones][:60])
    print('ACTIONS',[a.name for a in bpy.data.actions])
