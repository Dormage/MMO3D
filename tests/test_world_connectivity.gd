extends SceneTree
func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	var game: Node3D = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	for i in 600:
		await physics_frame
		if game.links_ready and NavigationServer3D.map_get_iteration_id(game.nav.map_rid()) > 0:
			break
		OS.delay_msec(3)
	if not game.links_ready or game.nav.polygons == 0 or not ("--region="+game.nav.cache_id in OS.get_cmdline_user_args()):
		push_error("Missing or incorrect navigation region")
		quit(1)
		return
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
	print("WORLD_POLYGONS count=",mesh.get_polygon_count()," unreachable=",failures)
	root.get_node("GameAudio").music.stop()
	game.queue_free()
	var until := Time.get_ticks_msec()+250
	while Time.get_ticks_msec()<until:
		await process_frame
		OS.delay_msec(5)
	quit(1 if failures else 0)
