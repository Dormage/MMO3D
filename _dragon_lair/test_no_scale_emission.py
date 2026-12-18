import bpy
from pathlib import Path
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/art/black_dragon/brood/BlackDragonBrood.blend')
scene=bpy.data.scenes['Elemental Brood Review']; bpy.context.window.scene=scene; scene.frame_set(0)
for mat in bpy.data.materials:
    if mat.name.startswith('BM_') and (mat.name.endswith('_Scales') or mat.name.endswith('_Membrane')):
        bs=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
        bs.inputs['Emission Strength'].default_value=0.0
out=Path('/home/dormage/code/MMO3D2/art/black_dragon/brood/renders')
shots=[('group','Brood_Group_Camera',800,450,'BoNo_scaleE_group.png'),('frost','Brood_Frost_Camera',800,600,'BoNo_scaleE_frost.png'),('fire','Brood_Fire_Camera',800,600,'BoNo_scaleE_fire.png'),('thunder','Brood_Thunder_Camera',800,600,'BoNo_scaleE_thunder.png')]
meshes={'frost':bpy.data.objects['Baby Dragon Frost'],'fire':bpy.data.objects['Baby Dragon Fire'],'thunder':bpy.data.objects['Baby Dragon Thunder']}
for key,cam,w,h,fname in shots:
    for k,obj in meshes.items(): obj.hide_render = key!='group' and k!=key
    scene.camera=bpy.data.objects[cam]
    scene.render.resolution_x=w; scene.render.resolution_y=h; scene.render.resolution_percentage=100
    scene.eevee.taa_render_samples=16
    scene.render.filepath=str(out/fname)
    bpy.ops.render.render(write_still=True)
    print('RENDERED',fname,flush=True)
print('OK')
