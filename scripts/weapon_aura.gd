extends RefCounted

const COLORS := [
	Color("#b3b3b3"), Color("#4dd94d"), Color("#4d99ff"),
	Color("#bf40ff"), Color("#ffb82e"), Color("#ff2626")
]


static func apply(model: Node3D, tier: int) -> void:
	if tier == 1:
		return
	var color: Color = COLORS[tier - 1]
	var shine := ShaderMaterial.new()
	shine.shader = preload("res://shaders/weapon_aura.gdshader")
	shine.set_shader_parameter("tint", color)
	shine.set_shader_parameter("tier", float(tier))
	var points := PackedVector3Array()
	var occupied := {}
	for mesh: MeshInstance3D in model.find_children("*", "MeshInstance3D", true, false):
		mesh.material_overlay = shine
		if tier < 3:
			continue
		var relative := model.global_transform.affine_inverse() * mesh.global_transform
		for vertex in mesh.mesh.get_faces():
			var pos: Vector3 = relative * vertex
			if pos.length() < 0.16:
				continue
			var cell := Vector3i((pos / 0.095).floor())
			if not occupied.has(cell):
				occupied[cell] = true
				points.append(pos)
	if points.is_empty():
		return
	var halo := MultiMeshInstance3D.new()
	halo.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var cloud := MultiMesh.new()
	cloud.transform_format = MultiMesh.TRANSFORM_3D
	cloud.mesh = _mote(color, false, 0.18 + tier * 0.055, 0.044 * (tier - 2))
	cloud.instance_count = points.size()
	for i in points.size():
		cloud.set_instance_transform(i, Transform3D(Basis.IDENTITY, points[i]))
	halo.multimesh = cloud
	model.add_child(halo)
	if tier >= 4:
		_embers(model, points, color, tier)
	if tier >= 5 and not model.name.begins_with("shield"):
		var bounds := AABB(points[0], Vector3.ZERO)
		for point in points:
			bounds = bounds.expand(point)
		var start := bounds.position.y if bounds.position.y < -0.6 else 0.12
		for i in range(tier - 4):
			_spiral(model, color, start, bounds.end.y, PI * i)


static func _spiral(model: Node3D, color: Color, start: float, end: float, phase: float) -> void:
	var strand := MeshInstance3D.new()
	var strip := PlaneMesh.new()
	strip.subdivide_depth = 72
	var shader := ShaderMaterial.new()
	shader.shader = preload("res://shaders/weapon_spiral.gdshader")
	shader.set_shader_parameter("tint", color)
	shader.set_shader_parameter("span", end - start)
	shader.set_shader_parameter("start", start)
	shader.set_shader_parameter("phase", phase)
	shader.set_shader_parameter("radius", 0.082 + (end - start) * 0.032)
	strip.material = shader
	strand.mesh = strip
	strand.custom_aabb = AABB(Vector3(-0.25, start, -0.25), Vector3(0.5, end - start, 0.5))
	strand.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	model.add_child(strand)


static func _mote(color: Color, spark: bool, size: float, intensity: float) -> QuadMesh:
	var material := ShaderMaterial.new()
	material.shader = preload("res://shaders/aura_mote.gdshader")
	material.set_shader_parameter("tint", color)
	material.set_shader_parameter("spark", spark)
	material.set_shader_parameter("intensity", intensity)
	var quad := QuadMesh.new()
	quad.size = Vector2.ONE * size
	quad.material = material
	return quad


static func _embers(model: Node3D, points: PackedVector3Array, color: Color, tier: int) -> void:
	var sparks := CPUParticles3D.new()
	sparks.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	sparks.amount = (tier - 3) * 9
	sparks.lifetime = 0.72
	sparks.local_coords = true
	sparks.emission_shape = CPUParticles3D.EMISSION_SHAPE_POINTS
	sparks.emission_points = points
	sparks.direction = Vector3.UP
	sparks.spread = 85.0
	sparks.gravity = Vector3.UP * 0.52
	sparks.initial_velocity_min = 0.09
	sparks.initial_velocity_max = 0.41
	sparks.scale_amount_min = 0.45
	sparks.scale_amount_max = 1.15
	var fade := Gradient.new()
	fade.colors = PackedColorArray([Color.TRANSPARENT, Color.WHITE, Color.WHITE, Color.TRANSPARENT])
	fade.offsets = PackedFloat32Array([0.0, 0.12, 0.52, 1.0])
	sparks.color_ramp = fade
	sparks.mesh = _mote(color, true, 0.155, 1.0)
	model.add_child(sparks)
