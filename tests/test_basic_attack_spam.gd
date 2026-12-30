extends "res://tests/test_network_movement.gd"
## Start a throwaway Rust server, then run with
## -- --server=ws://127.0.0.1:8088 --region=town. Plain --online is the live game.

func run() -> void:
	var game: Node3D = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	await create_timer(1.0).timeout
	var client: Node = game.player.network
	if client == null:
		return fail("Launch with --online or --server=ws://127.0.0.1:8088")
	if not await register(client):
		return fail("Registration failed")
	for i in 300:
		if client.self_id and game.links_ready:
			break
		await physics_frame
	if not client.self_id:
		return fail("No initial snapshot")
	var other: CharacterBody3D = load("res://player.tscn").instantiate()
	other.preview_only = true
	game.add_child(other)
	var observer := preload("res://scripts/movement_client.gd").new()
	game.add_child(observer)
	observer.start(other, server_url(), root.get_node("RegionState").current_id())
	if not await register(observer):
		return fail("Secondary account failed")
	for i in 300:
		if observer.peers.has(client.self_id) and client.peers.has(observer.self_id):
			break
		await physics_frame
	if not observer.peers.has(client.self_id) or not client.peers.has(observer.self_id):
		return fail("Players missing from region")
	var battle: Node = game.combat
	client.duel_request(observer.self_id)
	for i in 300:
		if not observer.combat_frames.is_empty() and observer.combat_frames.back().invited:
			break
		await physics_frame
	observer.duel_request(client.self_id,1)
	var casts := []
	var swings := []
	game.player._ap.animation_started.connect(func(clip):
		if clip == game.player._attack_clip: swings.append(client.clock))
	battle.frame_applied.connect(func(frame):
		for ev in frame.events:
			if ev[0]=="cast" and ev[1]==client.self_id:
				casts.append(frame.tick))
	var blocked := 0
	await create_timer(3.6).timeout
	if not casts.is_empty():
		return fail("Duel acceptance started an attack")
	battle.skills.use(0)
	for i in 180:
		await physics_frame
		if not casts.is_empty():
			break
	if casts.size() != 1:
		return fail("No first swing")
	var start: Vector3 = game.player.global_position
	var goal := start + Vector3.RIGHT
	var replies := []
	client.route_received.connect(func(_seq,path): replies.append(path))
	var request := Time.get_ticks_usec()
	if not game.player.move_to(goal,true):
		return fail("Dodge input refused")
	var latency := -1
	for i in 150:
		await physics_frame
		if latency < 0 and game.player.global_position.distance_to(start) > .01:
			latency = Time.get_ticks_usec() - request
	var remote: Vector3 = observer.peers[client.self_id].global_position
	print("DODGE first visible movement (us) ",latency," local ",game.player.global_position," remote ",remote," casts ",casts)
	if replies.is_empty() or replies[0].is_empty() or latency < 0 or remote.distance_to(goal) > .1 or game.player.global_position.distance_to(goal) > .1:
		return fail("Committed attack blocked movement or position diverged")
	if casts.size() != 1 or swings.size() != 1:
		return fail("Walking away did not end the attack")
	for i in 900:
		await physics_frame
		if casts.size() >= 3: break
		if i % 2 == 0:
			var cooling: bool = battle.skills.basic_remaining > 0 and battle.skills.global_cd <= 0
			var previous := swings.size()
			client.combat_intent(0,-observer.self_id)
			if cooling:
				blocked += 1
				if swings.size() != previous or battle.skills.pressed_slot == 0:
					return fail("Preview at tick %s with %s seconds left" % [client.clock,battle.skills.basic_remaining])
	await create_timer(.2).timeout
	if casts.size() != 3 or swings.size() != casts.size() or blocked < 10:
		return fail("Casts %s swings %s cooldown presses %d" % [casts,swings,blocked])
	# The last click keeps attacking without any further input.
	for i in 300:
		await physics_frame
		if casts.size() >= 5: break
	if casts.size() < 5 or swings.size() != casts.size():
		return fail("Attack did not continue: casts %s swings %s" % [casts,swings])
	print("PASS basic attack spam ",casts.size()," swings, ",blocked," cooldown presses")
	client.socket.close()
	observer.socket.close()
	unload_current_scene()
	await create_timer(.4).timeout
	root.get_node("GameAudio").shutdown(0)
