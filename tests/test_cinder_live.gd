extends "res://tests/test_online_boss.gd"

func run() -> void:
	game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	await create_timer(.8).timeout
	first = game.player.network
	var slot := int(OS.get_cmdline_user_args().has("--observer"))
	if not await login(first,"eye_player"+str(slot)):
		return fail("Login")
	battle = game.combat
	var last := -1
	var targeted := false
	var flights := {}
	var hits := 0
	for i in 840:
		await physics_frame
		if first.peers.is_empty() or first.monsters.actors.size()!=61:
			continue
		if not targeted:
			print("EYES 20 ",game.player.global_position)
			var nearest := INF
			var target := 0
			for id in first.monsters.actors:
				var mob = first.monsters.actors[id]
				if mob.species != "cinder_eye":
					continue
				var gap: float = mob.global_position.distance_to(game.player.global_position)
				if gap < nearest:
					nearest = gap
					target = id
			if slot == 0:
				first.combat_intent(0,target)
			targeted = true
		var frame: Dictionary = battle.last_frame
		if frame.is_empty() or last == frame.tick:
			continue
		last = frame.tick
		for id in first.monsters.actors:
			var mob = first.monsters.actors[id]
			var fx = mob.strike
			if mob.species == "cinder_eye" and fx and fx.visible and not fx.landed and first.clock-fx.start>60 and first.clock<fx.impact:
				if mob._player.current_animation != mob._clips.attack or fx.used < 15:
					return fail("Missing fireball or attack clip")
				var key := Vector2i(id,int(fx.impact))
				if fx.length_m > 2 and fx.fireball_center.z > 0.84 and fx.fireball_center.z < fx.length_m:
					flights[key] = true
				print("FLIGHT ",id," ",fx.start," ",fx.impact," ",first.clock," ",mob._player.current_animation," ",mob._player.current_animation_position," ",fx.fireball_center," ",fx.length_m)
		for ev in frame.events:
			if ev[0]=="monster_impact" or ev[0]=="hurt":
				var mob = first.monsters.actors.get(ev[1])
				if ev[0]=="monster_impact" and flights.has(Vector2i(ev[1],ev[4])):
					if not mob or not mob.strike.landed or mob.strike.fireball_center.distance_to(mob.strike.dest)>.01:
						return fail("Fireball missed impact")
					hits += 1
				print("EVENT ",last," ",ev," ",frame.heroes[str(int(ev[2]))].hp," ",mob and mob.strike and mob.strike.landed)
	if not hits:
		return fail("No ranged impact observed")
	print("RANGED_OK ",hits)
	first.socket.close()
	unload_current_scene()
	await create_timer(.4).timeout
	quit()
