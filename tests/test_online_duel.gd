extends "res://tests/test_network_movement.gd"
## Run with -- --online in First City against a test database.

# --region=graveyard uses BossTest --fixtures on a disposable server.
func join_region(client: Node, index: int) -> bool:
	if client.region_code != 4:
		return await register(client)
	for i in 600:
		if client.connected and current_scene.links_ready:
			break
		await physics_frame
	client.lobby.user.text = "rimefang_6_"+str(index)
	client.lobby.password.text = "arena_test"
	client.lobby.submit(false)
	for i in 600:
		await physics_frame
		if not client.busy:
			break
	if client.lobby.heroes.is_empty():
		return false
	client.lobby.enter(0)
	return true

func run() -> void:
	var game: Node3D = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	await create_timer(1.0).timeout
	var client: Node = game.player.network
	if client == null:
		return fail("Launch with --online or --server=ws://127.0.0.1:8088")
	if not await join_region(client,0):
		return fail("Registration failed")
	for i in 300:
		if client.self_id and game.links_ready:
			break
		await physics_frame
	if not client.self_id:
		return fail("No initial snapshot")
	var other: CharacterBody3D = load("res://player.tscn").instantiate()
	other.preview_only = true
	other.collision_layer = 0
	game.add_child(other)
	var observer := preload("res://scripts/movement_client.gd").new()
	game.add_child(observer)
	observer.start(other, server_url(), root.get_node("RegionState").current_id())
	if not await join_region(observer,1):
		return fail("Secondary account failed")
	await create_timer(0.6).timeout
	if not observer.peers.has(client.self_id) or not client.peers.has(observer.self_id):
		return fail("Players missing from region")
	var battle: Node = game.combat
	# Both sessions share this test physics world and spawn at the same point.
	observer.peers[client.self_id].collision_layer = 0
	await physics_frame
	var peer: Node3D = client.peers[observer.self_id]
	var screen: Vector2 = game.camera.unproject_position(peer.global_position+Vector3.UP)
	if not battle.click(screen) or battle.selection()!=peer:
		return fail("Could not pick player "+str([screen,peer.global_position,battle.enemy_at(screen),battle.selection(),peer]))
	await create_timer(.5).timeout
	var me := str(client.self_id)
	var them := str(observer.self_id)
	if battle.last_frame.inspected != -observer.self_id or battle.last_frame.heroes[me].target != 0:
		return fail("First click did not inspect passively")
	if not battle.click(screen):
		return fail("Second click missed")
	if client.region_code == 4:
		for i in 300:
			await physics_frame
			var state: Dictionary = battle.last_frame.heroes[them]
			if state.hp < state.max and battle.last_frame.heroes[me].target == -observer.self_id and battle.pvp:
				if observer.combat_frames.back().heroes[them].hp == state.hp and not battle.last_frame.duel:
					print("OPEN_PVP_SYNC_OK")
					client.socket.close()
					observer.socket.close()
					unload_current_scene()
					await create_timer(.35).timeout
					quit()
					return
		return fail("Missing synchronized PvP damage")
	client.combat_intent(1)
	await create_timer(.8).timeout
	if battle.last_frame.duel or battle.last_frame.heroes[str(observer.self_id)].hp != 500:
		return fail("Nonconsensual damage")
	var key := InputEventKey.new()
	key.keycode = KEY_J
	key.pressed = true
	battle._unhandled_key_input(key)
	if not battle.challenge.visible:
		return fail("Missing selected player challenge")
	battle.challenge.choose(0)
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
	var numbers := false
	var duel_hit := false
	for i in 2400:
		await physics_frame
		var frame: Dictionary = battle.last_frame
		if frame.duel:
			if frame.heroes[str(observer.self_id)].hp < 500:
				damage = true
			for ev in frame.events:
				if ev[0] == "duel_hit" and ev[4] > 0:
					duel_hit = true
			if duel_hit and not battle.hud.numbers.is_empty():
				numbers = true
			if i % 45 == 0:
				client.combat_intent(1)
			elif i % 10 == 0 and battle.skills.basic_remaining <= 0:
				battle.skills.use(0)
		elif damage:
			finished = true
			break
	await create_timer(.4).timeout
	if not finished or observer.combat_frames.back().duel:
		return fail("Duel did not complete "+str(battle.last_frame))
	if not numbers:
		return fail("Duel damage numbers missing")
	for state in battle.last_frame.heroes.values():
		if state.hp != state.max or state.target != 0:
			return fail("Duel reset failed")
	print("DUEL_SYNC_OK")
	client.socket.close()
	observer.socket.close()
	unload_current_scene()
	await create_timer(.35).timeout
	quit()
