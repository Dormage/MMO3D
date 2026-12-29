extends Node3D
## Decorative clusters are local to the region and have no collision.
const Art := preload("res://scripts/island_sanctums.gd")
const UP := Vector3.UP
const TILES_PATH := "res://assets/worlds/desert_town/ashkari_tiles.png"
const SHADE_PATH := "res://assets/worlds/desert_town/ashkari_shade.png"
const SAND_PATH := "res://assets/worlds/desert_town/ashkari_sand.png"
const DETAIL_PATH := "res://assets/worlds/desert_town/ashkari_detail.glb"
var _street: ShaderMaterial
var _shell: ShaderMaterial
var _patches: Array[MeshInstance3D] = []
var _sand: Texture2D
var rng := RandomNumberGenerator.new()

var sound: AudioStreamPlayer

func _exit_tree() -> void:
	if sound:
		sound.stop()
		sound.stream = null

func _ready() -> void:
	var storm := preload("res://scripts/kharoz_storm.gd").new()
	add_child(storm)
	if DisplayServer.get_name() == "headless":
		storm.survey(get_parent(),ShaderMaterial.new(),get_parent().find_children("DunePatch_*","MeshInstance3D",true,false))
		return
	_dress()
	storm.survey(get_parent(),_street,_patches)
	_landmarks()
	preload("res://scripts/civic_architecture.gd").new().bank(self,get_parent().find_child("SM_bld_36_mid_w",true,false),true)
	_horizon()
	add_to_group(&"bazaar_scenery")
	sound = AudioStreamPlayer.new()
	sound.bus = &"Ambient"
	sound.stream = preload("res://assets/worlds/desert_town/caravan.ogg")
	sound.volume_db = -17
	add_child(sound)
	sound.play()
	rng.seed = 1972
	var dust := ShaderMaterial.new()
	dust.shader = preload("res://shaders/island_vapor.gdshader")
	dust.set_shader_parameter("tint",Color("ffcc88"))
	dust.set_shader_parameter("vapor",preload("res://assets/worlds/island/vapor.png"))
	for z in [66,87,111,135]:
		var art := _batch()
		for sign_x in [-1,1]:
			for i in 12:
				var x: float = sign_x*rng.randf_range(9.6,17.0)
				var depth: float = z+rng.randf_range(-6,10)
				var y: float = get_parent()._ground_height(x,depth)
				if is_finite(y) and y < -2:
					_agave(art,Vector3(x,y-0.045,depth),rng.randf_range(0.38,1.14),i%4==0)
		_finish(art)
		var haze := MeshInstance3D.new()
		var plane := PlaneMesh.new()
		plane.size = Vector2(49,22)
		plane.subdivide_width = 16
		plane.subdivide_depth = 8
		plane.material = dust
		haze.mesh = plane
		haze.position = Vector3(0,-3.22,z)
		haze.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		haze.visibility_range_end = 58
		haze.add_to_group(&"bazaar_extra")
		add_child(haze)
	var garden := _batch()
	for side in [-1,1]:
		var foot := Vector3(2.94*side,0.04,2.96)
		garden.shaft(foot,foot+UP*0.68,0.31,0.52,Color("b35432"),0,10)
		garden.shaft(foot+UP*0.59,foot+UP*0.71,0.56,0.56,Color("249a97"),0,10)
		garden.shaft(foot+UP*0.71,foot+UP*0.75,0.56,0.54,Color("efae42"),0,10)
		_agave(garden,foot+UP*0.72,0.85,true)
		# Flowering vines spilling over the outer pavilion lintel.
		for i in 25:
			var p := Vector3(side*(2.56+i*0.23),5.51,2.53)
			var steps := int(4+3*cos(i*0.57)+rng.randf_range(0,4))
			for j in steps:
				var q := p+Vector3(rng.randf_range(-0.15,0.15),-0.16,0.03)
				garden.shaft(p,q,0.075,0.045,Color("355533"),0,4)
				for k in 3:
					var v := garden.ray(rng.randf_range(0,PI))*rng.randf_range(0.18,0.38)
					var a := v.cross(UP)*0.43
					garden.quad(p,p+v*0.55+a,q+v,p+v*0.55-a,Color("4b893e") if k else Color("28684a"))
				if rng.randf()<0.39:
					var c := q+Vector3.BACK*0.22
					garden.shaft(c,c+UP*0.18,0.045,0.18,Color("e32a70") if j%2 else Color("ff7782"),0.26,5)
				p=q
	_finish(garden)

func _batch() -> Art:
	var art := Art.new()
	art.st = SurfaceTool.new()
	art.st.begin(Mesh.PRIMITIVE_TRIANGLES)
	return art

func _finish(art: Art) -> void:
	var m := ShaderMaterial.new()
	m.shader = preload("res://shaders/bazaar_garden.gdshader")
	art.st.set_material(m)
	art.st.index()
	var patch := MeshInstance3D.new()
	patch.mesh = art.st.commit()
	patch.visibility_range_end = 62
	add_child(patch)

func _agave(art: Art,p: Vector3,s: float,bloom: bool) -> void:
	for i in 20:
		var ray := art.ray(i*2.4)
		var spread := 1.0-i*0.037
		var tip := p+(ray*spread+UP*(1.17-spread*0.81))*s
		var rib := p.lerp(tip,0.52)+UP*s*0.17
		var edge := ray.cross(UP)*s*0.14
		var col := Color("548659").lerp(Color("97bc74"),i*0.048)
		art.quad(p,rib+edge,tip,rib-UP*0.08*s,col)
		art.quad(p,rib-UP*0.08*s,tip,rib-edge,col.darkened(0.22))
	if bloom:
		art.shaft(p,p+UP*1.48*s,0.044*s,0.016*s,Color("879441"))
		for i in 6:
			var a := p+UP*s*(1.04+0.078*i)
			art.shaft(a,a+(art.ray(i*2.4)*0.15+UP*0.18)*s,0.04*s,0.085*s,Color("ff842a"),0.33,5)



func _west_gate(model: Node3D) -> void:
	const WestGate := preload("res://scripts/bazaar_west_gate.gd")
	# Reuse the south gate's glass arch and sun on the west wall.  The stone
	# gatehouse itself is not duplicated; the city wall arch and the new frame
	# carry the opening, which keeps the route walkable and cheap.
	var west := Node3D.new()
	west.name = "WestGateDetail"
	model.add_child(west)
	var xf: Transform3D = WestGate.glass_transform()
	for piece in ["Gate_Glass_6_8", "Gate_Fire_6_8"]:
		var source := model.find_child(piece, true, false) as MeshInstance3D
		if source == null:
			continue
		var copy := source.duplicate() as MeshInstance3D
		copy.name = "West_" + piece
		copy.transform = xf
		west.add_child(copy)
	# The frame and ramp are generated meshes using the same bazaar stone shell.
	if _shell != null:
		for pair in [["WestGateFrame", WestGate.frame_mesh()], ["WestGateRoad", WestGate.road_mesh()]]:
			var mi := MeshInstance3D.new()
			mi.name = pair[0]
			mi.mesh = pair[1]
			mi.material_override = _shell
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
			add_child(mi)

func _dress() -> void:
	var world := get_parent()
	_sand = load(SAND_PATH)
	_street = ShaderMaterial.new()
	_street.shader = preload("res://shaders/ashkari_street.gdshader")
	_street.set_shader_parameter("sand",_sand)
	_street.set_shader_parameter("shade",load(SHADE_PATH))
	var shell := ShaderMaterial.new()
	shell.shader = preload("res://shaders/ashkari_shell.gdshader")
	shell.set_shader_parameter("sand",_sand)
	shell.set_shader_parameter("tiles",load(TILES_PATH))
	_shell = shell
	var gate_shell := shell.duplicate() as ShaderMaterial
	gate_shell.set_shader_parameter("west_gate", 1.0)
	# Keep the node, including its obstruction layer, collision metadata and
	# shadow proxy. The original, classified surfaces are still used headlessly.
	for mesh: MeshInstance3D in world.find_children("SM_*","MeshInstance3D",true,false):
		if mesh.has_meta(&"ashkari_shell"):
			mesh.mesh = mesh.get_meta(&"ashkari_shell")
			mesh.material_override = gate_shell if mesh.name == &"SM_rampart" else shell
		elif mesh.name in [&"SM_ground_floor",&"SM_terrain"]:
			mesh.material_override = _street
			mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		elif mesh.name == &"SM_flora_desert":
			for patch: MeshInstance3D in mesh.find_children("DunePatch_*","MeshInstance3D",true,false):
				_patches.append(patch)
	var env := get_viewport().world_3d.environment
	if env:
		var old := {}
		var air := {"fog_enabled":true, "fog_mode":Environment.FOG_MODE_DEPTH,
			"fog_depth_begin":32.0,"fog_depth_end":181.0,"fog_depth_curve":.81,
			"fog_light_color":Color("f6bf8c"),"fog_density":.91,
			"adjustment_contrast":env.adjustment_contrast*.89,
			"tonemap_exposure":env.tonemap_exposure*.965}
		for key in air:
			old[key] = env.get(key)
		var exposure: float = world.get_script()._base_exposure
		if exposure > 0.0:
			old["tonemap_exposure"] = exposure
		for key in air:
			env.set(key,air[key])
		tree_exiting.connect(func():
			for key in old:
				env.set(key,old[key])
		, CONNECT_ONE_SHOT)


func set_quality(mode: int, free_camera: bool) -> void:
	_street.set_shader_parameter("simple",mode==1)
	get_tree().set_group(&"bazaar_extra",&"visible",mode!=1)
	for patch in _patches:
		patch.lod_bias = [.53,.32,.88][mode]
		patch.visibility_range_end = 0.0 if free_camera or mode==2 else (69.0 if mode==0 else 52.0)


func _horizon() -> void:
	var sky := MeshInstance3D.new()
	sky.name = "AmberHorizon"
	var dome := SphereMesh.new()
	dome.radius = 350
	dome.height = 700
	dome.radial_segments = 24
	dome.rings = 12
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/ashkari_sky.gdshader")
	mat.set_shader_parameter("vapor",preload("res://assets/worlds/island/vapor.png"))
	dome.material = mat
	sky.mesh = dome
	sky.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(sky)



func _landmarks() -> void:
	var model := preload("res://scripts/glb_util.gd").instantiate(DETAIL_PATH)
	if not model:
		return
	model.name = "Ashkari"
	add_child(model)
	const TYPES := {"Silk":1,"Leaf":2,"Jet":3,"Spray":4,"Fire":5,"Enamel":6,
		"Runner":7,"Mesa":8,"Oasis":9}
	var attachments := {
		"Gate":get_parent().find_child("SM_rampart",true,false),
		"Court":get_parent().find_child("SM_landmark_pavilion",true,false),
		"Temple":get_parent().find_child("SM_landmark_south",true,false)}
	var materials := {}
	for mesh: MeshInstance3D in model.find_children("*","MeshInstance3D",true,false):
		var part := String(mesh.name).get_slice("_",0)
		var source := attachments.get(part) as MeshInstance3D
		if source:
			if not source.has_meta(&"obstruction_trim"):
				source.set_meta(&"obstruction_trim",[])
			source.get_meta(&"obstruction_trim").append(mesh)
			part = String(mesh.name).get_slice("_",1)
		var kind: int = TYPES.get(part,0)
		if not materials.has(kind):
			var mat := ShaderMaterial.new()
			mat.shader = preload("res://shaders/ashkari_detail.gdshader")
			mat.set_shader_parameter("sand",_sand)
			mat.set_shader_parameter("kind",kind)
			materials[kind] = mat
		mesh.material_override = materials[kind]
		mesh.extra_cull_margin = .33
		if kind not in [0,1,9]:
			mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		if kind in [2,3,4,5]:
			mesh.visibility_range_end = 72.
		if kind==4:
			mesh.add_to_group(&"bazaar_extra")
	_west_gate(model)
	# All socket halos and reflected light on nearby stone in one draw.
	var sockets := model.find_children("Lantern_*","Node3D",true,false)
	if sockets.is_empty():
		return
	var light := ShaderMaterial.new()
	light.shader = preload("res://shaders/graveyard_lantern.gdshader")
	light.set_shader_parameter("tint",Vector3(.992,.483,.121))
	light.render_priority = 3
	var panel := QuadMesh.new()
	panel.size = Vector2.ONE*6.37
	panel.material = light
	var batch := MultiMesh.new()
	batch.mesh = panel
	batch.transform_format = MultiMesh.TRANSFORM_3D
	batch.instance_count = sockets.size()
	for i in sockets.size():
		batch.set_instance_transform(i,Transform3D(Basis.IDENTITY,to_local(sockets[i].global_position)))
	var lights := MultiMeshInstance3D.new()
	lights.name = "LanternGlow"
	lights.multimesh = batch
	lights.extra_cull_margin = 3.3
	lights.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	lights.add_to_group(&"bazaar_extra")
	add_child(lights)
