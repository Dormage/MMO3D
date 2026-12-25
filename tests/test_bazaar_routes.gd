extends SceneTree
## --headless --fixed-fps 60 --script tests/test_bazaar_routes.gd -- --region=desert --temporary-bag
const SITES := {"court":Vector2(0,-11),"west":Vector2(-24,0),"east":Vector2(24,0),
	"north":Vector2(0,-26),"fountain":Vector2(-6,18),"market":Vector2(7,22),
	"gate":Vector2(0,51),"stairs":Vector2(0,65),"camp":Vector2(0,90),"road":Vector2(0,137),
	"west_road":Vector2(-62,0),"west_pad":Vector2(-70,0),
	"dune_west":Vector2(-110,0),"dune_east":Vector2(110,0),
	"dune_north":Vector2(0,-96),"dune_south":Vector2(80,120)}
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
		if key=="gate":
			dest.y=0.27 # Ground ray hits the dome above the arch.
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
			while game.player.is_path_active() and ticks<7200:
				await physics_frame
				ticks+=1
			var pos: Vector3 = game.player.global_position
			print("BAZAAR_ROUTE ",key," back=",back," ticks=",ticks," end=",pos," goal=",goal," points=",path.size())
			if pos.distance_to(goal)>0.75 or ticks>=7200:
				failures+=1
				game.player.cancel_path()
				game.debug_teleport(spawn)
				break
	print("BAZAAR_DONE failures=",failures)
	root.get_node("GameAudio").music.stop()
	game.queue_free()
	var until := Time.get_ticks_msec()+250
	while Time.get_ticks_msec()<until:
		await process_frame
		OS.delay_msec(5)
	quit(1 if failures else 0)
