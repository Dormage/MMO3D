import bpy,sys
path='/home/dormage/code/MMO3D2/_dragon_lair/sintel_dragon/DRAGO001.blend'
try:
    bpy.ops.wm.open_mainfile(filepath=path)
    print('OPENED',path)
    print('VER',bpy.data.version)
    for o in bpy.data.objects:
        if o.type=='MESH':
            print('MESH',o.name,'verts',len(o.data.vertices),'polys',len(o.data.polygons),'mats',[m.name if m else None for m in o.data.materials], 'mods',[(m.name,m.type) for m in o.modifiers])
        elif o.type=='ARMATURE':
            print('ARM',o.name,'bones',len(o.data.bones))
        elif o.type in {'EMPTY','CURVE','CAMERA','LIGHT'}:
            print(o.type,o.name)
    print('ACTIONS',[a.name for a in bpy.data.actions][:20])
    print('IMAGES',[(i.name,i.filepath,i.size[:]) for i in bpy.data.images][:20])
    print('LIBS',[(l.name,l.filepath) for l in bpy.data.libraries])
except Exception as e:
    print('ERROR',type(e).__name__,e)
