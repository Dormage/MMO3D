extends SceneTree
## Offline road-portal smoke: click the pines north portal and expect the paired
## island south road approach, not the debug teleporter or the map spawn.
const Goods := preload("res://scripts/town_goods.gd")
var registry: Node
var failures := 0

func _initialize() -> void:
	_run.call_deferred()

func _ready_at(id: String) -> bool:
	for i in 1800:
		await physics_frame
		if current_scene and current_scene._region_switch_ready() and registry.current_id() == id \
				and NavigationServer3D.map_get_iteration_id(current_scene.nav.map_rid()) > 0 \
				and current_scene.town_services and current_scene.town_services.bodies.has(Goods.PORTAL) \
				and current_scene.nav.closest(current_scene.player.global_position).distance_to(current_scene.player.global_position) < 1.0:
			return true
	push_error("Region not ready: " + id)
	return false

func _road_portal(to_region: String) -> Node3D:
	for i in 600:
		await physics_frame
		var town = current_scene.town_services
		if town and town.road_portals != null:
			for portal in town.road_portals.portals:
				if portal.target == to_region:
					return portal
	push_error("No road portal to " + to_region)
	return null

func _run() -> void:
	if not OS.get_cmdline_user_args().has("--temporary-bag"):
		quit(1)
		return
	registry = root.get_node("RegionState")
	var game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	if not await _ready_at("pines"):
		quit(1)
		return
	var portal: Node3D = await _road_portal("island")
	if portal == null or not portal.arrival.is_finite():
		quit(1)
		return
	var expected: Vector3 = portal.arrival
	var approach: Vector3 = portal.site + (portal.approach - portal.site).normalized() * 1.5
	game.player.global_position = approach
	game.free_cam = true
	game.set_process(false)
	var camera: Camera3D = game.camera
	camera.global_position = portal.site + (portal.approach - portal.site).normalized() * 7.0 + Vector3(0, 3.0, 0)
	camera.look_at(portal.site + Vector3(0, 1.6, 0), Vector3.UP)
	camera.current = true
	await physics_frame
	await physics_frame
	var screen: Vector2 = camera.unproject_position(portal.site + Vector3(0, 1.6, 0))
	var input := InputEventMouseButton.new()
	input.position = screen
	input.button_index = MOUSE_BUTTON_LEFT
	input.pressed = true
	if not game.town_services.handle(input):
		push_error("Road portal click was not handled")
		failures += 1
	elif not await _ready_at("island"):
		failures += 1
	else:
		var landed = current_scene.player.global_position
		print("ROAD_ARRIVED region=%s at=%s expected=%s gap=%.2f" % [
			registry.current_id(), str(landed), str(expected), landed.distance_to(expected)])
		if landed.distance_to(expected) > 1.5:
			push_error("Road arrival is not the paired approach")
			failures += 1
		if registry.pending_arrival.is_finite():
			push_error("Offline arrival pending flag was not consumed")
			failures += 1
	print("ROAD_TEST failures=", failures)
	quit(1 if failures else 0)
