extends SceneTree
## Graphical smoke test. Run with --disable-vsync --script tests/test_bazaar_quality.gd -- --region=desert --temporary-bag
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
		print("SKIP Bazaar rendering requires a window")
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
	var fixtures := get_nodes_in_group(&"bazaar_extra")
	var region = game.map.region
	check(not fixtures.is_empty(),"Missing Bazaar quality controls")
	for key in ["Jet_*","Gate_Carving_*","Court_Carving_*","Temple_Carving_*","SM_ground_floor","SM_terrain"]:
		var detail = region.find_child(key,true,false)
		check(detail != null and detail.material_override is ShaderMaterial, "Missing " + key)
	for key in ["LanternGlow","AmberHorizon"]:
		check(region.find_child(key,true,false) != null,"Missing " + key)
	var buildings = region.find_children("SM_bld_*","MeshInstance3D",true,false)
	check(buildings.size()==42 and not region.find_child("SM_bld_10_west_m",true,false),"Unexpected building count or blocked west gate")
	for house in buildings:
		check((house.layers & game.camera.cull_mask)!=0 and (house.layers & game.cutaway.slice.cull_mask)==0,"Incorrect cutaway layer on "+house.name)
		check(house.mesh.get_surface_count()==1 and house.material_override is ShaderMaterial,"Missing atlas on "+house.name)
	var gate = region.find_child("SM_rampart",true,false)
	var trim: Array = gate.get_meta(&"obstruction_trim",[])
	check(not trim.is_empty(),"No gate ornaments registered")
	var ground = region.find_child("SM_ground_floor",true,false)
	var cover = region.find_child("DunePatch_*",true,false)
	var start_mode: int = game._quality
	for step in 3:
		var mode := (start_mode + step) % 3
		check(game._quality == mode, "F9 did not cycle the preset")
		check(ground.material_override.get_shader_parameter("simple") == (mode==1),"Wrong sand quality")
		check((cover.visibility_range_end==0.)==(mode==2),"Wrong vegetation range")
		for node in fixtures:
			check(node.visible == (mode != 1), "Unexpected visibility of " + node.name)
		for point in [Vector3(0,0,4),Vector3(-6,0,18),Vector3(0,-4,90),Vector3(0,0,51)]:
			game.debug_teleport(game.nav.closest(point))
			for i in 32:
				await process_frame
			if point.z==51:
				check(gate.layers==1 and game.cutaway.patch.visible,"Missing local gate cutaway")
				for part in trim:
					check(part.layers==gate.layers,"Detached gate trim")
			var times := PackedFloat64Array()
			var previous := Time.get_ticks_usec()
			for i in 120:
				await process_frame
				var now := Time.get_ticks_usec()
				times.append((now-previous)*.001)
				previous = now
			times.sort()
			print("BAZAAR %s at %s scale=%.2f median=%.2fms p95=%.2fms" % [
				game.QUALITY_NAMES[mode], point, root.scaling_3d_scale, times[60], times[113]])
		cycle()
		await process_frame
	check(game._quality == start_mode, "Failed to return to the initial preset")
	game._enter_free_camera()
	for i in 3:
		await process_frame
	check(cover.visibility_range_end==0., "Missing desert foliage in free camera")
	check(gate.layers==1,"Gate not restored in free camera")
	for part in trim:
		check(part.layers==gate.layers,"Hidden trim in free camera")
	game._exit_free_camera()
	check((cover.visibility_range_end==0.)==(start_mode==2), "Vegetation range did not resume")
	root.get_node("GameAudio").music.stop()
	game.queue_free()
	for i in 12:
		await process_frame
	for key in fog_before:
		check(env.get(key)==fog_before[key], "Changed %s from %s to %s on exit" % [key, fog_before[key], env.get(key)])
	check(get_nodes_in_group(&"bazaar_extra").is_empty(), "Scenery survived region exit")
	print("BAZAAR failures=", failures)
	quit(1 if failures else 0)
