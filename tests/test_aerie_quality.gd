extends SceneTree
## Graphical smoke test. Run with --disable-vsync --script tests/test_aerie_quality.gd -- --region=island --temporary-bag
## Compare timings on the same hardware. Slow hardware is not a test failure.
var failures := 0

func _initialize() -> void:
	run.call_deferred()

func check(ok: bool, message: String) -> void:
	if not ok:
		failures += 1
		push_error(message)

func cycle() -> void:
	for pressed in [true, false]:
		var event := InputEventKey.new()
		event.keycode = KEY_F9
		event.pressed = pressed
		root.push_input(event)

func run() -> void:
	if DisplayServer.get_name() == "headless":
		print("SKIP Flying Islands rendering requires a window")
		quit()
		return
	var game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	for i in 100:
		await physics_frame
	var fixtures := get_nodes_in_group(&"aerie_extra")
	var lamps := get_first_node_in_group(&"aerie_lights")
	if lamps == null or fixtures.is_empty():
		push_error("Missing Flying Islands scenery")
		quit(1)
		return
	var start_mode: int = game._quality
	for step in 3:
		var mode := (start_mode + step) % 3
		check(game._quality == mode, "F9 did not cycle the preset")
		check(lamps.is_processing() == (mode != 1), "Unexpected crystal lighting mode")
		for node in fixtures:
			check(node.visible == (mode != 1), "Unexpected visibility of " + node.name)
		for point in [Vector3(-17,0,15), Vector3(-56,2,-9), Vector3(-93,6,95)]:
			game.debug_teleport(game.nav.closest(point))
			for i in 32:
				await process_frame
			if mode == 1:
				for lamp in lamps.lights:
					check(not lamp.visible, "Performance left a lamp active")
			var times := PackedFloat64Array()
			var previous := Time.get_ticks_usec()
			for i in 120:
				await process_frame
				var now := Time.get_ticks_usec()
				times.append((now-previous)*.001)
				previous = now
			times.sort()
			print("AERIE %s at %s scale=%.2f median=%.2fms p95=%.2fms" % [
				game.QUALITY_NAMES[mode], point, root.scaling_3d_scale, times[60], times[113]])
		cycle()
		await process_frame
	check(game._quality == start_mode, "Failed to return to the initial preset")
	print("AERIE failures=", failures)
	quit(1 if failures else 0)
