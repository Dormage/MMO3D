extends SceneTree
## Walks every road of art/wetlands/roads.json from end to end.
## --headless --fixed-fps 60 --script tests/test_wetland_roads.gd -- --region=wetlands --temporary-bag --nopop
func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	var game: Node3D = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	for i in 120:
		await physics_frame
	var roads: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://art/wetlands/roads.json")).roads
	var failures := 0
	for key in roads:
		var path := PackedVector3Array()
		for p in roads[key]:
			path.append(Vector3(p[0],game.map.region._ground_height(p[0],p[1]),p[1]))
		game.player.cancel_path()
		game.debug_teleport(path[0]+Vector3.UP*.1)
		for i in 10:
			await physics_frame
		game.player.move_along(path)
		var ticks := 0
		while game.player.is_path_active() and ticks<3600:
			await physics_frame
			ticks += 1
		var pos: Vector3 = game.player.global_position
		var off := Vector2(pos.x-path[-1].x,pos.z-path[-1].z).length()
		if off>.75 or ticks>=3600:
			failures += 1
			print("ROAD_BLOCKED ",key," at ",pos," goal ",path[-1])
	print("ROADS_DONE roads=",roads.size()," failures=",failures)
	root.get_node("GameAudio").music.stop()
	game.queue_free()
	var until := Time.get_ticks_msec()+250
	while Time.get_ticks_msec()<until:
		await process_frame
		OS.delay_msec(5)
	quit(1 if failures else 0)
