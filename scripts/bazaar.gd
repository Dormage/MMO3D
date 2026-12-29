extends RefCounted

static func condition(root: Node3D) -> void:
	var shadow := StandardMaterial3D.new()
	shadow.cull_mode = BaseMaterial3D.CULL_DISABLED
	for node in root.find_children("SM_*","MeshInstance3D",true,false):
		var mi := node as MeshInstance3D
		if mi.name == &"SM_rampart":
			mi.mesh = preload("res://scripts/bazaar_west_gate.gd").open_wall(mi.mesh)
		if mi.name == &"SM_flora_desert":
			var surfaces: Array[int] = []
			for i in mi.mesh.get_surface_count():
				surfaces.append(i)
			preload("res://scripts/island_ground_cover.gd").bake(mi,surfaces,false,true)
			continue
		if mi.name in [&"SM_ground_floor",&"SM_terrain"]:
			for i in mi.mesh.get_surface_count():
				var base := mi.mesh.surface_get_material(i) as StandardMaterial3D
				if not base or not base.albedo_texture:
					continue
				var sand := ShaderMaterial.new()
				sand.shader = preload("res://shaders/bazaar_ground.gdshader")
				sand.set_shader_parameter("grain",base.albedo_texture)
				sand.set_shader_parameter("tint",base.albedo_color)
				sand.set_shader_parameter("dunes",mi.name==&"SM_terrain")
				sand.resource_name = base.resource_name
				mi.mesh.surface_set_material(i,sand)
			continue
		# Keep the named surfaces until the region has classified walkable faces
		# and built physics. The client then swaps just the visible mesh.
		_bake_shell(mi)
		# Preserve original materials and collision. The sun needs only the
		# silhouette, so collapse opaque architectural surfaces into one draw.
		if not (String(mi.name).begins_with("SM_bld_") or mi.name in [&"SM_rampart",&"SM_landmark_south",&"SM_gate_stair"]):
			continue
		var st := SurfaceTool.new()
		st.begin(Mesh.PRIMITIVE_TRIANGLES)
		for v in mi.mesh.get_faces():
			st.add_vertex(v)
		st.index()
		st.set_material(shadow)
		var proxy := MeshInstance3D.new()
		proxy.name = "SunSilhouette"
		proxy.mesh = st.commit()
		proxy.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		mi.add_child(proxy)


# Slot order matches the source GLB and the wrapped tiles in ashkari_fields.py.
const TILES := [
	"stone_dark","plaster_g","wood","wood_dark","stone_fine","iron",
	"lamp_glass","roof_red2","clay","shadow_stone","plaster_d","cloth_purple",
	"cloth_green","roof_earth2","plaster","paint_purple","cloth_orange","cloth_teal",
	"roof_sand","cloth_cream","plaster_b","ceramic_teal","planks","sack_clay",
	"foliage","palm_trunk","paint_teal","roof_earth","jute","foliage_olive",
	"plaster_c","cloth_weave","paint_green","gold","roof_ochre","ceramic_green",
	"rug_b","sack_sand","brick","cloth_blue","cloth_magenta","roof_brown",
	"plaster_f","foliage_deep","stone_warm","stone","sand_plate","foliage_dry",
	"foliage_dark","rug_a","rug_c","cloth_seam","hay","stone_pale",
	"sand_floor","cobble","sand_path","lane_stone","paving_dark","plaza_stone",
	"stone_cap","niche_dark","stone_dress","paving_alt","water_calm","water_ripple",
	"water","dome_teal","wall_render","wall_foot","wall_course","sand",
]


static func _bake_shell(mi: MeshInstance3D) -> void:
	var vertices := PackedVector3Array()
	var normals := PackedVector3Array()
	var uv := PackedVector2Array()
	var tiles := PackedVector2Array()
	var indices := PackedInt32Array()
	for i in mi.mesh.get_surface_count():
		var mat := mi.mesh.surface_get_material(i)
		if not mat:
			return
		var key := mat.resource_name.trim_prefix("M_")
		# The wind pass replaces foliage before the region bake.
		if mat is ShaderMaterial and mat.shader == preload("res://shaders/vegetation_wind.gdshader"):
			key = "foliage"
		var slot := TILES.find(key)
		var a := mi.mesh.surface_get_arrays(i)
		if slot < 0 or a[Mesh.ARRAY_NORMAL] == null or a[Mesh.ARRAY_TEX_UV] == null:
			push_warning("Ashkari kept the source surfaces on %s (%s)" % [mi.name,key])
			return
		var tag := 0
		if key.begins_with("cloth") or key.begins_with("rug"):
			tag = 1
		elif key.begins_with("foliage"):
			tag = 2
		elif key.begins_with("water"):
			tag = 3
		elif key.begins_with("plaster") or key.begins_with("wall"):
			tag = 4
		elif key == "dome_teal":
			tag = 5
		elif key in ["gold","lamp_glass","ceramic_teal","ceramic_green"]:
			tag = 6
		var base := vertices.size()
		var ix: PackedInt32Array = a[Mesh.ARRAY_INDEX]
		for k in ix.size():
			ix[k] += base
		indices.append_array(ix)
		vertices.append_array(a[Mesh.ARRAY_VERTEX])
		normals.append_array(a[Mesh.ARRAY_NORMAL])
		uv.append_array(a[Mesh.ARRAY_TEX_UV])
		var tags := PackedVector2Array()
		tags.resize(vertices.size()-base)
		tags.fill(Vector2(slot,tag))
		tiles.append_array(tags)
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = vertices
	arrays[Mesh.ARRAY_NORMAL] = normals
	arrays[Mesh.ARRAY_TEX_UV] = uv
	arrays[Mesh.ARRAY_TEX_UV2] = tiles
	arrays[Mesh.ARRAY_INDEX] = indices
	var importer := ImporterMesh.new()
	importer.add_surface(Mesh.PRIMITIVE_TRIANGLES,arrays)
	importer.generate_lods(60.,25.,[])
	mi.set_meta(&"ashkari_shell",importer.get_mesh())
