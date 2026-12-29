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
	var start: Vector3 = current_scene.player.global_position
	var path: PackedVector3Array = current_scene.nav.path(start, current_scene.nav.closest(portal.site))
	if path.size() < 2:
		push_error("No walkable route from the Bazaar to the west portal")
		quit(1)
		return
	print("WEST_PATH from=%s site=%s points=%d" % [str(start), str(portal.site), path.size()])
	for point in path:
		if absf(point.z) > 12:
			push_error("West route detours away from the gate at " + str(point))
			failures += 1
			break
	var space: PhysicsDirectSpaceState3D = current_scene.get_world_3d().direct_space_state
	for z in [-4.0, -1.5, 0.0, 1.5, 4.0]:
		var probe := PhysicsRayQueryParameters3D.create(Vector3(-42, 1.3, z), Vector3(-52, 1.3, z), 2)
		if space.intersect_ray(probe).is_empty() != (absf(z) < 2.45):
			push_error("Unexpected west wall collision at z=" + str(z))
			failures += 1
	var crossed := false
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
		var pos: Vector3 = current_scene.player.global_position
		if pos.x < -46 and pos.x > -48 and absf(pos.z) < 2.45 and absf(pos.y - 0.11) < 0.35:
			crossed = true
		if current_scene.player.global_position.distance_to(portal.site) <= Goods.REACH:
			current_scene.town_services.road_portals._activate(portal)
	if not crossed:
		push_error("Player never crossed the arch at street level")
		failures += 1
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
	root.get_node("GameAudio").shutdown(1 if failures else 0)
