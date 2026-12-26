extends SceneTree
## --fixed-fps 60 --script tests/test_veyl_reckoning.gd -- --region=ruins2 --temporary-bag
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
	var echoes := get_first_node_in_group("veyl_reckoning")
	var collectors := get_nodes_in_group("island_enemies").filter(func(a): return a.species=="veyl")
	if not echoes or collectors.is_empty():
		push_error("Missing Veyl or echoes")
		quit(1)
		return
	var boss: PopulationActor = collectors[0]
	boss.set_physics_process(false)
	boss._model_sleeping = false
	var strike = boss.strike
	var mesh: MultiMesh = echoes.masks
	var region = game.map.region
	var sites = JSON.parse_string(FileAccess.get_file_as_string("res://data/monster_sites.json")).veyl
	for site in sites:
		boss.global_position = Vector3(site[0],region._ground_height(site[0],site[1]),site[1])
		game.player.global_position = boss.global_position + Vector3.BACK*4.
		strike.begin(100,300,game.player,"shared_tithe")
		strike.sample(200)
		strike.stop_cast()
		check(echoes.pulse.z==0. and not echoes.is_processing(),"Cancelled cast left shadow")
		strike.begin(100,300,game.player,"shared_tithe",7.75)
		strike.sample(285)
		strike.release(300,game.player,"shared_tithe")
		strike.sample(300)
		echoes._process(.8)
		strike.release(300,game.player,"shared_tithe")
		check(is_equal_approx(echoes.pulse.w,.8),"Repeated hit restarted the shadow")
		check(mesh.visible_instance_count==12,"Missing skulls")
		check(echoes.wisps.visible_instance_count==mesh.visible_instance_count,"Shroud missing")
		check(echoes.global_position.is_equal_approx(boss.global_position) and echoes.pulse.z==7.75,"Wrong epicenter or radius")
		if DisplayServer.get_name()!="headless":
			check(echoes.land and echoes.land.get_shader_parameter("reckoning")==echoes.pulse,"Stone missed shadow")
			for i in mesh.visible_instance_count:
				var pos: Vector3 = echoes.to_global(mesh.get_instance_transform(i).origin)
				check(absf(pos.y-region._ground_height(pos.x,pos.z))<.01,"Skull off ground")
				check(pos.distance_to(boss.global_position)<7.75,"Skull outside shadow")
		strike.stop_cast()
		check(echoes.is_processing(),"Recovery removed skulls prematurely")
		print("VEYL_RECKONING site=",site," masks=",mesh.visible_instance_count)
		echoes._process(4.)
		check(not echoes.is_processing() and mesh.visible_instance_count==0 and echoes.pulse==Vector4.ZERO,"Reckoning did not clear")
	strike.release(600,game.player,"veyl")
	check(mesh.visible_instance_count==5 and echoes.global_position.distance_to(game.player.global_position)<.1,"Slash missed victim")
	for audio in root.find_children("*","AudioStreamPlayer3D",true,false)+root.find_children("*","AudioStreamPlayer",true,false):
		audio.stop()
	unload_current_scene()
	for i in 30:
		await process_frame
		OS.delay_msec(12)
	print("VEYL_RECKONING failures=",failures)
	quit(int(failures>0))
