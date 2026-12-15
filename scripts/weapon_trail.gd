extends Node3D
## Sample after the skeleton modifiers have aligned both hands. The latest
## point is the actual weapon tip, including off-axis heads such as the scythe.
var _local_tip := Vector3.ZERO
var _last_frame := -1
var _white: StandardMaterial3D

const MAX_AGE := 0.13
const MAX_POINTS := 18

var _holder: Node3D
var _tip_len := 0.9
var _tint := Color(1.0, 0.68, 0.22)
var _active := false
var _progress := 0.0
var _strength := 1.0
var _arc_base := PackedVector3Array()
var _arc_tip := PackedVector3Array()
var _anchor: Node3D
var _style := "slash"
var _points: Array[Dictionary] = []
var _mesh := ImmediateMesh.new()
var _mi := MeshInstance3D.new()
var _mat: StandardMaterial3D
var _clock := 0.0


func _ready() -> void:
	process_priority = 1001
	_mi.mesh = _mesh
	_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_mi.top_level = true
	_mi.visible = false
	_mat = StandardMaterial3D.new()
	_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_mat.vertex_color_use_as_albedo = true
	_mat.albedo_color = Color(1, 1, 1, 1)
	_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	_mat.no_depth_test = false
	_mat.disable_receive_shadows = true
	_white = _mat.duplicate()
	_white.blend_mode = BaseMaterial3D.BLEND_MODE_MIX
	add_child(_mi)


func setup(holder: Node3D, tip_len: float, tint: Color = Color(1.0, 0.56, 0.10)) -> void:
	_holder = holder
	_tip_len = tip_len
	_local_tip = Vector3.UP * tip_len
	_tint = tint
	_active = false
	_points.clear()
	_arc_base.clear()
	_arc_tip.clear()
	_mi.visible = false
	_mesh.clear_surfaces()


func set_tip(tip_len: float, tint: Color = Color(1.0, 0.56, 0.10)) -> void:
	_tip_len = tip_len
	_local_tip = Vector3.UP * tip_len
	_tint = tint


## Arrays are weapon-tip positions in ModelPivot local space.
func set_arc(base: PackedVector3Array, tip: PackedVector3Array, anchor: Node3D) -> void:
	_arc_base = base
	_arc_tip = tip
	_anchor = anchor


func set_anchor(anchor: Node3D) -> void:
	_anchor = anchor


func set_style(style: String) -> void:
	_style = style


func set_active(on: bool) -> void:
	_active = on
	_points.clear()
	_progress = 0.0
	_mi.visible = false
	_mesh.clear_surfaces()


func set_progress(p: float) -> void:
	_progress = clampf(p, 0.0, 1.0)


func _process(delta: float) -> void:
	if not _active or _holder == null or not _holder.is_visible_in_tree():
		if _mi.visible:
			_mi.visible = false
			_mesh.clear_surfaces()
		return
	if _style == "cast":
		_draw_cast()


func measure_tip(model: Node3D) -> void:
	var longest := 0.0
	for part: MeshInstance3D in model.find_children("*","MeshInstance3D",true,false):
		if not part.mesh is ArrayMesh:
			continue
		var relative := _holder.global_transform.affine_inverse() * part.global_transform
		for surface in part.mesh.get_surface_count():
			for vertex: Vector3 in part.mesh.surface_get_arrays(surface)[Mesh.ARRAY_VERTEX]:
				var point := relative * vertex
				if point.y > 0.0 and point.length_squared() > longest:
					longest = point.length_squared()
					_local_tip = point


func sample_swing(progress: float, delta: float) -> void:
	if not _active or not _holder.is_visible_in_tree() or _last_frame == Engine.get_process_frames():
		return
	_last_frame = Engine.get_process_frames()
	_clock += delta
	var tip := _holder.global_transform * _local_tip
	if progress < 0.15 or progress > 0.88:
		_points.clear()
		_mi.visible = false
		return
	_points.append({"pose":_holder.global_transform.orthonormalized(),"time":_clock})
	while _points.size() > MAX_POINTS or (_points.size() > 2 and _clock - _points[1].time > MAX_AGE):
		_points.pop_front()
	var camera := get_viewport().get_camera_3d()
	if camera == null or _points.size() < 2:
		return
	# Interpolate rotation around the palm first. A straight chord between
	# widely spaced frames would cut through the character on a fast turn.
	var path := PackedVector3Array()
	for i in range(1,_points.size()):
		var a: Transform3D = _points[i-1].pose
		var b: Transform3D = _points[i].pose
		var steps := clampi(ceili(a.basis.get_rotation_quaternion().angle_to(b.basis.get_rotation_quaternion()) / 0.25),1,8)
		for j in steps:
			path.append(a.interpolate_with(b,float(j)/steps) * _local_tip)
	path.append(tip)
	# Cut corners at wrist reversals, keeping both endpoints fixed.
	for pass_index in 2:
		var smooth := PackedVector3Array([path[0]])
		for i in range(1,path.size()):
			smooth.append(path[i-1].lerp(path[i],0.25))
			smooth.append(path[i-1].lerp(path[i],0.75))
		smooth.append(tip)
		path = smooth
	var length := 0.0
	for i in range(1,path.size()):
		length += path[i-1].distance_to(path[i])
	var strength := smoothstep(0.19,0.68,length) * smoothstep(0.15,0.31,progress) * (1.0-smoothstep(0.70,0.88,progress))
	_mi.visible = strength > 0.01
	if not _mi.visible:
		return
	var width := clampf(camera.global_position.distance_to(tip)*0.0019,0.021,0.05)
	_mesh.clear_surfaces()
	_mesh.surface_begin(Mesh.PRIMITIVE_TRIANGLES,_white)
	var view := camera.global_basis.z
	var side := camera.global_basis.x
	var previous := Vector3.ZERO
	var distance := 0.0
	for i in path.size():
		var tangent := path[mini(i+1,path.size()-1)] - path[maxi(i-1,0)]
		var normal := view.cross(tangent).normalized()
		if not normal.is_zero_approx():
			side = normal if side.dot(normal) >= 0 else -normal
		if i > 0:
			var segment := path[i].distance_to(path[i-1])
			var u := clampf(1.0-distance/maxf(length,0.01),0.0,1.0)
			distance += segment
			var v := clampf(1.0-distance/maxf(length,0.01),0.0,1.0)
			_strip(path[i-1],path[i],previous,side,u,v,width*2.7,0.0,_tint,0.22*strength)
			_strip(path[i-1],path[i],previous,side,u,v,width,0.0,Color.WHITE,strength)
			_strip(path[i-1],path[i],previous,side,u,v,width*0.42,width*3.4,Color.WHITE,0.64*strength)
		previous = side
	_mesh.surface_end()


func _strip(a: Vector3,b: Vector3,na: Vector3,nb: Vector3,u: float,v: float,width: float,offset: float,color: Color,opacity: float) -> void:
	var wa := width * (1.0-u)
	var wb := width * (1.0-v)
	a += na * offset * sin(PI*u)
	b += nb * offset * sin(PI*v)
	_mesh.surface_set_color(Color(color,opacity*sqrt(1.0-u)))
	_mesh.surface_add_vertex(a-na*wa)
	_mesh.surface_add_vertex(a+na*wa)
	_mesh.surface_set_color(Color(color,opacity*sqrt(1.0-v)))
	_mesh.surface_add_vertex(b+nb*wb)
	_mesh.surface_add_vertex(b+nb*wb)
	_mesh.surface_add_vertex(b-nb*wb)
	_mesh.surface_set_color(Color(color,opacity*sqrt(1.0-u)))
	_mesh.surface_add_vertex(a-na*wa)


func _draw_cast() -> void:
	var release := smoothstep(0.51, 0.77, _progress)
	_strength = smoothstep(0.07, 0.42, _progress) * (1.0 - release)
	if _strength < 0.01:
		_mi.visible = false
		return
	var tip := _holder.global_position + _holder.global_basis.y * _tip_len
	var frame := _anchor.global_basis.orthonormalized()
	var center := tip + frame.z * release * 0.35
	var radius := 0.07 + _strength * 0.14 + release * 0.43
	_mi.visible = true
	_mesh.clear_surfaces()
	_mesh.surface_begin(Mesh.PRIMITIVE_TRIANGLES, _mat)
	for i in 48:
		var a := TAU * i / 48.0 + _progress * 5.0
		var b := a + TAU / 48.0
		var start := frame.x * cos(a) + frame.y * sin(a)
		var end := frame.x * cos(b) + frame.y * sin(b)
		var width := 0.042 if i % 6 == 0 else 0.013
		_seg(center + start * (radius - width), center + start * radius,
				center + end * radius, center + end * (radius - width), 1.5)
	_mesh.surface_end()


func _v(p: Vector3, alpha: float) -> void:
	_mesh.surface_set_color(Color(_tint.r, _tint.g, _tint.b, alpha * _strength))
	_mesh.surface_add_vertex(p)

func _seg(b0: Vector3, t0: Vector3, t1: Vector3, b1: Vector3, fade: float) -> void:
	_v(b0, fade * 0.10)
	_v(t0, fade * 0.62)
	_v(t1, fade * 0.62)
	_v(b0, fade * 0.10)
	_v(t1, fade * 0.62)
	_v(b1, fade * 0.10)
