import bpy
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/art/black_dragon/BlackDragon.blend')
print('scenes', [s.name for s in bpy.data.scenes])
print('collections', [c.name for c in bpy.data.collections])
print('objects', [(o.name,o.type, len(o.data.vertices) if o.type=='MESH' else '') for o in bpy.data.objects])
print('actions', [a.name for a in bpy.data.actions])
for o in bpy.data.objects:
    if o.type=='ARMATURE':
        print('arm', o.name, o.animation_data, o.animation_data.action if o.animation_data else None)
