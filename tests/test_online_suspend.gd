extends "res://tests/test_network_movement.gd"
## Kick and suspend from the dashboard against a player who is really online.
## Run with -- --server=ws://127.0.0.1:PORT --region=desert
## --dashboard=http://localhost:PORT against a test database.

var dashboard := ""

func ask(path: String, body := {}) -> Variant:
	var web := HTTPRequest.new()
	root.add_child(web)
	web.process_mode = Node.PROCESS_MODE_ALWAYS
	var post := not body.is_empty()
	web.request(dashboard+path,["Content-Type: application/json"],HTTPClient.METHOD_POST if post else HTTPClient.METHOD_GET,JSON.stringify(body) if post else "")
	var answer: Array = await web.request_completed
	web.queue_free()
	var result = JSON.parse_string(answer[3].get_string_from_utf8())
	if post: print(path," ",answer[1]," ",result)
	return result

func act(path: String, body := {}) -> bool:
	return (await ask(path,body)).get("ok",false)

func until(done: Callable) -> bool:
	var end := Time.get_ticks_msec()+16000 # A client tries to reconnect for 13 s.
	while Time.get_ticks_msec() < end:
		if done.call(): return true
		await process_frame
	return false

## Sign in on a new connection. Returns what the lobby says, "" once in the world.
func sign_in(user: String, secret: String) -> String:
	var body: CharacterBody3D = load("res://player.tscn").instantiate()
	body.preview_only = true
	current_scene.add_child(body)
	var client := preload("res://scripts/movement_client.gd").new()
	current_scene.add_child(client)
	client.start(body,server_url(),root.get_node("RegionState").current_id())
	if not await until(func(): return client.connected): return "no connection"
	client.lobby.user.text = user
	client.lobby.password.text = secret
	client.lobby.submit(false)
	await until(func(): return not client.busy)
	await until(func(): return not client.lobby.heroes.is_empty() or "suspended" in client.lobby.notice.text)
	var said := ""
	if client.lobby.heroes.is_empty():
		said = client.lobby.notice.text
	else:
		client.lobby.enter(client.lobby.heroes.size()-1)
		await until(func(): return client.self_id or "suspended" in client.lobby.notice.text)
		if client.self_id == 0: said = client.lobby.notice.text
	client.socket.close()
	client.queue_free()
	body.queue_free()
	return said

func server_url() -> String:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--server="): return arg.trim_prefix("--server=")
	return ""

func run() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--dashboard="): dashboard = arg.trim_prefix("--dashboard=")
	var game: Node3D = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	await create_timer(1.0).timeout
	var client: Node = game.player.network
	var user := "Out"+str(randi()%1000000)
	var secret := str(randi())
	await until(func(): return client.connected and game.links_ready)
	client.lobby.user.text = user
	client.lobby.password.text = secret
	client.lobby.submit(true)
	await until(func(): return not client.lobby.heroes.is_empty())
	client.create_character(user+"_b",5)
	await until(func(): return client.lobby.heroes.size() == 2)
	client.lobby.enter(1)
	if not await until(func(): return client.self_id != 0): return fail("Not in the world")
	var id := 0
	for row in await ask("/api/accounts"):
		if row.name == user+"_b": id = int(row.character_id)
	if not await act("/api/disconnect",{"characterId":id}): return fail("Kick refused: "+str([id,client.self_id,client.connected,client.retry_until,client.status.text]))
	if not await until(func(): return client.self_id == 0): return fail("Still in the world after a kick")
	print("KICKED client says: ",client.status.text)
	var said := await sign_in(user,secret)
	if said != "": return fail("Kicked player cannot come back: "+said)
	for whole in [false,true]:
		if not await act("/api/suspend",{"characterId":id,"wholeAccount":whole,"suspended":true}): return fail("Suspend refused")
		said = await sign_in(user,secret)
		if said != ("This account is suspended." if whole else "This character is suspended."): return fail("Suspended sign in said: "+said)
		# Who is online is published about once a second.
		await create_timer(2.5,true,false,true).timeout
		for row in await ask("/api/accounts"):
			if row.character_id == id and (row.online or not row["account_suspended" if whole else "suspended"]): return fail("Player list is wrong: "+str([row.online,row.suspended,row.account_suspended]))
		if not await act("/api/suspend",{"characterId":id,"wholeAccount":whole,"suspended":false}): return fail("Lift refused")
		said = await sign_in(user,secret)
		if said != "": return fail("Cannot come back: "+said)
	print("ONLINE_SUSPEND_PASS")
	quit()
