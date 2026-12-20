extends SceneTree
## --headless --fixed-fps 60 --script tests/test_sobioor_routes.gd -- --region=sobioor --temporary-bag --nopop
const SITES := {"court":Vector2(-31,22),"scar":Vector2(37,34),
	"orrery":Vector2(-41.5,-36),"ribs":Vector2(-4,-43),"tombs":Vector2(42,-24),
	"west_camp":Vector2(-51,-9),"south_gate":Vector2(20,54),"crossroads":Vector2(-4,0),
	"north_ford":Vector2(-110,-76),"middle_ford":Vector2(-110,0),"south_ford":Vector2(-110,76),
	"north_village":Vector2(-41,-94),"east_village":Vector2(92,-72),
	"sunset_village":Vector2(75,87),"south_village":Vector2(-33,95)}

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
			print("SOBIOOR_ROUTE ",key," back=",back," ticks=",ticks," end=",pos," snapped=",snapped," points=",path.size())
			if pos.distance_to(snapped)>0.5 or ticks>=6500:
				failures+=1
				break
	print("SOBIOOR_DONE failures=",failures)
	# Let the audio server release the autoload's MP3 before test shutdown.
	root.get_node("GameAudio").music.stop()
	game.queue_free()
	var until := Time.get_ticks_msec()+250
	while Time.get_ticks_msec()<until:
		await process_frame
		OS.delay_msec(5)
	quit(1 if failures else 0)
