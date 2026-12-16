extends "res://tests/test_online_boss.gd"
## Run twice with RoadEncounter on port 18764, once with --observer.
func run() -> void:
	root.get_node("RegionState").select_by_id("ruins2")
	game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	await create_timer(.8).timeout
	first = game.player.network
	var slot := int(OS.get_cmdline_user_args().has("--observer"))
	if not await login(first,"road_player"+str(slot)):
		return fail("Login")
	battle = game.combat
	var original := []
	var empty := -1
	var casts := {}
	var hits := {}
	var beasts := OS.get_cmdline_user_args().has("--beasts")
	var pack_seen := false
	var extended := false
	var last := -1
	for i in 8500:
		await physics_frame
		var mobs: Dictionary = first.monsters.actors
		if first.peers.is_empty():
			continue
		if mobs.size()==47 and (original.is_empty() or empty>=0):
			var counts := {}
			for id in mobs:
				var role: String = mobs[id].species
				counts[role] = counts.get(role,0)+1
				if original.has(id):
					return fail("ID reused")
			print("PACK ",first.clock," ",counts," ",mobs.keys())
			if counts.get("gloomfang")!=20:
				return fail("Missing hounds")
			counts.erase("gloomfang")
			if counts.get("giltwatch")!=6:
				return fail("Missing owls")
			counts.erase("giltwatch")
			if counts.get("veyl")!=1: return fail("Missing Debt Collector")
			counts.erase("veyl")
			if counts.size()!=5 or counts.values().any(func(n): return n!=4):
				return fail("Wrong role distribution")
			if empty>=0:
				if absf(first.clock-empty-9000)>16 or (not beasts and hits.size()!=5) or (beasts and (not pack_seen or not extended or not hits.has("gloomfang") or not hits.has("giltwatch"))):
					return fail("Respawn or coverage "+str(hits))
				print("ROAD_OK ",hits)
				first.socket.close()
				unload_current_scene()
				await create_timer(.4).timeout
				quit()
				return
			original = mobs.keys()
		if mobs.is_empty() and not original.is_empty() and empty<0:
			empty = int(first.clock)
			print("EMPTY ",empty)
		if beasts and not first.monsters.frames.is_empty():
			var hunting := {}
			for entry in first.monsters.frames.back().entries.values():
				if entry.species=="gloomfang" and entry.target!=0:
					hunting[entry.target] = hunting.get(entry.target,0)+1
			if not pack_seen and hunting.values().has(4):
				print("HUNT ",hunting," ",first.clock)
				pack_seen = true
		for id in mobs:
			var mob = mobs[id]
			var fx = mob.strike
			if not fx or not fx.visible or mob._player.current_animation!=mob._clips.attack:
				continue
			var key := Vector2i(id,int(fx.impact))
			if not fx.landed and first.clock>fx.start+10 and fx.used>0:
				if mob.species=="gloomfang" and mob._model.position.z>.5:
					extended = true
				casts[key] = true
				print("POSE ",id," ",fx.start," ",fx.impact," ",first.clock," ",mob._player.current_animation_position," ",fx.used)
		var frame: Dictionary = battle.last_frame
		if frame.is_empty() or last==frame.tick:
			continue
		last = frame.tick
		for ev in frame.events:
			if ev[0] not in ["monster_impact","hurt"]:
				continue
			var mob = mobs.get(ev[1])
			if not mob:
				return fail("Missing attacker")
			if (mob.species in ["gloomfang","giltwatch"]) != beasts:
				continue
			var fx = mob.strike
			print("EVENT ",last," ",ev," ",frame.heroes[str(int(ev[2]))].hp," ",fx.landed," ",fx.used)
			if ev[0]=="hurt" and fx.landed and fx.used>=20 and casts.has(Vector2i(ev[1],last)) and ev[4]>0:
				hits[mob.species] = true
	fail("Timed out "+str(hits))
