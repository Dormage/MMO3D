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
		if not label.begins_with("Flora_") and label not in ["Terrain_GT","Backdrop_GT"] and not label.begins_with("Lava_"):
			_bake_structure(mi)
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
		if label == "Terrain_GT":
			_bake_ground(mi)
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


# Keep original named surfaces for collision and map export. At visual mount
# time the same node receives one indexed surface. UV2 selects the finish.
const FINISH := {
	"stone":0,"stone_warm":1,"stone_dark":2,"stone_cold":3,"stone_fine":4,"paving":5,
	"wood_pale":6,"wood":7,"wood_dark":8,"iron":9,"iron_rust":10,
	"cloth_red":11,"cloth_gold":12,"cloth_tan":13,"cloth_blue":14,
	"roof_slate":15,"roof_red":16,"roof_tower":15,"plaster_old":3,
	"clay":17,"thatch":18,"hay":18,"jute":19,"dirt":20,"scorch":21,"gravel":20,
	"cemetery_earth":22,"lava":23,"rock":3,"rock_dark":2,"bark":8,"bark_dead":8,
}

static func _bake_structure(mi: MeshInstance3D) -> void:
	var label := String(mi.name)
	var vertices := PackedVector3Array()
	var normals := PackedVector3Array()
	var tags := PackedVector2Array()
	var indices := PackedInt32Array()
	for i in mi.mesh.get_surface_count():
		var mat := mi.mesh.surface_get_material(i)
		if not mat:
			return
		var key := mat.resource_name.trim_prefix("GT_M_")
		var finish: int = FINISH.get(key,-1)
		if mat is ShaderMaterial and mat.shader == preload("res://shaders/vegetation_wind.gdshader"):
			finish = 24
		elif label == "Market_Lanterns_GT" and key == "cloth_gold":
			finish = 23
		elif label.begins_with("Market_Awning_") and key.begins_with("cloth"):
			finish = 25
		var a := mi.mesh.surface_get_arrays(i)
		if finish < 0 or a[Mesh.ARRAY_NORMAL] == null or a[Mesh.ARRAY_INDEX] == null:
			return # Leave unrecognised or non-indexed assets on their source materials.
		var ix: PackedInt32Array = a[Mesh.ARRAY_INDEX]
		var base := vertices.size()
		for k in ix.size():
			ix[k] += base
		indices.append_array(ix)
		vertices.append_array(a[Mesh.ARRAY_VERTEX])
		normals.append_array(a[Mesh.ARRAY_NORMAL])
		var swatch := PackedVector2Array()
		swatch.resize(vertices.size()-base)
		swatch.fill(Vector2(finish,1.0 if label.begins_with("Inner_Ruins_") else 0.0))
		tags.append_array(swatch)
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = vertices
	arrays[Mesh.ARRAY_NORMAL] = normals
	arrays[Mesh.ARRAY_TEX_UV2] = tags
	arrays[Mesh.ARRAY_INDEX] = indices
	var importer := ImporterMesh.new()
	importer.add_surface(Mesh.PRIMITIVE_TRIANGLES,arrays)
	if indices.size()>2400:
		importer.generate_lods(60.,25.,[])
	mi.set_meta(&"cinder_masonry",importer.get_mesh())


# The 410 m surface otherwise draws even its furthest hills in the close
# player and cutaway cameras. Split by whole triangle and copy both sides
# of a seam exactly, without simplifying or reordering the collision source.
class GroundTile:
	var remap := {}
	var vertices := PackedVector3Array()
	var normals := PackedVector3Array()
	var indices := PackedInt32Array()

static func _bake_ground(mi: MeshInstance3D) -> void:
	var cells := {}
	for surface in mi.mesh.get_surface_count():
		var mat := mi.mesh.surface_get_material(surface)
		if mat.resource_name == "GT_M_water":
			continue # The region draws this using the separate water apron.
		if not mat is ShaderMaterial or mat.shader != preload("res://shaders/city_ground.gdshader"):
			return
		var data := mi.mesh.surface_get_arrays(surface)
		var vertices: PackedVector3Array = data[Mesh.ARRAY_VERTEX]
		var normals: PackedVector3Array = data[Mesh.ARRAY_NORMAL]
		var indices: PackedInt32Array = data[Mesh.ARRAY_INDEX]
		for i in range(0,indices.size(),3):
			var v := vertices[indices[i]]
			var key := Vector2i(floori((v.x+22.)/44.),floori((v.z+22.)/44.))
			if not cells.has(key):
				cells[key] = GroundTile.new()
			var cell: GroundTile = cells[key]
			for j in 3:
				var k := indices[i+j]
				if not cell.remap.has(k):
					cell.remap[k] = cell.vertices.size()
					cell.vertices.append(vertices[k])
					cell.normals.append(normals[k])
				cell.indices.append(cell.remap[k])
		for cell: GroundTile in cells.values():
			cell.remap.clear()
	var tiles: Array[ArrayMesh] = []
	for cell: GroundTile in cells.values():
		var data := []
		data.resize(Mesh.ARRAY_MAX)
		data[Mesh.ARRAY_VERTEX] = cell.vertices
		data[Mesh.ARRAY_NORMAL] = cell.normals
		data[Mesh.ARRAY_INDEX] = cell.indices
		var mesh := ArrayMesh.new()
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,data)
		tiles.append(mesh)
	if not tiles.is_empty():
		mi.set_meta(&"cinder_ground",tiles)
