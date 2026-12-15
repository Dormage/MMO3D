extends SceneTree
## --headless --fixed-fps 60 --script tests/test_island_routes.gd -- --region=island --temporary-bag --nopop
const HOMES := preload("res://scripts/island_sanctums.gd").HOMES
func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	var game: Node3D = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	for i in 100:
		await physics_frame
	var spawn: Vector3 = game.player.global_position
	var failures := 0
	var goals := HOMES.duplicate()
	goals["northeast"] = Vector3(21,2,-28)
	goals["southeast"] = Vector3(21,2,21)
	for key in goals:
		for reverse in [false,true]:
			var goal: Vector3 = spawn if reverse else goals[key]
			game.player.cancel_path()
			for i in 8:
				await physics_frame
			if HOMES.has(key) and not reverse and not OS.get_cmdline_user_args().has("--nopop"):
				var found := false
				for enemy in get_nodes_in_group("island_enemies"):
					if enemy.species == key:
						found = true
						goal = enemy.global_position
						break
				if not found:
					push_error("Missing boss "+key)
					failures += 1
			var path: PackedVector3Array = game.nav.path(game.player.global_position,game.nav.closest(goal))
			if path.size() >= 2 and path[-1].distance_to(goal)<0.8:
				path.append(goal)
			game.player.move_along(path)
			var ticks := 0
			var low := INF
			while game.player.is_path_active() and ticks < 3000:
				await physics_frame
				ticks += 1
				low = minf(low,game.player.global_position.y)
			var pos: Vector3 = game.player.global_position
			print("ROUTE ",key," reverse=",reverse," ticks=",ticks," end=",pos," low=",low," points=",path.size())
			if pos.distance_to(goal)>0.7 or low < -0.15 or ticks>=3000:
				failures += 1
				print("BAD ",path)
	print("ROUTES failures=",failures)
	game.queue_free()
	# Fixed-fps tests can outrun the real-time audio mixer on teardown.
	var until := Time.get_ticks_msec()+250
	while Time.get_ticks_msec()<until:
		await process_frame
		OS.delay_msec(5)
	quit(1 if failures else 0)
