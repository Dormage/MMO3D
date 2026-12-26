extends SceneTree
## --headless --fixed-fps 60 --script tests/test_kharoz_dunes.gd -- --region=desert --temporary-bag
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
	var dunes := get_first_node_in_group("kharoz_dunes")
	var kings := get_nodes_in_group("island_enemies").filter(func(a): return a.species=="kharoz")
	if not dunes or kings.is_empty() or dunes.sockets.is_empty():
		push_error("Missing desert, Kharoz or dune scenery")
		quit(1)
		return
	var boss: PopulationActor = kings[0]
	boss.set_physics_process(false)
	boss._model_sleeping = false
	var strike = boss.strike
	var mesh: MultiMesh = dunes.debris.multimesh
	var region = game.map.region
	var sites = JSON.parse_string(FileAccess.get_file_as_string("res://data/monster_sites.json")).kharoz
	for site in sites:
		boss.global_position = Vector3(site[0],region._ground_height(site[0],site[1]),site[1])
		game.player.global_position = boss.global_position + Vector3.BACK*4.
		strike.begin(100,300,game.player,"eclipse_nova")
		strike.sample(200)
		strike.stop_cast()
		check(dunes.burn.z==0. and not dunes.is_processing(),"Cancelled cast lit the dunes")
		strike.begin(100,300,game.player,"eclipse_nova")
		strike.sample(255)
		strike.release(300,game.player,"eclipse_nova")
		strike.sample(300)
		dunes._process(.8)
		strike.release(300,game.player,"eclipse_nova")
		check(is_equal_approx(dunes.burn.w,.8),"Repeated hit restarted the storm")
		check(dunes.smoking>0 and mesh.visible_instance_count==54+dunes.smoking,"Missing fire or smoke")
		check(dunes.surface.get_shader_parameter("sunfire")==dunes.burn,"Sand pulse out of sync")
		check(dunes.global_position.is_equal_approx(boss.global_position),"Wrong epicenter")
		if DisplayServer.get_name()!="headless":
			for i in mesh.visible_instance_count:
				var pos: Vector3 = dunes.to_global(mesh.get_instance_transform(i).origin)
				if mesh.get_instance_custom_data(i).r>2.5:
					check(dunes.sockets.has(pos),"Smoke missed scenery")
				else:
					check(absf(pos.y-region._ground_height(pos.x,pos.z))<.01,"Fire off slope")
		print("KHAROZ_DUNES site=",site," smoke=",dunes.smoking," instances=",mesh.visible_instance_count)
		strike.stop_cast()
		check(dunes.is_processing(),"Recovery removed smoke prematurely")
		dunes._process(4.)
		check(not dunes.is_processing() and mesh.visible_instance_count==0 and dunes.burn==Vector4.ZERO,"Storm did not clear")
	strike.release(600,game.player,"kharoz")
	check(is_equal_approx(dunes.burn.z,3.65) and dunes.global_position.distance_to(game.player.global_position)<.1,"Verdict missed victim")
	for audio in root.find_children("*","AudioStreamPlayer3D",true,false)+root.find_children("*","AudioStreamPlayer",true,false):
		audio.stop()
	unload_current_scene()
	for i in 30:
		await process_frame
		OS.delay_msec(12)
	print("KHAROZ_DUNES failures=",failures)
	quit(int(failures>0))
