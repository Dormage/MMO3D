extends MultiMeshInstance3D
## Cosmetic aftermath of Winter's Maw. Independent of the damage disc and
## recovery so ice can fall and thaw after the boss has moved away.
const LIMIT := 64
var surfaces: Array
var branches: PackedVector3Array
var sockets := PackedVector3Array()
var winter := Vector4.ZERO

func _init() -> void:
	add_to_group("winter_surfaces")
	add_to_group("particle_emitters")

func _ready() -> void:
	set_process(false)
	top_level = true
	global_transform = Transform3D.IDENTITY
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var ice := CylinderMesh.new()
	ice.top_radius = .105
	ice.bottom_radius = .004
	ice.height = 1.
	ice.radial_segments = 5
	ice.rings = 0
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color("b9f4ff")
	mat.emission_enabled = true
	mat.emission = Color("5fd5ff")
	mat.roughness = .15
	ice.material = mat
	multimesh = MultiMesh.new()
	multimesh.mesh = ice
	multimesh.transform_format = MultiMesh.TRANSFORM_3D
	multimesh.instance_count = LIMIT
	multimesh.visible_instance_count = 0

func freeze_at(center: Vector3, reach: float) -> void:
	var radius := reach*1.55
	winter = Vector4(center.x,center.z,radius,0.)
	sockets.clear()
	var cells := {}
	for tip in branches:
		var delta := tip-center
		if delta.y < 2. or delta.y > 8. or delta.x*delta.x+delta.z*delta.z > radius*radius*.78:
			continue
		var cell := Vector3i((tip*1.45).floor())
		if cells.has(cell):
			continue
		cells[cell] = true
		sockets.append(tip)
		if sockets.size() == LIMIT:
			break
	set_process(true)
	_process(0.)

func _process(delta: float) -> void:
	winter.w += delta
	if winter.w >= 4.3:
		set_process(false)
		winter = Vector4.ZERO
	for mat: ShaderMaterial in surfaces:
		mat.set_shader_parameter("winter",winter)
	var count := 0
	for i in sockets.size():
		var p := sockets[i]
		var delay := fposmod(i*.618034,1.)
		var t := winter.w-.43-.24*delay
		var fall := maxf(0.,t-.34-.52*delay)
		var length := (.42+.77*delay)*smoothstep(0.,.29,t)*(1.-smoothstep(.46,.79,fall))
		if length < .01:
			continue
		p.y -= length*.5+10.*fall*fall
		var basis := Basis(Vector3.FORWARD,.07*sin(i)+fall*sin(4.7*i))
		multimesh.set_instance_transform(count,Transform3D(basis.scaled_local(Vector3(1,length,1)),p))
		count += 1
	multimesh.visible_instance_count = count

func _exit_tree() -> void:
	for mat: ShaderMaterial in surfaces:
		mat.set_shader_parameter("winter",Vector4.ZERO)
