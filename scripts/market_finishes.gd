extends RefCounted
## Instance overrides keep the cached GLB and collision geometry intact.
static func apply(region: Node3D) -> void:
	var town: bool = region.region_id == "town"
	var world := region.get_node_or_null("RegionWorld")
	if not world:
		return
	var finishes := {}
	for mesh: MeshInstance3D in world.find_children("SM_Town_Ground" if town else "*","MeshInstance3D",true,false):
		if not mesh.mesh:
			continue
		for i in mesh.mesh.get_surface_count():
			var base := mesh.get_active_material(i) as StandardMaterial3D
			if not base or not base.albedo_texture:
				continue
			if town:
				if base.resource_name != "M_Ground":
					continue
			elif not base.resource_name.begins_with("M_cloth_") or base.resource_name == "M_cloth_seam":
				continue
			if not finishes.has(base):
				var mat := ShaderMaterial.new()
				mat.shader = preload("res://shaders/market_square.gdshader") if town else preload("res://shaders/bazaar_silk.gdshader")
				mat.set_shader_parameter("atlas",base.albedo_texture)
				mat.set_shader_parameter("tint",base.albedo_color)
				mat.set_shader_parameter("painted",base.vertex_color_use_as_albedo)
				finishes[base] = mat
			mesh.set_surface_override_material(i,finishes[base])
