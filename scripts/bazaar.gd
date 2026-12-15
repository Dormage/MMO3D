extends RefCounted

static func condition(root: Node3D) -> void:
	var shadow := StandardMaterial3D.new()
	shadow.cull_mode = BaseMaterial3D.CULL_DISABLED
	for node in root.find_children("SM_*","MeshInstance3D",true,false):
		var mi := node as MeshInstance3D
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
