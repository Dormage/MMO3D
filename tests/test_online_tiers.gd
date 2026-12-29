extends "res://tests/test_network_movement.gd"
## The live server tells the client every monster's tier, and the map draws with
## the hidden monster outline. Run with -- --server=ws://127.0.0.1:PORT
## --region=wetlands against a test database. --picture DIR saves frames.

func run() -> void:
	var game: Node3D = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	await create_timer(1.0).timeout
	var client: Node = game.player.network
	if client == null:
		return fail("Launch with --server=ws://127.0.0.1:8088")
	if not await register(client):
		return fail("Registration failed")
	for i in 600:
		if client.self_id and game.links_ready and not client.monster_tiers.is_empty():
			break
		await physics_frame
	if client.monster_tiers.is_empty():
		return fail("The server sent no tiers")
	var file: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://backend_v2/data/monster_roster.json")).monsters
	if client.monster_tiers.size() != file.size():
		return fail("Tier list is incomplete")
	for species in file:
		if client.monster_tiers[species] != [int(file[species].tier),file[species].rank=="boss"]:
			return fail("Wrong tier for "+species)
	for i in 120: await physics_frame
	if not client.self_id or client.ack != client.sequence:
		return fail("The request was not acknowledged")
	print("ONLINE_TIERS_PASS ",client.monster_tiers.size()," actors=",client.monsters.actors.size())
	var args := OS.get_cmdline_user_args()
	if args.has("--picture"):
		var folder: String = args[args.find("--picture")+1]
		client.set_physics_process(false)
		var plates = root.get_node("Nameplates")
		plates.settings[plates.Category.MOB].name = plates.Visibility.ALWAYS
		var actors: Array = []
		for entry in JSON.parse_string(FileAccess.get_file_as_string("res://data/wetlands_monsters.json")).actors:
			for copy in 4:
				if actors.size() >= 28: break
				var actor := PopulationActor.new()
				actor.configure(entry)
				actor.add_to_group("island_enemies")
				game.add_child(actor)
				actor.set_physics_process(false)
				actors.append(actor)
		var screen := root.get_viewport_rid()
		RenderingServer.viewport_set_measure_render_time(screen,true)
		for i in actors.size():
			var angle := TAU*i*.381966
			var spot: Vector3 = game.player.global_position+Vector3(cos(angle),0,sin(angle))*(3.+i*.35)
			var ray := PhysicsRayQueryParameters3D.create(spot+Vector3.UP*6,spot+Vector3.DOWN*6,1)
			var ground := game.get_world_3d().direct_space_state.intersect_ray(ray)
			actors[i].global_position = ground.position if ground else spot
		for shot in 2:
			for i in 30: await process_frame
			await RenderingServer.frame_post_draw
			root.get_texture().get_image().save_png("%s/map%d.png" % [folder,shot])
			var hidden = game.find_child("HiddenMonsters",true,false)
			for on in [true,false]:
				hidden.set_process(on)
				if not on:
					for part in hidden.worn.keys(): hidden._take_off(part)
				for i in 20: await process_frame
				var spent := Vector2.ZERO
				for i in 90:
					await process_frame
					spent += Vector2(RenderingServer.viewport_get_measured_render_time_cpu(screen),RenderingServer.viewport_get_measured_render_time_gpu(screen))/90.
				print("RENDER_MS outline=",on," cpu=%.2f gpu=%.2f" % [spent.x,spent.y])
			hidden.set_process(true)
	quit()
