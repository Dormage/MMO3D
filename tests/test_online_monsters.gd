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
	var seen := {}
	var moved := false
	var matched := 0
	var first := {}
	for i in 300:
		await physics_frame
		for frame in client.monsters.frames:
			seen[frame.tick] = frame.entries
		for frame in observer.monsters.frames:
			if not seen.has(frame.tick):
				continue
			if seen[frame.tick] != frame.entries or frame.entries.size() != 15:
				return fail("Mismatched regional population")
			if first.is_empty():
				first = frame.entries
			for id in first:
				if first[id].point != frame.entries[id].point:
					moved = true
			matched = maxi(matched,frame.tick)
	if not moved or matched == 0 or client.monsters.actors.size() != 15:
		return fail("Missing synchronized movement")
	for actor in client.monsters.actors.values():
		if actor.is_physics_processing():
			return fail("Local wandering still enabled")
	print("MONSTERS_SYNC_OK tick=",matched," frames=",seen.size())
	client.socket.close()
	observer.socket.close()
	unload_current_scene()
	# Let the audio thread release the Wetlands ambience after teardown.
	await create_timer(0.35).timeout
	quit()
