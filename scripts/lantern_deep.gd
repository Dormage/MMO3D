extends Node3D
## Presentation only. The GLB floor and the double-sided Rim own collision.

const MASK := "res://assets/worlds/cave2/veins.png"
const FLORA := preload("res://shaders/lantern_flora.gdshader")
const GEM := preload("res://shaders/lantern_gem.gdshader")
const AURA := preload("res://shaders/lantern_aura.gdshader")
var lights: Array[OmniLight3D] = []
var sources: Array[Vector4] = []
var light_weights := PackedFloat32Array()
var cutoff := 26.
var last_focus := Vector3.INF

func _ready() -> void:
	var region := get_parent()
	for mesh in region.find_children("Rim","MeshInstance3D",true,false):
		mesh.visible = false
	if DisplayServer.get_name() == "headless":
		return
	var mask: Texture2D
	if ResourceLoader.exists(MASK):
		mask = load(MASK)
	else:
		mask = ImageTexture.create_from_image(Image.load_from_file(MASK))
	for key in ["LanternFloor","Moonmilk","Caps","Sunstone","Quartz","Fronds","Shale","Stems"]:
		var mat := ShaderMaterial.new()
		if key in ["LanternFloor","Moonmilk"]:
			mat.shader = preload("res://shaders/lantern_floor.gdshader") if key=="LanternFloor" else preload("res://shaders/moonmilk.gdshader")
			mat.set_shader_parameter("veins",mask)
		elif key in ["Quartz","Sunstone"]:
			mat.shader = GEM
			mat.set_shader_parameter("amber",key=="Sunstone")
		else:
			mat.shader = FLORA
			mat.set_shader_parameter("glow", {"Caps":1.05,"Fronds":.42,"Shale":.49,"Stems":.33}[key])
			mat.set_shader_parameter("fern",key=="Fronds")
		for mesh in region.find_children(key+"*","MeshInstance3D",true,false):
			mesh.material_override = mat
	var anchors: Array = JSON.parse_string(FileAccess.get_file_as_string("res://assets/worlds/cave2/lights.json"))
	for a in anchors:
		sources.append(Vector4(a[0],a[1],a[2],a[3]))
	_billboards(false)
	_billboards(true)
	# Reuse a small number of unshadowed lights for nearby minerals.
	for i in 8:
		var lamp := OmniLight3D.new()
		lamp.visible = false
		lamp.omni_attenuation = .78
		add_child(lamp)
		lights.append(lamp)
		light_weights.append(1.)

func _process(_delta: float) -> void:
	var camera := get_viewport().get_camera_3d()
	if camera == null or lights.is_empty():
		return
	var ray := -camera.global_basis.z
	var focus := camera.global_position + ray * camera.global_position.y / maxf(.1,-ray.y)
	if last_focus.distance_squared_to(focus) > .16:
		last_focus = focus
		_update_lights(focus)
	var t := Time.get_ticks_msec()*.001
	for i in lights.size():
		var light := lights[i]
		if light.visible:
			var p := light.position
			# Fade before handing the last light to another cluster.
			var distance := focus.distance_to(p)
			var rank_distance := distance * light_weights[i]
			var weight := 1.-smoothstep(cutoff*.7,cutoff,rank_distance)
			light.light_energy = weight * (3.3+.55*sin(t*1.7+p.x*.4+p.z*.13)) * (1.-smoothstep(15.,26.,distance))

func _priority(a: Vector4) -> float:
	return .5 if a.w == 0. or a.w >= 3.5 else 1.

func _update_lights(focus: Vector3) -> void:
	var nearby: Array[Vector2] = []
	for index in sources.size():
		var a := sources[index]
		var distance := Vector3(a.x,a.y,a.z).distance_squared_to(focus)
		if distance < 676.:
			nearby.append(Vector2(distance * _priority(a),index))
	nearby.sort()
	cutoff = sqrt(nearby[lights.size()].x) if nearby.size() > lights.size() else 26.
	for i in lights.size():
		var lamp := lights[i]
		lamp.visible = i < nearby.size()
		if lamp.visible:
			var a := sources[int(nearby[i].y)]
			light_weights[i] = sqrt(_priority(a))
			lamp.position = Vector3(a.x,a.y,a.z)
			var amber := a.w == 0.
			lamp.light_color = Color("ff9938") if amber else Color("4ccfff")
			lamp.omni_range = 9. if amber else (11. if a.w >= 3.5 else 7.)

func _billboards(flies: bool) -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = 827
	var sprites: Array[Vector4] = []
	var colors: Array[Color] = []
	for a in sources:
		var amber := a.w == 0.
		if not flies:
			sprites.append(Vector4(a.x,a.y,a.z,4.6 if amber else 2.5*a.w))
			colors.append(Color(1.,.43,.075) if amber else Color(.08,.57,1.))
			continue
		for i in (27 if a.w >= 3.5 or amber else 6):
			var angle := rng.randf_range(0.,TAU)
			var radius := rng.randf_range(.8,8.)
			sprites.append(Vector4(a.x+cos(angle)*radius,rng.randf_range(.5,2.4),
				a.z+sin(angle)*radius,rng.randf_range(.44,.94)))
			colors.append(Color(1.,.83,.23) if rng.randf() < .75 else Color(.36,1.,.8))
	var batch := MultiMesh.new()
	batch.transform_format = MultiMesh.TRANSFORM_3D
	batch.use_colors = true
	batch.instance_count = sprites.size()
	batch.mesh = QuadMesh.new()
	for i in sprites.size():
		var p := sprites[i]
		batch.set_instance_transform(i,Transform3D(Basis.IDENTITY.scaled(Vector3.ONE*p.w),Vector3(p.x,p.y,p.z)))
		batch.set_instance_color(i,colors[i])
	var mat := ShaderMaterial.new()
	mat.shader = AURA
	mat.set_shader_parameter("flies",flies)
	var field := MultiMeshInstance3D.new()
	field.name = "Fireflies" if flies else "CrystalHalos"
	field.multimesh = batch
	field.material_override = mat
	field.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	if flies:
		field.add_to_group("particle_emitters")
	add_child(field)
