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
		var label := String(mi.name)
		if label == "Backdrop_GT":
			mi.lod_bias = .19
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		elif label == "Terrain_GT":
			mi.lod_bias = .64
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		elif label.begins_with("Cemetery_Grave_") or label.begins_with("Market_") or label.begins_with("Arcade_Cargo") or label.begins_with("Yard_Stain"):
			mi.visibility_range_end = 84 if mi.mesh.get_aabb().size.y > 3 else 52
			mi.lod_bias = .65
			if mi.mesh.get_aabb().size.y < 2:
				mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var layers: Array[int] = []
		for i in mi.mesh.get_surface_count():
			var base := mi.mesh.surface_get_material(i)
			if not base:
				continue
			if base is StandardMaterial3D and label.begins_with("Market_") and base.resource_name.begins_with("GT_M_cloth_"):
				var fabric := base.duplicate() as StandardMaterial3D
				fabric.resource_name = base.resource_name
				var dye := Color("91324a") if "Awning" in label or base.resource_name.ends_with("red") else Color("42394e")
				if base.resource_name.ends_with("gold") and "Awning" not in label:
					dye = Color("b18c52")
				fabric.albedo_color = dye
				fabric.roughness = 1.0
				mi.mesh.surface_set_material(i,fabric)
			elif base is StandardMaterial3D and label.begins_with("Inner_Ruins_RuinedHall"):
				var masonry := base.duplicate() as StandardMaterial3D
				masonry.resource_name = base.resource_name
				masonry.albedo_color *= Color("afaaa0") if label.ends_with("06_GT") or label.ends_with("11_GT") else Color("d2c7af")
				masonry.roughness = 1.0
				mi.mesh.surface_set_material(i,masonry)
			elif base.resource_name=="GT_M_cemetery_earth" and base is StandardMaterial3D:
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
		if layers.is_empty():
			continue
		var trees := "Forest" in label or "Groves" in label or "Wood_GT" in label or "Trees" in label
		# Only subdivide dense meshes. Sparse world-wide scatter would cost
		# more in individual draw calls than it saves in triangles.
		var tiled: bool = mi.mesh is ArrayMesh and mi.mesh.get_aabb().size.length()>72 and layers.size()==mi.mesh.get_surface_count() and (trees or (mi.mesh as ArrayMesh).surface_get_array_index_len(0)>90000)
		if tiled:
			preload("res://scripts/island_ground_cover.gd").bake(mi,layers,false,true)
		if not tiled and mi.mesh.get_aabb().size.length()>72:
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			mi.lod_bias = .42
			continue
		_limit_foliage(mi,trees)
		for tile: MeshInstance3D in mi.find_children("Flora_Patch_*","MeshInstance3D",false,false):
			_limit_foliage(tile,trees)

static func _limit_foliage(tile: MeshInstance3D, trees: bool) -> void:
	tile.visibility_range_end = 148 if trees else 66
	tile.lod_bias = .43
	if not trees:
		tile.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
