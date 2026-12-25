extends SceneTree
## Rasterise collision-derived standable surfaces for the client character.
## This is a candidate generator: final truth is the real controller walk.
const STEP := 0.5
var game: Node3D
var space: PhysicsDirectSpaceState3D
var capsule: CapsuleShape3D
var capsule_shape: PhysicsShapeQueryParameters3D
var ray: PhysicsRayQueryParameters3D
var water: Node

func _initialize() -> void:
	run.call_deferred()

func _parse_bounds() -> Array:
	var raw := OS.get_environment("AUDIT_BOUNDS")
	var parts := raw.split(",")
	var out: Array = []
	for p in parts:
		out.append(float(p))
	return out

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
	if region.is_empty():
		push_error("--region required")
		quit(2); return
	game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	# Production readiness plus static service furniture.  --nopop removes the
	# town services (and their real colliders) entirely; keeping services and
	# disabling only population/combat preserves the map the player walks.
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
	space = root.world_3d.direct_space_state
	capsule = game.player.get_node("Collision").shape.duplicate() as CapsuleShape3D
	capsule_shape = PhysicsShapeQueryParameters3D.new()
	capsule_shape.shape = capsule
	capsule_shape.collision_mask = 2
	capsule_shape.collide_with_bodies = true
	capsule_shape.collide_with_areas = false
	ray = PhysicsRayQueryParameters3D.new()
	ray.collision_mask = 3
	ray.collide_with_areas = false
	water = game.nav
	var bounds := _parse_bounds()
	var xmin: float = bounds[0]; var xmax: float = bounds[1]
	var zmin: float = bounds[2]; var zmax: float = bounds[3]
	var ytop: float = bounds[4]; var ybottom: float = bounds[5]
	var max_cells := 0
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--maxcells="):
			max_cells = int(arg.trim_prefix("--maxcells="))
	var out_path := OS.get_environment("AUDIT_PHYS_OUT")
	if out_path.is_empty():
		out_path = ".path_audit/%s_physical.tsv" % region
	var out := FileAccess.open(out_path, FileAccess.WRITE)
	if out == null:
		push_error("cannot open " + out_path)
		quit(1); return
	out.store_line("# region=%s step=%.3f bounds=%.3f,%.3f,%.3f,%.3f,%.3f,%.3f" % [region, STEP, xmin, xmax, zmin, zmax, ytop, ybottom])
	var ix0 := int(floor(xmin / STEP)); var ix1 := int(floor(xmax / STEP))
	var iz0 := int(floor(zmin / STEP)); var iz1 := int(floor(zmax / STEP))
	var total := 0
	var kept := 0
	var blocked := 0
	var wet := 0
	var t0 := Time.get_ticks_msec()
	for ix in range(ix0, ix1 + 1):
		for iz in range(iz0, iz1 + 1):
			total += 1
			if max_cells > 0 and total > max_cells:
				break
			var x := (ix + 0.5) * STEP
			var z := (iz + 0.5) * STEP
			var start_y := ytop
			var hits := 0
			while start_y > ybottom and hits < 12:
				ray.from = Vector3(x, start_y, z)
				ray.to = Vector3(x, ybottom, z)
				var hit := space.intersect_ray(ray)
				if hit.is_empty():
					break
				hits += 1
				var pos: Vector3 = hit["position"]
				var normal: Vector3 = hit["normal"]
				start_y = pos.y - 0.06
				if normal.y < 0.5:
					continue
				if bool(water.call("is_water", pos + Vector3(0, 0.1, 0))):
					wet += 1
					continue
				capsule_shape.transform = Transform3D(Basis.IDENTITY, Vector3(x, pos.y + capsule.height * 0.5 + 0.02, z))
				var overlaps := space.intersect_shape(capsule_shape, 1)
				if not overlaps.is_empty():
					blocked += 1
					continue
				out.store_line("%d %d %d" % [ix, iz, roundi(pos.y * 1000.0)])
				kept += 1
			if max_cells > 0 and total >= max_cells:
				break
		if max_cells > 0 and total >= max_cells:
			break
	out.close()
	print("PHYSICAL region=%s total=%d cells kept=%d surfaces blocked=%d wet=%d ms=%d path=%s" % [region, total, kept, blocked, wet, Time.get_ticks_msec()-t0, out_path])
	game.queue_free()
	var until := Time.get_ticks_msec()+250
	while Time.get_ticks_msec()<until:
		await process_frame
		OS.delay_msec(5)
	quit()
