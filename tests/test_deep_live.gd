extends "res://tests/test_online_boss.gd"
## Two separate game clients with one of each species in the central chamber.
const ORDER := ["cinderclasp","gloamstalker","veilbloom"]
var slot := 0
var deaths := {}
var respawns := {}
var originals := {}
var last_cast := {}
var corpses := {}
var moved := {}
var poses := {}
var contacts := {}
var damage := {}
var recoils := {}
var hitters := {}

func record(frame: Dictionary) -> void:
	for ev in frame.events:
		if ev[0] not in ["swing","monster_impact","hurt","hit","death"]:
			continue
		var id: int = ev[1] if ev[0] in ["swing","monster_impact","hurt"] else ev[2]
		if not originals.has(id):
			continue
		var enemy = first.monsters.actors.get(id)
		var hp: int = enemy.health if enemy else -1
		var victim_hp: int = frame.heroes.get(str(ev[2]),{}).get("hp",-1)
		print("SYNC ",frame.tick," ",ev," ",hp," ",victim_hp)
		if ev[0]=="hit" and ev[4]>0:
			if hp > 0:
				if not enemy.flinch or not enemy.flinch.active:
					return fail("Missing recoil "+str(id))
				print("RECOIL ",frame.tick," ",id)
			hitters[Vector2i(id,ev[1])] = true
		if ev[0]=="hurt" and ev[4]>0:
			damage[id] = true
		if ev[0]=="death":
			if enemy and enemy.flinch and enemy.flinch.active:
				return fail("Recoil continued into death")
			deaths[id] = frame.tick
			if enemy and enemy.strike.visible:
				fail("Strike still visible at death")
			if enemy and enemy._dead and not enemy.targetable() and enemy._player.current_animation == enemy._clips.die:
				corpses[id] = weakref(enemy)

func run() -> void:
	slot = int(OS.get_cmdline_user_args().has("--slot=1"))
	root.get_node("RegionState").select_by_id("cave2")
	game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	await create_timer(.8).timeout
	first = game.player.network
	if not await login(first,"DeepScout"+str(slot)):
		return fail("Login")
	battle = game.combat
	battle.frame_applied.connect(record)
	var index := 0
	var next := 0.
	var snapshot := -1
	var dying := {}
	var previous := {}
	for i in 4500:
		await physics_frame
		var mobs: Dictionary = first.monsters.actors
		if first.peers.is_empty():
			continue
		if originals.is_empty():
			if mobs.size()!=3: continue
			next = first.clock+165.
			for id in mobs:
				originals[id] = mobs[id].species
			print("START ",first.self_id," ",game.player.position," ",originals)
		var a: Dictionary = first.monsters.frames.front()
		if snapshot != a.tick:
			snapshot = a.tick
			var points := {}
			for key in a.entries:
				points[key] = str(a.entries[key].point)
			print("MOVE ",snapshot," ",JSON.stringify(points))
		for key in corpses:
			var body = corpses[key].get_ref()
			if body and first.clock-deaths[key] > 65 and first.clock-deaths[key] < 150:
				if absf(body._player.current_animation_position-(first.clock-deaths[key])*.01) > .06:
					return fail("Death animation out of sync")
				dying[key] = true
		for id in mobs:
			var actor = mobs[id]
			if not originals.has(id):
				var old: int = originals.find_key(actor.species)
				if deaths.has(old) and not respawns.has(old) and actor.targetable() and actor.health==actor.base_health:
					if absf(first.clock-deaths[old]-1500)>35:
						return fail("Incorrect respawn delay")
					print("SPAWN ",old," ",id," ",actor.health)
					respawns[old] = id
					print("RETURN ",old," ",id," ",first.clock-deaths[old]," ",actor.health)
				continue
			if actor._dead: continue
			if actor.flinch and actor.flinch.active and actor.flinch.elapsed > 0:
				recoils[id] = true
			if previous.has(id) and previous[id].distance_to(actor.position)>.0001 and actor._player.current_animation in [actor._clips.walk, actor._clips.run]:
				moved[id] = true
			previous[id] = actor.position
			var fx = actor.strike
			if fx.visible and fx.used and actor._player.current_animation == actor._clips.attack:
				var spell = fx.spell_fx if fx.spell_fx else fx.lantern
				if not spell or not spell.is_visible_in_tree() or (spell == fx.lantern and spell.ribbons.is_empty()):
					return fail("Attack shaders unavailable")
				if not fx.landed and last_cast.get(id)!=fx.start:
					poses[id] = true
					last_cast[id] = fx.start
					print("POSE ",id," ",fx.start," ",fx.impact)
				if fx.landed and last_cast.get(id)==fx.start and not contacts.has(id):
					if first.clock-fx.impact > 15 or absf(actor._player.current_animation_position-fx.contact) > .16:
						return fail("Contact out of sync")
					contacts[id]=true
					print("CONTACT ",id," ",fx.impact," ",first.clock)
		if index<3 and first.clock>=next:
			var id: int = originals.find_key(ORDER[index])
			if deaths.has(id):
				index += 1
				next = first.clock+60
			elif mobs.has(id):
				battle.select_enemy(mobs[id])
				next = first.clock+112
				print("ACTION ",id," ",first.clock," ",game.player.position," ",mobs[id].position)
		if respawns.size()==3:
			break
	print("SUMMARY ",[moved,poses,contacts,damage,hitters,deaths,respawns])
	for id in originals:
		if not dying.has(id) or corpses[id].get_ref()!=null or not moved.has(id) or not contacts.has(id) or not damage.has(id) or not respawns.has(id):
			return fail("Incomplete lifecycle "+str(id))
	if recoils.size()!=3:
		return fail("Recoil did not advance on every rig")
	if hitters.size()!=6 or respawns.size()!=3:
		return fail("Missing attacks or respawns")
	first.socket.close()
	unload_current_scene()
	await create_timer(.4).timeout
	print("DEEP_LIVE_OK")
	quit()
