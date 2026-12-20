extends "res://scripts/region_map.gd"
## Separate scenery layer so the authored town and its cached meshes stay intact.
@export var original_nav: String
var outskirts: Node3D
const TYPES := ["Fir","Granite","Bloom","Wildflower","Cherry","Oak","Face",
	"Fern","Verge","Scree","Crag","Rush","Lily"]
const FIELD := "res://assets/worlds/town/greenmarch_field.png"
const GRAIN := preload("res://assets/worlds/wetlands/reedwater_grain.png")
var _finishes: Array[ShaderMaterial] = []
var _groves: Array[ShaderMaterial] = []
var _patches: Array[MultiMeshInstance3D] = []
var _thin_cover: Array[MultiMesh] = []

func _load_nav_markers() -> void:
	super._load_nav_markers()
	outskirts = get_node("NavMarkers")
	outskirts.name = "Greenmarch"
	var outer := nav_glb_path
	nav_glb_path = original_nav
	super._load_nav_markers()
	nav_glb_path = outer
	# The merged Props batch includes crops, fences, lamps and barrels.
	# Only the fixed stalls need physical sides, baked with their walk mask.
	var counters := get_node("NavMarkers").find_child("MarketCounters",true,false) as MeshInstance3D
	_add_trimesh_body(counters,"MarketCounters",layer_solid)
	counters.free()
	for child in outskirts.find_children("*","MeshInstance3D",true,false):
		child.visible = child.name.begins_with("Pasture_")

func _build_collision() -> void:
	for wall in _solids:
		if wall.name == &"SM_Town_Rampart":
			_open_gates(wall)
	super._build_collision()
	var floor_mesh := outskirts.find_child("PastureCollider",true,false) as MeshInstance3D
	_add_trimesh_body(floor_mesh,"Meadow",layer_ground)
	floor_mesh.free()
	var visual := DisplayServer.get_name()!="headless"
	var soil := ShaderMaterial.new()
	if visual:
		add_to_group(&"town_scenery")
		# Raw import fallback for the standalone world editor.
		var field: Texture2D
		if ResourceLoader.exists(FIELD):
			field = load(FIELD)
		if not field:
			var image := Image.load_from_file(FIELD)
			image.generate_mipmaps()
			field = ImageTexture.create_from_image(image)
		var water := ShaderMaterial.new()
		water.shader = preload("res://shaders/greenmarch_lake.gdshader")
		soil.shader = preload("res://shaders/greenmarch.gdshader")
		_finishes = [soil,water]
		for mat in _finishes:
			mat.set_shader_parameter("grain",GRAIN)
			mat.set_shader_parameter("field_map",field)
		var lakes := outskirts.find_child("Lakes",true,false) as MeshInstance3D
		lakes.material_override = water
		lakes.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		lakes.visible = true
		for i in 5:
			var mat := ShaderMaterial.new()
			mat.shader = preload("res://shaders/greenmarch_growth.gdshader")
			mat.set_shader_parameter("kind",i)
			mat.set_shader_parameter("grain",GRAIN)
			_groves.append(mat)
		for ground: MeshInstance3D in outskirts.find_children("Pasture_*","MeshInstance3D",true,false):
			ground.material_override = soil
			ground.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var batches := {}
	var bodies := {}
	var placements: Array = JSON.parse_string(FileAccess.get_file_as_string("res://assets/worlds/town/greenmarch.json"))
	for row in placements:
		if not visual and row[5]==0:
			continue
		var pos := Vector3(row[1],row[2],row[3])
		var tile := Vector2i(floori(pos.x/36),floori(pos.z/36))
		var key := Vector3i(tile.x,tile.y,TYPES.find(row[0]))
		if row[0] == "sawmill_yard":
			_detail("sawmill/sawmill_yard",pos+Vector3(0,-.137,2),0)
		elif key.z < 0 and row[0] != "MillPost":
			var folder := "explorer_camp" if row[0].begins_with("camp") else ("beekeeper" if row[0]=="beehive_trio" else "thommy")
			_detail(folder+"/"+row[0],pos,row[6])
		elif visual and key.z >= 0:
			if not batches.has(key):
				batches[key] = []
			batches[key].append(Transform3D(Basis(Vector3.UP,row[6]).scaled(Vector3.ONE*row[4]),pos))
		if row[5] > 0:
			if not bodies.has(tile):
				var body := StaticBody3D.new()
				body.collision_layer = layer_solid
				body.collision_mask = 0
				outskirts.add_child(body)
				bodies[tile] = body
			var shape := CylinderShape3D.new()
			shape.radius = row[5]
			shape.height = row[4]*(.45 if row[0]=="Fir" else .89)+.3
			if row[0] == "Face":
				shape.height = 5.
			var collider := CollisionShape3D.new()
			collider.shape = shape
			collider.position = pos + Vector3.UP*(shape.height*.5-.3)
			bodies[tile].add_child(collider)
	for key in batches:
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.mesh = outskirts.find_child(TYPES[key.z],true,false).mesh
		mm.instance_count = batches[key].size()
		for i in mm.instance_count:
			mm.set_instance_transform(i,batches[key][i])
		var batch := MultiMeshInstance3D.new()
		batch.multimesh = mm
		var type: String = TYPES[key.z]
		var kind := 0
		match type:
			"Cherry","Fir","Oak": kind = 1
			"Bloom","Wildflower","Verge","Fern": kind = 2
			"Lily": kind = 3
			"Rush": kind = 4
		batch.material_override = _groves[kind]
		batch.extra_cull_margin = .26
		batch.visibility_range_end = 122
		if kind>=2 or type=="Scree":
			_patches.append(batch)
			if type in ["Bloom","Wildflower","Fern","Verge","Scree"]:
				_thin_cover.append(mm)
			batch.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		outskirts.add_child(batch)

	# Tame observation animals are scenery, independent of combat spawns.
	_detail("monsters/deer",Vector3(-101,0,-1),1.9)
	_detail("monsters/bear_cub",Vector3(-95,0,-2),-2.1)

	if DisplayServer.get_name()!="headless":
		_petals()
		_landmarks()

func set_quality(mode: int, free_camera: bool) -> void:
	for mat in _finishes + _groves:
		mat.set_shader_parameter("simple",mode==1)
	_groves[1].set_shader_parameter("cutaway",not free_camera)
	for mm in _thin_cover:
		# The generator already shuffles the positions within each habitat.
		mm.visible_instance_count = ceili(mm.instance_count*.54) if mode==1 else -1
	for batch in _patches:
		batch.visibility_range_end = 96 if free_camera else [54,46,74][mode]

func _landmarks() -> void:
	var finishes := {}
	for part: MeshInstance3D in outskirts.find_children("Landmark_*","MeshInstance3D",true,false):
		var kind := ["Carved","Wick","Silk","Hive"].find(String(part.name).get_slice("_",1))
		if not finishes.has(kind):
			var mat := ShaderMaterial.new()
			mat.shader = preload("res://shaders/greenmarch_site.gdshader")
			mat.set_shader_parameter("grain",GRAIN)
			mat.set_shader_parameter("kind",kind)
			finishes[kind] = mat
		part.material_override = finishes[kind]
		part.visibility_range_end = 48 if kind==3 else 78
		part.extra_cull_margin = 1.15
		part.visible = true
		if kind!=0:
			part.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	for point in [Vector3(-93,.66,-6),Vector3(-86,1.35,-74),Vector3(95,1.58,74)]:
		var light := OmniLight3D.new()
		light.position = point
		light.distance_fade_enabled = true
		light.distance_fade_begin = 27.
		light.distance_fade_length = 9.
		light.light_color = Color("ff9845")
		light.light_energy = 1.62 if point.x==-93 else .66
		light.omni_range = 4.65
		outskirts.add_child(light)
		light.add_to_group(&"town_extra")
	_motes(Vector3(-93,.3,-6),true)
	_motes(Vector3(95,1.02,73.85),false)

func _motes(pos: Vector3, embers: bool) -> void:
	var particles := GPUParticles3D.new()
	particles.position = pos
	particles.visibility_range_end = 39.
	particles.amount = 24 if embers else 51
	particles.lifetime = 2.8 if embers else 1.3
	particles.visibility_aabb = AABB(Vector3(-4,-2,-4),Vector3(8,7,8))
	var drift := ParticleProcessMaterial.new()
	drift.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_SPHERE
	drift.emission_sphere_radius = .2
	drift.direction = Vector3.UP
	drift.spread = 22. if embers else 75.
	drift.initial_velocity_min = .49
	drift.initial_velocity_max = 1.35 if embers else 2.25
	drift.gravity = Vector3(.35,.03,.13) if embers else Vector3(.7,-4.,.6)
	drift.angular_velocity_max = 270.
	drift.scale_min = .28
	drift.scale_max = 1.12
	particles.process_material = drift
	var flake := QuadMesh.new()
	flake.size = Vector2(.034,.065)
	var paint := StandardMaterial3D.new()
	paint.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	paint.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	paint.albedo_color = Color(1.7,.58,.15) if embers else Color("deac69")
	flake.material = paint
	particles.draw_pass_1 = flake
	particles.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	outskirts.add_child(particles)
	particles.add_to_group(&"town_extra")

func _petals() -> void:
	var petals := GPUParticles3D.new()
	petals.amount = 140
	petals.lifetime = 7.
	petals.preprocess = 4.
	petals.visibility_aabb = AABB(Vector3(-25,-8,-25),Vector3(50,14,50))
	petals.visibility_range_end = 56
	var drift := ParticleProcessMaterial.new()
	drift.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	drift.emission_box_extents = Vector3(17,1.3,17)
	drift.direction = Vector3.RIGHT
	drift.initial_velocity_min = .32
	drift.initial_velocity_max = 1.15
	drift.gravity = Vector3(.04,-.32,.08)
	drift.angular_velocity_min = -170.
	drift.angular_velocity_max = 170.
	petals.process_material = drift
	var petal := QuadMesh.new()
	petal.size = Vector2(.093,.053)
	var blush := StandardMaterial3D.new()
	blush.albedo_color = Color("ffc5dd")
	blush.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	blush.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	petal.material = blush
	petals.draw_pass_1 = petal
	petals.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	petals.position = Vector3(15,4,-90)
	outskirts.add_child(petals)

func _detail(path: String, pos: Vector3, yaw: float) -> void:
	if DisplayServer.get_name()=="headless":
		return
	var model := preload("res://scripts/glb_util.gd").instantiate_raw("res://assets/models/"+path+".glb") as Node3D
	if path == "sawmill/sawmill_yard":
		# The two interactive actors replace the figures in the assembled yard.
		# Let the ground shader carry the mill yard into the neighbouring soil.
		for floor_piece in model.find_children("sawmill_yard*base*","MeshInstance3D",true,false):
			floor_piece.free()
		for worker in model.find_children("woodcutter*","MeshInstance3D",true,false):
			worker.free()
	outskirts.add_child(model)
	preload("res://scripts/townsfolk.gd").field_materials(model)
	model.position = pos
	model.rotation.y = yaw
	for m in model.find_children("*","MeshInstance3D",true,false):
		m.visibility_range_end = 48
	var anim := model.find_child("AnimationPlayer",true,false) as AnimationPlayer
	if anim and anim.has_animation("Mechanism"):
		anim.get_animation("Mechanism").loop_mode = Animation.LOOP_LINEAR
		anim.play("Mechanism")
	elif anim and anim.has_animation("Idle"):
		anim.get_animation("Idle").loop_mode = Animation.LOOP_LINEAR
		anim.play("Idle")

# Swing the wood and fittings outwards about the jambs. The arch stones
# share this surface but lie outside the thickness of the two doors.
func _open_gates(wall: MeshInstance3D) -> void:
	var a := wall.mesh.surface_get_arrays(0)
	var v: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
	var normals: PackedVector3Array = a[Mesh.ARRAY_NORMAL]
	var sides := {}
	for i in a[Mesh.ARRAY_INDEX].size()/3:
		var ids: PackedInt32Array = a[Mesh.ARRAY_INDEX].slice(i*3,i*3+3)
		var side := signf(v[ids[0]].z+v[ids[1]].z+v[ids[2]].z)
		for j in ids:
			if side != 0:
				sides[j] = side
	for i in v.size():
		var p := v[i]
		var x := 51.62 if p.x>0 else -50.69
		if absf(p.x-x)>.177 or absf(p.z)>1.89 or p.y>3.08 or p.y<-.06:
			continue
		var side: float = sides.get(i,-signf(normals[i].z))
		var hinge := Vector3(x,0,side*1.86)
		var rotation_basis := Basis(Vector3.UP,-signf(x)*side*1.7)
		v[i] = hinge+rotation_basis*(p-hinge)
		normals[i] = rotation_basis*normals[i]
	a[Mesh.ARRAY_VERTEX] = v
	a[Mesh.ARRAY_NORMAL] = normals
	var opened := ArrayMesh.new()
	opened.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,a)
	opened.surface_set_material(0,wall.mesh.surface_get_material(0))
	wall.mesh = opened
