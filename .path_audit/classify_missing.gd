extends SceneTree
var game: Node3D
## Probe every reported missing cell with the exporter capsule and the real player capsule.
func _initialize() -> void:
	run.call_deferred()
func _disable_dynamic_actors() -> int:
	var count := 0
	for n in root.find_children("*", "CharacterBody3D", true, false):
		var body := n as CharacterBody3D
		if body == null or body == game.player: continue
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
	var raw := FileAccess.get_file_as_string("res://.path_audit/report/%s/%s_accepted.json" % [region, region])
	var data: Dictionary = JSON.parse_string(raw)
	game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	for i in 600:
		await physics_frame
		if game.nav != null and game.links_ready and game.town_services != null and game.town_services.bodies.has(108) and NavigationServer3D.map_get_iteration_id(game.nav.map_rid())>0:
			break
		OS.delay_msec(3)
	if game.nav == null or not game.links_ready or game.town_services == null:
		push_error("Game did not reach production-ready state")
		quit(1); return
	var animated := _disable_dynamic_actors()
	print("AUDIT_DYNAMIC disabled=%d" % animated)
	await physics_frame
	var space := root.world_3d.direct_space_state
	var player_capsule: CapsuleShape3D = game.player.get_node("Collision").shape
	var export_shape: CapsuleShape3D = player_capsule.duplicate()
	export_shape.radius += 0.04
	export_shape.height -= 0.32
	var player_shape: CapsuleShape3D = player_capsule.duplicate()
	var ray := PhysicsRayQueryParameters3D.new()
	ray.collision_mask = 1
	ray.collide_with_areas = false
	var q := PhysicsShapeQueryParameters3D.new()
	q.collision_mask = 2
	q.collide_with_bodies = true
	q.collide_with_areas = false
	q.shape = export_shape
	var qp := PhysicsShapeQueryParameters3D.new()
	qp.collision_mask = 3
	qp.collide_with_bodies = true
	qp.collide_with_areas = false
	qp.shape = player_shape
	var out := []
	for c in data["cases"]:
		var cells := []
		var seen := {}
		for cell in c["missing_cells"]:
			var x: int = int(cell[0]); var z: int = int(cell[1]); var h: float = float(cell[2])
			var key := "%d,%d,%.3f" % [x,z,h]
			if seen.has(key): continue
			seen[key] = true
			var p := Vector3((x+0.5)*0.5, h, (z+0.5)*0.5)
			# Recast's navmesh height is above the collided floor.  The real
			# exporter resolves the floor with this ray and probes from there.
			ray.from = p + Vector3.UP*0.36
			ray.to = p - Vector3.UP*0.72
			var hit := space.intersect_ray(ray)
			var fp := p
			if not hit.is_empty():
				fp.y = (hit.position as Vector3).y
			q.transform = Transform3D(Basis.IDENTITY, fp + Vector3(0,1.01,0))
			var blockers := space.intersect_shape(q, 6)
			qp.transform = Transform3D(Basis.IDENTITY, fp + Vector3(0,player_shape.height*0.5+0.02,0))
			var pblockers := space.intersect_shape(qp, 6)
			var names := []
			for b in blockers:
				var col = b.get("collider")
				names.append(String(col.name) if col != null else "?")
			cells.append({"x":x,"z":z,"h":h,"floor_y":fp.y,"export_blocked":not blockers.is_empty(),"export_blockers":names,"player_blocked":not pblockers.is_empty()})
		out.append({"case_id":c["case_id"],"cells":cells})
	var dest := "res://.path_audit/report/%s/%s_missing_probe.json" % [region,region]
	var f := FileAccess.open(dest,FileAccess.WRITE)
	f.store_string(JSON.stringify({"region":region,"cases":out}))
	f.close()
	var total := 0
	var blocked := 0
	var player_blocked := 0
	for c in out:
		for cell in c["cells"]:
			total += 1
			if cell["export_blocked"]: blocked += 1
			if cell["player_blocked"]: player_blocked += 1
	print("MISSING_PROBE region=%s cells=%d export_blocked=%d player_blocked=%d" % [region,total,blocked,player_blocked])
	game.queue_free()
	for i in 20:
		await process_frame
	quit()
