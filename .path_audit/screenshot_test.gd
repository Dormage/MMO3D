extends SceneTree
func _initialize() -> void:
	run.call_deferred()
func run() -> void:
	var game: Node3D = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	for i in 80:
		await process_frame
	game.debug_free_pose(Vector3(-12, 5, 40), Vector3(-12, 0, 40))
	for i in 20:
		await process_frame
	var img: Image = root.get_texture().get_image()
	var path := ProjectSettings.globalize_path("res://.path_audit/screenshot_test.png")
	var err := img.save_png(path)
	print("SHOT err=",err," size=",img.get_size()," path=",path)
	game.queue_free()
	for i in 30:
		await process_frame
	quit()
