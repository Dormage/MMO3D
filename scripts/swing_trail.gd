extends MeshInstance3D
## Ribbon left by a fast edge. Call follow() every sample with both ends of the
## edge in the parent's space, and cut() whenever the motion is not a swing.
const LIFE := .13
var ribbon := ImmediateMesh.new()
var history: Array[Array] = [] # [clock, near end, far end]

func setup(tone: Color, edge: Color) -> void:
	mesh = ribbon
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/summoned_trail.gdshader")
	mat.set_shader_parameter("tone",tone)
	mat.set_shader_parameter("edge",edge)
	material_override = mat

func cut() -> void:
	history.clear()
	ribbon.clear_surfaces()

func follow(near: Vector3, far: Vector3, clock: float, power := 1.) -> void:
	# A rewind or a long gap means a different swing.
	if not history.is_empty() and (clock < history[-1][0] or clock-history[-1][0] > .1):
		history.clear()
	history.append([clock,near,far])
	while history[0][0] < clock-LIFE:
		history.pop_front()
	ribbon.clear_surfaces()
	if history.size() < 2 or history[0][2].distance_to(history[-1][2]) < .25:
		return
	ribbon.surface_begin(Mesh.PRIMITIVE_TRIANGLE_STRIP)
	for row in history:
		for side in 2:
			ribbon.surface_set_color(Color(1,1,1,power))
			ribbon.surface_set_uv(Vector2(1.-(clock-row[0])/LIFE,side))
			ribbon.surface_add_vertex(row[1+side])
	ribbon.surface_end()
