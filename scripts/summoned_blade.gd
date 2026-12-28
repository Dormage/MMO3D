extends Node3D
## A sword conjured for one attack. The owner calls pose() every sample; the
## blade grows out of the hilt as `form` rises and dissolves with `melt`.
## Y runs along the blade, X towards the cutting edge.
const LENGTH := 2.05
var ink := ShaderMaterial.new()
var trail := preload("res://scripts/swing_trail.gd").new()
var body := MeshInstance3D.new()

func setup(tone: Color, edge: Color) -> void:
	ink.shader = preload("res://shaders/summoned_blade.gdshader")
	ink.set_shader_parameter("tone",tone)
	ink.set_shader_parameter("edge",edge)
	body.mesh = _forge()
	body.material_override = ink
	body.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(body)
	add_child(trail)
	trail.setup(tone,edge)

## Hilt position, blade direction and cutting direction in the parent's space.
func pose(hilt: Vector3, along: Vector3, cut: Vector3, form: float, melt: float, clock: float, swinging := true) -> void:
	visible = form > .001 and melt < .999
	if not visible:
		trail.cut()
		return
	var y := along.normalized()
	var z := cut.cross(y).normalized()
	body.transform = Transform3D(Basis(y.cross(z),y,z),hilt)
	ink.set_shader_parameter("form",form)
	ink.set_shader_parameter("melt",melt)
	ink.set_shader_parameter("clock",clock)
	if not swinging:
		trail.cut()
	trail.follow(hilt+y*LENGTH*.35,hilt+y*LENGTH*.97,clock,1.-melt)

func tip() -> Vector3:
	return body.transform*Vector3(0,LENGTH,0)

## Barbed blade with a diamond section, thorn guard, wrapped grip and pommel.
## COLOR.r marks the hilt, COLOR.g brightens towards the edges.
static func _forge() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	st.set_smooth_group(-1)
	# A blade has to read from the game camera, so it is broad for its length.
	# Height, back edge, cutting edge, half thickness.
	var rows := [[.16,-.12,.13,.06],[.34,-.13,.23,.06],[.42,-.15,.15,.058],[.74,-.17,.26,.055],
		[.83,-.18,.16,.052],[1.18,-.17,.28,.046],[1.28,-.165,.18,.042],[1.62,-.08,.26,.03],[2.05,.20,.215,.002]]
	for i in rows.size()-1:
		var a: Array = rows[i]
		var b: Array = rows[i+1]
		for face in [-1.,1.]:
			var back_a := Vector3(a[1],a[0],0)
			var back_b := Vector3(b[1],b[0],0)
			var mid_a := Vector3((a[1]+a[2])*.42,a[0],a[3]*face)
			var mid_b := Vector3((b[1]+b[2])*.42,b[0],b[3]*face)
			var cut_a := Vector3(a[2],a[0],0)
			var cut_b := Vector3(b[2],b[0],0)
			_quad(st,back_a,back_b,mid_b,mid_a,Vector2(1,.15))
			_quad(st,cut_a,cut_b,mid_b,mid_a,Vector2(1,.15))
	# Guard thorns, grip and pommel.
	for side in [-1.,1.]:
		_spike(st,Vector3(0,.13,0),Vector3(.46*side,.32 if side > 0 else .02,0),.075)
		_spike(st,Vector3(.12*side,.15,0),Vector3(.24*side,-.05,0),.03)
	_spike(st,Vector3(0,.16,0),Vector3(0,-.30,0),.045)
	_spike(st,Vector3(0,-.20,0),Vector3(0,-.38,0),.085)
	st.generate_normals()
	return st.commit()

static func _quad(st: SurfaceTool, a: Vector3, b: Vector3, c: Vector3, d: Vector3, glow: Vector2) -> void:
	for row in [[a,glow.x],[b,glow.x],[c,glow.y],[a,glow.x],[c,glow.y],[d,glow.y]]:
		st.set_color(Color(0,row[1],0))
		st.set_uv(Vector2(row[0].x,row[0].y/LENGTH))
		st.add_vertex(row[0])

static func _spike(st: SurfaceTool, a: Vector3, b: Vector3, width: float) -> void:
	var y := (b-a).normalized()
	var x := y.cross(Vector3.BACK).normalized()
	var z := x.cross(y)
	for i in 5:
		var u := (x*cos(i*TAU/5.)+z*sin(i*TAU/5.))*width
		var v := (x*cos((i+1)*TAU/5.)+z*sin((i+1)*TAU/5.))*width
		var ring := a.lerp(b,.3)
		for point in [a+u*.5,ring+v,ring+u,a+u*.5,a+v*.5,ring+v,ring+u,ring+v,b]:
			st.set_color(Color(1,.25,0))
			st.set_uv(Vector2(point.x,point.y/LENGTH))
			st.add_vertex(point)
