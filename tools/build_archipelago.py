"""Run after sky_archipelago.py with Blender 5, in a fresh scene."""
import bpy,gzip,json,numpy as np
from pathlib import Path
from collections import defaultdict
root=Path(globals().get('ROOT') or Path(__file__).resolve().parents[1])
art=root/'art/archipelago'
scene=bpy.data.scenes.new('Flying Islands • Sky Gardens')
bpy.context.window.scene=scene
with gzip.open(art/'batches.json.gz','rt') as handle:groups=json.load(handle)
palette={}
for key,rows in groups.items():
    material=bpy.data.materials.new('Garden_'+key)
    material.use_nodes=True
    nodes=material.node_tree.nodes
    shader=nodes.get('Principled BSDF')
    shader.inputs['Roughness'].default_value=.82
    attr=nodes.new('ShaderNodeVertexColor')
    attr.layer_name='Pigment'
    material.node_tree.links.new(attr.outputs[0],shader.inputs['Base Color'])
    batches=defaultdict(list)
    for points,col in rows:
        k='' if key.startswith(('Dragon_', 'Mandible_')) or key in ['SkyFloor','Nimbus','Lagoon','Foam','Cascade','Wyrms','Escarpment','Planks'] else '_%d_%d'%(points[0][0]//60,points[0][1]//60)
        batches[k].append((points,col))
    for k,data in batches.items():
        name='Aerie_'+key+k
        mesh=bpy.data.meshes.new(name)
        vv={};faces=[];colors=[]
        for points,col in data:
            idx=tuple(dict.fromkeys(vv.setdefault((x,-z,h),len(vv)) for x,z,h in points))
            if len(idx)<3:continue
            if col not in palette:palette[col]=[*( (v/255.)**2.2 for v in bytes.fromhex(col)),1]
            colors.extend([palette[col]]*len(idx))
            faces.append(idx)
        mesh.from_pydata(list(vv),[],faces)
        mesh.materials.append(material)
        layer=mesh.color_attributes.new(name='Pigment',type='BYTE_COLOR',domain='CORNER')
        layer.data.foreach_set('color',np.asarray(colors,dtype=np.float32).ravel())
        if key=='Nimbus':
            for poly in mesh.polygons:poly.use_smooth=True
        mesh.update()
        obj=bpy.data.objects.new(name,mesh)
        scene.collection.objects.link(obj)
        if key=='Nimbus':obj.hide_select=True
bpy.ops.export_scene.gltf(filepath=str(root/'assets/worlds/island/sky_gardens.glb'),export_format='GLB',use_active_scene=True,export_animations=False,export_vertex_color='ACTIVE',export_yup=True)
bpy.data.libraries.write(str(art/'Sky Gardens.blend'),{scene},fake_user=True,compress=True)
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        space=area.spaces.active
        space.shading.type='SOLID'
        space.shading.color_type='VERTEX'
        space.overlay.show_overlays=False
        space.clip_end=1600
        space.region_3d.view_location=(0,0,0)
        space.region_3d.view_distance=215
result={'scene':scene.name,'batches':len(scene.objects)}
