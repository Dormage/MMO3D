extends SceneTree
## Graphical smoke test. Run with --disable-vsync --script tests/test_sobioor_quality.gd -- --region=sobioor --temporary-bag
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
		print("SKIP Sobioor rendering requires a window")
		quit()
		return
	var game = load("res://game.tscn").instantiate()
	var env := root.world_3d.environment
	var fog_before := {}
	if env:
		for key in ["adjustment_contrast","adjustment_saturation","fog_enabled","fog_mode","fog_depth_begin","fog_depth_end","fog_depth_curve","fog_light_color","fog_density"]:
			fog_before[key] = env.get(key)
	root.add_child(game)
	current_scene = game
	for i in 100:
		await physics_frame
	var fixtures := get_nodes_in_group(&"sobioor_extra")
	var region = game.map.region
	check(not fixtures.is_empty(),"Missing Sobioor quality controls")
	for key in ["Eclipse_*","Zenith_*","Nadir_*","Cloth_*","Scrub_*","Backdrop_*","Glass_*"]:
		var detail = region.find_child(key,true,false)
		check(detail != null and detail.material_override is ShaderMaterial, "Missing " + key)
	for key in ["Sand","Molten"]:
		var mesh = region.find_child(key,true,false)
		check(mesh != null and mesh.material_override is ShaderMaterial,"Missing terrain shader for " + key)
	for key in ["Sirocco","OchreSky","Eruptions"]:
		check(region.find_child(key,true,false) != null,"Missing " + key)
	var start_mode: int = game._quality
	for step in 3:
		var mode := (start_mode + step) % 3
		check(game._quality == mode, "F9 did not cycle the preset")
		for node in fixtures:
			check(node.visible == (mode != 1), "Unexpected visibility of " + node.name)
		for point in [Vector3(26,0,28),Vector3(-31,0,22),Vector3(37,0,34),Vector3(-41.5,0,-36),Vector3(42,3,-24)]:
			game.debug_teleport(game.nav.closest(point))
			for i in 32:
				await process_frame
			var times := PackedFloat64Array()
			var previous := Time.get_ticks_usec()
			for i in 120:
				await process_frame
				var now := Time.get_ticks_usec()
				times.append((now-previous)*.001)
				previous = now
			times.sort()
			print("SOBIOOR %s at %s scale=%.2f median=%.2fms p95=%.2fms" % [
				game.QUALITY_NAMES[mode], point, root.scaling_3d_scale, times[60], times[113]])
		cycle()
		await process_frame
	check(game._quality == start_mode, "Failed to return to the initial preset")
	root.get_node("GameAudio").music.stop()
	game.queue_free()
	for i in 12:
		await process_frame
	for key in fog_before:
		check(env.get(key)==fog_before[key], "Changed %s from %s to %s on exit" % [key, fog_before[key], env.get(key)])
	check(get_nodes_in_group(&"sobioor_extra").is_empty(), "Scenery survived region exit")
	print("SOBIOOR failures=", failures)
	quit(1 if failures else 0)
