extends "res://tests/test_online_boss.gd"
## Run twice against BossVisualEncounter dragon_lair:black_dragon, once with --observer.
func run() -> void:
	var slot := int(OS.get_cmdline_user_args().has("--observer"))
	game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	await create_timer(.8).timeout
	first = game.player.network
	if not await login(first,"black_dragon"+str(slot)):
		return fail("Login")
	battle = game.combat
	var last := -1
	var actors := {}
	var clips := {}
	var flight_min := INF
	var flight_max := -INF
	var impacts := {}
	var landed := false
	for i in 2000:
		await physics_frame
		var frame: Dictionary = battle.last_frame
		if frame.is_empty() or frame.tick == last:
			continue
		last = frame.tick
		for enemy in first.monsters.actors.values():
			if not enemy.dragon_fx or enemy.dragon_fx._skin.size()!=4:
				return fail("Missing dragon visuals")
			actors[enemy.species] = true
			if enemy.dragon_fx.is_busy():
				clips[enemy._player.assigned_animation] = true
				if enemy.dragon_fx.adult:
					var head_y: float = enemy.dragon_fx._mouth_pos().y
					flight_min = minf(flight_min,head_y)
					flight_max = maxf(flight_max,head_y)
					if enemy.dragon_fx._skill=="wingstorm":
						print("POSE ",frame.tick," ",enemy._player.assigned_animation," ",snappedf(head_y,.01))
				if enemy.dragon_fx._landing_done:
					landed = true
		for ev in frame.events:
			if ev[0] in ["monster_impact","hurt"]:
				print("RAID ",frame.tick," ",JSON.stringify(ev))
				if ev[0]=="monster_impact":
					impacts[ev[3]]=true
		if landed and actors.size()==4 and impacts.has("wingstorm") and impacts.has("call_brood") and impacts.has("breath"):
			break
	print("RAID_ACTORS ",actors," CLIPS ",clips," IMPACTS ",impacts)
	first.socket.close()
	unload_current_scene()
	# The impact frame starts both hit and stun sounds on the persistent
	# audio bus. Stop them before the headless audio driver shuts down.
	for voice in root.get_node("GameAudio").voices:
		voice.stop()
	await create_timer(.5).timeout
	quit(0 if flight_max-flight_min>2.0 and landed and actors.size()==4 and clips.has("BD2_Fly") and impacts.has("wingstorm") and impacts.has("breath") and impacts.has("call_brood") else 1)
