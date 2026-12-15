extends Node3D
## Local +Z follows the attacker-to-target line. All shapes retire with the hit.
var color: Color
var tier: int
var reach: float
var high: float
var action: String

func play(id: String, rank: int, tint: Color, origin: Vector3, enemy: Node3D) -> void:
	action = id
	tier = rank
	color = tint
	global_position = enemy.global_position
	var delta := global_position - origin
	rotation.y = atan2(delta.x,delta.z)
	reach = 0.88 + tier * 0.09 + minf(enemy.body_radius,1.5) * 0.52
	high = clampf(enemy.model_height * 0.48,0.46,1.55)
	match id:
		"rend":
			_arc(-0.84,0.0,1.0)
			_arc(0.82,0.085,0.83)
		"flurry":
			for i in 3 + int(tier / 3.0):
				_arc((-1 if i % 2 else 1) * (0.24 + i * 0.2),i * 0.055,0.86)
		"execute":
			_arc(PI * 0.5,0.0,1.14)
			_split(2 if tier < 4 else 6,0.08)
		"gouge":
			for i in 2 + int(tier / 4.0):
				_arc(-0.42,i * 0.04,0.78 + 0.14 * i,i * 0.18 - 0.15)
		"shatter":
			_split(4 + tier,0.0)
			_wave(0.0)
		"bonk":
			_wave(0.0)
			if tier >= 4:
				_wave(0.115)
			for i in 4 + tier:
				var dir := Vector3.RIGHT.rotated(Vector3.UP,TAU*i/(4+tier))
				_ray(Vector3.UP*high + dir*0.24,dir*reach*0.8 + Vector3.UP*0.74,0.07,0.0)
		"waraxe_blood_rush":
			_arc(0.37,0.0,1.25)
			for side in [-1,1]:
				_ray(Vector3(side*0.42,high,-minf(delta.length(),3.0)),Vector3.BACK*3.1,0.14,0.0)
		"impale":
			for i in 3:
				_ray(Vector3((i-1)*0.32,high,-1.3),Vector3.BACK*reach*1.95,0.12,0.06*i)
		"lunge":
			_ray(Vector3(0,high,-1.75),Vector3.BACK*(2.5+reach),0.17,0.0)
			for i in 1 + int(tier / 2.0):
				_wave(i*0.055,true)
		"harvest":
			_arc(0.08,0.0,1.32)
			_arc(-0.13,0.09,1.12)
			for i in 2 + tier:
				var point := Vector3.RIGHT.rotated(Vector3.UP,i*2.4)*reach + Vector3.UP*high
				_ray(point, to_local(origin+Vector3.UP) - point,0.055,i*0.034)
	create_tween().tween_interval(0.88).finished.connect(queue_free)

func _shape(mesh: Mesh, mat: Material) -> MeshInstance3D:
	var node := MeshInstance3D.new()
	node.mesh = mesh
	node.material_override = mat
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(node)
	return node

func _arc(angle: float, delay: float, radius: float, shift := 0.0) -> void:
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/melee_arc.gdshader")
	mat.set_shader_parameter("tint",color)
	mat.set_shader_parameter("rank",float(tier))
	mat.set_shader_parameter("gain",0.0)
	var blade := _shape(PlaneMesh.new(),mat)
	blade.position = Vector3(0,high + shift,-reach * 0.53)
	var base := Basis(Vector3.BACK,angle)
	var size := radius * reach
	var tween := create_tween()
	tween.tween_interval(delay)
	tween.tween_method(func(t: float):
		blade.basis = (base * Basis(Vector3.UP,lerpf(-1.9,1.48,t))).scaled(Vector3.ONE*size*(0.68+0.38*t))
		mat.set_shader_parameter("gain",smoothstep(0.0,0.12,t)*(1.0-smoothstep(0.5,1.0,t)))
	,0.0,1.0,0.39)

func _glow() -> StandardMaterial3D:
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.albedo_color = color.lerp(Color.WHITE,0.24)
	mat.emission_enabled = true
	mat.emission = color
	mat.emission_energy_multiplier = 1.5
	mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	return mat

func _wave(delay: float, vertical := false) -> void:
	var hoop := TorusMesh.new()
	hoop.inner_radius = 0.92
	hoop.outer_radius = 1.0
	var mat := _glow()
	var ring := _shape(hoop,mat)
	ring.position = Vector3.UP * (high if vertical else 0.085)
	if vertical:
		ring.rotation.x = PI * 0.5
		ring.position.z = delay * 6.0 - 0.55
	ring.scale = Vector3.ONE * 0.001
	var tween := create_tween().set_parallel()
	tween.tween_property(ring,"scale",Vector3.ONE*reach*(0.56 if vertical else 1.4),0.38).set_delay(delay)
	tween.tween_property(mat,"albedo_color:a",0.0,0.28).set_delay(delay+0.1)

func _split(count: int, delay: float) -> void:
	for i in count:
		var dir := Vector3.RIGHT.rotated(Vector3.UP,TAU*i/count)
		var corner := dir.rotated(Vector3.UP,0.28) * reach * 0.51
		_ray(Vector3.UP*0.09,corner,0.094,delay)
		_ray(corner+Vector3.UP*0.09,dir*reach*0.83,0.062,delay+0.065)

func _ray(at: Vector3, vector: Vector3, width: float, delay: float) -> void:
	if vector.is_zero_approx():
		return
	var spike := CylinderMesh.new()
	spike.radial_segments = 6
	spike.height = vector.length()
	spike.bottom_radius = width*(0.75+tier*0.1)
	spike.top_radius = 0.003
	var mat := _glow()
	var node := _shape(spike,mat)
	node.quaternion = Quaternion(Vector3.UP,vector.normalized())
	node.position = at
	node.scale = Vector3.ONE*0.001
	var tween := create_tween().set_parallel()
	tween.tween_property(node,"scale",Vector3.ONE,0.13).set_delay(delay)
	tween.tween_property(node,"position",at + vector*0.5,0.13).set_delay(delay)
	tween.tween_property(mat,"albedo_color:a",0.0,0.3).set_delay(delay+0.12)

