extends "res://tests/test_network_movement.gd"
## Run with -- --online in Walled Town against a test database.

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
	await create_timer(0.6).timeout
	if not observer.peers.has(client.self_id) or not client.peers.has(observer.self_id):
		return fail("Players missing from region")
	var battle: Node = game.combat
	client.combat_intent(0,-observer.self_id)
	await create_timer(.8).timeout
	if battle.last_frame.duel or battle.last_frame.heroes[str(observer.self_id)].hp != 500:
		return fail("Nonconsensual damage")
	client.duel_request(observer.self_id)
	await create_timer(.35).timeout
	if observer.combat_frames.is_empty() or not observer.combat_frames.back().invited:
		return fail("No challenge")
	observer.duel_request(client.self_id,0)
	await create_timer(.35).timeout
	if battle.last_frame.opponent != 0:
		return fail("Decline failed")
	client.duel_request(observer.self_id)
	await create_timer(.35).timeout
	observer.duel_request(client.self_id,1)
	var damage := false
	var finished := false
	for i in 2400:
		await physics_frame
		var frame: Dictionary = battle.last_frame
		if frame.duel:
			if frame.heroes[str(observer.self_id)].hp < 500:
				damage = true
			if i % 45 == 0:
				client.combat_intent(1)
		elif damage:
			finished = true
			break
	await create_timer(.4).timeout
	if not finished or observer.combat_frames.back().duel:
		return fail("Duel did not complete "+str(battle.last_frame))
	for state in battle.last_frame.heroes.values():
		if state.hp != state.max or state.target != 0:
			return fail("Duel reset failed")
	print("DUEL_SYNC_OK")
	client.socket.close()
	observer.socket.close()
	unload_current_scene()
	await create_timer(.35).timeout
	quit()
