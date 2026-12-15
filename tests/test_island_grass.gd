extends SceneTree
## --headless --fixed-fps 60 --script tests/test_island_grass.gd -- --region=island --temporary-bag --nopop
func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	var game: Node3D = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	for i in 100:
		await physics_frame
	# Previously inside the projected obstacle grid despite clear grass.
	var failures := 0
	var spawn: Vector3 = game.player.global_position
	for point in [Vector3(-5.25,0,2.75),Vector3(-2.75,0,-9.75),Vector3(10.75,0,-.75),Vector3(10.75,0,7.25)]:
		game.player.cancel_path()
		game.debug_teleport(spawn)
		for frame in 15:
			await physics_frame
		var result: Dictionary = game.attempt_click(game.camera.unproject_position(point))
		for tick in 480:
			await physics_frame
			if not game.player.is_path_active():
				break
		var error: float = game.player.global_position.distance_to(point)
		print("GRASS ",point," ",result.reason," end=",game.player.global_position)
		if not result.found or error>.65:
			failures += 1
	print("GRASS failures=",failures)
	unload_current_scene()
	await process_frame
	OS.delay_msec(300)
	quit(1 if failures else 0)
