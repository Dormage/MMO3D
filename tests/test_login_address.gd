extends "res://tests/test_online_inventory.gd"
## Start with --server=ws://127.0.0.1:1 and a disposable --test-port=... server.
const Client := preload("res://scripts/movement_client.gd")

func run() -> void:
	var port := ""
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--test-port="):
			port = arg.trim_prefix("--test-port=")
	if not port.is_valid_int():
		return fail("Missing test port")
	for address in ["192.168.10.8","10.0.3.2","172.16.0.1","172.31.255.1","localhost","127.0.0.1"]:
		if Client.server_url(address) != "ws://"+address+":8088":
			return fail("Rejected "+address)
	for address in ["172.32.0.1","192.169.0.1","8.8.8.8","10.1.1.1:0","10.1.1.1:65536","10.1.1.1@example.com","10.1.1.1/","10.1.1.999",""]:
		if Client.server_url(address) != "":
			return fail("Accepted "+address)
	change_scene_to_file("res://boot.tscn")
	await scene_changed
	var state := root.get_node("RegionState")
	var client: Node
	for tick in 900:
		await physics_frame
		client = state.inventory.remote.connection
		if client and client.waiting_for_address:
			break
	if not client or not client.waiting_for_address or not client.lobby.visible:
		return fail("Expected retryable login after unavailable server")
	if current_scene.has_node("Map") or Input.mouse_mode != Input.MOUSE_MODE_VISIBLE:
		return fail("Login should precede world creation and show the pointer")
	var lobby: Control = client.lobby
	lobby.server.text = "127.0.0.1:"+port
	lobby.user.text = username
	lobby.password.text = password
	lobby.submit(true)
	for tick in 600:
		await physics_frame
		if lobby.heroes.size()>0:
			break
	if lobby.heroes.is_empty() or client.endpoint != "ws://127.0.0.1:"+port:
		return fail("New address failed: "+lobby.notice.text)
	if not lobby.gallery.visible or not lobby.portrait.mannequin:
		return fail("No character preview")
	var endpoint: String = client.endpoint
	lobby.enter(0)
	for tick in 1200:
		await physics_frame
		if current_scene and current_scene.has_node("Map") and current_scene.links_ready:
			client = current_scene.player.network
			if client.self_id and state.inventory.snapshot.rev >= 0 and not state.splash:
				break
		if tick == 1199:
			return fail("Character entry failed")
	if state.session_server != endpoint:
		return fail("Lost server address")
	client.logout()
	await scene_changed
	if current_scene.scene_file_path != "res://boot.tscn":
		return fail("Logout did not restore lobby")
	print("LOGIN_ADDRESS_OK")
	unload_current_scene()
	await process_frame
	quit()
