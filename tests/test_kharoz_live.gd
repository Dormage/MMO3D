extends "res://tests/test_online_boss.gd"

# Run twice with RoadEncounter --king, adding --observer to the second client.
func run() -> void:
	var debt := OS.get_cmdline_user_args().has("--debt")
	var species := "veyl" if debt else "kharoz"
	root.get_node("RegionState").select_by_id("ruins2" if debt else "desert")
	game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	await create_timer(.8).timeout
	first = game.player.network
	var slot := int(OS.get_cmdline_user_args().has("--observer"))
	if not await login(first,"road_player"+str(slot)):
		return fail("Login")
	battle = game.combat
	var boss := 0
	var retry := 0
	var wards := {}
	var strikes := {}
	for i in 5400:
		await physics_frame
		if not boss:
			if first.peers.is_empty() or first.monsters.actors.size()!=(47 if debt else 41):
				continue
			for id in first.monsters.actors:
				if first.monsters.actors[id].species==species:
					boss=id
		var frame: Dictionary = battle.last_frame
		if not boss or frame.is_empty():
			continue
		var mob = first.monsters.actors.get(boss)
		var status: Dictionary = frame.monsters.get(str(boss),{})
		var ward = status.get("effects",{}).get("blood_contract" if debt else "sun_seal")
		if ward and mob and mob.strike.ward and mob.strike.ward.visible:
			wards[ward.end] = ward.source
		if mob and mob.strike.visible and mob.strike.used>0 and mob._player.current_animation==mob._clips[mob.strike.role]:
			strikes[mob.strike.role]=true
		for ev in frame.events:
			if ev[1]==boss and ev[0] in ["monster_impact","hurt"]:
				print("CONTACT ",frame.tick," ",ev)
			if ev[0]=="monster_impact" and ev[1]==boss:
				strikes[ev[3]]=true
			if ev[0]=="death" and ev[2]==boss:
				if wards.size()<3 or strikes.size()!=4:
					return fail("Missing ward or attack "+str([wards,strikes]))
				print("KING_OK ",wards," ",strikes)
				await create_timer(.3).timeout
				first.socket.close()
				unload_current_scene()
				# Allow the audio mixer to retire the region playback before quitting.
				await create_timer(.4).timeout
				quit()
				return
		var me = frame.heroes[str(first.self_id)]
		if i%180==0:
			print(frame.tick," boss ",frame.monsters.get(str(boss),{}).get("hp",3600)," me ",me.hp," at ",game.player.global_position)
		if i%30==0 and me.target==boss:
			if me.effects.has("execution_window") or me.effects.get("trained_shot",{}).get("count",0)>=2:
				first.combat_intent(1)
			elif i%120==0:
				first.combat_intent(4)
		if me.target==0 and frame.tick>=retry:
			first.combat_intent(0,boss)
			retry=frame.tick+50
	fail("Timed out "+str(wards))
