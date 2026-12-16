extends "res://tests/test_online_boss.gd"
## Two real clients against RoadEncounter --sky or --desert, one with --observer.
const SKY := ["cloudhart","vesper_owl","spire_drake","tideclaw","aurora_ray"]

const DUNES := ["sun_scarab","opal_cobra","sirocco","glass_stinger","maw_of_dust"]

func run() -> void:
	var desert := OS.get_cmdline_user_args().has("--desert")
	var species := DUNES if desert else SKY
	var total := 41 if desert else 45
	var region := "desert" if desert else "island"
	root.get_node("RegionState").select_by_id(region)
	game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	await create_timer(.8).timeout
	first = game.player.network
	var observer := OS.get_cmdline_user_args().has("--observer")
	if not await login(first,"road_player"+str(int(observer))):
		return fail("Login")
	battle = game.combat
	var original := {}
	var returned := {}
	var cleared := -1
	var casts := {}
	var hits := {}
	var last := -1
	var pulled := false
	var safe_ticks := 0
	var counts := {}
	var delays := {}
	for entry in JSON.parse_string(FileAccess.get_file_as_string("res://data/%s_monsters.json"%region)).actors:
		counts[entry.key] = int(entry.count)
		delays[entry.key] = int(entry.get("respawnSeconds",60))*100
	for i in 8500:
		await physics_frame
		var mobs: Dictionary = first.monsters.actors
		if first.peers.is_empty(): continue
		var tick := int(first.clock)
		if desert and not mobs.is_empty():
			for mob in mobs.values():
				var p: Vector3 = mob.global_position
				if absf(p.x)<=52.25 and p.z>=-52.25 and p.z<=55.25:
					return fail("Bazaar breach "+str([mob.species,p]))
			if hits.size()==5 and cleared<0 and absf(game.player.global_position.x)<52 and absf(game.player.global_position.z)<52:
				safe_ticks+=1
				if safe_ticks>45:
					for mob in mobs.values():
						if mob.get_meta("target_id",0)!=0: return fail("Still targeting inside Bazaar")
		if original.is_empty():
			if mobs.size()!=total: continue
			for id in mobs:
				original[id] = mobs[id].species
			print("FULL ",tick," ",original)
			for k in counts:
				if original.values().count(k)!=counts[k]: return fail("Initial "+k)
		if mobs.is_empty() and cleared<0:
			if desert and safe_ticks<30: return fail("No retreat into Bazaar")
			cleared = tick
			print("CLEARED ",tick," ",hits)
		if cleared>=0:
			for id in mobs:
				if original.has(id): return fail("Reused ID")
				if returned.has(id): continue
				var k: String = mobs[id].species
				returned[id]=k
				print("RETURN ",id," ",k," ",tick-cleared)
				if abs(tick-cleared-delays[k])>16: return fail("Cooldown "+k)
			if returned.size()==total:
				if mobs.size()!=total: return fail("Unstable count")
				for k in counts:
					if returned.values().count(k)!=counts[k]: return fail("Respawn "+k)
				if hits.size()!=5: return fail("Coverage "+str(hits))
				print("DESERT_OK " if desert else "SKY_OK ",hits)
				first.socket.close()
				unload_current_scene()
				await create_timer(.4).timeout
				quit()
				return
			continue
		for id in mobs:
			var mob = mobs[id]
			if mob.species not in species: continue
			if not observer and not pulled and mob.species==species[0] and game.player.global_position.distance_to(mob.global_position)<1.9:
				first.combat_intent(0,id)
				pulled = true
				print("PULL ",id)
			var fx = mob.strike
			if not fx.visible or fx.landed or fx.used==0 or mob._player.current_animation!=mob._clips.attack: continue
			var key := Vector2i(id,int(fx.impact))
			if first.clock>fx.start+20 and not casts.has(key):
				casts[key]=true
				print("POSE ",mob.species," ",id," ",fx.start," ",fx.impact," ",first.clock," ",mob._player.current_animation_position," ",fx.used)
		var frame: Dictionary = battle.last_frame
		if frame.is_empty() or last==frame.tick: continue
		last=frame.tick
		for ev in frame.events:
			if ev[0] not in ["monster_impact","hurt"]: continue
			var mob = mobs.get(ev[1])
			if not mob or mob.species not in species: continue
			var fx = mob.strike
			print("EVENT ",last," ",ev," ",frame.heroes[str(int(ev[2]))].hp," ",fx.landed," ",fx.used," ",mob._player.current_animation_position)
			if ev[0]=="hurt" and fx.landed and fx.used>=20 and casts.has(Vector2i(ev[1],last)) and ev[4]>0:
				hits[mob.species]=true
				if not observer and mob.species==species[0]: first.combat_intent(0,0)
	fail("Timeout "+str(hits))
