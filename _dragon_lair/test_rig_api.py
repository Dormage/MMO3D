import bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath='/home/dormage/code/MMO3D2/art/black_dragon/v2/source/shadow-dragon.glb')
arm=bpy.data.objects['Armature']; ad=arm.data
print('has collections',hasattr(ad,'collections'))
try:
    c=ad.collections.new('TEST'); print('created',c.name)
    b=ad.bones['Hips']; print('assign attempt'); c.assign(b); print('assigned', [x.name for x in c.bones])
except Exception as e:
    print('ERRCOLL',type(e).__name__,e)
print('view transforms', [e.name for e in bpy.context.scene.view_settings.bl_rna.properties['view_transform'].enum_items])
print('current view', bpy.context.scene.view_settings.view_transform, 'look', bpy.context.scene.view_settings.look)
print('looks', [e.name for e in bpy.context.scene.view_settings.bl_rna.properties['look'].enum_items])
print('surface_render_method', bpy.data.materials.get('Scales').surface_render_method, 'use_backface', bpy.data.materials.get('Scales').use_backface_culling)
