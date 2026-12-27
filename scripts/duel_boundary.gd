extends MeshInstance3D
## The edge of a duel, seen only by the two players in it. The server sends the
## area to them alone and decides who left it.

const SEGMENTS := 180
const HEIGHT := 2.4
const BAND := .45
const GOLD := Color("ffb01f")
const RED := Color("ff2a14")
const SHADER := "shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, shadows_disabled%s;
uniform vec4 tint : source_color;
uniform float strength = 1.;
void fragment() {
	// Below zero is the painted band on the ground, above it the low wall.
	float band = smoothstep(-1., -.75, UV.y);
	float wall = pow(1. - max(UV.y, 0.), 1.4) * (.5 + .15 * sin(UV.x * 6.2832 + TIME * 1.5));
	ALBEDO = tint.rgb;
	ALPHA = UV.y < 0. ? band * .9 * strength : wall * strength;
}"
static var _shaders: Array[Shader] = []
var _shape := []

func _init() -> void:
	top_level = true
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	if _shaders.is_empty():
		for mode: String in ["",", depth_test_disabled"]:
			var shader := Shader.new()
			shader.code = SHADER % mode
			_shaders.append(shader)
	var paint := ShaderMaterial.new()
	paint.shader = _shaders[0]
	# A faint copy keeps the edge readable behind walls and trees.
	var hidden := ShaderMaterial.new()
	hidden.shader = _shaders[1]
	hidden.set_shader_parameter("strength",.3)
	paint.next_pass = hidden
	material_override = paint
	hide()

## `area` is the duelArea of a combat frame, or an empty dictionary.
func present(area: Dictionary) -> void:
	visible = not area.is_empty()
	if not visible:
		_shape = []
		return
	for paint: ShaderMaterial in [material_override,material_override.next_pass]:
		paint.set_shader_parameter("tint",RED if area.leave else GOLD)
	var shape := [area.center,area.radius]
	if shape != _shape:
		_shape = shape
		_build(Vector3(area.center[0],area.center[1],area.center[2])*.001,area.radius*.001)

func _build(center: Vector3, radius: float) -> void:
	global_transform = Transform3D(Basis.IDENTITY,center)
	var space := get_world_3d().direct_space_state
	var query := PhysicsRayQueryParameters3D.new()
	query.collision_mask = 1 # terrain only
	var vertices := PackedVector3Array()
	var uvs := PackedVector2Array()
	var indices := PackedInt32Array()
	var last := 0.0
	for i in SEGMENTS+1:
		var foot := Vector3(radius,0,0).rotated(Vector3.UP,i*TAU/SEGMENTS)
		# Start near the last height so the line follows hills, not rooftops.
		query.from = center+foot+Vector3.UP*(last+4.0)
		query.to = query.from+Vector3.DOWN*30.0
		var hit := space.intersect_ray(query)
		if hit:
			last = hit.position.y-center.y
		foot.y = last+.08
		var inner := foot-foot.slide(Vector3.UP).normalized()*BAND
		vertices.append_array([inner,foot,foot,foot+Vector3.UP*HEIGHT])
		uvs.append_array([Vector2(i,-1),Vector2(i,-.001),Vector2(i,0),Vector2(i,1)])
		if i < SEGMENTS:
			for n: int in [i*4,i*4+2]:
				indices.append_array([n,n+1,n+4,n+4,n+1,n+5])
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = vertices
	arrays[Mesh.ARRAY_TEX_UV] = uvs
	arrays[Mesh.ARRAY_INDEX] = indices
	var strip := ArrayMesh.new()
	strip.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays)
	mesh = strip
