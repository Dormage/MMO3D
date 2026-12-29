extends SceneTree
## --script tests/test_town_square.gd -- --region=town --temporary-bag
## Headless checks service access. A window also tests rendering and F9.
const Goods := preload("res://scripts/town_goods.gd")
const SHELL := preload("res://scripts/view_cutaway.gd").SHELL_LAYER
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
	var light := {}
	if env:
		for key in ["tonemap_exposure","adjustment_contrast","adjustment_saturation","fog_density",
				"fog_depth_begin","fog_depth_end","fog_depth_curve","fog_light_color",
				"ambient_light_energy","ambient_light_color"]:
			before[key] = env.get(key)
	if sun:
		for key in ["light_energy","light_color","rotation","shadow_opacity","directional_shadow_split_1",
				"directional_shadow_mode","directional_shadow_max_distance"]:
			light[key] = sun.get(key)
	root.add_child(game)
	current_scene = game
	for i in 600:
		await physics_frame
		if game.equipment_panel and game.links_ready and NavigationServer3D.map_get_iteration_id(game.nav.map_rid())>0:
			break
		OS.delay_msec(3)
	var bodies: Dictionary = game.town_services.bodies
	check(bodies.keys().filter(func(id): return id < 1000).size()==18,"Missing town services")
	for id in bodies:
		if id >= 1000:
			check(bodies[id].collision_layer==8,"Resident blocks walking %s" % id)
		var body: StaticBody3D = bodies[id]
		var point := body.global_position + body.global_basis.z*(1.30 if id>=Goods.EXTRACTOR else 1.72)
		var goal: Vector3 = game.nav.closest(point)
		var path: PackedVector3Array = game.nav.path(game.player.global_position,goal)
		check(path.size()>=2 and path[-1].distance_to(goal)<=.8 and path[-1].distance_to(body.global_position)<=Goods.REACH,
				"Unreachable service %s" % body.name)
	print("TOWN services and residents=",bodies.size())
	var graphical := DisplayServer.get_name()!="headless"
	if graphical:
		check(get_nodes_in_group(&"city_guards").size()==8,"Missing city guards")
		# The surrounding meadows share both quality groups with the square.
		var town: Node
		for layer in get_nodes_in_group(&"town_scenery"):
			if layer.get_script() == preload("res://scripts/town_square.gd"):
				town = layer
				break
		check(town!=null,"Missing town scenery")
		if town:
			await check_render(game,town)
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
		for key in light:
			check(sun.get(key)==light[key],"Sun left changed "+key)
		check(get_nodes_in_group(&"town_extra").is_empty(),"Scenery survived region exit")
	print("TOWN_SQUARE failures=",failures)
	quit(1 if failures else 0)


func check_render(game: Node, town: Node) -> void:
	var source := game.map.find_child("SM_Town_Buildings",true,false) as MeshInstance3D
	var houses: Dictionary = town._houses
	check(houses.size()==34 and source.layers==0,"Buildings were not separated")
	var total := 0
	for block: MeshInstance3D in houses.values():
		total += block.mesh.surface_get_array_index_len(0)
	check(total==source.mesh.surface_get_array_index_len(0),"Building coverage changed")
	print("TOWN buildings=",houses.size()," triangles=",total/3)
	var extras := get_nodes_in_group(&"town_extra").filter(func(node): return town.is_ancestor_of(node))
	check(extras.size()==3,"Missing scenery effects")
	for batch in extras:
		check(batch.multimesh.instance_count>0,"Empty "+batch.name)
	var start: int = game._quality
	for step in 3:
		var mode := (start+step)%3
		check(game._quality==mode,"F9 failed to cycle")
		check(town._ground.get_shader_parameter("simple")==(mode==1),"Wrong ground quality")
		for batch in extras:
			check(batch.visible==(mode!=1),"Wrong quality for "+batch.name)
		# The crop beds are now walkable. Stand by the north gable under the
		# axle, so the camera ray crosses the mill instead of open farmland.
		var mill := Vector3(3.75,0,31.25)
		for point in [Vector3(.5,0,4.4),Vector3(-14.8,0,8.3),mill,Vector3(28,0,6)]:
			game.debug_teleport(game.nav.closest(point))
			for i in 32:
				await process_frame
			if point.x==.5:
				check(houses[22].layers==SHELL and houses[27].layers==SHELL,"Market roofs changed layers")
			if point==mill:
				check(houses[33].layers==SHELL and game.cutaway.patch.visible,"Mill cutaway missing")
				var trim: Array = houses[33].get_meta(&"obstruction_trim",[])
				check(not trim.is_empty(),"Missing mill trim")
				for part in trim:
					check(part.layers==houses[33].layers,"Detached mill trim")
			var times := PackedFloat64Array()
			var previous := Time.get_ticks_usec()
			for i in 90:
				await process_frame
				var now := Time.get_ticks_usec()
				times.append((now-previous)*.001)
				previous = now
			times.sort()
			print("TOWN %s at %s scale=%.2f median=%.2fms p95=%.2fms" % [
				game.QUALITY_NAMES[mode],point,root.scaling_3d_scale,times[45],times[85]])
		for pressed in [true,false]:
			var event := InputEventKey.new()
			event.keycode = KEY_F9
			event.pressed = pressed
			root.push_input(event)
		await process_frame
	game._enter_free_camera()
	for i in 3:
		await process_frame
	for house in houses.values():
		check((house.layers & game.camera.cull_mask)!=0,"Missing house in free camera")
	check(not game.cutaway.patch.visible,"Scenery still fading in free camera")
	game._exit_free_camera()
	await create_timer(.45).timeout
	check(game.cutaway.patch.visible,"Scenery cutaway did not resume")
