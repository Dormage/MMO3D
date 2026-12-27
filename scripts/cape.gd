extends MeshInstance3D
## Damped hem displacement in character space. All surfaces share the
## deformation, including the embroidery and the gemstone.
var embers: CPUParticles3D
var actor: CharacterBody3D
var pivot: Node3D
var previous_yaw := 0.0
var offset := Vector2.ZERO
var speed := Vector2.ZERO
var phase := 0.0
# The shoulders' own movement inside a swing, in the character's frame.
const HEM := Vector3(0, -0.75, -0.22)
var hem := Vector3.INF
var drift := Vector3.ZERO
var stir := 0.0


func _ready() -> void:
	pivot = find_parent("ModelPivot") as Node3D
	actor = pivot.get_parent() as CharacterBody3D
	previous_yaw = pivot.rotation.y
	extra_cull_margin = 0.7
	var skeleton := get_parent().get_parent() as Skeleton3D
	skeleton.skeleton_updated.connect(_hang_from_shoulders)


func _hang_from_shoulders() -> void:
	# Keep the clasp fixed as the torso leans. Gravity takes over most of
	# the pitch and roll while the cape still follows the character's yaw.
	var joint := get_parent() as BoneAttachment3D
	var up := (joint.global_basis.inverse() * Vector3.UP).normalized()
	var tilt := Quaternion.IDENTITY.slerp(Quaternion(Vector3.UP, up), 0.65)
	var clasp := Vector3(0, 0.121, -0.22)
	transform = Transform3D(Basis(tilt), clasp - tilt * clasp)


func _process(delta: float) -> void:
	if actor.inspection_freeze or delta <= 0.0:
		return
	var turn := angle_difference(previous_yaw, pivot.rotation.y) / delta
	previous_yaw = pivot.rotation.y
	var velocity := pivot.global_basis.inverse() * actor.velocity
	var pace := clampf(Vector2(velocity.x, velocity.z).length() / 4.0, 0.0, 1.0)
	var target := Vector2(clampf(turn * 0.045 - velocity.x * 0.045, -0.31, 0.31),
			clampf(pace * 0.44 - velocity.y * 0.045, 0.0, 0.52))
	_drag(delta)
	pace = maxf(pace, stir)
	var remaining := minf(delta, 0.1)
	while remaining > 0.0:
		var step := minf(remaining, 1.0 / 90.0)
		speed += ((target - offset) * 90.0 - speed * 13.0) * step
		offset += speed * step
		remaining -= step
	phase = fmod(phase + delta * (2.1 + pace * 6.0), TAU)
	var curl := (speed * -0.055).clamp(Vector2(-0.16, -0.12), Vector2(0.16, 0.16))
	if embers:
		# Follow the displaced hem until emission. Each spark then drifts freely.
		embers.position = 0.81 * Vector3(offset.x, 0.64 * offset.length_squared(), -offset.y)
	for i in mesh.get_surface_count():
		var material := mesh.surface_get_material(i) as ShaderMaterial
		material.set_shader_parameter("motion", Vector3(offset.x, offset.y, phase))
		material.set_shader_parameter("curl", curl)


## Cloth has inertia: when a swing throws the shoulders one way, the hem stays
## behind, then catches up and overshoots.
func _drag(delta: float) -> void:
	var joint := get_parent() as Node3D
	var now := pivot.global_transform.affine_inverse() * (joint.global_transform * HEM)
	if hem == Vector3.INF or now.distance_to(hem) > 1.0:
		hem = now
	var pushed := drift.lerp((now - hem) / delta, 1.0 - exp(-delta * 38.0))
	hem = now
	var change := pushed - drift
	drift = pushed
	speed.x = clampf(speed.x - change.x * 1.15, -4.5, 4.5)
	speed.y = clampf(speed.y + change.z * 1.15, -4.5, 4.5)
	offset = offset.clamp(Vector2(-0.42, -0.02), Vector2(0.42, 0.62))
	stir = maxf(stir * exp(-delta * 3.0), clampf(drift.length() * 0.35, 0.0, 0.8))
