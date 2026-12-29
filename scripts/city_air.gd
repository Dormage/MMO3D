extends Node3D
const VAPOR := preload("res://assets/worlds/island/vapor.png")
const DETAIL_PATH := "res://assets/worlds/ruins2/cinder_detail.glb"
const STONE_PATH := "res://assets/worlds/ruins2/cinder_stone.png"
const SHADE_PATH := "res://assets/worlds/ruins2/cinder_shade.png"
var _cover: Array[MeshInstance3D] = []
var _floor_mat: ShaderMaterial
var _sound: AudioStreamPlayer


func _ready() -> void:
	var reckoning := preload("res://scripts/veyl_reckoning.gd").new()
	add_child(reckoning)
	if DisplayServer.get_name() == "headless":
		reckoning.setup(get_parent(),null)
		return
	add_to_group(&"city_scenery")
	_dusk()
	_finishes()
	reckoning.setup(get_parent(),_floor_mat)
	_ruins()
	preload("res://scripts/black_market.gd").new().build(self)
	_sound = AudioStreamPlayer.new()
	_sound.bus = &"Ambient"
	_sound.stream = preload("res://assets/worlds/ruins2/echoes.ogg")
	_sound.volume_db = -16
	add_child(_sound)
	_sound.play()
	var rng := RandomNumberGenerator.new()
	rng.seed = 1524
	for bed in [Vector2(-88.4,-108.4),Vector2(-24,56.2),Vector2(-11,-13.6),Vector2(107.55,-87.04)]:
		_plant(bed,rng)
	var sites := [Vector2(0,0),Vector2(-11,-13),Vector2(4,26),Vector2(4,-82),
		Vector2(-88.4,-108.4),Vector2(-24,56.2),Vector2(107.55,-87.04),Vector2(114,-43),
		Vector2(-107.48,18),Vector2(42,-128.2),Vector2(107.55,58.2),Vector2(-81.79,63.8),
		Vector2(92.01,-110.49),Vector2(104.1,-125.08),Vector2(99.26,-114.13),Vector2(119.18,-122.99)]
	for site in sites:
		var y: float = get_parent()._ground_height(site.x,site.y)
		if not is_finite(y):
			continue
		var hot: bool = site.x>80 and site.y< -105
		var center := Vector3(site.x,y+0.38,site.y)
		var fog := MeshInstance3D.new()
		var plane := PlaneMesh.new()
		plane.size = Vector2(30,26)
		plane.subdivide_width = 10
		plane.subdivide_depth = 10
		var mist := ShaderMaterial.new()
		mist.shader = preload("res://shaders/island_vapor.gdshader")
		mist.set_shader_parameter("tint",Color("e96128" if hot else "75819c"))
		mist.set_shader_parameter("vapor",VAPOR)
		plane.material = mist
		fog.mesh = plane
		fog.position = center
		fog.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		fog.visibility_range_end = 48
		fog.add_to_group(&"city_extra")
		add_child(fog)
		var motes := MultiMeshInstance3D.new()
		var batch := MultiMesh.new()
		batch.transform_format = MultiMesh.TRANSFORM_3D
		batch.use_custom_data = true
		var quad := QuadMesh.new()
		var glow := ShaderMaterial.new()
		glow.shader = preload("res://shaders/sanctum_motes.gdshader")
		glow.set_shader_parameter("tint",Color("ff5314" if hot else "ffda84" if site.length()<60 else "79ffdc"))
		glow.set_shader_parameter("style",0.0 if hot else 1.0)
		quad.material = glow
		batch.mesh = quad
		batch.instance_count = 65 if hot else 24
		for i in batch.instance_count:
			batch.set_instance_transform(i,Transform3D(Basis.IDENTITY,Vector3(rng.randf_range(-10,10),0,rng.randf_range(-10,10))))
			batch.set_instance_custom_data(i,Color(rng.randf(),rng.randf(),rng.randf(),1))
		batch.custom_aabb = AABB(Vector3(-13,-1,-13),Vector3(26,6,26))
		motes.multimesh = batch
		motes.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		motes.visibility_range_end = 36
		motes.position = center
		motes.add_to_group(&"city_extra")
		add_child(motes)

# One small mesh per garden. Leave the approach clear on both sides.
func _plant(site: Vector2,rng: RandomNumberGenerator) -> void:
	var art := preload("res://scripts/island_sanctums.gd").new()
	art.st = SurfaceTool.new()
	art.st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var up := Vector3.UP
	var tint := Color("71e8ea") if site.y< -50 else Color("ffc967")
	var count := 0
	for i in 82:
		var angle := rng.randf_range(-1.04,1.04)+PI*(i%2)
		var offset := art.ray(angle)*rng.randf_range(4.35,6.2)
		var p := Vector3(site.x,0,site.y)+offset
		p.y = get_parent()._ground_height(p.x,p.z)-0.055
		if not p.is_finite():
			continue
		count+=1
		var size := rng.randf_range(0.33,0.84)
		for j in 9:
			var dir := art.ray(2.4*j+i)
			var tip := p+(dir*(0.39+j*0.06)+up*(1.15-j*0.1))*size
			var edge := dir.cross(up)*size*0.14
			var rib := p.lerp(tip,0.56)+up*size*0.18
			art.quad(p,rib+edge,tip,rib-edge,Color("346941").lerp(Color("92ad48"),j/10.0))
		if i%3==0:
			var bud := p+up*size*1.25
			art.shaft(p,bud,0.024,0.014,Color("48864a"),0,4)
			for j in 5:
				var petal := art.ray(j*TAU/5)
				var edge := petal.cross(up)*0.084
				art.tri(bud-edge,bud+petal*0.21+up*0.13,bud+edge,tint,0.56)
	if count==0:
		return
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/sanctum.gdshader")
	art.st.set_material(mat)
	art.st.index()
	var bed := MeshInstance3D.new()
	bed.mesh = art.st.commit()
	bed.visibility_range_end = 48
	bed.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(bed)

func _exit_tree() -> void:
	if _sound:
		_sound.stop()
		_sound.stream = null


func _dusk() -> void:
	var air := get_viewport().world_3d.environment
	var sun := get_tree().root.find_child("SkySun",true,false) as DirectionalLight3D
	if air and sun:
		var old := {}
		var light := sun.light_color
		var strength := sun.light_energy
		var mood := {"fog_enabled":true, "fog_mode":Environment.FOG_MODE_DEPTH,
			"fog_depth_begin":28., "fog_depth_end":121., "fog_depth_curve":.945,
			"fog_light_color":Color("49485e"), "fog_density":.93,
			"adjustment_contrast":air.adjustment_contrast*.887,
			"adjustment_saturation":air.adjustment_saturation*.91,
			"ambient_light_energy":1.18, "ambient_light_color":Color("878897"),
			"tonemap_exposure":air.tonemap_exposure*.81}
		for key in mood:
			old[key] = air.get(key)
		var region = get_parent().get_script()
		old["tonemap_exposure"] = region._base_exposure
		old["ambient_light_energy"] = region._base_ambient
		# The region loader sets an override for Second City on the shared sky.
		var sky := get_node_or_null("/root/Atmosphere")
		if sky:
			old["ambient_light_sky_contribution"] = sky.ambient_sky_contribution
		for key in mood:
			air.set(key,mood[key])
		sun.light_color = Color("c6ccd9")
		sun.light_energy = strength*.72
		tree_exiting.connect(func():
			if is_instance_valid(sun):
				sun.light_color = light
				sun.light_energy = strength
			for key in old:
				air.set(key,old[key])
		, CONNECT_ONE_SHOT)
	var dome := SphereMesh.new()
	dome.radius = 360.
	dome.height = 720.
	dome.radial_segments = 24
	dome.rings = 12
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/cinder_sky.gdshader")
	mat.set_shader_parameter("vapor",VAPOR)
	dome.material = mat
	var sky_mesh := MeshInstance3D.new()
	sky_mesh.name = "Dusk"
	sky_mesh.mesh = dome
	sky_mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(sky_mesh)


func _finishes() -> void:
	var region := get_parent().get_node("RegionWorld")
	var wall := ShaderMaterial.new()
	wall.shader = preload("res://shaders/cinder_wall.gdshader")
	var stone: Texture2D = load(STONE_PATH)
	var shade: Texture2D = load(SHADE_PATH)
	wall.set_shader_parameter("stone",stone)
	for mesh: MeshInstance3D in region.find_children("*","MeshInstance3D",true,false):
		if mesh.has_meta(&"cinder_masonry"):
			mesh.mesh = mesh.get_meta(&"cinder_masonry")
			mesh.material_override = wall
			if String(mesh.name).begins_with("Inner_Ruins_RuinedHall_"):
				mesh.layers = preload("res://scripts/view_cutaway.gd").SHELL_LAYER
		elif mesh.name == &"Terrain_GT":
			for i in mesh.mesh.get_surface_count():
				var source := mesh.mesh.surface_get_material(i) as ShaderMaterial
				if source and source.shader == preload("res://shaders/city_ground.gdshader"):
					if not _floor_mat:
						_floor_mat = source.duplicate() as ShaderMaterial
						_floor_mat.set_shader_parameter("shade",shade)
						_floor_mat.set_shader_parameter("stone",stone)
					mesh.set_surface_override_material(i,_floor_mat)
			if _floor_mat and mesh.has_meta(&"cinder_ground"):
				mesh.layers = 0
				for tile: ArrayMesh in mesh.get_meta(&"cinder_ground"):
					var slab := MeshInstance3D.new()
					slab.mesh = tile
					slab.material_override = _floor_mat
					slab.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
					slab.add_to_group(&"city_ground")
					add_child(slab)
					slab.global_transform = mesh.global_transform
		elif String(mesh.name).begins_with("Flora_") and mesh.visibility_range_end>0.:
			mesh.set_meta(&"city_range",mesh.visibility_range_end)
			_cover.append(mesh)


func set_quality(mode: int, free_camera: bool) -> void:
	get_tree().set_group(&"city_extra",&"visible",mode!=1)
	if _floor_mat:
		_floor_mat.set_shader_parameter("simple",mode==1)
	for patch in _cover:
		var trees := float(patch.get_meta(&"city_range"))>100.
		patch.lod_bias = [.39,.24,.68][mode]
		patch.visibility_range_end = 0. if free_camera else ([79.,57.,148.][mode] if trees else [54.,43.,66.][mode])


func _ruins() -> void:
	var model := preload("res://scripts/glb_util.gd").instantiate(DETAIL_PATH)
	if not model:
		return
	model.name = "Cinder"
	add_child(model)
	var finishes := {}
	var region := get_parent().get_node("RegionWorld")
	for mesh: MeshInstance3D in model.find_children("*","MeshInstance3D",true,false):
		var owner_name := String(mesh.name).get_slice("__",0)
		var part := String(mesh.name).get_slice("__",1).get_slice("_",0)
		if owner_name != "Street":
			var wall := region.find_child(owner_name,true,false) as MeshInstance3D
			if wall:
				mesh.layers = wall.layers
				if not wall.has_meta(&"obstruction_trim"):
					wall.set_meta(&"obstruction_trim",[])
				wall.get_meta(&"obstruction_trim").append(mesh)
		var kind := 1 if part=="Rag" else 2 if part=="Glow" else 0
		if not finishes.has(kind):
			var mat := ShaderMaterial.new()
			mat.shader = preload("res://shaders/cinder_detail.gdshader")
			mat.set_shader_parameter("stone",load(STONE_PATH))
			mat.set_shader_parameter("kind",kind)
			finishes[kind] = mat
		mesh.material_override = finishes[kind]
		mesh.extra_cull_margin = .29
		mesh.visibility_range_end = 107. if kind==0 else 76.
		if kind != 0:
			mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var flames := model.find_children("Flame_*","Node3D",true,false)
	var smoke := flames + model.find_children("Smoke_*","Node3D",true,false)
	var lamps := flames + model.find_children("Lamp_*","Node3D",true,false)
	_batch("Hearths",flames,preload("res://shaders/cinder_flame.gdshader"),1)
	_batch("Firelight",lamps,preload("res://shaders/cinder_spill.gdshader"),1)
	_batch("Smoke",smoke,preload("res://shaders/cinder_smoke.gdshader"),6)
	_batch("Embers",flames,preload("res://shaders/cinder_smoke.gdshader"),11)


# Four draws cover the entire map. The shader collapses distant billboards
# before rasterization and animates each fire from its own stable phase.
func _batch(label: String, sockets: Array, shader: Shader, count: int) -> void:
	if sockets.is_empty():
		push_error("Missing Second City sockets for "+label)
		return
	var rng := RandomNumberGenerator.new()
	rng.seed = 399
	var mat := ShaderMaterial.new()
	mat.shader = shader
	var sparks := label=="Embers"
	if label!="Firelight":
		mat.set_shader_parameter("vapor",VAPOR)
	if count>1:
		mat.set_shader_parameter("sparks",sparks)
	mat.render_priority = 1 if label=="Firelight" else 3 if label=="Hearths" else 2
	var panel := QuadMesh.new()
	panel.size = Vector2.ONE
	panel.material = mat
	var batch := MultiMesh.new()
	batch.mesh = panel
	batch.transform_format = MultiMesh.TRANSFORM_3D
	batch.use_custom_data = true
	batch.instance_count = sockets.size()*count
	var index := 0
	for socket: Node3D in sockets:
		var s := float(String(socket.name).get_slice("_",1))*.01
		var point := to_local(socket.global_position)
		var seed_value := fposmod(point.x*.413+point.z*.724,1.)
		for j in count:
			var speed := rng.randf_range(.62,1.31) if sparks else .22+seed_value*.145
			var phase := rng.randf() if count>1 else seed_value
			batch.set_instance_transform(index,Transform3D(Basis.IDENTITY,point))
			batch.set_instance_custom_data(index,Color(s,phase,seed_value+float(j)/count,speed))
			index+=1
	var node := MultiMeshInstance3D.new()
	node.name = label
	node.multimesh = batch
	node.extra_cull_margin = 13.
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	if count>1:
		node.add_to_group(&"city_extra")
	add_child(node)
