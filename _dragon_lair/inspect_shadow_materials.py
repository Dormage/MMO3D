import bpy,json
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath='/home/dormage/code/MMO3D2/_dragon_lair/vinish/shadow-dragon.glb')
for m in bpy.data.materials:
    if not m.use_nodes: continue
    print('MAT',m.name,'blend',m.blend_method if hasattr(m,'blend_method') else None,'surface',getattr(m,'surface_render_method',None))
    for n in m.node_tree.nodes:
        if n.type=='BSDF_PRINCIPLED':
            vals={}
            for key in ['Base Color','Metallic','Roughness','IOR','Alpha','Normal','Emission Color','Emission Strength','Coat Weight','Coat Roughness','Specular IOR Level','Subsurface Weight','Subsurface Radius','Subsurface Scale','Transmission Weight']:
                if key in n.inputs:
                    v=n.inputs[key].default_value
                    try: v=tuple(round(x,3) for x in v)
                    except: pass
                    vals[key]=v
            print(' PRINC',vals)
            print(' LINKS',[(l.from_socket.name,l.to_socket.name) for l in m.node_tree.links if l.to_node==n])
        if n.type=='TEX_IMAGE': print(' TEX',n.image.name if n.image else None,'cs',n.image.colorspace_settings.name if n.image else None,'interp',n.interpolation,'ext',n.extension)
