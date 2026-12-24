extends "res://tests/test_network_movement.gd"
## Run with -- --online --region=wetlands against a test database.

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
	var bag: Node = root.get_node("RegionState").inventory
	var battle: Node = game.combat
	var victims: Array = client.monsters.actors.values().filter(func(a): return a.species == "catfish")
	if victims.is_empty():
		return fail("Missing Wetlands targets")
	var enemy: PopulationActor = victims[0]
	var id: int = enemy.get_meta("server_id")
	client.combat_intent(0,99999999)
	await create_timer(.4).timeout
	if battle.target != null:
		return fail("Accepted unknown target")
	if not game.player.move_to(enemy.global_position):
		return fail("Movement failed")
	for i in 2000:
		await physics_frame
		if game.player.global_position.distance_to(enemy.global_position) < 14:
			break
	print("COMBAT_APPROACH ",game.player.global_position," enemy=",enemy.global_position)
	battle.select_enemy(enemy)
	var hit := false
	var skill := false
	var retaliated := false
	var dead := false
	var observer_death := false
	for i in 1800:
		await physics_frame
		for frame in observer.combat_frames:
			for ev in frame.events:
				if ev[1] == client.self_id and ev[2] == id:
					if ev[0] == "death":
						observer_death = true
					if ev[0] == "hit":
						hit = true
					if ev[0] == "resolve" and ev[3] == "rend_t1":
						skill = true
		if hit and battle.health < battle.maximum and not retaliated:
			retaliated = true
			battle.select_enemy(enemy)
		if hit and not retaliated and battle.target:
			battle.cancel()
		if not skill and retaliated and battle.target and i%15 == 0:
			battle.skills.use(1)
		if skill and is_instance_valid(enemy) and enemy.targetable() and i % 30 == 0:
			battle.select_enemy(enemy)
		if not client.monsters.actors.has(id) and observer_death:
			dead = true
			break
	if not dead or not hit or not retaliated or not skill or bag.remote.drops.is_empty():
		return fail("Combat sync failed "+str([hit,skill,dead,observer_death,bag.remote.drops,game.player.global_position,battle.last_frame]))
	if not observer.combat_frames.back().monsters.get(str(id),{}).is_empty():
		await create_timer(.3).timeout
	if observer.monsters.frames.back().entries.has(id):
		return fail("Observer still sees dead monster")
	var gold: int = bag.snapshot.gold
	var point: Vector3 = bag.remote.drops.values()[0].pos
	if game.player.global_position.distance_to(point) > 2.8:
		game.player.move_to(point)
		await create_timer(.8).timeout
	bag.collect()
	var message: String = await bag.remote.completed
	await process_frame
	if message != "" or bag.snapshot.gold != gold+5 or not bag.remote.drops.is_empty():
		return fail("Could not collect confirmed rewards "+message)
	print("COMBAT_SYNC_OK hp=",battle.health," gold=",bag.snapshot.gold)
	client.socket.close()
	observer.socket.close()
	unload_current_scene()
	await create_timer(.35).timeout
	quit()
