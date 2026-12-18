import bpy
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/art/black_dragon/v2/BlackDragon_v2.blend')
o=bpy.data.objects['BD2_Review_Rim']; d=o.data
for attr in ['visible_camera','visible_diffuse','visible_glossy','visible_transmission','visible_volume_scatter','visible_shadow','hide_render','hide_viewport']:
    print('OBJPROP',attr, getattr(o,attr,'<missing>'))
for attr in ['use_shadow','use_camera','show_in_front','use_volumetric','use_shadow_jitter']:
    print('DATAPROP',attr,getattr(d,attr,'<missing>'))
print('light type', d.type, 'shape', d.shape, 'energy', d.energy)
# any render visibility for lights?
print([p.identifier for p in o.bl_rna.properties if 'visib' in p.identifier.lower() or 'camera' in p.identifier.lower()])
print([p.identifier for p in d.bl_rna.properties if 'visib' in p.identifier.lower() or 'camera' in p.identifier.lower()])
