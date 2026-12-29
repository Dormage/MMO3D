extends "res://tests/test_network_movement.gd"
## Run by tests/test_disconnect_live.py: sign in, enter and stay.
func run() -> void:
	var game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	var net: Node
	for i in 900:
		await physics_frame
		net = game.player.network
		if net and net.connected and game.links_ready: break
	if not net or not net.connected: return fail("No connection")
	net.lobby.user.text = "LinkTester"
	net.lobby.password.text = OS.get_environment("LINK_PASSWORD")
	net.lobby.submit("--sign-up" in OS.get_cmdline_user_args())
	for i in 600:
		await physics_frame
		if not net.busy: break
	if net.lobby.heroes.is_empty(): return fail(net.lobby.notice.text)
	net.lobby.enter(0)
	for i in 1200:
		await physics_frame
		game = current_scene
		if game == null or not game.get("combat") or not game.links_ready: continue
		net = game.player.network
		if net and net.self_id and not game.combat.last_frame.is_empty(): break
	if not net or not net.self_id: return fail("Could not enter: "+net.lobby.notice.text)
	print("READY in world")
	for i in 60*200: await physics_frame
	quit()
