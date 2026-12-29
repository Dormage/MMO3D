extends SceneTree
## --headless --fixed-fps 60 --script tests/test_graveyard_routes.gd -- --region=graveyard --temporary-bag --nopop
const SITES := {"chapel":Vector2(-27,-22),"crowned_skull":Vector2(43,-26),
	"crypt":Vector2(60,-1),"pond":Vector2(-33,23),"bridge":Vector2(118,-8),
	"north_gate":Vector2(0,-107),"south":Vector2(29,63),
	"west_moor":Vector2(-110,0),"east_bank":Vector2(121,-8),
	"north_hill":Vector2(-85,-113),"south_moor":Vector2(29,115),
	"lake_road":Vector2(41.25,-71.25),"lake_turn":Vector2(55.75,-72.25)}

func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	var game: Node3D = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	# The first load bakes the map. Wait until the navigation server has it.
	for i in 900:
		await physics_frame
		if game.links_ready and NavigationServer3D.map_get_iteration_id(game.nav.map_rid())>0:
			break
		OS.delay_msec(3)
	for i in 100:
		await physics_frame
	var spawn: Vector3 = game.player.global_position
	# A disconnected destination can still return a non-empty partial path.
	# Check the endpoint of every polygon on the synchronized runtime map.
	var mesh: NavigationMesh = game.nav.navmesh
	var vertices := mesh.get_vertices()
	var failures := 0
	for i in mesh.get_polygon_count():
		var face := mesh.get_polygon(i)
		var center := Vector3.ZERO
		for index in face:
			center += vertices[index]
		center = game.nav.region.to_global(center / face.size())
		# Recast faces can be non-planar. Project the average onto the triangles.
		center = game.nav.closest(center)
		var route: PackedVector3Array = game.nav.path(spawn, center)
		if route.is_empty() or route[-1].distance_to(center) > .05:
			if failures < 10:
				push_error("Unreachable polygon %d at %s ended %s" % [i, center, route[-1] if route.size() else null])
			failures += 1
	print("GY_POLYGONS count=",mesh.get_polygon_count()," unreachable=",failures)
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
			while game.player.is_path_active() and ticks<6000:
				await physics_frame
				ticks+=1
			var pos: Vector3 = game.player.global_position
			print("GY_ROUTE ",key," back=",back," ticks=",ticks," end=",pos," goal=",goal," points=",path.size())
			if pos.distance_to(goal)>0.75 or ticks>=6000:
				failures+=1
				break
	print("GY_DONE failures=",failures)
	# Let the audio server release the autoload's MP3 before test shutdown.
	root.get_node("GameAudio").music.stop()
	game.queue_free()
	var until := Time.get_ticks_msec()+250
	while Time.get_ticks_msec()<until:
		await process_frame
		OS.delay_msec(5)
	quit(1 if failures else 0)
