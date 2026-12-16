extends SceneTree
## --headless --fixed-fps 60 --script tests/test_golems.gd -- --region=island --temporary-bag

func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	var game: Node = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	for i in 400:
		await physics_frame
		if i>100 and NavigationServer3D.map_get_iteration_id(game.nav.map_rid())>0:
			break
	var seen := {}
	var queens := 0
	for mob: PopulationActor in get_nodes_in_group("island_enemies"):
		if mob.species=="ice_queen":
			queens+=1
			continue
		if not mob.species.begins_with("golem"): continue
		var path: PackedVector3Array = game.nav.path(game.player.global_position,game.nav.closest(mob.global_position))
		print("GOLEM ",mob.species," pos=",mob.global_position," route=",path.size()," roles=",mob._clips)
		if path.size()<2 or path[-1].distance_to(mob.global_position)>1 or mob.max_health!=180 or mob.spawn_pool.size()!=8:
			push_error("Missing golem route or stats")
			quit(1)
			return
		for role in ["idle","walk","run","attack","hit","die"]:
			if mob._clips[role].is_empty():
				push_error("Missing "+role)
				quit(1)
				return
		seen[mob.species]=seen.get(mob.species,0)+1
	var ok := queens==5 and seen=={"golem1":3,"golem2":3,"golem3":3}
	unload_current_scene()
	OS.delay_msec(350) # Let real-time ambience stop during fixed-step tests.
	await process_frame
	quit(0 if ok else 1)
