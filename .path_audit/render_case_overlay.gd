extends SceneTree
# Usage: godot --path . --script .path_audit/render_case_overlay.gd -- <region> <case_json> <out_prefix>
func _initialize() -> void:
	run.call_deferred()

func _mat(c: Color, alpha: float = 1.0) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.albedo_color = Color(c.r, c.g, c.b, alpha)
	if alpha < 1.0:
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.no_depth_test = true
	return m

func _box(parent: Node3D, a: Vector3, b: Vector3, width: float, color: Color) -> void:
	var d := b - a
	if d.length() < 0.01: return
	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = Vector3(width, 0.02, d.length())
	mi.mesh = bm
	mi.material_override = _mat(color)
	parent.add_child(mi)
	mi.position = (a + b) * 0.5
	mi.rotation.y = atan2(d.x, d.z)

func _sphere(parent: Node3D, p: Vector3, color: Color) -> void:
	var mi := MeshInstance3D.new()
	var sm := SphereMesh.new()
	sm.radius = 0.16; sm.height = 0.32
	mi.mesh = sm
	mi.material_override = _mat(color)
	mi.position = p
	mi.no_depth_test = true
	parent.add_child(mi)

func _label(parent: Node3D, text: String, p: Vector3, color: Color) -> void:
	var l := Label3D.new()
	l.text = text
	l.modulate = color
	l.font_size = 96
	l.pixel_size = 0.0025
	l.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	l.no_depth_test = true
	l.outline_size = 12
	l.position = p
	parent.add_child(l)

func run() -> void:
	var args = OS.get_cmdline_user_args()
	var region = args[0]
	var cj = JSON.parse_string(FileAccess.get_file_as_string(args[1]))
	var outprefix = args[2]
	var a = cj['origin_A']; var b = cj['destination_B']
	var A := Vector3(float(a['x']), float(a['y']), float(a['z']))
	var B := Vector3(float(b['x']), float(b['y']), float(b['z']))
	var missing = cj['missing_client_nav_cells']
	var route = cj.get('server_route_waypoints', [])
	var ps: PackedScene = load("res://scenes/region_%s.tscn" % region)
	var map: Node3D = ps.instantiate()
	root.add_child(map)
	var markers := Node3D.new(); markers.name = "AuditMarkers"; root.add_child(markers)
	var pts: Array[Vector3] = [A, B]
	for c in missing:
		var p := Vector3((float(c[0]) + 0.5) * 0.5, float(c[2]) + 0.08, (float(c[1]) + 0.5) * 0.5)
		pts.append(p)
		var mi := MeshInstance3D.new()
		var bm := BoxMesh.new(); bm.size = Vector3(0.46, 0.04, 0.46)
		mi.mesh = bm; mi.material_override = _mat(Color(1.0, 0.15, 0.15, 0.65)); mi.position = p
		markers.add_child(mi)
	_box(markers, A + Vector3(0, 0.22, 0), B + Vector3(0, 0.22, 0), 0.14, Color(0.2, 1.0, 1.0, 0.95))
	var rp: Array[Vector3] = []
	for r in route:
		rp.append(Vector3(float(r[0]), float(r[1]) + 0.1, float(r[2])))
	for i in range(1, rp.size()):
		if rp[i].distance_to(rp[i-1]) > 0.2:
			_box(markers, rp[i-1] + Vector3(0, 0.1, 0), rp[i] + Vector3(0, 0.1, 0), 0.10, Color(1.0, 0.55, 0.05, 0.95))
	_sphere(markers, A + Vector3(0, 0.4, 0), Color(0.1, 1.0, 0.2))
	_sphere(markers, B + Vector3(0, 0.4, 0), Color(0.2, 0.4, 1.0))
	_label(markers, "A", A + Vector3(0, 1.4, 0), Color(0.1, 1.0, 0.2))
	_label(markers, "B", B + Vector3(0, 1.4, 0), Color(0.3, 0.5, 1.0))
	var center := Vector3(0,0,0); var maxspan := 4.0
	for p in pts:
		center += p
		maxspan = max(maxspan, abs(A.x - B.x), abs(A.z - B.z))
	center /= float(pts.size())
	center.y = A.y
	var cam := Camera3D.new(); root.add_child(cam); cam.current = true; cam.far = 300
	cam.projection = Camera3D.PROJECTION_ORTHOGONAL
	cam.size = max(8.0, maxspan * 1.8)
	cam.position = Vector3(center.x, center.y + 35.0, center.z)
	cam.look_at(Vector3(center.x, center.y, center.z), Vector3(0, 0, -1))
	for i in 5:
		await process_frame
	var img: Image = root.get_texture().get_image()
	var p1 = ProjectSettings.globalize_path(outprefix + "_top.png")
	img.save_png(p1)
	cam.projection = Camera3D.PROJECTION_PERSPECTIVE
	cam.fov = 55.0
	cam.position = Vector3(center.x, center.y + 10.0, center.z + 14.0)
	cam.look_at(Vector3(center.x, center.y + 0.5, center.z), Vector3.UP)
	for i in 3:
		await process_frame
	img = root.get_texture().get_image()
	var p2 = ProjectSettings.globalize_path(outprefix + "_oblique.png")
	img.save_png(p2)
	print("CASE_OVERLAY ", p1, " ", p2)
	quit()
