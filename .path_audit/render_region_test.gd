extends SceneTree
func _initialize() -> void:
	run.call_deferred()
func run() -> void:
	var region := "town"
	var ps: PackedScene = load("res://scenes/region_%s.tscn" % region)
	var map: Node3D = ps.instantiate()
	root.add_child(map)
	# Camera above the region, looking down. Atmosphere is an autoload.
	var cam := Camera3D.new()
	root.add_child(cam)
	cam.current = true
	cam.projection = Camera3D.PROJECTION_ORTHOGONAL
	cam.size = 40.0
	cam.far = 200.0
	cam.position = Vector3(-12, 30, 40)
	cam.look_at(Vector3(-12, 0, 40), Vector3(0, 0, -1))
	for i in 8:
		await process_frame
	var img: Image = root.get_texture().get_image()
	var path := ProjectSettings.globalize_path("res://.path_audit/region_test.png")
	var err := img.save_png(path)
	print("REGION_SHOT err=",err," size=",img.get_size()," path=",path)
	quit()
