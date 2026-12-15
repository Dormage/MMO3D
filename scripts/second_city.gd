extends RefCounted

static func condition(root: Node3D) -> void:
	var land := ShaderMaterial.new()
	land.shader = preload("res://shaders/city_ground.gdshader")
	land.set_shader_parameter("fields",preload("res://assets/worlds/ruins2/roads.png"))
	land.set_shader_parameter("grain",preload("res://assets/worlds/ruins2/ruins2_terrain_GT_luma_tile_dirt.png"))
	land.set_shader_parameter("blocks",preload("res://assets/worlds/ruins2/ruins2_terrain_GT_luma_tile_flag.png"))
	land.set_shader_parameter("cloud",preload("res://assets/worlds/island/vapor.png"))
	var fire := ShaderMaterial.new()
	fire.shader = preload("res://shaders/city_rift.gdshader")
	fire.set_shader_parameter("vapor",preload("res://assets/worlds/island/vapor.png"))
	for mi: MeshInstance3D in root.find_children("*","MeshInstance3D",true,false):
		if not mi.mesh:
			continue
		if String(mi.name).begins_with("Cemetery_Grave_") or String(mi.name).begins_with("Market_"):
			mi.visibility_range_end = 96
		var layers: Array[int] = []
		for i in mi.mesh.get_surface_count():
			var base := mi.mesh.surface_get_material(i)
			if not base:
				continue
			if base.resource_name=="GT_M_cemetery_earth" and base is StandardMaterial3D:
				var soil := base.duplicate() as StandardMaterial3D
				soil.albedo_color = Color("755e4c")
				mi.mesh.surface_set_material(i,soil)
			elif mi.name==&"Terrain_GT" and base.resource_name.begins_with("GT_M_") and base.resource_name!="GT_M_water":
				# Keep the original material names for physics classification.
				var mat := land.duplicate()
				mat.resource_name = base.resource_name
				mi.mesh.surface_set_material(i,mat)
			elif base.resource_name in ["GT_M_lava","GT_M_ember"]:
				mi.mesh.surface_set_material(i,fire)
			if String(mi.name).begins_with("Flora_"):
				layers.append(i)
		if not layers.is_empty() and layers.size()==mi.mesh.get_surface_count() and mi.mesh.get_aabb().size.length()>72 and mi.mesh.get_faces().size()>90000:
			preload("res://scripts/island_ground_cover.gd").bake(mi,layers,false,true)
