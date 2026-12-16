extends "res://tests/test_online_boss.gd"

# Run twice with RoadEncounter --court, adding --observer to the second client.
func run() -> void:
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
	var prisons := {}
	var strikes := {}
	for i in 5400:
		await physics_frame
		if not boss:
			if first.peers.is_empty() or first.monsters.actors.size()!=61:
				continue
			for id in first.monsters.actors:
				if first.monsters.actors[id].species=="ossivar":
					boss=id
		var frame: Dictionary = battle.last_frame
		if not boss or frame.is_empty():
			continue
		for key in frame.heroes:
			var actor = battle._hero(first,int(key))
			var effect = frame.heroes[key].effects.get("bone_prison")
			if effect and actor and actor.has_node("BonePrison") and not prisons.has(effect.end):
				prisons[effect.end]=key
				print("CAGE ",key," ",effect.end)
		for ev in frame.events:
			if ev[0]=="monster_impact" and ev[1]==boss:
				strikes[ev[4]]=true
			if ev[0]=="death" and ev[2]==boss:
				if prisons.size()<3 or strikes.is_empty():
					return fail("Missing prison or attack")
				print("COURT_OK ",prisons," ",strikes)
				await create_timer(.3).timeout
				game.queue_free()
				await process_frame
				quit()
				return
		var me = frame.heroes[str(first.self_id)]
		if i%180==0:
			print(frame.tick," boss ",frame.monsters.get(str(boss),{}).get("hp",3200)," me ",me.hp," at ",game.player.global_position)
		if i%30==0 and me.target==boss and not me.effects.has("bone_prison"):
			if me.effects.has("execution_window") or me.effects.get("trained_shot",{}).get("count",0)>=2:
				first.combat_intent(1)
			elif i%120==0:
				first.combat_intent(4)
		if me.target==0 and not me.effects.has("bone_prison") and frame.tick>=retry:
			first.combat_intent(0,boss)
			retry=frame.tick+50
	fail("Timed out "+str(prisons))
