extends SkeletonModifier3D
## Presentation only. Never move the capsule, path or combat origin.
var actor: Node
var wings: MeshInstance3D
var age := 0.
var glide := 0.

func _process_modification_with_delta(delta: float) -> void:
	var sk := get_skeleton()
	age += delta
	var idle: bool = actor._current_clip == "Idle"
	var moving: bool = actor._walk_latch > 0. and idle
	glide = lerpf(glide,float(moving),1.-exp(-7.*delta))
	var lift := smoothstep(.08,.84,age) if not actor.defeated else 0.
	var up := sk.global_basis.inverse()*Vector3.UP
	var right: Vector3 = (sk.global_basis.inverse()*actor._pivot.global_basis.x).normalized()
	var hips := sk.find_bone("Hips")
	var pose := sk.get_bone_global_pose(hips)
	pose.origin += up*lift*(.45-.078*cos(wings._time*2.45)+.06*glide)
	pose.basis = Basis(right,glide*.30*lift)*pose.basis
	sk.set_bone_global_pose(hips,pose)
	if idle:
		for side in ["Left","Right"]:
			var knee := sk.find_bone(side+"Leg")
			var leg := sk.get_bone_global_pose(knee)
			leg.basis = Basis(right,lift*(.29+glide*.27))*leg.basis
			sk.set_bone_global_pose(knee,leg)

# Keep the seal under the flight modifier for cleanup and inherited visibility,
# but outside the animated skeleton transform. HUD portraits have no terrain.
var seal: MeshInstance3D
var last_feet := Vector3.INF
var normal := Vector3.UP
var ground_offset := 0.0

func _ready() -> void:
	if actor.get_viewport() is SubViewport and actor.preview_only:
		set_physics_process(false)
		return
	# The network client updates both local and remote actors at priority 1.
	# Sample the floor after that move, even when our skeleton is earlier in the tree.
	process_physics_priority = 2
	seal = MeshInstance3D.new()
	seal.name = "FlightSeal"
	seal.top_level = true
	seal.visible = false
	seal.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var disc := PlaneMesh.new()
	disc.size = Vector2(2.64,2.64)
	seal.mesh = disc
	var magic := ShaderMaterial.new()
	magic.shader = preload("res://shaders/teleport_circle.gdshader")
	magic.set_shader_parameter("flight",true)
	magic.render_priority = -1
	seal.material_override = magic
	wings.circle = magic
	add_child(seal)

func _physics_process(_delta: float) -> void:
	seal.visible = actor.is_visible_in_tree() and not actor.defeated and not actor.has_meta("veiled") and age > .07
	if not seal.is_visible_in_tree():
		return
	var feet: Vector3 = actor.global_position
	if last_feet.distance_squared_to(feet) > .0025:
		last_feet = feet
		var ray := PhysicsRayQueryParameters3D.create(feet+Vector3.UP*.55,feet-Vector3.UP*1.5,1)
		var floor_hit: Dictionary = actor.get_world_3d().direct_space_state.intersect_ray(ray)
		normal = floor_hit.get("normal",Vector3.UP)
		if normal.y < .55:
			normal = Vector3.UP
		ground_offset = floor_hit.get("position",feet).y - feet.y
	var radius := smoothstep(.06,.68,age)
	var basis := Basis(Quaternion(Vector3.UP,normal)).scaled(Vector3.ONE*maxf(radius,.01))
	seal.global_transform = Transform3D(basis,feet+Vector3.UP*ground_offset+normal*.037)
