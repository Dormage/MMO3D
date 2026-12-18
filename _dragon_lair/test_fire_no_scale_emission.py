import bpy
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/art/black_dragon/brood/BlackDragonBrood.blend')
scene=bpy.data.scenes['Elemental Brood Review']; bpy.context.window.scene=scene; scene.frame_set(0)
for name in ['BM_Fire_Scales','BM_Fire_Membrane']:
    mat=bpy.data.materials[name]
    bs=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    bs.inputs['Emission Strength'].default_value=0.0
for obj in bpy.data.objects:
    if obj.type=='MESH' and obj.name.startswith('Baby Dragon'):
        obj.hide_render = obj.name != 'Baby Dragon Fire'
scene.camera=bpy.data.objects['Brood_Fire_Camera']
scene.render.resolution_x=800; scene.render.resolution_y=600; scene.render.resolution_percentage=100
scene.eevee.taa_render_samples=16
scene.render.filepath='/home/dormage/code/MMO3D2/art/black_dragon/brood/renders/Brood_preview_fire_no_scale_emission.png'
bpy.ops.render.render(write_still=True)
print('OK')
