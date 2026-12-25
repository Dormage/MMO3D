extends SceneTree
## Offline west gate and road link: walk from the Bazaar interior through the new
## west arch and down the ramp to the desert_W portal, then land at the Sobioor
## east road approach.  The debug teleporter menus are not used.
const Goods := preload("res://scripts/town_goods.gd")
var registry: Node
var failures := 0

func _initialize() -> void:
	_run.call_deferred()

func _ready_at(id: String) -> bool:
	for i in 2400:
		await physics_frame
		if current_scene and current_scene._region_switch_ready() and registry.current_id() == id \
				and NavigationServer3D.map_get_iteration_id(current_scene.nav.map_rid()) > 0 \
				and current_scene.town_services and current_scene.town_services.bodies.has(Goods.PORTAL) \
				and current_scene.nav.closest(current_scene.player.global_position).distance_to(current_scene.player.global_position) < 1.0:
			return true
	push_error("Region not ready: " + id)
	return false

func _run() -> void:
	if not OS.get_cmdline_user_args().has("--temporary-bag"):
		quit(1)
		return
	registry = root.get_node("RegionState")
	var game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	if not await _ready_at("desert"):
		quit(1)
		return
	var portal: Node3D = null
	for i in 600:
		await physics_frame
		var town = current_scene.town_services
		if town and town.road_portals != null:
			for candidate in town.road_portals.portals:
				if candidate.portal_id == "desert_W":
					portal = candidate
					break
		if portal != null:
			break
	if portal == null or portal.target != "sobioor" or not portal.arrival.is_finite():
		push_error("Missing desert_W -> sobioor road portal")
		quit(1)
		return
	var expected: Vector3 = portal.arrival
	var start := Vector3(-50.0, -3.8, 0.0)
	current_scene.player.global_position = start
	await physics_frame
	await physics_frame
	if current_scene.player.global_position.distance_to(start) > 2.0:
		push_error("West gate test start is not on the Bazaar floor")
		quit(1)
		return
	var path: PackedVector3Array = current_scene.nav.path(
		current_scene.player.global_position, current_scene.nav.closest(portal.site))
	if path.size() < 2:
		push_error("No walkable route from the Bazaar to the west portal")
		quit(1)
		return
	print("WEST_PATH from=%s site=%s points=%d" % [str(start), str(portal.site), path.size()])
	var space: PhysicsDirectSpaceState3D = current_scene.get_world_3d().direct_space_state
	var probe := PhysicsRayQueryParameters3D.create(Vector3(-50.0, -2.5, 0.0), Vector3(-58.0, -4.8, 0.0), 2)
	var hit: Dictionary = space.intersect_ray(probe)
	print("WEST_WALL_PROBE hit=%s" % str(hit.get("position", "none")))
	for probe_y in [-2.0, -2.5, -3.0, -3.4, -3.7, -3.85]:
		var p_hit: Dictionary = space.intersect_ray(PhysicsRayQueryParameters3D.create(
			Vector3(-50.0, probe_y, 0.0), Vector3(-54.0, probe_y, 0.0), 2))
		print("WEST_RAY y=%.2f hit=%s" % [probe_y, str(p_hit.get("position", "none"))])
	for probe_x in [-50.2, -50.5, -50.8, -51.0]:
		var p_hit2: Dictionary = space.intersect_ray(PhysicsRayQueryParameters3D.create(
			Vector3(probe_x, -3.8, 0.0), Vector3(probe_x, -1.5, 0.0), 2))
		print("WEST_RAY_UP x=%.2f hit=%s" % [probe_x, str(p_hit2.get("position", "none"))])
	if not current_scene.player.move_along(path):
		push_error("Could not start the west gate walk")
		quit(1)
		return
	var walked := false
	for i in 3600:
		await physics_frame
		if registry.current_id() != "desert":
			walked = true
			break
		if current_scene == null or current_scene.player == null or current_scene.player.defeated:
			break
		if current_scene.player.global_position.distance_to(portal.site) <= Goods.REACH:
			current_scene.town_services.road_portals._activate(portal)
	if not walked or not await _ready_at("sobioor"):
		if current_scene != null and current_scene.player != null:
			print("WEST_STUCK pos=%s near=%.2f path=%s pending=%s" % [
				str(current_scene.player.global_position),
				current_scene.player.global_position.distance_to(portal.site),
				str(current_scene.player.is_path_active()),
				str(current_scene.town_services.road_portals.pending != null)])
		push_error("West gate route did not reach the road portal")
		failures += 1
	else:
		var landed: Vector3 = current_scene.player.global_position
		print("WEST_LANDED region=%s at=%s expected=%s gap=%.2f" % [
			registry.current_id(), str(landed), str(expected), landed.distance_to(expected)])
		if landed.distance_to(expected) > 1.5:
			push_error("West road arrival is not the paired Sobioor approach")
			failures += 1
		if registry.pending_arrival.is_finite():
			push_error("Offline arrival pending flag was not consumed")
			failures += 1
	print("WEST_TEST failures=", failures)
	quit(1 if failures else 0)
