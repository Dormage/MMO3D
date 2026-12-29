extends SceneTree
## Graphical smoke test. Run with --disable-vsync --script tests/test_wetlands_quality.gd -- --region=wetlands --temporary-bag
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
		print("SKIP Wetlands rendering requires a window")
		quit()
		return
	var game = load("res://game.tscn").instantiate()
	var env := root.world_3d.environment
	var fog_before := {}
	if env:
		for key in ["tonemap_exposure","adjustment_contrast","adjustment_saturation","fog_enabled","fog_mode","fog_depth_begin","fog_depth_end","fog_depth_curve","fog_light_color","fog_density"]:
			fog_before[key] = env.get(key)
	root.add_child(game)
	current_scene = game
	for i in 100:
		await physics_frame
	var fixtures := get_nodes_in_group(&"wetland_extra")
	var region = game.map.region
	check(not fixtures.is_empty(),"Missing Wetlands quality controls")
	for key in ["Board_*","Iris_*","Crown_*","Light_*","Wheel_*","SM_Ground","SM_RibCourt","WaterExtension"]:
		var detail = region.find_child(key,true,false)
		check(detail != null and detail.material_override is ShaderMaterial, "Missing " + key)
	for key in ["Damselflies","MarshHorizon","EmberGlow","SpiritGlow"]:
		check(region.find_child(key,true,false) != null,"Missing " + key)
	check(not region.find_child("SM_Bridges",true,false).visible,"Double bridge")
	var river = region.find_child("WaterExtension",true,false)
	check(region.find_child("SM_Vegetation",true,false)==null,"The old tangle is back")
	var cover = region.find_child("broadleaf_0_*",true,false)
	var tufts = region.find_child("grass_0_*",true,false)
	check(tufts.cast_shadow==GeometryInstance3D.SHADOW_CASTING_SETTING_OFF,"Grass shadow pass")
	var start_mode: int = game._quality
	for step in 3:
		var mode := (start_mode + step) % 3
		check(game._quality == mode, "F9 did not cycle the preset")
		check(river.material_override.get_shader_parameter("simple") == (mode==1),"Wrong water quality")
		check(is_equal_approx(cover.visibility_range_end,[62.,50.,84.][mode]+28.4),"Wrong vegetation range")
		for node in fixtures:
			check(node.visible == (mode != 1), "Unexpected visibility of " + node.name)
		for point in [Vector3(0,1,0),Vector3(-11,1,-5),Vector3(27,2,12.7),Vector3(-18,1,-27),Vector3(81,2,-57)]:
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
			print("WETLANDS %s at %s scale=%.2f median=%.2fms p95=%.2fms" % [
				game.QUALITY_NAMES[mode], point, root.scaling_3d_scale, times[60], times[113]])
		cycle()
		await process_frame
	check(game._quality == start_mode, "Failed to return to the initial preset")
	var court = region.find_child("SM_RibCourt",true,false)
	game._enter_free_camera()
	await process_frame
	await process_frame
	check(not game.cutaway.patch.visible,"Free camera should see full scenery")
	check(not court.material_override.get_shader_parameter("cutaway"),"Court still open in free camera")
	check(cover.visibility_range_end==0., "Missing distant plants in free camera")
	game._exit_free_camera()
	await create_timer(.45).timeout
	check(game.cutaway.patch.visible,"Scenery cutaway did not resume")
	check(court.material_override.get_shader_parameter("cutaway"),"Court opening did not resume")
	check(is_equal_approx(cover.visibility_range_end,[62.,50.,84.][start_mode]+28.4), "Vegetation range did not resume")
	root.get_node("GameAudio").music.stop()
	game.queue_free()
	for i in 12:
		await process_frame
	for key in fog_before:
		check(env.get(key)==fog_before[key], "Changed %s from %s to %s on exit" % [key, fog_before[key], env.get(key)])
	check(get_nodes_in_group(&"wetland_extra").is_empty(), "Scenery survived region exit")
	print("WETLANDS failures=", failures)
	quit(1 if failures else 0)
