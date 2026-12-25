extends SceneTree
## Validate candidates with the real client CharacterBody and direct steering.
## This deliberately does not ask the navigation server for a path.
var game: Node3D
var player: CharacterBody3D

func _initialize() -> void:
	run.call_deferred()

func _ready_case(pos: Vector3) -> bool:
	game.debug_teleport(pos + Vector3(0, 0.10, 0))
	player.set_scripted_input(Vector2.ZERO)
	player.cancel_path()
	player.velocity = Vector3.ZERO
	player.set("_cam_yaw", 0.0)
	for i in 20:
		await physics_frame
	return player.global_position.distance_to(pos) < 0.8

func _disable_dynamic_actors() -> int:
	var count := 0
	for n in root.find_children("*", "CharacterBody3D", true, false):
		var body := n as CharacterBody3D
		if body == null or body == player: continue
		if not (body is PopulationActor or body is MonsterActor or body.is_in_group("population")):
			continue
		body.visible = false
		body.collision_layer = 0
		body.collision_mask = 0
		body.set_physics_process(false)
		body.process_mode = Node.PROCESS_MODE_DISABLED
		count += 1
	for group in ["city_guards", "smugglers"]:
		for n in root.get_tree().get_nodes_in_group(group):
			if n is CollisionObject3D:
				n.collision_layer = 0
				n.collision_mask = 0
				n.visible = false
			if n is Node3D:
				n.set_physics_process(false)
			n.process_mode = Node.PROCESS_MODE_DISABLED
			count += 1
	for n in root.find_children("*", "Node3D", true, false):
		var script = n.get_script()
		if script != null and script.resource_path.get_file() in ["population_field.gd", "monster_field.gd"]:
			n.set("enabled", false)
			count += 1
	var combat = game.get_node_or_null("IslandCombat")
	if combat != null:
		combat.queue_free()
		count += 1
	return count

func run() -> void:
	var region := ""
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--region="):
			region = arg.trim_prefix("--region=")
	var cases_path := OS.get_environment("AUDIT_CASES")
	if cases_path.is_empty():
		cases_path = "res://.path_audit/%s_validate.json" % region
	var raw := FileAccess.get_file_as_string(cases_path)
	if raw.is_empty():
		push_error("cannot read " + cases_path)
		quit(1); return
	var data: Dictionary = JSON.parse_string(raw)
	var cases: Array = data["cases"]
	game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	# Production readiness, not merely "some navmesh exists".  The map's
	# town services install static furniture and nav footprints after the base
	# navmesh; --nopop would remove them and create shortcuts through furniture.
	for i in 600:
		await physics_frame
		if game.nav != null and game.links_ready and game.town_services != null and game.town_services.bodies.has(108) and NavigationServer3D.map_get_iteration_id(game.nav.map_rid())>0:
			break
		OS.delay_msec(3)
	if game.nav == null or not game.links_ready or game.town_services == null:
		push_error("Game did not reach production-ready state")
		quit(1); return
	player = game.player
	var animated := _disable_dynamic_actors()
	print("AUDIT_DYNAMIC disabled=%d" % animated)
	await physics_frame
	var out_path := OS.get_environment("AUDIT_WALK_OUT")
	if out_path.is_empty():
		out_path = "res://.path_audit/%s_walk.json" % region
	var results := []
	var index := 0
	for c in cases:
		var a: Array = c["a_pos"]
		var b: Array = c["b_pos"]
		var a3 := Vector3(float(a[0]), float(a[2]), float(a[1]))
		var b3 := Vector3(float(b[0]), float(b[2]), float(b[1]))
		var start_ok: bool = await _ready_case(a3)
		var start_pos := player.global_position
		var ok := false
		var frames := 0
		var min_dist := start_pos.distance_to(b3)
		var stuck := 0
		var track := [start_pos]
		var last_pos := start_pos
		var min_y := start_pos.y
		var max_y := start_pos.y
		var stop_horizontal := 0.32
		var stop_3d := 0.35
		if start_ok and start_pos.distance_to(b3) > 0.30:
			var limit := mini(12000, maxi(300, int(ceil(start_pos.distance_to(b3) / 0.06 * 60.0)) + 600))
			while frames < limit:
				var d := b3 - player.global_position
				var dy := absf(d.y)
				d.y = 0.0
				if d.length() <= stop_horizontal:
					# Horizontal arrival is not enough.  A cliff fall that lands under
					# the destination must not count as a walkable shortcut.
					ok = dy <= stop_3d
					break
				d = d.normalized()
				# _cam_yaw is zero: world (dx,dz) -> scripted (dx,-dz).
				player.set_scripted_input(Vector2(d.x, -d.z))
				await physics_frame
				frames += 1
				if frames % 3 == 0:
					if not track.is_empty() and player.global_position.distance_to(track[-1]) > 0.02:
						track.append(player.global_position)
				var dist := player.global_position.distance_to(b3)
				min_dist = minf(min_dist, dist)
				min_y = minf(min_y, player.global_position.y)
				max_y = maxf(max_y, player.global_position.y)
				if player.global_position.distance_to(last_pos) < 0.0005:
					stuck += 1
				else:
					stuck = 0
				last_pos = player.global_position
				if stuck > 90:
					break
			player.set_scripted_input(Vector2.ZERO)
			var end_dist := player.global_position.distance_to(b3)
			min_y = minf(min_y, player.global_position.y)
			max_y = maxf(max_y, player.global_position.y)
			if end_dist <= stop_3d:
				ok = true
			else:
				ok = false
			if not track.is_empty() and player.global_position.distance_to(track[-1]) > 0.02:
				track.append(player.global_position)
		elif start_ok:
			ok = true
		results.append({
			"index": index,
			"cluster": c.get("cluster"),
			"start_ok": start_ok,
			"walk_ok": ok,
			"frames": frames,
			"start": [start_pos.x, start_pos.z, start_pos.y],
			"end": [player.global_position.x, player.global_position.z, player.global_position.y],
			"min_distance": min_dist,
			"end_distance": player.global_position.distance_to(b3),
			"y_min": min_y,
			"y_max": max_y,
			"a": [a3.x, a3.z, a3.y],
			"b": [b3.x, b3.z, b3.y],
			"extra": c.get("extra"),
			"track": track.map(func(p): return [p.x, p.z, p.y]),
		})
		print("WALK index=%d cluster=%s ok=%s frames=%d start_ok=%s min=%.2f end=(%.2f,%.2f,%.2f) b=(%.2f,%.2f,%.2f)" % [
			index, str(c.get("cluster")), str(ok), frames, str(start_ok), min_dist,
			player.global_position.x, player.global_position.z, player.global_position.y, b3.x, b3.z, b3.y])
		index += 1
	var f := FileAccess.open(out_path, FileAccess.WRITE)
	f.store_string(JSON.stringify({"region": region, "results": results}))
	f.close()
	print("WALK_DONE region=%s cases=%d ok=%d path=%s" % [region, results.size(), results.filter(func(r): return r["walk_ok"]).size(), out_path])
	game.queue_free()
	var until := Time.get_ticks_msec()+250
	while Time.get_ticks_msec()<until:
		await process_frame
		OS.delay_msec(5)
	quit()
