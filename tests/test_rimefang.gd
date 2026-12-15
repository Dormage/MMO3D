extends SceneTree
## --headless --fixed-fps 60 --script tests/test_rimefang.gd -- --region=graveyard --temporary-bag

func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	var game: Node = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	for i in 300:
		await physics_frame
		if i>90 and NavigationServer3D.map_get_iteration_id(game.nav.map_rid())>0:
			break
	var bosses := get_nodes_in_group("island_enemies").filter(func(a): return a.species=="rimefang")
	if bosses.size()!=1 or bosses[0].species!="rimefang":
		push_error("Expected one Rimefang")
		quit(1)
		return
	var boss: PopulationActor = bosses[0]
	var path: PackedVector3Array = game.nav.path(game.player.global_position,game.nav.closest(boss.global_position))
	print("RIMEFANG ",boss.global_position," path=",path.size()," roles=",boss._clips)
	if path.size()<2 or path[-1].distance_to(boss.global_position)>1 or boss.spawn_pool.size()!=3:
		quit(1)
		return
	for role in ["idle","walk","run","attack","hit","die"]:
		if boss._clips[role].is_empty():
			quit(1)
			return
	# A late observer starts at the authoritative phase, including missed swing events.
	var fx = boss.frost
	var cast := {"start":25,"end":125,"reach":3.35}
	fx.sample(90,cast)
	if not fx.visible or absf(boss._player.current_animation_position-.65)>.01:
		quit(1)
		return
	fx.sample(95,{})
	if fx.visible:
		quit(1)
		return
	fx.release(125)
	fx.sample(145,{})
	if not fx.visible or fx.blades.visible_instance_count != 24:
		quit(1)
		return
	fx.sample(210,{})
	if fx.visible:
		quit(1)
		return
	print("RIMEFANG_LATE_SYNC_OK")
	game.player.move_along(path)
	for i in 1200:
		await physics_frame
		if game.player.global_position.distance_to(boss.global_position)<4:
			print("RIMEFANG_REACHED")
			game.combat.select_enemy(boss)
			var hp: int = game.combat.health
			for tick in 480:
				await physics_frame
				if boss.health < boss.max_health and game.combat.health < hp:
					print("RIMEFANG_COMBAT_OK")
					unload_current_scene()
					# Fixed physics frames can outrun the real-time ambience thread.
					OS.delay_msec(350)
					await process_frame
					quit()
					return
			break
	quit(1)
