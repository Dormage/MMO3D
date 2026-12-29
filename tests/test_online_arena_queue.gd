extends "res://tests/test_network_movement.gd"
## Two players queue, one declines, then both confirm and fight, wherever they are.
## Set GO to a region to wait for the match there. Set OUT to save pictures (needs a window).
class Probe:
	var watching := false
	var active := false
	var events := {}
	func receive(data):
		events[data.type] = data

func shot(name: String) -> void:
	var out := OS.get_environment("OUT")
	if out:
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png(out+"/"+OS.get_environment("GO")+"_"+name+".png")

func until(test: Callable, seconds: float) -> bool:
	var end := Time.get_ticks_msec()+int(seconds*1000)
	while Time.get_ticks_msec()<end:
		if test.call(): return true
		await process_frame
	return false

func ask(net: Node, op: int, id := 0) -> void:
	var packet := StreamPeerBuffer.new()
	packet.big_endian = true
	packet.put_u8(op)
	packet.put_32(id)
	net._send(0x0602,packet.data_array)

func key(code: Key) -> void:
	for down in [true,false]:
		var event := InputEventKey.new()
		event.keycode = code
		event.pressed = down
		root.push_input(event,true)
	await process_frame

func run() -> void:
	var registry = root.get_node("RegionState")
	var game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	await create_timer(1.).timeout
	var client = game.player.network
	if not await register(client): return fail("Login")
	var town = game.town_services
	if not await until(func(): return town.approaches.has(118),10.): return fail("No arena manager on this server")
	var desk: Vector3 = town.approaches[118]
	client.move_to(desk)
	if not await until(func(): return town._near(118),20.): return fail("Desk unreachable")
	town._open(118)
	if not await until(func(): return client.arena.dialog.visible,3.): return fail("Desk menu")
	if not "Nobody" in client.arena.dialog.body.text: return fail("Queue line "+client.arena.dialog.body.text)
	await create_timer(.3).timeout
	await shot("desk")
	client.arena.dialog.choose(0)
	client.arena.dialog.hide()
	if not await until(func(): return client.arena.queued and client.arena.queue_button.visible,8.): return fail("Not queued: %s" % [[client.arena.queued,client.arena.crowds,client.arena.status.text,game.player.global_position,client.arena.dialog.visible]])
	await create_timer(.3).timeout
	await shot("queued")
	var go := OS.get_environment("GO")
	if go and go!="town":
		client.move_to(registry.portal_approach)
		await create_timer(1.).timeout
		if not await until(func(): return not client.moving,45.): return fail("Gate unreachable")
		if not client.travel("town",go): return fail("Travel refused")
		var hero: int = client.self_id
		var old: int = game.get_instance_id()
		if not await until(func(): return registry.current_id()==go and is_instance_valid(current_scene) and current_scene and current_scene.get_instance_id()!=old and current_scene.get("player") and current_scene.player.network and current_scene.player.network.self_id==hero and current_scene.links_ready,40.): return fail("No arrival in "+go)
		game = current_scene
		client = game.player.network
		if not await until(func(): return client.arena.queued and client.arena.queue_button.visible,5.): return fail("Queue place lost while travelling")
	var arena = client.arena
	var home: Vector3 = game.player.global_position
	var other = load("res://player.tscn").instantiate()
	other.preview_only = true
	other.collision_layer = 0
	game.add_child(other)
	var rival := preload("res://scripts/movement_client.gd").new()
	game.add_child(rival)
	rival.start(other,server_url(),"town")
	rival.arena = Probe.new()
	if not await register(rival): return fail("Rival login")
	if not await until(func(): return rival.self_id != 0,10.): return fail("Rival world")
	rival.move_to(desk)
	var far := func(): return rival.frames.is_empty() or not rival.frames.back().points.has(rival.self_id) or Vector2(rival.frames.back().points[rival.self_id].x-desk.x,rival.frames.back().points[rival.self_id].z-desk.z).length()>1.
	if not await until(func(): return not far.call(),25.): return fail("Rival desk")
	await create_timer(.3).timeout
	ask(rival,9)
	if not await until(func(): return not arena.invite.is_empty(),4.): return fail("No popup")
	# A skill key pressed as the popup opens must not answer it
	await key(KEY_1)
	await key(KEY_ESCAPE)
	if arena.invite.is_empty() or not arena.dialog.visible: return fail("Popup answered by accident")
	await create_timer(.8).timeout
	await shot("popup")
	if "Test" in arena.dialog.body.text or "Test" in str(rival.arena.events.invite): return fail("Name given away")
	# The rival declines: we stay, they go
	ask(rival,3,int(rival.arena.events.invite.id))
	if not await until(func(): return arena.invite.is_empty() and not arena.dialog.visible,3.): return fail("Popup stayed")
	await create_timer(.3).timeout
	if not arena.queued or rival.arena.events.queue.queued: return fail("Wrong player dropped")
	rival.arena.events.erase("invite")
	ask(rival,9)
	if not await until(func(): return not arena.invite.is_empty() and rival.arena.events.has("invite"),4.): return fail("No second popup")
	await create_timer(.8).timeout
	await key(KEY_1)
	if not await until(func(): return arena.confirmed and arena.queue_button.disabled,1.): return fail("Not confirmed")
	await create_timer(.4).timeout
	if arena.active: return fail("Started before both confirmed")
	await shot("confirmed")
	ask(rival,2,int(rival.arena.events.invite.id))
	if not await until(func(): return arena.active,4.): return fail("No match")
	if arena.queue_button.visible and arena.queued: return fail("Still queued in the match")
	await create_timer(1.5).timeout
	if game.combat.hud.get_node("Minimap").region!="arena" or absf(game.player.global_position.z)<19: return fail("Not in the court")
	if not client.peers.has(rival.self_id): return fail("Opponent missing")
	await shot("court")
	client.move_to(Vector3(0,0,-8))
	await create_timer(3.).timeout
	await shot("fight")
	rival._send(9)
	if not await until(func(): return not arena.active,5.): return fail("No return")
	await create_timer(1.5).timeout
	if game.player.global_position.distance_to(home)>.1 or arena.queued or arena.queue_button.visible: return fail("Return %s, home %s" % [game.player.global_position,home])
	await shot("home")
	print("QUEUE LIVE PASS ",go)
	client.set_physics_process(false)
	client.socket.close()
	root.get_node("GameAudio").music.stop()
	await create_timer(.3).timeout
	quit()
