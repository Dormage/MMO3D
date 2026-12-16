extends SceneTree
## --headless --fixed-fps 60 --script tests/test_island_crossings.gd -- --region=island --temporary-bag --nopop
func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	var game: Node3D = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	for i in 100:
		await physics_frame
	var failures := 0
	for span in JSON.parse_string(FileAccess.get_file_as_string("res://data/sky_spans.json")):
		var start := Vector3(span[0],span[2],span[1])
		var end := Vector3(span[3],span[5],span[4])
		var axis := (end-start).slide(Vector3.UP).normalized()
		start -= axis*1.1
		end += axis*1.1
		for direction in [1,-1]:
			var a := start if direction == 1 else end
			var b := end if direction == 1 else start
			game.player.cancel_path()
			game.debug_teleport(a+Vector3.UP*0.1)
			for i in 8:
				await physics_frame
			var path: PackedVector3Array = game.nav.path(a,b)
			var low := INF
			var high := -INF
			if path.size() >= 2:
				game.player.move_along(path)
				for i in 1200:
					await physics_frame
					var pos: Vector3 = game.player.global_position
					low = minf(low,pos.y)
					high = maxf(high,pos.y)
					if not game.player.is_path_active():
						break
			var gap: float = game.player.global_position.distance_to(b)
			print("CROSS ",a," -> ",b," points=",path.size()," heights=",low,"..",high," gap=",gap)
			if gap > 0.65 or low < minf(start.y,end.y)-.45 or high < maxf(start.y,end.y)-.45:
				print("FAILED PATH ",path," at ",game.player.global_position)
				failures += 1
	print("CROSSINGS failures=",failures)
	game.queue_free()
	# Fixed-fps tests can outrun the real-time audio mixer on teardown.
	var until := Time.get_ticks_msec()+250
	while Time.get_ticks_msec()<until:
		await process_frame
		OS.delay_msec(5)
	quit(1 if failures else 0)
