import bpy
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/art/black_dragon/v2/BlackDragon_v2.blend')
print('SCENE',bpy.context.scene.name)
print('COLLECTIONS',[(c.name,[o.name for o in c.objects]) for c in bpy.data.collections])
mesh=bpy.data.objects['Black Dragon v2']; arm=bpy.data.objects['Black Dragon v2 Rig']
print('MESH_MATERIALS',[s.material.name if s.material else None for s in mesh.material_slots])
print('MESH_MODIFIERS',[(m.name,m.type,m.object.name if hasattr(m,'object') and m.object else None) for m in mesh.modifiers])
print('MESH_PARENT',mesh.parent.name if mesh.parent else None,'ARM_PARENT',arm.parent.name if arm.parent else None)
for m in bpy.data.materials:
    if not m.name.startswith('BD2_'): continue
    print('MAT',m.name,'use_nodes',m.use_nodes,'double_sided',not m.use_backface_culling,'surface_render_method',getattr(m,'surface_render_method',None))
    if m.node_tree:
        for n in m.node_tree.nodes:
            if n.type=='TEX_IMAGE':
                print('  IMG_NODE',n.name,'image',n.image.name if n.image else None,'cs',n.image.colorspace_settings.name if n.image else None)
            elif n.type=='BSDF_PRINCIPLED':
                print('  BSDF',{k:(tuple(v.default_value) if hasattr(v.default_value,'__len__') else v.default_value) for k,v in []})
        # dump input links for principled and outputs
        bs=next((n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED'),None)
        if bs:
            for inp in bs.inputs:
                if inp.is_linked:
                    ln=inp.links[0]; print('  LINK',inp.name,'<-',ln.from_node.type,ln.from_node.name,ln.from_socket.name)
                elif inp.name in ('Base Color','Metallic','Roughness','Emission Color','Emission Strength','Coat Weight','Coat Roughness','Normal','IOR','Specular IOR Level'):
                    v=inp.default_value
                    try: v=tuple(round(x,4) for x in v)
                    except Exception: pass
                    print('  VAL',inp.name,v)
print('ACTIONS')
for a in bpy.data.actions:
    print(' ACT',a.name,'slots',[(getattr(s,'identifier',None),getattr(s,'target_id_type',None),getattr(s,'name_display',None)) for s in getattr(a,'slots',[])], 'layered',getattr(a,'is_action_layered',None))
ad=arm.animation_data
print('ANIM active',ad.action.name if ad and ad.action else None,'slot',getattr(ad,'action_slot',None) if ad else None)
if ad:
    for t in ad.nla_tracks:
        for s in t.strips:
            print(' NLA',t.name,t.mute,s.name,s.action.name if s.action else None, 'slot',getattr(s,'action_slot',None))
