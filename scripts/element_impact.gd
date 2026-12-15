extends Node3D
## Short-lived geometry in world space. A single tween drives each impact.
var tier: int
var radius: float
var kind: String
var pieces: Array[Node3D] = []
var duration: float
var small: bool
var ring: Node3D

func play(element: String, rank: int, enemy: Node3D, basic: bool) -> void:
	kind = element
	tier = rank
	small = basic
	global_position = enemy.global_position + Vector3.UP * 0.035
	radius = clampf(enemy.body_radius,0.45,1.55) + 0.18 + tier * 0.055
	duration = (0.65 if basic else 1.05) + tier * 0.044
	match kind:
		"fire": _fire()
		"frost": _ice()
		"nature": _roots()
	_animate(0.0)
	var tween := create_tween()
	tween.tween_method(_animate,0.0,1.0,duration)
	tween.tween_callback(queue_free)

func _piece(parent: Node3D, mesh: Mesh, mat: Material) -> MeshInstance3D:
	var part := MeshInstance3D.new()
	part.mesh = mesh
	part.material_override = mat
	part.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(part)
	return part

func _lit(color: Color, strength: float) -> StandardMaterial3D:
	var mat := StandardMaterial3D.new()
	mat.albedo_color = color
	mat.emission_enabled = true
	mat.emission = color
	mat.emission_energy_multiplier = strength
	mat.roughness = 0.24
	return mat

func _fire() -> void:
	var flame := QuadMesh.new()
	flame.size = Vector2(1.05,1.36)
	var count := (3 if small else 6) + tier
	for i in count:
		var mat := ShaderMaterial.new()
		mat.shader = preload("res://shaders/spell_flame.gdshader")
		mat.set_shader_parameter("phase",i * 2.4)
		var tongue := _piece(self,flame,mat)
		var angle := TAU * i / count
		tongue.position = Vector3.RIGHT.rotated(Vector3.UP,angle) * radius * (0.72 if small else 0.93)
		mat.set_shader_parameter("outward",tongue.position.normalized())
		tongue.rotation = Vector3(0.0,angle,-0.23)
		pieces.append(tongue)
	var shock := TorusMesh.new()
	shock.inner_radius = 0.94
	shock.outer_radius = 1.0
	ring = _piece(self,shock,_lit(Color("ff5a0c"),2.4))

func _ice() -> void:
	var crystal := CylinderMesh.new()
	crystal.radial_segments = 6
	crystal.rings = 0
	crystal.top_radius = 0.125
	crystal.bottom_radius = 0.16
	crystal.height = 0.78
	var tip := CylinderMesh.new()
	tip.radial_segments = 6
	tip.top_radius = 0.0
	tip.bottom_radius = 0.125
	tip.height = 0.32
	var blue := _lit(Color("1d9bec"),0.55)
	var white := _lit(Color("7cdfff"),0.46)
	var count := 3 + tier
	for i in count:
		var angle := TAU * i / count
		var shard := _piece(self,crystal,blue if i % 2 == 0 else white)
		shard.position = Vector3.RIGHT.rotated(Vector3.UP,angle) * radius
		shard.rotation = Vector3(0.0,angle,-0.32 - 0.18 * sin(i * 5.0))
		_piece(shard,tip,white).position.y = 0.55
		pieces.append(shard)
		if tier >= 3:
			var facet := _piece(shard,crystal,white)
			facet.scale = Vector3(0.42,0.68,0.64)
			facet.position = Vector3(0.10,-0.13,0.04)
			facet.rotation.z = -0.32
			_piece(facet,tip,white).position.y = 0.55
	ring = Node3D.new()
	add_child(ring)
	for i in 6:
		var arm := Node3D.new()
		ring.add_child(arm)
		arm.rotation.y = TAU * i / 6
		_branch(arm,Vector3.ZERO,Vector3.RIGHT,0.035,white)
		if tier >= 3:
			for side in [-1,1]:
				_branch(arm,Vector3.RIGHT * 0.56,Vector3(0.79,0,0.2 * side),0.023,white)

func _branch(parent: Node3D, a: Vector3, b: Vector3, width: float, mat: Material) -> void:
	var stem := CylinderMesh.new()
	stem.radial_segments = 6
	stem.bottom_radius = width
	stem.top_radius = width * 0.78
	stem.height = a.distance_to(b) + 0.02
	var segment := _piece(parent,stem,mat)
	segment.position = a.lerp(b,0.5)
	segment.quaternion = Quaternion(Vector3.UP,a.direction_to(b))

func _roots() -> void:
	var bark := _lit(Color("60401b"),0.22)
	var green := _lit(Color("55b827"),0.55)
	var gold := _lit(Color("c6f64b"),0.66)
	var leaf := SphereMesh.new()
	leaf.radial_segments = 6
	leaf.rings = 3
	leaf.radius = 0.095
	leaf.height = 0.42
	var count := 2 + ceili(tier * 0.5)
	for i in count:
		var vine := Node3D.new()
		add_child(vine)
		vine.rotation.y = TAU * i / count
		pieces.append(vine)
		var last := Vector3.RIGHT * radius * 1.45 - Vector3.UP * 0.18
		for j in range(1,9):
			var t := j / 8.0
			var point := Vector3.RIGHT.rotated(Vector3.UP,t * 2.3) * radius * (0.78 + 0.67 * pow(1.0 - t,4.0))
			point.y = t
			_branch(vine,last,point,0.126 - t * 0.085,bark if j < 4 else green)
			if j % 3 == 2 or (tier >= 5 and j == 7):
				var blade := _piece(vine,leaf,gold if j == 8 else green)
				var axis := (point.slide(Vector3.UP).normalized() + Vector3.UP * 0.68).normalized()
				blade.quaternion = Quaternion(Vector3.UP,axis)
				blade.position = point + axis * 0.16
				blade.scale.z = 0.45
			last = point

func _animate(t: float) -> void:
	var height := (0.72 + tier * 0.18) * (0.65 if small else 1.0)
	for i in pieces.size():
		var part := pieces[i]
		var delay := 0.065 * (i % 3)
		var rise := smoothstep(delay,delay + (0.27 if kind == "nature" else 0.14),t)
		var fade := 1.0 - smoothstep(0.56 + delay,1.0,t)
		var h := height * (1.0 + 0.24 * sin(i * 2.4)) * rise * fade
		if kind == "nature":
			part.rotation.y = TAU * i / pieces.size() + 0.88 * rise
			part.scale.y = maxf(h,0.001)
			part.position.y = -0.16 * (1.0 - rise * fade)
		else:
			var width := (0.65 + tier * 0.085) * rise * fade
			part.scale = Vector3(maxf(width,0.001),maxf(h,0.001),maxf(width,0.001))
			part.position.y = h * (0.50 if kind == "fire" else 0.34)
		part.visible = h > 0.015
	if ring:
		var wave := smoothstep(0.0,0.5,t)
		ring.scale = Vector3.ONE * radius * (0.46 + 1.14 * wave)
		ring.position.y = 0.04
		if kind == "fire":
			ring.scale.y *= maxf(0.01,1.0 - wave)
			ring.visible = t < 0.47
		else:
			ring.scale *= maxf(0.01,1.0 - smoothstep(0.65,1.0,t))

