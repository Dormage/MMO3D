extends SceneTree
## --headless --fixed-fps 60 --script tests/test_ruins_routes.gd -- --region=ruins2 --temporary-bag
const SITES := {"south":Vector2(4,34),"west":Vector2(-75.56,-27),"east":Vector2(83.38,-20),
	"north":Vector2(4,-88.08),"shrine":Vector2(-24,53.4),"hidden":Vector2(-88.4,-104.24),
	"west_tower":Vector2(-103.59,18),"east_tower":Vector2(104.1,58.2),"north_tower":Vector2(42,-122.99),
	"cemetery":Vector2(114,-36),"burial_ground":Vector2(114,-51),"rift":Vector2(92.01,-110.49),
	"northwest_summit":Vector2(-61,-80)}

func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	var game: Node3D = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	for i in 100:
		await physics_frame
	var spawn: Vector3 = game.player.global_position
	for i in 200:
		if NavigationServer3D.map_get_iteration_id(game.nav.map_rid())>0 and game.nav.path(game.player.global_position,Vector3(4,2,0)).size()>1:
			break
		OS.delay_msec(4)
		await physics_frame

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
			var path: PackedVector3Array = game.nav.path(game.player.global_position,game.nav.closest(goal))
			if path.size()<2:
				failures+=1
				push_error("Missing path to "+key)
				break
			if not game.player.move_along(path):
				push_error("Rejected route to "+key)
				failures+=1
				break
			var ticks := 0
			while game.player.is_path_active() and ticks<5400:
				await physics_frame
				ticks+=1
			var pos: Vector3 = game.player.global_position
			print("RUINS_ROUTE ",key," back=",back," ticks=",ticks," end=",pos," goal=",goal," points=",path.size())
			if pos.distance_to(goal)>0.75 or ticks>=5400:
				failures+=1
				game.player.cancel_path()
				game.debug_teleport(spawn)
				break
	# A route around the ravine can also reach the far bank. Require the
	# controller to cross the raised crown in each direction.
	var banks := [Vector3(9.75,2.14,-96.25),Vector3(14.75,.87,-82.25)]
	for side in 2:
		game.player.cancel_path()
		game.debug_teleport(banks[side]+Vector3.UP*.08)
		for i in 8:
			await physics_frame
		var goal: Vector3 = banks[1-side]
		var path: PackedVector3Array = game.nav.path(game.player.global_position,goal)
		var crossed := false
		if game.player.move_along(path):
			for i in 600:
				await physics_frame
				var feet: Vector3 = game.player.global_position
				if absf(feet.z+92.32)<.5 and absf(feet.x-11.74)<1.65 and feet.y>3.25:
					crossed = true
				if not game.player.is_path_active():
					break
		print("RUINS_BRIDGE side=",side," crown=",crossed," end=",game.player.global_position)
		if not crossed or game.player.global_position.distance_to(goal)>.55:
			failures+=1
	print("RUINS_DONE failures=",failures)
	root.get_node("GameAudio").music.stop()
	game.queue_free()
	var until := Time.get_ticks_msec()+250
	while Time.get_ticks_msec()<until:
		await process_frame
		OS.delay_msec(5)
	quit(1 if failures else 0)
