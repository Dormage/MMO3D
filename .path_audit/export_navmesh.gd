extends SceneTree
## Dump the client's baked navigation mesh in world space for offline diffing.
func _initialize() -> void:
	run.call_deferred()
func run() -> void:
	var region := ""
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--region="):
			region = arg.trim_prefix("--region=")
	if region.is_empty():
		push_error("--region required")
		quit(2); return
	var game: Node3D = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	# Mirror tools/export_navigation.gd exactly.  An early navmesh capture misses
	# map scripts, link stitching, marker obstacles and other runtime navigation
	# additions.  That produces false navmesh-only and server-only cells.
	for i in 600:
		await physics_frame
		if game.nav != null and game.links_ready and game.town_services != null and game.town_services.bodies.has(108) and NavigationServer3D.map_get_iteration_id(game.nav.map_rid())>0:
			break
		OS.delay_msec(3)
	if game.nav == null or not game.links_ready or game.town_services==null or not game.town_services.bodies.has(108):
		push_error("Navigation not ready after 600 physics frames")
		quit(1); return
	if game.nav.cache_id != region or root.get_node("RegionState").current_id() != region:
		push_error("Region mismatch: arg=%s nav=%s current=%s" % [region, game.nav.cache_id, root.get_node("RegionState").current_id()])
		quit(1); return
	if region=="town" and game.nav.marker_obstacles.size()!=18:
		push_error("Town furniture was not baked")
		quit(1); return
	var mesh: NavigationMesh = game.nav.navmesh
	var xf: Transform3D = game.nav.region.global_transform
	var verts := PackedVector3Array()
	for v in mesh.get_vertices():
		var w: Vector3 = xf * v
		verts.append(w)
	var polys := []
	for i in mesh.get_polygon_count():
		var p := mesh.get_polygon(i)
		var arr := []
		for idx in p:
			arr.append(int(idx))
		polys.append(arr)
	var out := {
		"region": region,
		"polygons": polys.size(),
		"vertices": verts.size(),
		"cell": mesh.cell_size,
		"agent_radius": mesh.agent_radius,
		"agent_height": mesh.agent_height,
		"agent_max_climb": mesh.agent_max_climb,
		"agent_max_slope": mesh.agent_max_slope,
		"navmesh_vertices": [],
		"navmesh_polygons": polys,
	}
	# Keep JSON compact by flattening xyz.
	var flat := PackedFloat32Array()
	flat.resize(verts.size() * 3)
	for i in verts.size():
		flat[i * 3] = verts[i].x
		flat[i * 3 + 1] = verts[i].y
		flat[i * 3 + 2] = verts[i].z
	out["vertices_flat"] = Array(flat)
	out.erase("navmesh_vertices")
	var output := OS.get_environment("PATH_AUDIT_OUT")
	if output.is_empty():
		output = "res://.path_audit"
	var path := output.path_join(region + "_navmesh.json")
	var f := FileAccess.open(path, FileAccess.WRITE)
	if f == null:
		push_error("cannot write " + path)
		quit(1); return
	f.store_string(JSON.stringify(out))
	f.close()
	print("EXPORTED_NAVMESH region=%s polys=%d verts=%d path=%s" % [region, polys.size(), verts.size(), path])
	game.queue_free()
	var until := Time.get_ticks_msec()+250
	while Time.get_ticks_msec()<until:
		await process_frame
		OS.delay_msec(5)
	quit()
