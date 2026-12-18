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
	for role in ["idle","walk","run","attack","nova","hit","die"]:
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
	var maw := {"start":240,"end":440,"reach":6.55,"key":"winters_maw"}
	fx.sample(403,maw)
	if boss._player.current_animation!="Nova" or absf(boss._player.current_animation_position-1.63)>.001:
		return fail("Late Winter's Maw joined at the wrong pose")
	if fx.blades.visible_instance_count or fx.mist.visible_instance_count!=36 or fx.field.get_shader_parameter("burst"):
		return fail("Incorrect effects during howl")
	fx.release(440,true)
	fx.sample(454,{})
	var upright:Transform3D = fx._tooth_transform(3,.14)
	fx.sample(473,{})
	var bite:Transform3D = fx._tooth_transform(3,.33)
	if upright.basis.y.y<3. or bite.basis.y.dot(bite.origin.normalized())>-2.:
		return fail("The long canines should rise and close towards the centre")
	if absf(boss._player.current_animation_position-2.33)>.001 or not fx.field.get_shader_parameter("burst"):
		return fail("Bite animation and burst must share the impact clock")
	fx.sample(521,{})
	if fx.visible or boss._player.current_animation=="Nova":
		return fail("Winter's Maw did not settle")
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
					for audio in root.find_children("*","AudioStreamPlayer",true,false):
						audio.stop()
					unload_current_scene()
					# Fixed physics frames can outrun the real-time ambience thread.
					var release_until := Time.get_ticks_msec()+350
					while Time.get_ticks_msec() < release_until:
						await process_frame
						OS.delay_msec(5)
					quit()
					return
			break
	quit(1)

func fail(reason:String) -> void:
	push_error(reason)
	quit(1)
