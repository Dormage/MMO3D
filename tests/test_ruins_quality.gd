extends SceneTree
## --script tests/test_ruins_quality.gd -- --region=ruins2 --temporary-bag
## Headless checks the cached geometry. In a window also check all F9 modes.
var failures := 0

func _initialize() -> void:
	run.call_deferred()

func check(ok: bool, message: String) -> void:
	if not ok:
		failures += 1
		push_error(message)

func run() -> void:
	var game = load("res://game.tscn").instantiate()
	var env := root.world_3d.environment
	var sun := root.find_child("SkySun",true,false) as DirectionalLight3D
	var before := {}
	if env:
		for key in ["tonemap_exposure","adjustment_contrast","adjustment_saturation","fog_enabled",
				"fog_mode","fog_depth_begin","fog_depth_end","fog_depth_curve","fog_light_color",
				"fog_density","ambient_light_color","ambient_light_energy","ambient_light_sky_contribution"]:
			before[key] = env.get(key)
	var light := sun.light_color if sun else Color.WHITE
	var energy := sun.light_energy if sun else 0.
	root.add_child(game)
	current_scene = game
	for i in 100:
		await physics_frame
	var region = game.map.region
	var terrain: MeshInstance3D = region.find_child("Terrain_GT",true,false)
	var tiles: Array = terrain.get_meta(&"cinder_ground",[])
	var source_indices := 0
	var rendered_indices := 0
	for i in terrain.mesh.get_surface_count():
		var mat := terrain.mesh.surface_get_material(i) as ShaderMaterial
		if mat and mat.shader == preload("res://shaders/city_ground.gdshader"):
			source_indices += terrain.mesh.surface_get_array_index_len(i)
	for tile: ArrayMesh in tiles:
		rendered_indices += tile.surface_get_array_index_len(0)
	check(not tiles.is_empty() and source_indices==rendered_indices,"Terrain coverage changed")
	print("RUINS tiles=",tiles.size()," triangles=",rendered_indices/3)
	var gate: MeshInstance3D = region.find_child("Gate_South_GT",true,false)
	check(gate.has_meta(&"cinder_masonry"),"Gate has no combined render mesh")
	var graphical := DisplayServer.get_name()!="headless"
	if graphical:
		check(get_nodes_in_group(&"city_ground").size()==tiles.size() and terrain.layers==0,"Ground batching failed")
		await check_render(game,region,gate)
	for audio in root.find_children("*","AudioStreamPlayer",true,false):
		audio.stop()
	game.queue_free()
	var until := Time.get_ticks_msec()+250
	while Time.get_ticks_msec()<until:
		await process_frame
		OS.delay_msec(5)
	if graphical:
		for key in before:
			check(env.get(key)==before[key],"Region left changed "+key)
		check(sun.light_color==light and sun.light_energy==energy,"Sun failed to reset")
		check(get_nodes_in_group(&"city_extra").is_empty(),"Scenery survived region exit")
	print("RUINS_QUALITY failures=", failures)
	quit(1 if failures else 0)


func check_render(game: Node, region: Node, gate: MeshInstance3D) -> void:
	var fixtures := get_nodes_in_group(&"city_extra")
	for key in ["Hearths","Firelight","Smoke","Embers"]:
		var batch := region.find_child(key,true,false) as MultiMeshInstance3D
		check(batch and batch.multimesh.instance_count>0,"Missing "+key)
	var houses := region.find_children("Inner_Ruins_RuinedHall_*_GT","MeshInstance3D",true,false)
	var rebuilt := 0
	for house: MeshInstance3D in houses:
		check(house.mesh.get_surface_count()==1 and house.material_override is ShaderMaterial,"Missing masonry on "+house.name)
		if house.has_meta(&"obstruction_trim"):
			rebuilt+=1
	check(rebuilt==6,"Missing roof ornaments")
	var trim: Array = gate.get_meta(&"obstruction_trim",[])
	check(not trim.is_empty(),"No gate ornaments registered")
	var ground := get_first_node_in_group(&"city_ground") as MeshInstance3D
	var cover := region.find_child("Flora_Patch_*",true,false) as MeshInstance3D
	var start: int = game._quality
	for step in 3:
		var mode := (start+step)%3
		check(game._quality==mode,"F9 failed to cycle")
		check(ground.material_override.get_shader_parameter("simple") == (mode==1),"Wrong stone quality")
		for node in fixtures:
			check(node.visible == (mode!=1),"Wrong visibility of "+node.name)
		for point in [Vector3(4,2,-25),Vector3(-23,2,-23),Vector3(4,1,44),Vector3(4,2,20)]:
			game.debug_teleport(game.nav.closest(point))
			for i in 32:
				await process_frame
			if point.z==20:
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
			print("RUINS %s at %s scale=%.2f median=%.2fms p95=%.2fms" % [
				game.QUALITY_NAMES[mode],point,root.scaling_3d_scale,times[60],times[113]])
		for pressed in [true,false]:
			var event := InputEventKey.new()
			event.keycode=KEY_F9
			event.pressed=pressed
			root.push_input(event)
		await process_frame
	game._enter_free_camera()
	for i in 3:
		await process_frame
	check(cover.visibility_range_end==0., "Missing free-camera trees")
	check(gate.layers==1,"Gate not restored in free camera")
	for part in trim:
		check(part.layers==gate.layers,"Hidden trim in free camera")
	game._exit_free_camera()
	check(cover.visibility_range_end>0., "Tree range did not resume")
