extends "res://tests/test_network_movement.gd"
## Moves and reconnects a teleport in the admin panel while a player is online,
## then walks through it. Changes the layout, so use a throwaway server:
## --server=ws://127.0.0.1:PORT --panel=http://127.0.0.1:PORT --temporary-bag
var panel := ""

func call_panel(path: String, body: Variant = null) -> Dictionary:
	var http := HTTPRequest.new()
	root.add_child(http)
	if body == null:
		http.request(panel+path)
	else:
		http.request(panel+path,["Content-Type: application/json"],HTTPClient.METHOD_POST,JSON.stringify(body))
	var reply: Array = await http.request_completed
	http.queue_free()
	return {"code":reply[1],"body":JSON.parse_string(reply[3].get_string_from_utf8())}

func until(done: Callable, frames := 900) -> bool:
	for i in frames:
		if done.call():
			return true
		await physics_frame
	return false

func roads() -> Node:
	return current_scene.town_services.road_portals if current_scene and current_scene.get("town_services") else null

func portal_to(region: String) -> Node3D:
	for portal in roads().portals if roads() else []:
		if portal.target == region:
			return portal
	return null

func run() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--panel="):
			panel = arg.trim_prefix("--panel=")
	var game: Node3D = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	await create_timer(1.).timeout
	var client: Node = game.player.network
	if client == null or not await register(client):
		return fail("Registration failed")
	var registry := root.get_node("RegionState")
	if not await until(func(): return client.self_id and not client.teleports.is_empty() and portal_to("pines") != null):
		return fail("No teleports from the server")
	var layout: Dictionary = (await call_panel("/api/world/town")).body.teleports
	layout.links = layout.links.filter(func(link): return not link.has("town_N") and not link.has("sobioor_S"))
	layout.links.append(["town_N","sobioor_S"])
	var moved: Dictionary = layout.gates.filter(func(gate): return gate.id == "town_N")[0]
	var other: Dictionary = layout.gates.filter(func(gate): return gate.id == "sobioor_S")[0]
	var here: Vector3 = client.motion.confirmed
	var saved := false
	for offset in [Vector3(9,0,0),Vector3(-9,0,0),Vector3(0,0,9),Vector3(0,0,-9)]:
		moved.position = [here.x+offset.x,here.y,here.z+offset.z]
		moved.approach = moved.position
		var reply := await call_panel("/api/world/town/teleports",layout)
		saved = reply.code == 200
		if saved:
			break
		print("REFUSED ",reply)
	if not saved:
		return fail("Panel refused the layout")
	if not await until(func(): return portal_to("sobioor") != null and portal_to("pines") == null,300):
		return fail("The open game did not get the new layout")
	var portal := portal_to("sobioor")
	if portal.global_position.distance_to(Vector3(moved.position[0],moved.position[1],moved.position[2])) > .01:
		return fail("Teleport shown elsewhere")
	print("MOVED ",portal.global_position)
	roads()._activate(portal)
	if not await until(func(): return registry.current_id() == "sobioor" and portal_to("town") != null and current_scene.player.network.self_id != 0,2400):
		return fail("Did not arrive in Sobioor")
	var gap: float = current_scene.player.network.motion.confirmed.distance_to(Vector3(other.approach[0],other.approach[1],other.approach[2]))
	if gap > 1.:
		return fail("Arrived %.1f m from the other end" % gap)
	if portal_to("ruins2") != null:
		return fail("The old connection is still there")
	print("LIVE_TELEPORTS_PASS gap=%.2f" % gap)
	quit()
