extends SceneTree
## --fixed-fps 60 --script tests/test_vorrakh_caldera.gd -- --region=sobioor --temporary-bag
var failures := 0

func _initialize() -> void:
	run.call_deferred()

func check(ok: bool, reason: String) -> void:
	if not ok:
		failures += 1
		push_error(reason)

func run() -> void:
	var game: Node = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	while not game.links_ready:
		await process_frame
	var caldera := get_first_node_in_group("vorrakh_caldera")
	var wyrms := get_nodes_in_group("island_enemies").filter(func(a): return a.species=="vorrakh")
	if not caldera or wyrms.is_empty():
		push_error("Missing Vorrakh or caldera")
		quit(1)
		return
	var boss: PopulationActor = wyrms[0]
	boss.set_physics_process(false)
	boss._model_sleeping = false
	var strike = boss.strike
	var mesh: MultiMesh = caldera.jets
	var region = game.map.region
	var sites = JSON.parse_string(FileAccess.get_file_as_string("res://data/monster_sites.json")).vorrakh
	for site in sites:
		boss.global_position = Vector3(site[0],region._ground_height(site[0],site[1]),site[1])
		game.player.global_position = boss.global_position + Vector3.BACK*4.
		strike.begin(100,300,game.player,"eclipse_nova")
		strike.sample(200)
		check(caldera.pulse.w<0. and caldera.is_processing(),"Missing eclipse on charge")
		strike.stop_cast()
		check(caldera.pulse.z==0. and not caldera.is_processing(),"Cancelled cast left shadow")
		strike.begin(100,300,game.player,"eclipse_nova",7.75)
		strike.sample(285)
		strike.release(300,game.player,"eclipse_nova")
		strike.sample(300)
		caldera._process(.8)
		strike.release(300,game.player,"eclipse_nova")
		check(is_equal_approx(caldera.pulse.w,.8),"Repeated hit restarted the shadow")
		check(mesh.visible_instance_count==12,"Missing vents")
		check(caldera.rocks.visible_instance_count==mesh.visible_instance_count*4,"Basalt missing")
		check(caldera.global_position.is_equal_approx(boss.global_position) and caldera.pulse.z==7.75,"Wrong epicenter or radius")
		if DisplayServer.get_name()!="headless":
			check(caldera.terrain.size()>1,"Missing sand or relics")
			for mat in caldera.terrain:
				check(mat.get_shader_parameter("sunfall")==caldera.pulse,"Stone missed eclipse")
			for i in mesh.visible_instance_count:
				var pos: Vector3 = caldera.to_global(mesh.get_instance_transform(i).origin)
				check(absf(pos.y-region._ground_height(pos.x,pos.z))<.01,"Vent off ground")
				check(pos.distance_to(boss.global_position)<7.75,"Vent outside shadow")
		strike.stop_cast()
		check(caldera.is_processing(),"Recovery removed vents prematurely")
		print("VORRAKH_CALDERA site=",site," jets=",mesh.visible_instance_count)
		caldera._process(4.)
		check(not caldera.is_processing() and mesh.visible_instance_count==0 and caldera.pulse==Vector4.ZERO,"Caldera did not clear")
	strike.release(600,game.player,"vorrakh")
	check(mesh.visible_instance_count==5 and caldera.global_position.distance_to(game.player.global_position)<.1,"Maw missed victim")
	for audio in root.find_children("*","AudioStreamPlayer3D",true,false)+root.find_children("*","AudioStreamPlayer",true,false):
		audio.stop()
	unload_current_scene()
	for i in 30:
		await process_frame
		OS.delay_msec(12)
	print("VORRAKH_CALDERA failures=",failures)
	quit(int(failures>0))
