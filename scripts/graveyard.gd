extends Node3D
const MOOR := preload("res://assets/worlds/graveyard/moor.png")
const VAPOR := preload("res://assets/worlds/island/vapor.png")
const ROCK := preload("res://assets/worlds/graveyard/textures/rock_granite.png")
const PAVERS := preload("res://assets/worlds/graveyard/textures/tile_cobble_bridge.png")

static func condition(root: Node3D) -> void:
	var terrain := ShaderMaterial.new()
	terrain.shader = preload("res://shaders/graveyard_soil.gdshader")
	terrain.set_shader_parameter("moor",MOOR)
	terrain.set_shader_parameter("soil",preload("res://assets/worlds/graveyard/textures/tile_dirt_ground.png"))
	terrain.set_shader_parameter("pavers",PAVERS)
	var water := ShaderMaterial.new()
	water.resource_name = "Water_Runtime"
	water.shader = preload("res://shaders/graveyard_water.gdshader")
	water.set_shader_parameter("vapor",VAPOR)
	# RegionWorld is attached to the map before conditioning. Bake its water
	# settings into the shared material for both lake surfaces.
	var region := root.get_parent()
	for key in ["water_color", "water_glow_color", "water_glow_strength",
			"water_bubble_strength", "water_bubble_scale", "water_bubble_density", "water_bubble_speed"]:
		water.set_shader_parameter(key, region.get(key))
	for mi: MeshInstance3D in root.find_children("*","MeshInstance3D",true,false):
		if not String(mi.name).begins_with("SM_"):
			continue
		var mesh := ArrayMesh.new()
		var split: Array[int] = []
		for i in mi.mesh.get_surface_count():
			var mat := mi.mesh.surface_get_material(i)
			var key := mat.resource_name.to_lower() if mat else ""
			if key == "water_hidden":
				continue
			var arrays := mi.mesh.surface_get_arrays(i)
			if mi.name == &"SM_Ground" and key=="m_ground":
				mat = terrain
				# Lower only the soil poking through the east bridge deck.
				var vs: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
				for j in vs.size():
					var p := vs[j]
					if p.x>93 and p.x<115 and absf(p.z+8)<3.8:
						vs[j].y = minf(p.y,1.05)
				arrays[Mesh.ARRAY_VERTEX] = vs
				_grass(root,vs)
			elif key in ["m_water","m_waterext"]:
				mat = water
			elif key == "m_path":
				mat = terrain
			elif mat is StandardMaterial3D:
				mat = mat.duplicate()
				if mi.name == &"SM_Buildings" and key in ["m_ashlar","m_stonelight","m_slate","m_slatedark"]:
					var brick := ShaderMaterial.new()
					brick.resource_name = mat.resource_name
					brick.shader = preload("res://shaders/graveyard_masonry.gdshader")
					brick.set_shader_parameter("stone",ROCK)
					brick.set_shader_parameter("hue",Color("8290af") if "slate" in key else Color("c4bec7"))
					mat = brick
				elif key in ["m_stonelight","m_ashlar","m_slate","m_slatedark","m_stonemoss","m_rocktex","m_roofpale"]:
					mat.albedo_texture = ROCK
					mat.uv1_triplanar = true
					mat.uv1_world_triplanar = true
					mat.uv1_scale = Vector3.ONE*0.39
					mat.albedo_color = Color("8991a5") if "dark" in key or "roof" in key else Color("b0afb3")
					if "moss" in key:
						mat.albedo_color = Color("738559")
				elif key in ["m_lampglass","m_lampwarm","m_windowtex"]:
					mat.emission_enabled = true
					mat.emission = Color("ffa34b")
					mat.emission_energy_multiplier = 1.6
				elif key=="m_bone":
					mat.albedo_color = Color("a99d87") if mi.name!=&"SM_Vegetation" else Color("797180")
				elif "bark" in key or "twig" in key:
					mat.albedo_color = Color("836a6e")
				elif key=="m_cobblebridge":
					mat.uv1_triplanar = true
					mat.uv1_world_triplanar = true
					mat.uv1_scale = Vector3.ONE*0.19
			if mi.name in [&"SM_Vegetation",&"SM_Props"] and arrays[Mesh.ARRAY_INDEX].size()>30000:
				split.append(mesh.get_surface_count())
			mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays)
			mesh.surface_set_material(mesh.get_surface_count()-1,mat)
		mi.mesh = mesh
		if not split.is_empty():
			preload("res://scripts/island_ground_cover.gd").bake(mi,split,true)

static func _grass(root: Node3D,vs: PackedVector3Array) -> void:
	var image := MOOR.get_image()
	if image.is_compressed():
		image.decompress()
	var rng := RandomNumberGenerator.new()
	rng.seed = 5729
	var groups := {}
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in 12:
		var dir := Vector3.RIGHT.rotated(Vector3.UP,i*2.4)
		var side := dir.cross(Vector3.UP)*0.041
		var base := dir*rng.randf_range(0.03,0.28)-Vector3.UP*0.06
		st.add_vertex(base-side)
		st.add_vertex(base+side)
		st.add_vertex(base+dir*0.16+Vector3.UP*rng.randf_range(0.27,0.64))
	st.generate_normals()
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/graveyard_sedge.gdshader")
	st.set_material(mat)
	var tuft := st.commit()
	for v in vs:
		if v.y<0.015 or rng.randf()>0.26:
			continue
		var mask := image.get_pixel(int((v.x+128)*8),int((v.z+128)*8))
		if mask.r>0.34 or mask.g<0.43:
			continue
		var cell := Vector2i(floori(v.x/24),floori(v.z/24))
		if not groups.has(cell):
			groups[cell]=PackedVector3Array()
		groups[cell].append(v)
	for cell in groups:
		var batch := MultiMesh.new()
		batch.transform_format = MultiMesh.TRANSFORM_3D
		batch.use_custom_data = true
		batch.mesh = tuft
		batch.instance_count = groups[cell].size()
		for j in batch.instance_count:
			var size := rng.randf_range(0.5,1.42)
			var b := Basis(Vector3.UP,rng.randf()*TAU).scaled(Vector3.ONE*size)
			batch.set_instance_transform(j,Transform3D(b,groups[cell][j]))
			batch.set_instance_custom_data(j,Color(rng.randf(),0,0))
		var field := MultiMeshInstance3D.new()
		field.multimesh = batch
		field.visibility_range_end = 48
		field.visibility_range_end_margin = 4
		field.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		root.add_child(field)


func _ready() -> void:
	var sound := AudioStreamPlayer.new()
	sound.stream = preload("res://assets/worlds/graveyard/vespers.ogg")
	sound.volume_db = -14
	add_child(sound)
	sound.play()
	_lanterns()
	_poison_haze()
	var rng := RandomNumberGenerator.new()
	rng.seed = 1524
	for spot in [Vector2(0,0),Vector2(-27,-17),Vector2(43,-26),Vector2(60,-3),
			Vector2(-33,23),Vector2(104,-8),Vector2(0,-105),Vector2(29,63),
			Vector2(24,-7),Vector2(-14,12),Vector2(-48,-24),Vector2(-16,-7)]:
		var y: float = get_parent()._ground_height(spot.x,spot.y)
		if spot.x==104:
			y=1.35
		if not is_finite(y):
			continue
		var center := Vector3(spot.x,y+0.52,spot.y)
		var fog := MeshInstance3D.new()
		var plane := PlaneMesh.new()
		plane.size = Vector2(30,26)
		plane.subdivide_width = 10
		plane.subdivide_depth = 10
		var mist := ShaderMaterial.new()
		mist.shader = preload("res://shaders/island_vapor.gdshader")
		mist.set_shader_parameter("tint",Color("86b9c9"))
		mist.set_shader_parameter("vapor",VAPOR)
		plane.material = mist
		fog.mesh = plane
		fog.position = center
		fog.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		fog.visibility_range_end = 48
		add_child(fog)
		var motes := MultiMeshInstance3D.new()
		var batch := MultiMesh.new()
		batch.transform_format = MultiMesh.TRANSFORM_3D
		batch.use_custom_data = true
		var quad := QuadMesh.new()
		var glow := ShaderMaterial.new()
		glow.shader = preload("res://shaders/sanctum_motes.gdshader")
		glow.set_shader_parameter("tint",Color("40ffbd"))
		glow.set_shader_parameter("style",1.0)
		quad.material = glow
		batch.mesh = quad
		batch.instance_count = 33
		for i in batch.instance_count:
			batch.set_instance_transform(i,Transform3D(Basis.IDENTITY,Vector3(rng.randf_range(-10,10),0,rng.randf_range(-10,10))))
			batch.set_instance_custom_data(i,Color(rng.randf(),rng.randf(),rng.randf(),1))
		batch.custom_aabb = AABB(Vector3(-13,-1,-13),Vector3(26,6,26))
		motes.multimesh = batch
		motes.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		motes.visibility_range_end = 36
		motes.position = center
		add_child(motes)


# One small mesh for the grave lights. The iron frames and glowing panes share
# a vertex-colour material, with no extra shadow maps or per-lamp lights.
func _lanterns() -> void:
	var art := preload("res://scripts/island_sanctums.gd").new()
	art.st = SurfaceTool.new()
	art.st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var iron := Color("363248")
	var brass := Color("a67444")
	var fire := Color("ffae43")
	var lights := PackedVector3Array()
	var up := Vector3.UP
	for point in [Vector2(-4,-2),Vector2(4,2),Vector2(-18,-8),Vector2(-24,-11),
			Vector2(-30,-11),Vector2(40,-24),Vector2(46,-24),Vector2(57,1),Vector2(63,1),
			Vector2(-30,18),Vector2(30,-12),Vector2(-3,-102),Vector2(3,-102),
			Vector2(93,-10.7),Vector2(93,-5.3),Vector2(115,-10.7),Vector2(115,-5.3)]:
		var y: float = get_parent()._ground_height(point.x,point.y)
		if not is_finite(y):
			continue
		var p := Vector3(point.x,y,point.y)
		lights.append(p+up*1.74)
		art.shaft(p-up*0.18,p+up*0.25,0.31,0.21,iron)
		art.shaft(p+up*0.25,p+up*1.35,0.12,0.065,brass)
		art.shaft(p+up*1.35,p+up*1.48,0.17,0.32,iron)
		art.shaft(p+up*1.48,p+up*2,0.2,0.26,fire,2.4,4)
		art.shaft(p+up*2,p+up*2.35,0.4,0.04,iron,0,4)
		art.shaft(p+up*2.35,p+up*2.54,0.07,0,brass)
		for j in 4:
			var dir := art.ray(PI*0.5*j+PI*0.25)
			art.shaft(p+up*1.46+dir*0.21,p+up*2+dir*0.27,0.032,0.032,iron)
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/sanctum.gdshader")
	art.st.set_material(mat)
	art.st.index()
	var lamps := MeshInstance3D.new()
	lamps.mesh = art.st.commit()
	lamps.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(lamps)
	var glow := ShaderMaterial.new()
	glow.shader = preload("res://shaders/graveyard_lantern.gdshader")
	glow.render_priority = 3
	_billboards("LanternGlow", lights, glow, 7.0)



# Sample the actual water mesh, including the river beyond the navigation grid.
# One batch for both the mist and the reflected colour on nearby opaque surfaces.
func _poison_haze() -> void:
	var lake := get_parent().find_child("SM_Water",true,false) as MeshInstance3D
	if not lake or not lake.mesh:
		return
	var sites := {}
	var local := global_transform.affine_inverse() * lake.global_transform
	for i in lake.mesh.get_surface_count():
		var vertices: PackedVector3Array = lake.mesh.surface_get_arrays(i)[Mesh.ARRAY_VERTEX]
		for v in vertices:
			var p := local * v
			var cell := Vector2i((Vector2(p.x,p.z)/4.0).floor())
			if not sites.has(cell):
				sites[cell] = p
	if sites.is_empty():
		return
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/poison_haze.gdshader")
	mat.set_shader_parameter("vapor",VAPOR)
	mat.set_shader_parameter("tint",get_parent().water_glow_color)
	mat.set_shader_parameter("strength",get_parent().water_glow_strength)
	mat.render_priority = 2
	_billboards("PoisonHaze", PackedVector3Array(sites.values()), mat, 11.0)


func _billboards(label: String, points: PackedVector3Array, mat: ShaderMaterial, diameter: float) -> void:
	if points.is_empty():
		return
	var quad := QuadMesh.new()
	quad.size = Vector2.ONE * diameter
	quad.material = mat
	var batch := MultiMesh.new()
	batch.transform_format = MultiMesh.TRANSFORM_3D
	batch.mesh = quad
	batch.instance_count = points.size()
	for i in points.size():
		batch.set_instance_transform(i,Transform3D(Basis.IDENTITY,points[i]))
	var layer := MultiMeshInstance3D.new()
	layer.name = label
	layer.multimesh = batch
	layer.extra_cull_margin = diameter * 0.5
	layer.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(layer)
