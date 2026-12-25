extends SceneTree
# Usage: godot --path . --script .path_audit/render_high3d.gd -- <region> <accepted_json> <outdir>
# Renders one top-down 3D review image for every high-priority accepted case.
var map: Node3D
var markers: Node3D
var cam: Camera3D

func _initialize() -> void:
	run.call_deferred()

func _mat(c: Color, alpha: float = 1.0) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.albedo_color = Color(c.r, c.g, c.b, alpha)
	if alpha < 1.0:
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	return m

func _box(parent: Node3D, a: Vector3, b: Vector3, width: float, color: Color) -> void:
	var d := b - a
	if d.length() < 0.01:
		return
	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = Vector3(width, 0.03, d.length())
	mi.mesh = bm
	mi.material_override = _mat(color)
	parent.add_child(mi)
	mi.position = (a + b) * 0.5
	mi.rotation.y = atan2(d.x, d.z)

func _sphere(parent: Node3D, p: Vector3, color: Color) -> void:
	var mi := MeshInstance3D.new()
	var sm := SphereMesh.new()
	sm.radius = 0.18; sm.height = 0.36
	mi.mesh = sm
	mi.material_override = _mat(color)
	mi.position = p
	parent.add_child(mi)

func _label(parent: Node3D, text: String, p: Vector3, color: Color) -> void:
	var l := Label3D.new()
	l.text = text
	l.modulate = color
	l.font_size = 96
	l.pixel_size = 0.0025
	l.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	l.no_depth_test = true
	l.outline_size = 14
	l.position = p
	parent.add_child(l)

func _to3(p: Array) -> Vector3:
	return Vector3(float(p[0]), float(p[2]), float(p[1]))

func _capture(path: String) -> void:
	# llvmpipe shader compilation can leave the first captures blank.  Wait for
	# a frame with real image contrast before writing the evidence file.
	for attempt in 45:
		for i in 3:
			await process_frame
		await RenderingServer.frame_post_draw
		var img: Image = root.get_texture().get_image()
		var small: Image = img.duplicate()
		small.resize(64, 36, Image.INTERPOLATE_BILINEAR)
		var lo := 1e9; var hi := -1e9
		for y in range(0, 36, 2):
			for x in range(0, 64, 2):
				var v := small.get_pixel(x, y).get_luminance()
				lo = minf(lo, v); hi = maxf(hi, v)
		if hi - lo > 0.06 or attempt == 44:
			img.save_png(path)
			return
		await create_timer(1.0).timeout

func run() -> void:
	var args = OS.get_cmdline_user_args()
	if args.size() < 3:
		push_error("usage: region accepted_json outdir")
		quit(2); return
	var region = args[0]
	var accpath = args[1]
	var outdir = args[2]
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(outdir))
	var data = JSON.parse_string(FileAccess.get_file_as_string(accpath))
	var ps: PackedScene = load("res://scenes/region_%s.tscn" % region)
	map = ps.instantiate()
	root.add_child(map)
	markers = Node3D.new(); markers.name = "AuditMarkers"; root.add_child(markers)
	cam = Camera3D.new(); root.add_child(cam); cam.current = true; cam.far = 500.0
	# Let the region's deferred meshes and shaders settle before the first capture.
	for i in 8:
		await process_frame
	await create_timer(2.0).timeout
	var count := 0
	for c in data["cases"]:
		if float(c.get("walk_extra", c.get("extra", 0.0))) < 5.0:
			continue
		cam.current = true
		for n in markers.get_children():
			n.queue_free()
		var A := _to3(c["a_pos"]); var B := _to3(c["b_pos"])
		var pts: Array[Vector3] = [A, B]
		for cell in c["missing_cells"]:
			var p := Vector3((float(cell[0]) + 0.5) * 0.5, float(cell[2]) + 0.12, (float(cell[1]) + 0.5) * 0.5)
			pts.append(p)
			var mi := MeshInstance3D.new()
			var bm := BoxMesh.new(); bm.size = Vector3(0.46, 0.05, 0.46)
			mi.mesh = bm; mi.material_override = _mat(Color(1.0, 0.12, 0.12, 0.72)); mi.position = p
			markers.add_child(mi)
		# actual client walk
		var track = c.get("walk", {}).get("track", [])
		for i in range(1, track.size()):
			var a := _to3(track[i-1]) + Vector3(0, 0.18, 0)
			var b := _to3(track[i]) + Vector3(0, 0.18, 0)
			_box(markers, a, b, 0.10, Color(0.0, 0.95, 1.0, 1.0))
		# straight A-B reference
		_box(markers, A + Vector3(0, 0.22, 0), B + Vector3(0, 0.22, 0), 0.04, Color(1, 1, 1, 0.95))
		# production server route
		var rp: Array[Vector3] = []
		for r in c.get("route", []):
			rp.append(_to3(r) + Vector3(0, 0.14, 0))
		for i in range(1, rp.size()):
			if rp[i].distance_to(rp[i-1]) > 0.2:
				_box(markers, rp[i-1], rp[i], 0.13, Color(1.0, 0.55, 0.05, 0.95))
		_sphere(markers, A + Vector3(0, 0.45, 0), Color(0.1, 1.0, 0.2))
		_sphere(markers, B + Vector3(0, 0.45, 0), Color(0.2, 0.4, 1.0))
		_label(markers, "A", A + Vector3(0, 1.2, 0), Color(0.1, 1.0, 0.2))
		_label(markers, "B", B + Vector3(0, 1.2, 0), Color(0.3, 0.5, 1.0))
		var xmin := 1e9; var xmax := -1e9; var zmin := 1e9; var zmax := -1e9; var ymax := -1e9
		for p in pts:
			xmin = minf(xmin, p.x); xmax = maxf(xmax, p.x)
			zmin = minf(zmin, p.z); zmax = maxf(zmax, p.z); ymax = maxf(ymax, p.y)
		var cx := (xmin + xmax) * 0.5; var cz := (zmin + zmax) * 0.5
		var dx := xmax - xmin + 3.0; var dz := zmax - zmin + 3.0
		var vertical := maxf(dz, dx * 9.0 / 16.0) * 1.25
		cam.projection = Camera3D.PROJECTION_ORTHOGONAL
		cam.size = maxf(7.0, vertical)
		cam.position = Vector3(cx, ymax + 35.0, cz)
		cam.look_at(Vector3(cx, ymax, cz), Vector3(0, 0, -1))
		var path := ProjectSettings.globalize_path(outdir + "/" + c["case_id"] + "_3d_top.png")
		await _capture(path)
		print("CASE3D ", c["case_id"], " ", path)
		count += 1
	print("CASE3D_DONE region=%s count=%d" % [region, count])
	quit()
