import bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath='/home/dormage/code/MMO3D2/art/black_dragon/v2/source/shadow-dragon.glb')
for name in ['Shadow_Dragon_Body','Armature','Icosphere']:
    o=bpy.data.objects.get(name)
    if o:
        print('OBJ',name,'type',o.type,'loc',tuple(round(x,3) for x in o.location),'rot',tuple(round(x,3) for x in o.rotation_euler),'scale',tuple(round(x,3) for x in o.scale),'parent',o.parent.name if o.parent else None,'mods',[(m.name,m.type,getattr(m,'object',None).name if getattr(m,'object',None) else None) for m in o.modifiers])
print('ACTIVE ACTION', bpy.context.scene.frame_current, bpy.data.objects['Armature'].animation_data.action.name if bpy.data.objects['Armature'].animation_data and bpy.data.objects['Armature'].animation_data.action else None)
print('FPS',bpy.context.scene.render.fps, bpy.context.scene.render.fps_base)
