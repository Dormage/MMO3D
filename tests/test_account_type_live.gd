extends "res://tests/test_network_movement.gd"
## Run by tests/test_account_type_live.py on an empty test server.
func run() -> void:
	var game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	var controls = root.get_node("Controls")
	var net: Node
	for i in 900:
		await physics_frame
		net = game.player.network
		if net and net.connected and game.links_ready: break
	if not net or not net.connected: return fail("No connection")
	if controls.gm: return fail("--gm must not count online")
	net.lobby.user.text = "SmokeMaster"
	net.lobby.password.text = str(randi())
	net.lobby.submit(true)
	for i in 600:
		await physics_frame
		if not net.busy: break
	if net.lobby.heroes.is_empty(): return fail(net.lobby.notice.text)
	print("READY hero")
	for i in 90: await physics_frame # The test moves the hero to a map with monsters.
	net.lobby.enter(0)
	# Another map than the one behind the login window loads a new scene.
	for i in 1200:
		await physics_frame
		game = current_scene
		if game == null or not game.get("combat") or not game.links_ready: continue
		net = game.player.network
		if net and net.self_id and not game.combat.last_frame.is_empty(): break
	if not net or not net.self_id: return fail("Could not enter")
	print("REGION ",root.get_node("RegionState").current_id())
	if controls.gm: return fail("New account is a game master")
	print("READY player")
	for wanted in [true,false]:
		for i in 900:
			await physics_frame
			if controls.gm == wanted: break
		if controls.gm != wanted: return fail("Role change not received")
		print("READY ","gm" if wanted else "back")
	# Fight, then rest. Every change of health must be explained by numbers.
	var combat = game.combat
	var tally := {"hurt":0,"healed":0,"shown":0,"first":-1,"last":0,"max":0,"dead":false}
	combat.frame_applied.connect(func(frame: Dictionary) -> void:
		var me: Dictionary = frame.heroes.get(str(net.self_id),{})
		if me.is_empty() or tally.dead: return
		if tally.first < 0: tally.first = me.hp
		tally.last = me.hp
		if me.hp <= 0: tally.dead = true
		for ev in frame.get("events",[]):
			if ev[0] == "hurt" and ev[2] == net.self_id: tally.hurt += ev[4]
		tally.healed += combat.healing(combat._prior.get("heroes",{}).get(str(net.self_id),{}),me,frame.get("events",[]),net.self_id,true))
	var began := Time.get_ticks_msec()
	while Time.get_ticks_msec()-began < 45000:
		await physics_frame
		for entry in combat.hud.numbers:
			if entry.kind == "heal" and entry.mine and not entry.has("seen"):
				entry.seen = true
				tally.shown += entry.amount
		if tally.healed > 0 and tally.hurt > 0 and tally.shown >= tally.healed: break
		if tally.hurt < 25 and Engine.get_physics_frames()%30 == 0:
			var near: Node = null
			for id in net.monsters.actors:
				var mob = net.monsters.actors[id]
				if not mob._dead and not mob.chest and (near == null or mob.global_position.distance_to(game.player.global_position) < near.global_position.distance_to(game.player.global_position)): near = mob
			if near and near.global_position.distance_to(game.player.global_position) > 4: net.move_to(near.global_position)
			elif near: net.combat_intent(0,near.get_meta("server_id"))
		elif tally.hurt >= 25 and Engine.get_physics_frames()%60 == 0:
			net.combat_intent(0)
			net.move_to(game.spawn_point() if game.has_method("spawn_point") else Vector3.ZERO)
	print("HEALTH ",tally)
	if tally.hurt == 0 or tally.healed == 0: return fail("No fight or no healing to look at")
	if not tally.dead and tally.first+tally.healed-tally.hurt != tally.last: return fail("Numbers do not add up")
	if tally.shown < tally.healed: return fail("Healing not shown")
	print("ACCOUNT_TYPE_LIVE_PASS")
	quit()
