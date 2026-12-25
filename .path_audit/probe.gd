extends SceneTree
func _initialize() -> void:
	run.call_deferred()
func run() -> void:
	var game: Node3D = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	for i in 240:
		await physics_frame
		if game.nav != null and game.nav.polygons > 0 and game.nav.map_rid().is_valid():
			break
	print("PROBE region=", str(root.get_node("RegionState").current_id()), " polygons=", game.nav.polygons, " vertices=", game.nav.vertices, " nav_cells=", game.nav.nav_cells, " player=", game.player.global_position)
	var mesh: NavigationMesh = game.nav.navmesh
	print("PROBE mesh polys=", mesh.get_polygon_count(), " verts=", mesh.get_vertices().size(), " cell=", mesh.cell_size)
	var nav_file := "res://backend_v2/maps/%s.nav" % str(root.get_node("RegionState").current_id())
	print("PROBE nav_file=", nav_file, " exists=", FileAccess.file_exists(nav_file), " access=", FileAccess.open(nav_file, FileAccess.READ) != null)
	game.queue_free()
	var until := Time.get_ticks_msec()+250
	while Time.get_ticks_msec()<until:
		await process_frame
		OS.delay_msec(5)
	quit()
