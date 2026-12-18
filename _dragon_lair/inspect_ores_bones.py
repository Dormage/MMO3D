import bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
path='/home/dormage/code/MMO3D2/_asset_audit/tree/Character_OresDragon_/Assets/Character OresDragon/meshes/OresDragonLow2.fbx'
bpy.ops.import_scene.fbx(filepath=path)
for ob in bpy.data.objects:
    if ob.type=='ARMATURE':
        print('ARM',ob.name,'bones',len(ob.data.bones))
        for b in ob.data.bones:
            print('BONE',b.name,'parent',b.parent.name if b.parent else '-', 'head',tuple(round(x,2) for x in b.head_local), 'tail',tuple(round(x,2) for x in b.tail_local))
    if ob.type=='MESH':
        print('MESH',ob.name,'verts',len(ob.data.vertices),'tris',sum(len(p.vertices)-2 for p in ob.data.polygons),'dims',tuple(round(x,2) for x in ob.dimensions))
