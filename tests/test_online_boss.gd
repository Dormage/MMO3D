extends "res://tests/test_network_movement.gd"
## Dedicated test database only, seeded by BossTest --fixtures.
var game: Node
var first: Node
var second: Node
var battle: Node
var subject := ""
var seen := {}

class ObserverWorld extends Node3D:
	var player
	var camera
	var nav
	var map
	var loot_view


func login(client: Node, user: String) -> bool:
	for i in 1200:
		await physics_frame
		if client.connected and game.links_ready:
			break
	if not client.connected:
		return false
	client.lobby.user.text = user
	client.lobby.password.text = "arena_test"
	client.lobby.submit(false)
	for i in 300:
		await physics_frame
		if not client.busy:
			break
	if client.lobby.heroes.is_empty():
		return false
	client.lobby.enter(0)
	for i in 400:
		await physics_frame
		if client.self_id:
			return true
	return false

func run() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--fight="):
			subject = arg.trim_prefix("--fight=")
	var controls := subject in ["controls","curse","roots","flurry"]
	var weapon: String = {"curse":"curse_staff","roots":"s_staff","flurry":"katana"}.get(subject,"loop_staff")
	game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	await create_timer(.8).timeout
	first = game.player.network
	if not await login(first,"test_"+weapon if controls else subject+"_6_0"):
		return fail("First character login failed")
	var other: CharacterBody3D = load("res://player.tscn").instantiate()
	other.preview_only = true
	game.add_child(other)
	second = preload("res://scripts/movement_client.gd").new()
	game.add_child(second)
	second.start(other,server_url(),root.get_node("RegionState").current_id())
	if not await login(second,"test_mace" if controls else subject+"_6_1"):
		return fail("Second character login failed")
	await create_timer(.6).timeout
	battle = game.combat
	if not first.peers.has(second.self_id) or not second.peers.has(first.self_id):
		return fail("Missing peer")
	var ok: bool = await control_test() if controls else await encounter()
	if not ok:
		return fail("Fight failed "+subject+" "+str(seen))
	first.socket.close()
	second.socket.close()
	unload_current_scene()
	await create_timer(.4).timeout
	print("FIGHT_OK ",subject," ",seen)
	quit()

func encounter() -> bool:
	var id := 0
	for key in first.monsters.actors:
		if first.monsters.actors[key].species == subject:
			id = key
	if not id:
		return false
	if subject == "rimefang":
		return await frost_test(id)
	battle.select_enemy(first.monsters.actors[id])
	second.combat_intent(0,id)
	var last := 0
	var rendered := {}
	var confirmed := {}
	for i in 2700:
		await physics_frame
		var enemy = first.monsters.actors.get(id)
		if enemy and enemy.strike and enemy.strike.visible and enemy.strike.landed:
			rendered[int(enemy.strike.impact)] = true
		for actor in battle.hud.windups:
			if is_instance_valid(actor) and actor.species == subject:
				var windup: Dictionary = battle.hud.windups[actor]
				if windup.end > windup.start and windup.reach > 0 and windup.victim in [first.self_id,second.self_id]:
					seen.telegraph = true
		if i % 45 == 0:
			for net in [first,second]:
				if net.combat_frames.is_empty() and net != first:
					continue
				var state: Dictionary = battle.last_frame.heroes.get(str(net.self_id),{})
				if state.get("effects",{}).has("execution_window") or state.get("effects",{}).get("trained_shot",{}).get("count",0)>=2:
					net.combat_intent(1)
				elif i%180 == 45:
					net.combat_intent(4)
		for frame in second.combat_frames:
			if frame.tick <= last:
				continue
			last = frame.tick
			for ev in frame.events:
				if ev[2] == id and ev[0] == "hit":
					seen[ev[1]] = true
				if ev[2] == id and ev[0] == "resolve":
					seen[ev[3]] = true
				if ev[2] == id and ev[0] == "death":
					seen.death = true
				if ev[1] == id and ev[0] == "monster_impact":
					confirmed[ev[4]] = true
				if ev[1] == id and ev[0] == "swing":
					seen.swing = true
		if seen.has("death") and not first.monsters.actors.has(id):
			for tick in rendered:
				if confirmed.has(tick):
					seen.synchronized_impact = tick
			return seen.has("synchronized_impact") and seen.has(first.self_id) and seen.has(second.self_id) and seen.has("swing") and seen.has("telegraph")
	return false

func control_test() -> bool:
	var observer: Node
	if subject == "controls":
		observer = load("res://scripts/online_combat.gd").new()
		var view := ObserverWorld.new()
		view.player = second.player
		view.camera = game.camera
		view.nav = game.nav
		view.map = game.map
		view.loot_view = game.loot_view
		game.add_child(view)
		view.add_child(observer)
		observer.set_process_unhandled_input(false)
		observer.set_process_unhandled_key_input(false)
		# East from spawn is obstructed. Reverse on the clear north/south lane.
		var start: Vector3 = game.player.global_position
		first.move_to(start+Vector3.FORWARD)
		first.move_to(start+Vector3.BACK*4)
		first.combat_intent(6)
		await create_timer(.8).timeout
		seen.dash = game.player.global_position.z-start.z
		if absf(seen.dash-3)>.15 or second.peers[first.self_id].global_position.distance_to(game.player.global_position)>.15:
			return false
		first.move_to(start)
		await create_timer(1.3).timeout
	first.duel_request(second.self_id)
	await create_timer(.3).timeout
	second.duel_request(first.self_id,1)
	if subject == "flurry":
		var victim := str(second.self_id)
		var caster := str(first.self_id)
		await create_timer(.72).timeout
		var initial: Dictionary = battle.last_frame.heroes[victim]
		seen.poison = initial.effects.get("poison_stack",{}).get("count",0)
		if seen.poison != 4:
			return false
		first.combat_intent(1)
		for i in 65:
			await physics_frame
			var frame: Dictionary = battle.last_frame
			if not frame.heroes[caster].effects.has("flow"):
				continue
			for peer in second.combat_frames:
				if frame.tick != peer.tick:
					continue
				seen.hits = []
				for ev in frame.events:
					if ev[0] == "duel_hit" and ev[1] == first.self_id:
						seen.hits.append(ev[4])
				if seen.hits.is_empty():
					continue
				return frame.heroes == peer.heroes and frame.events == peer.events and seen.hits.slice(1) == [4,3,2,1] and not frame.heroes[victim].effects.has("poison_stack")
		return false
	if subject == "curse":
		var victim := str(second.self_id)
		var hp: int = battle.last_frame.heroes[victim].hp
		seen.stacks = []
		for i in 650:
			await physics_frame
			var frame: Dictionary = battle.last_frame
			var state: Dictionary = frame.heroes[victim]
			var count: int = state.effects.get("curse_dot",{}).get("count",0)
			if count == 0:
				continue
			for peer in second.combat_frames:
				if frame.tick != peer.tick:
					continue
				if state != peer.heroes[victim]:
					return false
				if not seen.stacks.has(count):
					seen.stacks.append(count)
					if count <= 28 and hp != state.hp:
						return false
				if state.hp < hp:
					seen.tick_damage = hp-state.hp
				if count == 50:
					return seen.stacks == [14,28,42,50] and seen.has("tick_damage")
		return false
	if subject == "roots":
		await create_timer(.95).timeout
		second.combat_intent(0,0)
		first.combat_intent(1)
		var victim := str(second.self_id)
		var caster := str(first.self_id)
		for i in 100:
			await physics_frame
			if battle.last_frame.heroes[victim].effects.has("nature_root"):
				seen.root=true
				break
		if not seen.has("root"):
			return false
		var start: Vector3 = first.peers[second.self_id].global_position
		var hp: int = battle.last_frame.heroes[caster].hp
		second.move_to(start+Vector3.BACK*3)
		second.combat_intent(6)
		await create_timer(.14).timeout
		second.combat_intent(0,-first.self_id)
		for i in 55:
			await physics_frame
			var state: Dictionary = battle.last_frame.heroes[victim]
			if not state.effects.has("nature_root") or start.distance_to(first.peers[second.self_id].global_position)>.08:
				return false
			if state.get("cast") != null:
				seen.rooted_attack=true
			if battle.last_frame.heroes[caster].hp < hp:
				for peer in second.combat_frames:
					if peer.tick == battle.last_frame.tick and peer.heroes == battle.last_frame.heroes:
						seen.damage=hp-peer.heroes[caster].hp
						return seen.has("rooted_attack") and not peer.cooldowns.has("lboots_dash_t3")
		return false
	await create_timer(1.05).timeout
	first.combat_intent(0,0)
	second.combat_intent(0,0)
	await create_timer(.25).timeout
	# Separate the two characters before testing the direction of a push.
	var pos := Vector3(1.25,0,5.75)
	second.move_to(pos)
	first.move_to(pos+Vector3.BACK*1.5)
	await create_timer(1.6).timeout
	var origin: Vector3 = game.player.global_position
	if origin.distance_to(pos)<1:
		return false
	first.combat_intent(0,-second.self_id)
	first.combat_intent(1)
	for i in 150:
		await physics_frame
		if battle.skills.casting.begins_with("firebolt"):
			seen.casting=true
			break
	if not seen.has("casting"):
		return false
	var key := InputEventKey.new()
	key.keycode = KEY_S
	key.pressed = true
	Input.parse_input_event(key)
	await create_timer(.23).timeout
	first.combat_intent(0,0)
	key.pressed = false
	Input.parse_input_event(key)
	await create_timer(.3).timeout
	if battle.skills.casting != "" or battle.skills.cooldowns.has("firebolt_t3") or game.player.global_position.distance_to(origin)<.15:
		return false
	seen.walk_cancel=true
	first.move_to(origin)
	await create_timer(.65).timeout
	first.combat_intent(0,-second.self_id)
	first.combat_intent(1)
	# Send both intents before display interpolation. Waiting for the rendered
	# windup can land the slam in execution, where the full cooldown is owed.
	origin = game.player.global_position
	second.combat_intent(0,-first.self_id)
	second.combat_intent(2)
	for i in 51:
		await physics_frame
		var peer: Node = second.peers[first.self_id]
		for ev in battle.last_frame.events:
			if ev[0] == "interrupted" and ev[1] == first.self_id:
				# The opening mace attack can still be reducing cooldown recovery.
				seen.rattled = battle.skills.buffs.has("rattled")
				seen.penalty = battle.last_frame.cooldowns.get("firebolt_t3",0) - battle.last_frame.tick
		if peer._attacking and game.player._attacking:
			var local_cast: Dictionary = battle.last_frame.heroes[str(first.self_id)].get("cast",{})
			if local_cast.get("key","").begins_with("firebolt") and observer.last_frame.heroes[str(first.self_id)].get("cast",{}) == local_cast:
				seen.shared_cast = true
		if observer.hud.stuns.has(peer) and not observer.hud.breaks.is_empty() and not peer._attacking:
			seen.peer_interrupt=true
		if first.peers[second.self_id].shield_motion.action == "aspis_shield_slam" and observer.player.shield_motion.action == "aspis_shield_slam":
			seen.slam=true
		if battle.hud.stuns.has(game.player) and not battle.hud.breaks.is_empty():
			seen.feedback=true
	seen.push = game.player.global_position.distance_to(origin)
	seen.interrupted = battle.skills.casting == "" and seen.get("penalty",0) == (575 if seen.get("rattled",false) else 500)
	seen.stun = battle.skills.buffs.has("aspis_stun")
	seen.peer_error = second.peers[first.self_id].global_position.distance_to(game.player.global_position)
	return seen.has("shared_cast") and seen.has("peer_interrupt") and seen.has("slam") and seen.peer_error<.1 and absf(seen.push-3.0)<.1 and seen.interrupted and seen.stun and seen.has("feedback")

# Run with --region=graveyard --fight=rimefang and BossTest --fixtures.
func frost_test(id: int) -> bool:
	var boss: PopulationActor = first.monsters.actors[id]
	battle.select_enemy(boss)
	second.combat_intent(0,id)
	var timeline := {}
	for tick in 1500:
		await physics_frame
		if not is_instance_valid(boss):
			return false
		for frame in second.combat_frames:
			var cast: Dictionary = frame.monsters.get(str(id),{}).get("windup",{})
			if cast:
				timeline[cast.end] = cast.start
			for event in frame.events:
				if event[0] == "frost_wave" and event[1] == id:
					seen.peer_release = event[4]
		var fx = boss.frost
		if not fx.visible or timeline.get(int(fx.impact),-1) != fx.start:
			continue
		if not fx.released and boss._player.current_animation == boss._clips.attack:
			seen.windup = fx.impact
		if fx.released and fx.blades.visible_instance_count > 0 and seen.get("peer_release") == fx.impact and seen.get("windup") == fx.impact:
			return true
	return false
