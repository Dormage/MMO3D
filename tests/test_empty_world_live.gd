extends "res://tests/test_network_movement.gd"
## Run by tests/test_empty_world_live.py. On a server without monsters or NPCs
## the client must not draw any of its own.
func run() -> void:
	var game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	var net: Node
	for i in 1800:
		await physics_frame
		net = game.player.network
		if net and net.connected and game.links_ready: break
	if not net or not net.connected: return fail("No connection")
	var name := "Empty"
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--hero="): name = arg.trim_prefix("--hero=")
	net.lobby.user.text = name
	net.lobby.password.text = str(randi())
	net.lobby.submit(true)
	for i in 600:
		await physics_frame
		if not net.busy: break
	if net.lobby.heroes.is_empty(): return fail(net.lobby.notice.text)
	print("READY hero")
	for i in 120: await physics_frame
	net.lobby.enter(0)
	for i in 1800:
		await physics_frame
		game = current_scene
		if game == null or not game.get("combat") or not game.links_ready: continue
		net = game.player.network
		if net and net.self_id and not game.combat.last_frame.is_empty(): break
	if not net or not net.self_id: return fail("Could not enter")
	for i in 240: await physics_frame
	var region: String = root.get_node("RegionState").current_id()
	var strays := {}
	for bones: Skeleton3D in game.find_children("*","Skeleton3D",true,false):
		# Portraits have their own viewport, and the travel gates are fixed.
		if bones.is_visible_in_tree() and bones.get_viewport() == root and not game.player.is_ancestor_of(bones) \
				and not "/FairyBrenda/" in str(game.get_path_to(bones)) and not "/Teleporter/" in str(game.get_path_to(bones)):
			strays[str(game.get_path_to(bones)).left(150)] = bones.global_position.round()
	for group in ["population","island_enemies","city_guards","smugglers"]:
		for actor in get_nodes_in_group(group):
			strays[group+" "+str(actor.name)] = actor.global_position.round()
	for id in game.town_services.bodies:
		if id != 108: # The travel gate.
			strays["service %d" % id] = game.town_services.bodies[id].global_position.round()
	for path in strays:
		print("STRAY ",region," ",path," ",strays[path])
	print("EMPTY ",region," strays=",strays.size()," services=",game.town_services.bodies.keys())
	quit(1 if strays else 0)
