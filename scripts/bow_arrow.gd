extends Node3D
## Visual flight only. The combat clock supplies progress and owns the hit.
const GREAT := "gbow_confident_shot"
const RECURVE := "rbow_silencing_arrow"
const SKILLS := [GREAT,RECURVE]
var start: Vector3
var action: String
var tier: int
var tint: Color
var trail := ImmediateMesh.new()
var paint := StandardMaterial3D.new()
var released := false

static func release_phase(id: String) -> float:
	return 0.61 if id == GREAT else 0.49

static func contact(enemy: Node3D, player: Node3D) -> Vector3:
	var center: Vector3 = enemy.global_position + Vector3.UP*enemy.model_height*0.52
	return center + center.direction_to(player.global_position+Vector3.UP)*enemy.body_radius*0.84

func _material(color: Color) -> StandardMaterial3D:
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.albedo_color = color
	return mat

func _part(mesh: Mesh, mat: Material) -> MeshInstance3D:
	var part := MeshInstance3D.new()
	part.mesh = mesh
	part.material_override = mat
	part.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(part)
	return part

func setup(id: String, rank: int) -> void:
	action = id
	tier = rank
	tint = Color("ffbf30") if id == GREAT else (Color("bd68ff") if id == RECURVE else Color("fff3cf"))
	var accent := _material(tint)
	var shaft := CylinderMesh.new()
	shaft.radial_segments = 8
	shaft.top_radius = 0.024
	shaft.bottom_radius = 0.024
	shaft.height = 0.83
	_part(shaft,_material(Color("874823"))).position.y = -0.54
	var head := CylinderMesh.new()
	head.radial_segments = 4
	head.top_radius = 0.0
	head.bottom_radius = 0.095 if id in SKILLS else 0.073
	head.height = 0.22
	_part(head,accent).position.y = -0.11
	for i in 3:
		var feather := PrismMesh.new()
		feather.size = Vector3(0.13,0.22,0.022)
		var vane := _part(feather,accent)
		vane.rotation.y = TAU*i/3
		vane.position = vane.basis.x*0.042 - Vector3.UP*0.85
	paint.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	paint.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	paint.vertex_color_use_as_albedo = true
	paint.cull_mode = BaseMaterial3D.CULL_DISABLED
	var ribbon := _part(trail,paint)
	ribbon.top_level = true
	ribbon.global_transform = Transform3D.IDENTITY
	visible = false

func _path(end: Vector3, t: float) -> Vector3:
	var h := minf(0.65,start.distance_to(end)*0.07)
	if action == RECURVE:
		h *= 0.35
	return start.lerp(end,t) + Vector3.UP * (4.0*h*t*(1.0-t))

func advance(player: Node3D, enemy: Node3D, t: float) -> void:
	var end := contact(enemy,player)
	if not released:
		var grip: Vector3 = player._bow_holder.global_position
		start = grip + grip.direction_to(end)*minf(0.42,grip.distance_to(end)*0.25)
		released = t > 0.0
	visible = t > -0.48
	global_position = _path(end,maxf(t,0.0))
	var direction := global_position.direction_to(_path(end,maxf(t,0.0)+0.01))
	if direction.is_zero_approx():
		return
	quaternion = Quaternion(Vector3.UP,direction)
	if not released:
		return
	var camera := get_viewport().get_camera_3d()
	if not camera:
		return
	var side := direction.cross(camera.global_basis.z).normalized()
	var back := Vector3.UP * 0.84
	var extent := minf(t,1.35/maxf(0.1,start.distance_to(end)))
	trail.clear_surfaces()
	for layer in (2 if action in SKILLS else 1):
		trail.surface_begin(Mesh.PRIMITIVE_TRIANGLE_STRIP,paint)
		for i in 10:
			var u := i/9.0
			var center := _path(end,t - extent*(1.0-u)) - basis*back
			var width := 0.029 if layer == 0 else 0.066+tier*0.012
			trail.surface_set_color(Color(Color.WHITE if layer == 0 else tint,u*(0.95 if layer == 0 else 0.54)))
			trail.surface_add_vertex(center-side*width*u)
			trail.surface_add_vertex(center+side*width*u)
		trail.surface_end()

