extends "res://tests/test_network_movement.gd"
## Dedicated test database only, seeded by BossTest --fixtures.
var game: Node
var first: Node
var second: Node
var battle: Node
var subject := ""
var seen := {}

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
	var controls := subject == "controls"
	game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	await create_timer(.8).timeout
	first = game.player.network
	if not await login(first,"test_loop_staff" if controls else subject+"_6_0"):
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
	first.duel_request(second.self_id)
	await create_timer(.3).timeout
	second.duel_request(first.self_id,1)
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
	for i in 150:
		await physics_frame
		if battle.skills.casting.begins_with("firebolt"):
			break
	if not battle.skills.casting.begins_with("firebolt"):
		return false
	second.combat_intent(0,-first.self_id)
	second.combat_intent(2)
	for i in 51:
		await physics_frame
		if battle.hud.stuns.has(game.player) and not battle.hud.breaks.is_empty():
			seen.feedback=true
	seen.push = game.player.global_position.distance_to(origin)
	seen.interrupted = battle.skills.casting == "" and battle.skills.cooldowns.get("firebolt_t3", INF) <= 5.0
	seen.stun = battle.skills.buffs.has("aspis_stun")
	return absf(seen.push-3.0)<.1 and seen.interrupted and seen.stun and seen.has("feedback")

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
