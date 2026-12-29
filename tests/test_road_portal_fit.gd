extends SceneTree
## Run once per road region with --region=... --offline --temporary-bag.
## Check the live collision floor, not the height stored in the travel data.

func _initialize() -> void:
	_run.call_deferred()

func _run() -> void:
	if not OS.get_cmdline_user_args().has("--temporary-bag") or not OS.get_cmdline_user_args().has("--offline"):
		quit(1)
		return
	var game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	var roads: Node3D
	for i in 3000:
		await physics_frame
		if game.links_ready and game.town_services and game.town_services.road_portals:
			roads = game.town_services.road_portals
			break
	if not roads or roads.portals.is_empty():
		push_error("No road gates in scene")
		quit(1)
		return
	for i in 3:
		await physics_frame
	var space: PhysicsDirectSpaceState3D = game.get_world_3d().direct_space_state
	var failures := 0
	var region: String = root.get_node("RegionState").current_id()
	var expected := 0
	for gate in load("res://scripts/road_portals.gd")._packed().values():
		if gate.region == region:
			expected += 1
	if expected != roads.portals.size():
		push_error("Missing gate in " + region)
		failures += 1
	for portal in roads.portals:
		var frame: MeshInstance3D = portal.get_node("Visual/portal")
		var disc: MeshInstance3D = portal.get_node("Visual/surface")
		var center := disc.to_global(disc.get_aabb().get_center())
		var pick: CollisionShape3D = portal.body.get_child(0)
		if pick.global_position.distance_to(center) > .01:
			push_error("Misaligned portal click target " + portal.portal_id)
			failures += 1
		var up := Vector3.UP*2
		for i in 24:
			var angle := TAU*i/24
			var foot := frame.to_global(Vector3(1.95*cos(angle),0,.96*sin(angle)))
			var floor_hit := space.intersect_ray(PhysicsRayQueryParameters3D.create(foot+up,foot-up,1))
			if floor_hit.is_empty() or floor_hit.position.y < foot.y+frame.get_aabb().position.y or floor_hit.position.y > foot.y+.24:
				push_error("Exposed or buried footing at %s, sample %d" % [portal.portal_id,i])
				failures += 1
				break
		# A wall across the approach can hide a gate even with a sound foundation.
		var eye: Vector3 = portal.approach + Vector3.UP*1.6
		var hit := space.intersect_ray(PhysicsRayQueryParameters3D.create(eye,center,2|16))
		if hit.get("collider") != portal.body:
			push_error("Blocked portal " + portal.portal_id)
			failures += 1
	print("ROAD_FIT region=",region," gates=",roads.portals.size()," failures=",failures)
	# Let the audio mixer release region-owned looping ambience before exit.
	game.queue_free()
	var until := Time.get_ticks_msec()+150
	while Time.get_ticks_msec()<until:
		await process_frame
	root.get_node("GameAudio").shutdown(1 if failures else 0)
