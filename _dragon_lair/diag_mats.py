import bpy
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/art/dragon_lair/DragonLair.blend')
for name in ['Lair_GlyphViolet','Lair_GlyphCyan','Lair_ShardViolet','Lair_ShardBlue','Lair_ShardPale','Lair_PortalSurface']:
    m=bpy.data.materials[name]
    n=next(x for x in m.node_tree.nodes if x.type=='BSDF_PRINCIPLED')
    print(name, 'base', tuple(round(v,3) for v in n.inputs['Base Color'].default_value), 'emit', tuple(round(v,3) for v in n.inputs['Emission Color'].default_value), 'str', n.inputs['Emission Strength'].default_value, 'rough', n.inputs['Roughness'].default_value)
    print('  links', [(l.from_node.type,l.from_socket.name,l.to_socket.name) for l in m.node_tree.links])
scene=bpy.context.scene
print('view', scene.view_settings.view_transform, scene.view_settings.look, scene.view_settings.exposure)
