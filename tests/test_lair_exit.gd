extends SceneTree
## godot --headless --fixed-fps 60 --script tests/test_lair_exit.gd -- --region=dragon_lair --offline --temporary-bag

const Goods := preload("res://scripts/town_goods.gd")

func _initialize() -> void:
	run.call_deferred()

func fail(reason: String) -> void:
	push_error(reason)
	quit(1)

func run() -> void:
	var game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	for i in 600:
		await physics_frame
		if game.links_ready and game.town_services and game.town_services.bodies.has(Goods.PORTAL):
			break
		OS.delay_msec(3)
	var services = game.town_services
	var disc := game.map.find_child("SM_PortalSurface", true, false) as MeshInstance3D
	if not disc or not services or not services.bodies.has(Goods.PORTAL):
		return fail("Missing obsidian portal")
	await physics_frame
	var center := disc.global_transform * disc.get_aabb().get_center()
	var spawn: Vector3 = game.player.global_position
	var gate: Vector3 = services.bodies[Goods.PORTAL].global_position
	var route: PackedVector3Array = game.nav.path(Vector3(0, 0, 26), gate)
	if route.size() < 2 or route[-1].distance_to(gate) > Goods.REACH:
		return fail("No route back from the arena")
	var click := InputEventMouseButton.new()
	click.button_index = MOUSE_BUTTON_LEFT
	click.pressed = true
	# The headless display defaults to 64 × 64 even with --resolution.
	root.mode = Window.MODE_WINDOWED
	for size in [Vector2i(1024, 768), Vector2i(1920, 800), Vector2i(1280, 720)]:
		root.size = size
		await process_frame
		var aspect: float = game.camera.get_camera_projection().get_aspect()
		if not is_equal_approx(aspect, float(size.x) / size.y):
			return fail("Unexpected camera aspect at %s" % size)
		print("LAIR_VIEWPORT ", root.size, " aspect ", aspect)
		for site in [spawn, Vector3(2, .01, 46), Vector3(0, .01, 38)]:
			for zoom in [game.CAM_MIN_DIST, game.CAM_MAX_DIST, game.CAM_START_DIST]:
				game.debug_teleport(site)
				game.debug_camera_to(site, zoom)
				# Sample the opening above and below its center along the wall.
				for offset in [-1.4, 1.4, 0.0]:
					var point := center + Vector3.BACK * float(offset)
					click.position = game.camera.unproject_position(point)
					if not game.camera.is_position_in_frustum(point) or services.pick(click.position) != Goods.PORTAL:
						return fail("Portal unreachable from %s at zoom %s, offset %s" % [site, zoom, offset])
	root.push_input(click, true)
	for i in 240:
		await physics_frame
		if services.menu.visible:
			break
	if not services.menu.visible or services.menu.page != "return_to_town":
		return fail("No return dialog after walking to the arch")
	services.menu.choose(0)
	var state = root.get_node("RegionState")
	for i in 900:
		await physics_frame
		if state.current_id() == "town" and current_scene and current_scene.links_ready and not state.transition_in_progress:
			print("LAIR_EXIT_OK")
			unload_current_scene()
			await process_frame
			quit()
			return
		OS.delay_msec(4)
	fail("Did not arrive in town")
