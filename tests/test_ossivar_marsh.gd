extends SceneTree
## --fixed-fps 60 --script tests/test_ossivar_marsh.gd -- --region=wetlands --temporary-bag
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
	var marsh := get_first_node_in_group("ossivar_marsh")
	var kings := get_nodes_in_group("island_enemies").filter(func(a): return a.species=="ossivar")
	if not marsh or kings.is_empty():
		push_error("Missing Ossivar or marsh")
		quit(1)
		return
	var boss: PopulationActor = kings[0]
	boss.set_physics_process(false)
	boss._model_sleeping = false
	var strike = boss.strike
	var mesh: MultiMesh = marsh.vents
	var region = game.map.region
	var sites = JSON.parse_string(FileAccess.get_file_as_string("res://data/monster_sites.json")).ossivar
	for site in sites:
		boss.global_position = Vector3(site[0],region._ground_height(site[0],site[1]),site[1])
		game.player.global_position = boss.global_position + Vector3.BACK*4.
		strike.begin(100,330,game.player,"bone_cathedral")
		strike.sample(200)
		strike.stop_cast()
		check(marsh.pulse.z==0. and not marsh.is_processing(),"Cancelled cast left poison")
		strike.begin(100,330,game.player,"bone_cathedral",7.75)
		strike.sample(285)
		strike.release(330,game.player,"bone_cathedral")
		strike.sample(330)
		marsh._process(.8)
		strike.release(330,game.player,"bone_cathedral")
		check(is_equal_approx(marsh.pulse.w,.8),"Repeated hit restarted the pool")
		check(mesh.visible_instance_count==32,"Missing smoke")
		check(marsh.soil.get_shader_parameter("blight")==marsh.pulse,"Marsh pulse out of sync")
		check(marsh.global_position.is_equal_approx(boss.global_position) and marsh.pulse.z==7.75,"Wrong epicenter or radius")
		if DisplayServer.get_name()!="headless":
			check(marsh.court and marsh.court.get_shader_parameter("blight")==marsh.pulse,"Stone missed poison")
			for i in mesh.visible_instance_count:
				var pos: Vector3 = marsh.to_global(mesh.get_instance_transform(i).origin)
				check(absf(pos.y-region._ground_height(pos.x,pos.z))<.01,"Smoke off ground")
				check(pos.distance_to(boss.global_position)<7.75,"Smoke outside pool")
		strike.stop_cast()
		check(marsh.is_processing(),"Recovery removed smoke prematurely")
		print("OSSIVAR_MARSH site=",site," vents=",mesh.visible_instance_count)
		marsh._process(4.)
		check(not marsh.is_processing() and mesh.visible_instance_count==0 and marsh.pulse==Vector4.ZERO,"Poison did not clear")
	strike.release(600,game.player,"ossivar")
	check(mesh.visible_instance_count==12 and marsh.global_position.distance_to(game.player.global_position)<.1,"Slash missed victim")
	for audio in root.find_children("*","AudioStreamPlayer3D",true,false)+root.find_children("*","AudioStreamPlayer",true,false):
		audio.stop()
	unload_current_scene()
	for i in 30:
		await process_frame
		OS.delay_msec(12)
	print("OSSIVAR_MARSH failures=",failures)
	quit(int(failures>0))
