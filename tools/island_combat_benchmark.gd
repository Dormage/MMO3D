extends SceneTree
## Use --territories to measure each fight at its shrine instead of the landing.
## Use --disable-vsync --script tools/island_combat_benchmark.gd -- --region=island --temporary-bag
func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	if DisplayServer.get_name() == "headless" or not OS.get_cmdline_user_args().has("--temporary-bag"):
		push_error("Use graphical Godot with -- --region=island --temporary-bag")
		quit(1)
		return
	var game: Node3D = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	for i in 100:
		await physics_frame
	if game.combat == null:
		quit(1)
		return
	var start: Vector3 = game.player.global_position
	for id in ["prismarch","azure_dragon","eclipse_seraph"]:
		var boss: PopulationActor
		for enemy in get_nodes_in_group("island_enemies"):
			if enemy.species == id:
				boss = enemy
				break
		if not boss:
			quit(1)
			return
		var home := boss._home
		game.combat.cancel()
		game.combat.health = game.combat.maximum
		if OS.get_cmdline_user_args().has("--territories"):
			game.player.cancel_path()
			game.debug_teleport(home + Vector3.BACK*(boss.body_radius+1.25))
			print("BOSS_HOME ",id," ",home," route_points=",game.nav.path(start,home).size())
		else:
			boss._home = start + Vector3.RIGHT*(boss.body_radius+1.25)
		boss.global_position = boss._home
		boss.velocity = Vector3.ZERO
		boss._wait = 10.0
		boss._has_target = false
		boss.set_physics_process(true)
		game.combat.select_enemy(boss)
		for i in 60:
			await physics_frame
		var times := PackedFloat64Array()
		var late := 0
		var began := Time.get_ticks_usec()
		var previous := began
		while previous-began < 8000000:
			await process_frame
			var now := Time.get_ticks_usec()
			var ms := (now-previous)/1000.0
			times.append(ms)
			if ms > 1000.0/30.0:
				late += 1
			previous = now
		times.sort()
		print("BOSS_BENCH %s fps=%.1f p95_ms=%.2f late=%d/%d damage=%d" % [id, times.size()*1000000.0/(previous-began),times[ceili(times.size()*0.95)-1],late,times.size(),boss.max_health-boss.health])
		if boss.health >= boss.max_health or not boss._model.is_visible_in_tree() or game.combat.target != boss:
			quit(1)
			return
		game.combat.cancel()
		boss._home = home
		boss.global_position = home
	quit()
