import bpy
mat=bpy.data.materials.new('t'); mat.use_nodes=True; nt=mat.node_tree; nt.nodes.clear()
out=nt.nodes.new('ShaderNodeOutputMaterial'); bsdf=nt.nodes.new('ShaderNodeBsdfPrincipled'); em=nt.nodes.new('ShaderNodeEmission'); mix=nt.nodes.new('ShaderNodeMixShader'); geo=nt.nodes.new('ShaderNodeNewGeometry'); sep=nt.nodes.new('ShaderNodeSeparateXYZ'); mr=nt.nodes.new('ShaderNodeMapRange')
print('mix inputs',[i.name for i in mix.inputs], 'mr inputs',[i.name for i in mr.inputs], 'geo outputs',[o.name for o in geo.outputs], 'em outputs',[o.name for o in em.outputs])
nt.links.new(geo.outputs['Position'],sep.inputs['Vector']); nt.links.new(sep.outputs['Y'],mr.inputs['Value']); nt.links.new(mr.outputs['Result'],mix.inputs[0]); nt.links.new(bsdf.outputs['BSDF'],mix.inputs[1]); nt.links.new(em.outputs['Emission'],mix.inputs[2]); nt.links.new(mix.outputs['Shader'],out.inputs['Surface'])
print('NODES_OK')
