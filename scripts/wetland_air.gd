extends Node3D
const VAPOR := preload("res://assets/worlds/island/vapor.png")
const Spans := preload("res://scripts/wetland_spans.gd")

const BANKS_PATH := "res://assets/worlds/wetlands/reedwater_banks.png"
const GRAIN_PATH := "res://assets/worlds/wetlands/reedwater_grain.png"
const DETAIL_PATH := "res://assets/worlds/wetlands/reedwater_detail.glb"

var _patches: Array[MeshInstance3D] = []
var _soil := ShaderMaterial.new()
var _river: ShaderMaterial
var _grain: Texture2D
var _crown: ShaderMaterial
var _court: ShaderMaterial


func _dress() -> void:
	var world := get_parent()
	var banks: Texture2D = load(BANKS_PATH)
	_grain = load(GRAIN_PATH)
	var ground := world.find_child("SM_Ground",true,false) as MeshInstance3D
	var water := world.find_child("WaterExtension",true,false) as MeshInstance3D
	_soil.shader = preload("res://shaders/reedwater_bank.gdshader")
	_river = ShaderMaterial.new()
	_river.shader = preload("res://shaders/reedwater_river.gdshader")
	for mat: ShaderMaterial in [_soil,_river]:
		mat.set_shader_parameter("grain",_grain)
		mat.set_shader_parameter("banks",banks)
	if water:
		water.material_override = _river
	if ground:
		ground.material_override = _soil
		ground.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	const KINDS := {"SM_Vegetation":0,"SM_EyeFlower":1,"SM_RibCourt":2,"SM_Sluice":3,"SM_Props":4}
	for key in KINDS:
		var parent := world.find_child(key,true,false) as MeshInstance3D
		if not parent:
			continue
		var wild := ShaderMaterial.new()
		wild.shader = preload("res://shaders/reedwater_wild.gdshader")
		wild.set_shader_parameter("grain",_grain)
		wild.set_shader_parameter("kind",KINDS[key])
		if key == "SM_RibCourt":
			_court = wild
		var group := parent.find_children("MarshPatch_*","MeshInstance3D",true,false)
		group.append(parent)
		for mesh: MeshInstance3D in group:
			mesh.material_override = wild
			if key == "SM_Vegetation":
				mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
				_patches.append(mesh)
	var env := get_viewport().world_3d.environment
	if env:
		var old := {}
		var haze := {"fog_enabled":true, "fog_mode":Environment.FOG_MODE_DEPTH,
			"fog_depth_begin":24.0,"fog_depth_end":88.0,"fog_depth_curve":.89,
			"fog_light_color":Color("72a3ac"),"fog_density":.95,
			"adjustment_contrast":env.adjustment_contrast*.885,
			"tonemap_exposure":env.tonemap_exposure*.81}
		for key in haze:
			old[key] = env.get(key)
		# RegionMap has already applied its exposure multiplier by this point.
		# Return the shared sky to its authored value between scenes.
		var exposure: float = world.get_script()._base_exposure
		if exposure > 0.0:
			old["tonemap_exposure"] = exposure
		for key in haze:
			env.set(key,haze[key])
		tree_exiting.connect(func():
			for key in old:
				env.set(key,old[key])
		, CONNECT_ONE_SHOT)
	add_to_group(&"wetland_scenery")


# The deck geometry follows the separate walkable proxies in wetland_spans.gd.
# Keep the original visible until the new render-only layer has loaded.
func _landmarks() -> void:
	var model := preload("res://scripts/glb_util.gd").instantiate(DETAIL_PATH)
	if not model:
		return
	model.name = "Reedwater"
	add_child(model)
	const TYPES := {"Board":1,"Ribbon":2,"Weed":3,"Crown":4,"Petal":5,"Wheel":6,
		"Light":7,"Iris":8,"Skyline":9,"Tree":10}
	var materials := {}
	var decks := false
	for mesh: MeshInstance3D in model.find_children("*","MeshInstance3D",true,false):
		var kind: int = TYPES.get(String(mesh.name).get_slice("_",0),0)
		if not materials.has(kind):
			var mat := ShaderMaterial.new()
			mat.shader = preload("res://shaders/reedwater_iris.gdshader") if kind==8 else preload("res://shaders/reedwater_detail.gdshader")
			mat.set_shader_parameter("grain",_grain)
			if kind!=8:
				mat.set_shader_parameter("kind",kind)
			materials[kind] = mat
		mesh.material_override = materials[kind]
		mesh.extra_cull_margin = 3.0 if kind==6 else .3
		if kind not in [0,1,6,10]:
			mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		if kind in [2,3,5]:
			mesh.visibility_range_end = 63
		if kind==4:
			_crown = materials[kind]
		if kind==1:
			decks = true
	var old := get_parent().find_child("SM_Bridges",true,false) as MeshInstance3D
	if decks and old:
		old.hide()
	_lamp_glow(model,"Ember",Vector3(.72,.273,.059))
	_lamp_glow(model,"Spirit",Vector3(.042,.46,.41))


# The sockets in the GLB track the lanterns on the sloping decks. Two
# depth-aware glow batches avoid a shadow or light pass for each fixture.
func _lamp_glow(model: Node3D, label: String, tint: Vector3) -> void:
	var sockets := model.find_children(label+"_*","Node3D",true,false)
	if sockets.is_empty():
		return
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/graveyard_lantern.gdshader")
	mat.set_shader_parameter("tint",tint)
	mat.render_priority = 3
	var quad := QuadMesh.new()
	quad.size = Vector2.ONE*5.2
	quad.material = mat
	var batch := MultiMesh.new()
	batch.transform_format = MultiMesh.TRANSFORM_3D
	batch.mesh = quad
	batch.instance_count = sockets.size()
	for i in sockets.size():
		batch.set_instance_transform(i,Transform3D(Basis.IDENTITY,to_local(sockets[i].global_position)))
	var layer := MultiMeshInstance3D.new()
	layer.name = label+"Glow"
	layer.multimesh = batch
	layer.extra_cull_margin = 2.7
	layer.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	layer.add_to_group(&"wetland_extra")
	add_child(layer)


func set_quality(mode: int, free_camera: bool) -> void:
	_river.set_shader_parameter("simple",mode==1)
	if _crown:
		_crown.set_shader_parameter("cutaway",not free_camera)
	if _court:
		_court.set_shader_parameter("cutaway",not free_camera)
	get_tree().set_group(&"wetland_extra",&"visible",mode!=1)
	for patch in _patches:
		patch.lod_bias = [.34,.22,.59][mode]
		patch.visibility_range_end = 0.0 if free_camera or mode==2 else (59.0 if mode==0 else 47.0)


func _horizon() -> void:
	var sky := MeshInstance3D.new()
	sky.name = "MarshHorizon"
	var dome := SphereMesh.new()
	dome.radius = 350
	dome.height = 700
	dome.radial_segments = 24
	dome.rings = 12
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/reedwater_haze.gdshader")
	mat.set_shader_parameter("vapor",VAPOR)
	dome.material = mat
	sky.mesh = dome
	sky.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(sky)


# One batch of damselflies. Follow figure eights over the water, with a
# separate fast wing cycle. The shader handles motion even in the free camera.
func _gliders() -> void:
	var shape := SurfaceTool.new()
	shape.begin(Mesh.PRIMITIVE_TRIANGLES)
	for side in [-1,1]:
		for z in [-.062,.062]:
			var tip := Vector3(side*.31,.041,z*1.97)
			var mid := Vector3(side*.264,.029,z*.16)
			for point in [Vector3(0,0,z),tip,mid]:
				shape.set_uv(Vector2(1.,1. if z>0 else 0.))
				shape.add_vertex(point)
		for point in [Vector3(0,0,-.294),Vector3(side*.04,0,.089),Vector3(0,0,.14)]:
			shape.set_uv(Vector2.ZERO)
			shape.add_vertex(point)
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/reedwater_glider.gdshader")
	shape.set_material(mat)
	var batch := MultiMesh.new()
	batch.mesh = shape.commit()
	batch.transform_format = MultiMesh.TRANSFORM_3D
	batch.use_custom_data = true
	batch.instance_count = 32
	var rng := RandomNumberGenerator.new()
	rng.seed = 827
	for i in batch.instance_count:
		var span: Array = Spans.SPANS[i%4]
		var side: Vector2 = (span[1]-span[0]).normalized().orthogonal()
		var p: Vector2 = span[0].lerp(span[1],rng.randf_range(.32,.68))
		p += side*rng.randf_range(3.9,8.2)*(1 if i%8>=4 else -1)
		batch.set_instance_transform(i,Transform3D(Basis.IDENTITY,Vector3(p.x,rng.randf_range(.95,1.8),p.y)))
		batch.set_instance_custom_data(i,Color(rng.randf(),rng.randf(),0.,1.))
	var swarm := MultiMeshInstance3D.new()
	swarm.name = "Damselflies"
	swarm.multimesh = batch
	swarm.extra_cull_margin = 3.0
	swarm.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	swarm.add_to_group(&"wetland_extra")
	add_child(swarm)


func _ready() -> void:
	var blight := preload("res://scripts/ossivar_blight.gd").new()
	add_child(blight)
	if DisplayServer.get_name() == "headless":
		blight.setup(get_parent(),_soil,null)
		return
	_dress()
	blight.setup(get_parent(),_soil,_court)
	_landmarks()
	_horizon()
	_gliders()
	var sound := AudioStreamPlayer.new()
	sound.bus = &"Ambient"
	sound.stream = preload("res://assets/worlds/wetlands/reed_song.ogg")
	sound.volume_db = -16
	add_child(sound)
	sound.play()
	var rng := RandomNumberGenerator.new()
	rng.seed = 1524
	var sites := [Vector3(0,1,0),Vector3(-13,2,-10),Vector3(72,1.3,10),Vector3(81,2.5,-57)]
	for span in Spans.SPANS:
		var mid: Vector2 = span[0].lerp(span[1],0.5)
		sites.append(Vector3(mid.x,0.36,mid.y))
		_lotus(span,rng)
	for center in sites:
		var fog := MeshInstance3D.new()
		var plane := PlaneMesh.new()
		plane.size = Vector2(30,26)
		plane.subdivide_width = 10
		plane.subdivide_depth = 10
		var mist := ShaderMaterial.new()
		mist.shader = preload("res://shaders/island_vapor.gdshader")
		mist.set_shader_parameter("tint",Color("a7dac7"))
		mist.set_shader_parameter("vapor",VAPOR)
		plane.material = mist
		fog.mesh = plane
		fog.position = center
		fog.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		fog.visibility_range_end = 48
		fog.add_to_group(&"wetland_extra")
		add_child(fog)
		var motes := MultiMeshInstance3D.new()
		var batch := MultiMesh.new()
		batch.transform_format = MultiMesh.TRANSFORM_3D
		batch.use_custom_data = true
		var quad := QuadMesh.new()
		var glow := ShaderMaterial.new()
		glow.shader = preload("res://shaders/sanctum_motes.gdshader")
		glow.set_shader_parameter("tint",Color("ffde61"))
		glow.set_shader_parameter("style",1.0)
		quad.material = glow
		batch.mesh = quad
		batch.instance_count = 44
		for i in batch.instance_count:
			batch.set_instance_transform(i,Transform3D(Basis.IDENTITY,Vector3(rng.randf_range(-10,10),0,rng.randf_range(-10,10))))
			batch.set_instance_custom_data(i,Color(rng.randf(),rng.randf(),rng.randf(),1))
		batch.custom_aabb = AABB(Vector3(-13,-1,-13),Vector3(26,6,26))
		motes.multimesh = batch
		motes.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		motes.visibility_range_end = 36
		motes.position = center
		motes.add_to_group(&"wetland_extra")
		add_child(motes)


func _lotus(span: Array, rng: RandomNumberGenerator) -> void:
	var art := preload("res://scripts/island_sanctums.gd").new()
	art.st = SurfaceTool.new()
	art.st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var side: Vector2 = (span[1]-span[0]).normalized().orthogonal()
	var count := 0
	for i in 36:
		var bank: Vector2 = span[0].lerp(span[1],rng.randf_range(0.13,0.87))
		bank += side*rng.randf_range(3.0,9.0)*(-1 if i%2 else 1)
		var y: float = get_parent()._ground_height(bank.x,bank.y)
		if not is_finite(y) or y > -0.07 or y < -1.6:
			continue
		count += 1
		var p := Vector3(bank.x,0.055+0.001*i,bank.y)
		var size := rng.randf_range(0.24,0.53)
		for j in 11:
			art.tri(p,p+art.ray(j*PI/6)*size,p+art.ray((j+1)*PI/6)*size,Color("529950"))
		if count%3!=1:
			continue
		for j in 12:
			var dir := art.ray(j*PI/6)
			var rim := dir.cross(Vector3.UP)*0.084
			var tip := p+dir*(0.16 if j%2 else 0.3)+Vector3.UP*(0.31 if j%2 else 0.17)
			art.quad(p,p.lerp(tip,0.55)-rim,tip,p.lerp(tip,0.55)+rim,Color("ffdadd" if j%2 else "fb749b"),0.5)
		art.shaft(p,p+Vector3.UP*0.19,0.09,0.065,Color("ffb52e"),1.4)
	if count==0:
		return
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/sanctum.gdshader")
	art.st.set_material(mat)
	art.st.index()
	var flowers := MeshInstance3D.new()
	flowers.mesh = art.st.commit()
	flowers.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	flowers.visibility_range_end = 48
	add_child(flowers)
