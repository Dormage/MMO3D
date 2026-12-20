extends "res://tests/test_online_inventory.gd"
## Pair --lead and --observer on a fresh WildlifeFixture server.
func run() -> void:
	var lead := OS.get_cmdline_user_args().has("--lead")
	username = "WildTesterA" if lead else "WildTesterB"
	password = "wildlifeFixture"
	var game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	if not await login(game,false):
		return fail("Login")
	var net = game.player.network
	var bag = net.state.inventory
	var expected := {"bee":0,"bear":0}
	var animals := preload("res://scripts/monster_strike.gd").WILDLIFE.keys()
	for round_id in animals.size()*2:
		var index := round_id%animals.size()
		var species = animals[index]
		var mine := lead == ((index%2 == 0) != (round_id>=animals.size()))
		var enemy
		while not enemy or net.peers.is_empty():
			await physics_frame
			for actor in net.monsters.actors.values():
				if actor.species == species and not actor._dead:
					enemy = actor
		var id = enemy.get_meta("server_id")
		var peer = net.peers.values()[0]
		var attacker = net.self_id if mine else net.peers.keys()[0]
		var victim = game.player if mine else peer
		print("Visit ",species," ",id," attacker ",attacker)
		game.player.move_to(enemy.global_position)
		while game.player.global_position.distance_to(enemy.global_position)>1 or peer.global_position.distance_to(enemy.global_position)>1:
			await physics_frame
		var sent := false
		var until := Time.get_ticks_msec()+850
		var tick := -1
		var dead := false
		var hits := 0
		var provoked := false
		var damage_ticks := {}
		var impact_ticks := {}
		var spectator = str(net.peers.keys()[0] if mine else net.self_id)
		var previous_hp := -1
		var swings := {}
		var poses := {}
		var impacts := {}
		while not dead or game.combat.last_frame.tick < tick:
			await physics_frame
			if mine and not sent and Time.get_ticks_msec()>until:
				net.combat_intent(0,id)
				sent = true
			for frame in [game.combat.last_frame]+net.combat_frames:
				if dead:
					break
				if not frame or frame.tick<=tick:
					continue
				tick = frame.tick
				var hp := int(frame.heroes[spectator].hp)
				if hp < previous_hp:
					return fail(species+" damaged the bystander")
				previous_hp = hp
				var target = frame.monsters.get(str(id),{}).get("target",0)
				if target and (target!=attacker or (mine and not sent)):
					return fail("Wrong target")
				for ev in frame.events:
					if ev[0] in ["hurt","swing","monster_impact"] and ev[1]==id:
						if not provoked or ev[2]!=attacker or (mine and not sent):
							return fail("Wrong victim")
						if ev[0]=="swing":
							swings[tick] = tick+ev[4]
						if ev[0]=="hurt":
							if ev[4]<=0 or tick not in swings.values():
								return fail("Damage outside the attack timeline")
							hits+=1
							damage_ticks[int(tick)] = true
					elif ev[0] in ["hit","death"] and ev[2]==id:
						if ev[0]=="hit":
							provoked = true
						if ev[1]!=attacker:
							return fail("Wrong killer")
						dead = ev[0]=="death"
					else:
						continue
					print("WIRE ",JSON.stringify([tick,ev,frame.heroes[str(attacker)].hp]))
			if is_instance_valid(enemy) and enemy.strike.visible:
				var fx = enemy.strike
				if fx.aim!=victim:
					return fail("Wrong visual target")
				if not poses.has(fx.start):
					print("POSE ",fx.start," ",fx.impact," ",enemy._player.current_animation)
					if enemy._player.current_animation!=enemy._clips.attack or swings.get(int(fx.start))!=fx.impact:
						return fail("Attack clip or timing mismatch")
					poses[fx.start]=true
				if fx.landed and fx.used>0 and not impacts.has(fx.start):
					if fx.pieces.visible_instance_count!=fx.used:
						return fail(species+" missing effect instances")
					impacts[fx.start]=true
					impact_ticks[int(fx.impact)] = true
					print("FX ",species," ",fx.start," ",fx.impact," ",fx.used)
		await create_timer(.65).timeout
		if not hits or poses.size()!=swings.size() or impacts.size()!=hits or impact_ticks!=damage_ticks:
			return fail("%s swings %s poses %s impacts %s damage events %d" % [species,swings,poses,impacts,hits])
		if mine and expected.has(species):
			expected[species]+=1
		if bag.quest_state("bee_venom").objectives.bees.progress!=expected.bee or bag.quest_state("crag_pass").objectives.bears.progress!=expected.bear:
			return fail("Wrong credit")
	print("PASS wildlife")
	root.get_node("GameAudio").shutdown()
	quit()
