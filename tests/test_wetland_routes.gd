extends SceneTree
## --headless --fixed-fps 60 --script tests/test_wetland_routes.gd -- --region=wetlands --temporary-bag --nopop
const SITES := {"west":Vector2(-81.28,-45.03),"crossing":Vector2(-30.35,13.49),
	"north":Vector2(-21.3,-34.1),"east":Vector2(42,12.34),
	"sluice":Vector2(72,10),"ribs":Vector2(81,-57),"flower":Vector2(-11,-5),
	"north clearing":Vector2(-24,-92),"north-east clearing":Vector2(75,-88),"west clearing":Vector2(-88,-14),
	"south field":Vector2(-45,92),"round the pond":Vector2(-100,42),"south-east shore":Vector2(94,66),
	"sluice island":Vector2(66,39),"islet":Vector2(62,46.5),"peninsula":Vector2(49,82),
	"south-east island":Vector2(79,90),"south island":Vector2(38,111),"north-west island":Vector2(-96.8,-93.5)}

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
			game.player.move_along(path)
			var ticks := 0
			while game.player.is_path_active() and ticks<3600:
				await physics_frame
				ticks+=1
			var pos: Vector3 = game.player.global_position
			print("MARSH_ROUTE ",key," back=",back," ticks=",ticks," end=",pos," goal=",goal," points=",path.size())
			if pos.distance_to(goal)>0.75 or ticks>=3600:
				failures+=1
				game.player.cancel_path()
				game.debug_teleport(spawn)
				break
	print("MARSH_DONE failures=",failures)
	root.get_node("GameAudio").music.stop()
	game.queue_free()
	var until := Time.get_ticks_msec()+250
	while Time.get_ticks_msec()<until:
		await process_frame
		OS.delay_msec(5)
	quit(1 if failures else 0)
