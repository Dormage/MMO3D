extends SceneTree
## --headless --fixed-fps 60 --script tests/test_pines_routes.gd -- --region=pines --temporary-bag --nopop
const SITES := {"north":Vector2(14,-87),"west":Vector2(-83,-70),"south":Vector2(30,95),"east":Vector2(82,71),"bank":Vector2(-96,-2),"grove":Vector2(-83,61),"ridge":Vector2(86,-64),"west_annex":Vector2(-104,-56),"east_annex":Vector2(100,55)}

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
	for span in preload("res://scripts/island_crossings.gd").SPANS:
		for direction in [1,-1]:
			var a: Vector3 = span[0]-span[1]*1.3
			var b: Vector3 = span[0]+span[1]*(span[2]+1.3)
			if direction<0:
				var tmp := a
				a=b
				b=tmp
			game.debug_teleport(a+Vector3.UP*.1)
			for i in 8: await physics_frame
			var route: PackedVector3Array = game.nav.path(a,b)
			game.player.move_along(route)
			for i in 750:
				await physics_frame
				if not game.player.is_path_active(): break
			if game.player.global_position.distance_to(b)>.65:
				push_error("Bridge failure %s to %s at %s"%[a,b,game.player.global_position])
				failures+=1
	game.debug_teleport(spawn)
	for i in 8: await physics_frame
	for key in SITES:
		var s: Vector2 = SITES[key]
		var dest := Vector3(s.x,game.map.region._ground_height(s.x,s.y),s.y)
		if not dest.is_finite():
			push_error("Missing ground at "+key)
			failures+=1
			continue
		for back in [false,true]:
			var goal := spawn if back else dest
			# The client snaps a click off an obstacle to the closest walkable point.
			var snapped: Vector3 = game.nav.closest(goal)
			if snapped.distance_to(goal) > 1.0:
				failures+=1
				push_error("No walkable ground near "+key)
				break
			var path: PackedVector3Array = game.nav.path(game.player.global_position,snapped)
			if path.size()<2:
				failures+=1
				push_error("Missing path to "+key)
				break
			game.player.move_along(path)
			var ticks := 0
			while game.player.is_path_active() and ticks<6500:
				await physics_frame
				ticks+=1
			var pos: Vector3 = game.player.global_position
			print("PINES_ROUTE ",key," back=",back," ticks=",ticks," end=",pos," snapped=",snapped," points=",path.size())
			if pos.distance_to(snapped)>0.5 or ticks>=6500:
				failures+=1
				break
	print("PINES_DONE failures=",failures)
	# Let the audio server release the autoload's MP3 before test shutdown.
	root.get_node("GameAudio").music.stop()
	game.queue_free()
	var until := Time.get_ticks_msec()+250
	while Time.get_ticks_msec()<until:
		await process_frame
		OS.delay_msec(5)
	quit(1 if failures else 0)
