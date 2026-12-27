extends RefCounted

const COLORS := [
	Color("#b3b3b3"), Color("#4dd94d"), Color("#4d99ff"),
	Color("#bf40ff"), Color("#ffb82e"), Color("#ff2626")
]

# The extra length is visual only. It never changes the weapon's measured tip.
const REACH := [0.0, 0.045, 0.11, 0.50, 1.12, 1.72]
# A bow projects from both ends. Leave clearance between the lower limb and floor.
const BOW_REACH := [0.0, 0.045, 0.11, 0.22, 0.37, 0.53]


static func _surface(tier: int, armor: bool) -> ShaderMaterial:
	var shine := ShaderMaterial.new()
	shine.shader = preload("res://shaders/weapon_aura.gdshader")
	shine.set_shader_parameter("tint", COLORS[tier - 1])
	shine.set_shader_parameter("tier", float(tier))
	shine.set_shader_parameter("armor", armor)
	return shine


# The loadout assigns a stable model name to each immutable weapon or shield.
# Share only local-space geometry. Particles and transforms belong to the wearer.
static var _profiles := {}


static func apply(model: Node3D, tier: int) -> void:
	if tier <= 1:
		return
	var shield := model.name.begins_with("shield")
	var shine := _surface(tier, shield)
	var parts := model.find_children("*", "MeshInstance3D", true, false)
	for part: MeshInstance3D in parts:
		part.material_overlay = shine
	if not _profiles.has(model.name):
		var vertices := PackedVector3Array()
		for part: MeshInstance3D in parts:
			var relative := model.global_transform.affine_inverse() * part.global_transform
			for i in part.mesh.get_surface_count():
				vertices.append_array(relative * part.mesh.surface_get_arrays(i)[Mesh.ARRAY_VERTEX])
		if vertices.is_empty():
			return
		_profiles[model.name] = {"points": _rim(vertices)} if shield else _blade(vertices)
	var profile: Dictionary = _profiles[model.name]
	var points: PackedVector3Array = profile.points
	if shield:
		if model.name in ["shield_round", "shield_aspis"]:
			_orbit(model, tier, Vector2(points[0].x, points[0].y).length())
		else:
			_instances(model, "Ward", _spark_mesh(tier, 0.18 + tier * 0.043, points.size()), points)
	else:
		_filaments(model, tier, profile.high, profile.low)
		if tier >= 4:
			# Packed arrays are shared by all tiers of this model. Sample the
			# luminous tip only for this wearer, leaving the cached steel alone.
			points = points.duplicate()
			var ends: PackedVector3Array = model.get_meta("aura_ends")
			for i in ends.size():
				var base: Vector3 = profile.high if i == 0 else profile.low
				for j in 12:
					points.append(base.lerp(ends[i], (j+1) / 12.0))
	if tier >= 4:
		sparks(model, points, tier, (tier - 3) * (4 if shield else 9))


static func _blade(vertices: PackedVector3Array) -> Dictionary:
	var high := vertices[0]
	var low := vertices[0]
	var occupied := {}
	for point in vertices:
		if point.y > high.y:
			high = point
		if point.y < low.y:
			low = point
		if point.length() > 0.18:
			occupied[Vector3i((point / 0.085).floor())] = point
	return {"high": high, "low": low, "points": PackedVector3Array(occupied.values())}


# March around the shield in equal steps so an aspis, kite and tower shield
# each carry their own outline without bunching light at the corners.
static func _rim(vertices: PackedVector3Array) -> PackedVector3Array:
	var xy := PackedVector2Array()
	for v in vertices:
		xy.append(Vector2(v.x, v.y))
	var perimeter := Curve2D.new()
	for p in Geometry2D.convex_hull(xy):
		perimeter.add_point(p)
	perimeter.bake_interval = 0.035
	var points := PackedVector3Array()
	for i in 64:
		var p := perimeter.sample_baked(i * perimeter.get_baked_length() / 64.0)
		p += p.normalized() * 0.016
		points.append(Vector3(p.x, p.y, -0.06))
	return points


# A single disc in the plane of the shield follows the wrist through a bash.
# The rotating outer band remains visible from behind the shield as well.
static func _orbit(model: Node3D, tier: int, radius: float) -> void:
	var ward := MeshInstance3D.new()
	ward.name = "Ward"
	ward.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var ring := QuadMesh.new()
	ring.size = Vector2.ONE * radius * (2.84 + 0.10 * tier)
	var material := ShaderMaterial.new()
	material.shader = preload("res://shaders/shield_ward.gdshader")
	material.set_shader_parameter("tint", COLORS[tier - 1])
	material.set_shader_parameter("tier", float(tier))
	ring.material = material
	ward.mesh = ring
	ward.position.z = -0.085
	model.add_child(ward)


static func _instances(model: Node3D, label: String, mesh: Mesh, points: PackedVector3Array) -> MultiMeshInstance3D:
	var glow := MultiMeshInstance3D.new()
	glow.name = label
	glow.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var cloud := MultiMesh.new()
	cloud.transform_format = MultiMesh.TRANSFORM_3D
	cloud.mesh = mesh
	cloud.instance_count = points.size()
	for i in points.size():
		cloud.set_instance_transform(i, Transform3D(Basis.IDENTITY, points[i]))
	glow.multimesh = cloud
	model.add_child(glow)
	return glow


static func _filaments(model: Node3D, tier: int, high: Vector3, low: Vector3) -> void:
	var bow := low.y < -0.6
	var extension: float = BOW_REACH[tier - 1] * high.y if bow else REACH[tier - 1]
	if not bow:
		# Short blades grow into full light swords. Polearms already have a
		# long silhouette, so cap the total length in model space.
		extension *= clampf((2.83 - high.y) / REACH[-1], 0.0, 1.0) if tier >= 4 else minf(high.y, 1.0)
	var start := low.y - extension if bow else 0.09
	var tip := high.y + extension
	var material := ShaderMaterial.new()
	material.shader = preload("res://shaders/gear_filament.gdshader")
	material.set_shader_parameter("tier", float(tier))
	material.set_shader_parameter("tint", COLORS[tier - 1])
	material.set_shader_parameter("bow", bow)
	var curve := high.z * (1.0 + extension / high.y)
	material.set_shader_parameter("steel_curve", high.z)
	material.set_shader_parameter("curve", curve)
	var ends := PackedVector3Array([Vector3(0, tip, curve)])
	if bow:
		ends.append(Vector3(0, start, curve))
	model.set_meta("aura_ends", ends)
	material.set_shader_parameter("start", start)
	material.set_shader_parameter("tip", tip)
	material.set_shader_parameter("extension", extension)
	var strip := PlaneMesh.new()
	strip.subdivide_depth = 64 if tier >= 4 else 16
	strip.material = material
	var strands := PackedVector3Array([Vector3.ZERO])
	if tier >= 4:
		strands.append(Vector3.ZERO)
	if tier >= 5:
		strands.append(Vector3.ZERO)
	var aura := _instances(model, "Filaments", strip, strands)
	aura.custom_aabb = AABB(Vector3(0, start, 0), Vector3(0, tip-start, 0)).expand(ends[0]).grow(0.52)


static func _spark_mesh(tier: int, size: float, rim_count := 0) -> QuadMesh:
	var material := ShaderMaterial.new()
	material.shader = preload("res://shaders/gear_sparks.gdshader")
	material.set_shader_parameter("tint", COLORS[tier - 1])
	material.set_shader_parameter("tier", float(tier))
	material.set_shader_parameter("rim", rim_count > 0)
	material.set_shader_parameter("count", float(maxi(1, rim_count)))
	var quad := QuadMesh.new()
	quad.size = Vector2.ONE * size
	quad.material = material
	return quad


static func sparks(model: Node3D, points: PackedVector3Array, tier: int, amount: int) -> CPUParticles3D:
	var dust := CPUParticles3D.new()
	dust.name = "Stardust"
	dust.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	dust.amount = amount
	dust.lifetime = 0.48 + 0.14 * (tier - 4)
	dust.local_coords = false
	dust.emission_shape = CPUParticles3D.EMISSION_SHAPE_POINTS
	dust.emission_points = points
	dust.spread = 180.0
	dust.gravity = Vector3.UP * 0.8
	dust.initial_velocity_min = 0.12
	dust.initial_velocity_max = 0.58
	dust.scale_amount_min = 0.45
	dust.scale_amount_max = 1.2
	var fade := Gradient.new()
	fade.colors = PackedColorArray([Color.TRANSPARENT, Color.WHITE, Color.WHITE, Color.TRANSPARENT])
	fade.offsets = PackedFloat32Array([0.0, 0.07, 0.39, 1.0])
	dust.color_ramp = fade
	dust.mesh = _spark_mesh(tier, 0.14 + 0.066 * (tier - 4))
	model.add_child(dust)
	return dust


static func armor(part: MeshInstance3D, tier: int, helmet: bool) -> void:
	if tier <= 1:
		return
	part.material_overlay = _surface(tier, true)
	if tier < 4:
		return
	var bounds := part.mesh.get_aabb()
	var lights := PackedVector3Array()
	var radius := bounds.size.x * 0.52
	for i in 12:
		var azimuth := TAU * i / 12.0
		var point := Vector3(cos(azimuth), 0.0, sin(azimuth)) * radius
		point.y = bounds.end.y * (0.54 if helmet else 0.43)
		lights.append(point)
	_instances(part, "Aureole", _mote(COLORS[tier-1], false, 0.21 + 0.05*tier, 0.075 * (tier-3)), lights)
	if tier >= 5:
		sparks(part, lights, tier, 3 if helmet else 2)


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
