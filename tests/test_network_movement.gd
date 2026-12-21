extends SceneTree

func _initialize() -> void:
	run.call_deferred()

func fail(reason: String) -> void:
	push_error(reason)
	quit(1)

func register(client: Node) -> bool:
	for i in 600:
		if client.connected and current_scene.links_ready:
			break
		await physics_frame
	var name := "Test" + str(randi())
	client.lobby.user.text = name
	client.lobby.password.text = str(randi())
	client.lobby.submit(true)
	for i in 600:
		if not client.busy:
			break
		await physics_frame
	if client.lobby.heroes.is_empty():
		print(client.lobby.notice.text)
		return false
	if client.region_code == 2:
		client.create_character("Marsh", 2)
		for i in 120:
			if not client.busy:
				break
			await physics_frame
	client.lobby.enter(client.lobby.heroes.size() - 1)
	return true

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
	for i in 600:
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
	if "--redirects" in OS.get_cmdline_user_args():
		await redirects(game,client,observer)
		return
	var bag: Node = root.get_node("RegionState").inventory
	if bag.local != null or bag.snapshot.rev != 0:
		return fail("Missing server inventory")
	bag.equip(bag.item_intent("1"))
	await create_timer(0.45).timeout
	if bag.snapshot.rev != 1 or game.player.equipment.main_hand[0] != "great_bow":
		return fail("Inventory not confirmed")
	if observer.peers[client.self_id].equipment.main_hand[0] != "great_bow":
		return fail("Observer equipment did not update")
	bag.drop(bag.item_intent("2"))
	await create_timer(0.35).timeout
	if bag.nearby.is_empty():
		return fail("Missing drop")
	bag.collect()
	await create_timer(0.35).timeout
	if bag.snapshot.rev != 3 or not bag.ground.is_empty():
		return fail("Drop recovery")
	var origin: Vector3 = game.player.global_position
	var goal := Vector3(-11.25, 1.846, -4.75) if client.region_code == 2 else Vector3(3.25, -0.002, 6.25)
	game.player.move_to(Vector3(goal.x, 888, goal.z))
	await create_timer(0.35).timeout
	var restarts := []
	for actor in [game.player, observer.peers[client.self_id]]:
		if actor._ap.current_animation != "Walk":
			return fail("Expected walking before redirect")
		actor._ap.animation_started.connect(func(clip): restarts.append(clip), CONNECT_ONE_SHOT)
	game.player.move_to(origin)
	await create_timer(0.20).timeout
	if not restarts.is_empty():
		return fail("Redirect restarted locomotion " + str(restarts))
	game.player.cancel_path()
	await create_timer(0.35).timeout
	var stopped: Vector3 = game.player.global_position
	if origin.distance_to(stopped) < 0.1 or stopped.distance_to(goal) < 0.1:
		return fail("Stop failed at " + str(stopped))
	game.player.move_to(Vector3(10000, 0, 10000))
	await create_timer(0.35).timeout
	if not client.rejected or stopped != game.player.global_position:
		return fail("Invalid goal changed location")
	if client.region_code == 1:
		var result: Dictionary = game.attempt_click(game.camera.unproject_position(goal))
		if result.reason != "requested":
			return fail("Click failed " + str(result))
	else:
		game.player.move_to(goal)
	var samples := 0
	for i in 600:
		var before: Vector3 = game.player.global_position
		await physics_frame
		var distance := before.distance_to(game.player.global_position)
		if distance > 0.001 and distance < 0.15:
			samples += 1
		if not game.player.is_path_active():
			break
	await create_timer(0.3).timeout
	var remote: Vector3 = observer.peers[client.self_id].global_position
	if samples < 3 or remote.distance_to(goal) > 0.002 or game.player.global_position.distance_to(goal) > 0.002:
		return fail("Sync error %s %s %s" % [remote, game.player.global_position, samples])
	game.player.set_cam_yaw(0.0)
	game.player.set_scripted_input(Vector2.RIGHT)
	await create_timer(0.45).timeout
	game.player.set_scripted_input(Vector2.ZERO)
	await create_timer(0.35).timeout
	if game.player.is_path_active() or game.player.global_position.distance_to(goal) < 0.2:
		return fail("Keyboard steering or release failed")
	var old_id := observer.self_id
	observer.queue_free()
	await create_timer(0.45).timeout
	if client.peers.has(old_id):
		return fail("Disconnected peer still visible")
	var isolated := preload("res://scripts/movement_client.gd").new()
	game.add_child(isolated)
	isolated.start(other, server_url(), "town" if client.region_code == 2 else "wetlands")
	if not await register(isolated):
		return fail("Secondary account failed")
	await create_timer(0.45).timeout
	if not isolated.self_id or isolated.peers.has(client.self_id) or client.peers.has(isolated.self_id):
		return fail("Region isolation failed")
	game.queue_free()
	await create_timer(0.4).timeout
	print("NETWORK_OK goal=", goal, " interpolated steps=", samples)
	quit()

func server_url() -> String:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--server="):
			return arg.trim_prefix("--server=")
	return "ws://127.0.0.1:8088"

# Use the town fixture with the latency relay. Several clicks are in flight at once.
func redirects(game: Node, client: Node, observer: Node) -> void:
	var start: Vector3 = game.player.global_position
	var east := Vector3(3.25,-.002,6.25)
	var replies := []
	var responsive := false
	client.route_received.connect(func(seq, path): replies.append([seq,path]))
	for i in 6:
		var goal := east if i%2==0 else start
		var request: Dictionary = game.attempt_click(game.camera.unproject_position(goal))
		if not request.found:
			return fail("Could not click "+str(request))
		var seq: int = client.pending_move
		for j in 180:
			await physics_frame
			if i == 0 and client.motion.playback.distance_to(start) < .001 and game.player.global_position.distance_to(goal) < start.distance_to(goal)-.02:
				responsive = true
			if game._route_active:
				break
		if not responsive:
			return fail("No movement before authoritative playback")
		if not game._route_active or replies.back()[0]!=seq or game._route_path[-1].distance_to(goal)>.4:
			return fail("Wrong route for "+str([goal,request.point,seq,replies.size(),client.rejected]))
		await create_timer(.2).timeout
	var before: int = client.sequence
	for destination in [east,east+Vector3.BACK]:
		var click := InputEventMouseButton.new()
		click.button_index = MOUSE_BUTTON_LEFT
		click.pressed = true
		click.position = game.camera.unproject_position(destination)
		game._handle_left_click(click)
		game._handle_left_click(click)
	if client.sequence != before+2:
		return fail("Two distinct same-frame clicks must each send exactly one request")
	for i in 15:
		var goal := east if i%2==0 else start
		if not game.attempt_click(game.camera.unproject_position(goal)).found:
			return fail("Burst click failed")
		await create_timer(.025).timeout
	for i in 360:
		await physics_frame
		if game._route_active and game._route_path[-1].distance_to(east)>.4:
			return fail("Stale response overwrote latest route")
		if not game.player.is_path_active() and game.player.global_position.distance_to(east)<.4:
			break
	await create_timer(.6).timeout
	var remote: Vector3 = observer.peers[client.self_id].global_position
	if remote.distance_to(east)>.4 or game.player.global_position.distance_to(east)>.4:
		return fail("Players disagree after burst "+str([remote,game.player.global_position]))
	game.attempt_click(game.camera.unproject_position(start))
	await create_timer(.27).timeout
	if not game.player.walking_route():
		return fail("Missing route before blocked click")
	game.player.move_to(Vector3(10000,0,10000),true)
	await create_timer(.9).timeout
	if game.player.walking_route() or game._route_active or not client.rejected:
		return fail("Old route survived rejected redirect")
	remote = observer.peers[client.self_id].global_position
	if game.player.global_position.distance_to(remote) > .002 or remote.distance_to(client.motion.confirmed) > .002:
		return fail("Rejected redirect did not settle on both clients")
	game.player.set_cam_yaw(0.0)
	game.player.set_scripted_input(Vector2.RIGHT)
	for frame in 30:
		await physics_frame
		if frame == 3 and game.player.global_position.x <= remote.x + .02:
			return fail("Steering waited for the server")
	game.player.set_scripted_input(Vector2.ZERO)
	await create_timer(.9).timeout
	if game.player.is_path_active() or game.player.global_position.x < remote.x + .5:
		return fail("Delayed steering or release failed")
	if game.player.global_position.distance_to(observer.peers[client.self_id].global_position) > .002:
		return fail("Stop did not settle on both clients")
	# Disconnect while the return click is still in flight. Either the move
	# made it to the server or it didn't. Resume must follow its decision.
	var identity: int = client.self_id
	if not game.player.move_to(start,true): return fail("Return move")
	await physics_frame
	await physics_frame
	client.socket.close()
	for i in 420:
		await physics_frame
		if client.resumed: break
	if client.resumed != 1 or client.self_id != identity or paused:
		return fail("Did not resume the same character")
	await create_timer(2.4).timeout
	remote = observer.peers[identity].global_position
	if game.player.global_position.distance_to(remote) > .002 or remote.distance_to(client.motion.confirmed) > .002:
		return fail("Motion after resume diverged")
	print("PASS 23 redirects, immediate local motion, observer, rejection, steering and reconnect")
	observer.socket.close()
	client.socket.close()
	unload_current_scene()
	await create_timer(.4).timeout
	root.get_node("GameAudio").shutdown(0)
