extends Node3D
## Sample after the skeleton modifiers have aligned both hands. The latest
## point is the actual weapon tip, including off-axis heads such as the scythe.
var _local_tip := Vector3.ZERO
var _light_tip := Vector3.ZERO
var _weapon: Node3D
var _last_frame := -1
var _white: StandardMaterial3D
var _paint := Color.TRANSPARENT
## The soft glow around the edge. Only the player's own swing pays for it.
var halo := true

const Tuning := preload("res://scripts/combat_tuning.gd")
const MAX_POINTS := 24

var _holder: Node3D
var _tip_len := 0.9
var _tier := 1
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


func setup(holder: Node3D, tip_len: float, tint: Color = Color(1.0, 0.56, 0.10), tier := 1) -> void:
	_tier = tier
	_holder = holder
	_tip_len = tip_len
	_local_tip = Vector3.UP * tip_len
	_weapon = null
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
	_weapon = null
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
	if model.has_meta("aura_ends"):
		_weapon = model
		_light_tip = model.get_meta("aura_ends")[0]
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


## The skill's own colour, or transparent for a plain steel swing.
func set_paint(color: Color) -> void:
	_paint = color


func sample_swing(progress: float, delta: float) -> void:
	if not _active or not _holder.is_visible_in_tree() or _last_frame == Engine.get_process_frames():
		return
	_last_frame = Engine.get_process_frames()
	_clock += delta
	if progress < 0.12 or progress > 0.9:
		_points.clear()
		_mi.visible = false
		return
	# Record the animated tip at each sample. The weapon swells during impact,
	# and the older part of the cut must stay where the light actually passed.
	var outer := _local_tip * Tuning.trail_reach
	if is_instance_valid(_weapon):
		var light := _weapon.transform * _light_tip
		# A hooked blade turns back toward the hand. Its point can be closer
		# than the staff cap even though it leads the cut.
		if _weapon.has_meta("aura_arc") or light.length_squared() > outer.length_squared():
			outer = light
	_points.append({"pose":_holder.global_transform.orthonormalized(), "time":_clock, "tip":outer})
	var lifetime := Tuning.trail_time + 0.016 * maxi(0, _tier - 3)
	while _points.size() > MAX_POINTS or (_points.size() > 2 and _clock - _points[1].time > lifetime):
		_points.pop_front()
	var camera := get_viewport().get_camera_3d()
	if camera == null or _points.size() < 2:
		return
	# Interpolate rotation around the palm first. A straight chord between
	# widely spaced frames would cut through the character on a fast turn.
	# Each row runs from inside the blade to slightly beyond its real tip.
	var inner := _local_tip * Tuning.trail_inner
	var tips := PackedVector3Array()
	var roots := PackedVector3Array()
	for i in range(1,_points.size()):
		var a: Transform3D = _points[i-1].pose
		var b: Transform3D = _points[i].pose
		var steps := clampi(ceili(a.basis.get_rotation_quaternion().angle_to(b.basis.get_rotation_quaternion()) / 0.2),1,8)
		for j in steps:
			var u := float(j)/steps
			var pose := a.interpolate_with(b,u)
			var from_tip: Vector3 = _points[i-1].tip
			tips.append(pose * from_tip.lerp(_points[i].tip,u))
			roots.append(pose * inner)
	var last: Transform3D = _points[-1].pose
	tips.append(last * outer)
	roots.append(last * inner)
	# Round off wrist reversals without moving either end.
	tips = _round(tips)
	roots = _round(roots)
	var length := 0.0
	for i in range(1,tips.size()):
		length += tips[i-1].distance_to(tips[i])
	var skill := _paint.a > 0.0
	var strength := smoothstep(0.19,0.68,length) * smoothstep(0.12,0.27,progress) * (1.0-smoothstep(0.7,0.9,progress))
	_mi.visible = strength > 0.01
	if not _mi.visible:
		return
	var body := _paint if skill else Tuning.trail_steel.lerp(_tint,0.18 + 0.152 * (_tier-1))
	var edge := body.lerp(Color.WHITE,0.55 if skill else 0.85)
	var accent := Color("#8563ff") if _tier == 6 and not skill else body.lightened(0.32)
	var width := clampf(camera.global_position.distance_to(tips[-1])*0.0042,0.045,0.1) * (1.3 if skill else 1.0)
	_mesh.clear_surfaces()
	_mesh.surface_begin(Mesh.PRIMITIVE_TRIANGLES,_white)
	var view := camera.global_basis.z
	var side := camera.global_basis.x
	var previous := Vector3.ZERO
	var distance := 0.0
	# Keep long cuts translucent across the player while retaining a bright edge.
	var fill := lerpf(1.0, 0.55, smoothstep(1.4, 2.6, outer.length()))
	for i in tips.size():
		var tangent := tips[mini(i+1,tips.size()-1)] - tips[maxi(i-1,0)]
		var normal := view.cross(tangent).normalized()
		if not normal.is_zero_approx():
			side = normal if side.dot(normal) >= 0 else -normal
		if i > 0:
			var u := distance/maxf(length,0.01)
			distance += tips[i].distance_to(tips[i-1])
			var v := distance/maxf(length,0.01)
			# u and v are 0 at the oldest point and 1 at the blade.
			var fade_a := pow(u,1.35)*strength
			var fade_b := pow(v,1.35)*strength
			_sheet(roots[i-1],tips[i-1],roots[i],tips[i],body,fade_a*fill,fade_b*fill)
			if halo and Controls.quality != 1:
				_strip(tips[i-1],tips[i],previous,side,1.0-u,1.0-v,width*2.4,0.0,body,0.34*strength)
			if _tier >= 4:
				# A second, finer cut converges with the tip at the leading edge.
				var a := tips[i-1].lerp(roots[i-1],0.46*(1.0-u))
				var b := tips[i].lerp(roots[i],0.46*(1.0-v))
				_strip(a,b,previous,side,1.0-u,1.0-v,width*0.68,0.0,accent,strength)
			_strip(tips[i-1],tips[i],previous,side,1.0-u,1.0-v,width,0.0,edge,strength)
		previous = side
	_mesh.surface_end()


static func _round(path: PackedVector3Array) -> PackedVector3Array:
	if path.size() < 3:
		return path
	var smooth := PackedVector3Array([path[0]])
	for i in range(1,path.size()):
		smooth.append(path[i-1].lerp(path[i],0.25))
		smooth.append(path[i-1].lerp(path[i],0.75))
	smooth.append(path[-1])
	return smooth


## The swept surface: clear at the hand, dense towards the cutting edge.
func _sheet(r0: Vector3,t0: Vector3,r1: Vector3,t1: Vector3,color: Color,a: float,b: float) -> void:
	var m0 := r0.lerp(t0,0.62)
	var m1 := r1.lerp(t1,0.62)
	var row := [[r0,m0,r1,m1,0.0,0.3],[m0,t0,m1,t1,0.3,0.72]]
	for part: Array in row:
		var near_a := Color(color,part[4]*a)
		var far_a := Color(color,part[5]*a)
		var near_b := Color(color,part[4]*b)
		var far_b := Color(color,part[5]*b)
		for corner: Array in [[part[0],near_a],[part[1],far_a],[part[3],far_b],[part[0],near_a],[part[3],far_b],[part[2],near_b]]:
			_mesh.surface_set_color(corner[1])
			_mesh.surface_add_vertex(corner[0])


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
	var radius := 0.1 + _strength * 0.24 + release * 0.55
	_mi.visible = true
	_mesh.clear_surfaces()
	_mesh.surface_begin(Mesh.PRIMITIVE_TRIANGLES, _mat)
	for i in 48:
		var a := TAU * i / 48.0 + _progress * 5.0
		var b := a + TAU / 48.0
		var start := frame.x * cos(a) + frame.y * sin(a)
		var end := frame.x * cos(b) + frame.y * sin(b)
		var width := 0.075 if i % 6 == 0 else 0.026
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
