extends SceneTree
# Usage: godot --path . --script .path_audit/render_region_case.gd -- <region> <x> <z> <height> <outdir> <prefix>
func _initialize() -> void:
	run.call_deferred()
func run() -> void:
	var args = OS.get_cmdline_user_args()
	var region = args[0]
	var cx = float(args[1]); var cz = float(args[2]); var floor_y = float(args[3])
	var outdir = args[4]; var prefix = args[5]
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(outdir))
	var ps: PackedScene = load("res://scenes/region_%s.tscn" % region)
	var map: Node3D = ps.instantiate()
	root.add_child(map)
	var cam := Camera3D.new()
	root.add_child(cam)
	cam.current = true
	cam.far = 300.0
	# Oblique view from the south.
	cam.projection = Camera3D.PROJECTION_PERSPECTIVE
	cam.fov = 55.0
	cam.position = Vector3(cx, floor_y + 10.5, cz + 14.0)
	cam.look_at(Vector3(cx, floor_y + 0.5, cz), Vector3.UP)
	for i in 4:
		await process_frame
	var img: Image = root.get_texture().get_image()
	var p1 = ProjectSettings.globalize_path(outdir + "/" + prefix + "_oblique.png")
	img.save_png(p1)
	# Orthographic top-down.
	cam.projection = Camera3D.PROJECTION_ORTHOGONAL
	cam.size = 14.0
	cam.position = Vector3(cx, floor_y + 20.0, cz)
	cam.look_at(Vector3(cx, floor_y, cz), Vector3(0,0,-1))
	for i in 3:
		await process_frame
	img = root.get_texture().get_image()
	var p2 = ProjectSettings.globalize_path(outdir + "/" + prefix + "_top.png")
	img.save_png(p2)
	print("CASE_SHOT ", p1, " ", p2)
	quit()
