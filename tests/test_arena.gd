extends "res://tests/test_network_movement.gd"
class Probe:
	var watching := false
	var events := {}
	func receive(data):
		events[data.type] = data
var game
func peer():
	var other = load("res://player.tscn").instantiate()
	other.preview_only = true
	other.collision_layer = 0
	game.add_child(other)
	var net := preload("res://scripts/movement_client.gd").new()
	game.add_child(net)
	net.start(other,server_url(),"town")
	net.arena = Probe.new()
	if not await register(net):
		return null
	await create_timer(.6).timeout
	return net

func request(net,op,id):
	var packet := StreamPeerBuffer.new()
	packet.big_endian = true
	packet.put_u8(op)
	packet.put_32(id)
	net._send(0x0602,packet.data_array)

func run() -> void:
	game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	await create_timer(1.).timeout
	var client = game.player.network
	if not await register(client):
		return fail("Login")
	await create_timer(.7).timeout
	var a = await peer()
	var b = await peer()
	var arena = client.arena
	var town = game.town_services
	var desk = town.bodies[118]
	var point = desk.global_position+desk.global_basis.z*1.72
	for net in [client,a,b]:
		net.move_to(point)
	await create_timer(1.6).timeout
	if not town._near(118):
		return fail("Desk unreachable "+str(game.player.global_position))
	var minimap = game.combat.hud.get_node("Minimap")
	var authoritative: Vector3 = client.frames.back().points[client.self_id]
	if minimap.region!="town" or not minimap.terrain or not minimap.visible or minimap.origin!=Vector2(authoritative.x,authoritative.z):
		return fail("Town minimap or server coordinates")
	var home = game.player.global_position
	town._open(118)
	await create_timer(.4).timeout
	if not arena.dialog.visible or arena.picker.item_count!=2:
		return fail("Roster missing")
	arena.dialog.choose(0)
	await create_timer(.4).timeout
	if not a.arena.events.has("invite"):
		return fail("Missing prompt")
	request(a,3,a.arena.events.invite.id)
	await create_timer(.3).timeout
	request(a,1,client.self_id)
	await create_timer(.4).timeout
	if not arena.invite:
		return fail("No return invite")
	arena.dialog.choose(0)
	await create_timer(.65).timeout
	if minimap.region!="arena" or not minimap.terrain or not arena.active or arena.watching or abs(game.player.global_position.z)<19 or game.map.visible:
		return fail("Court transition")
	print("COUNTDOWN ",arena.status.text)
	await create_timer(3).timeout
	client.move_to(Vector3(0,0,0))
	await create_timer(1.).timeout
	if not client.moving:
		return fail("Movement locked")
	a._send(9)
	await create_timer(1.9).timeout
	if arena.active or game.player.global_position.distance_to(home)>.05:
		return fail("Return "+str(game.player.global_position))
	var c = await peer()
	var d = await peer()
	var e = await peer()
	d.move_to(point)
	await create_timer(1.7).timeout
	request(b,1,c.self_id)
	request(d,1,e.self_id)
	await create_timer(.45).timeout
	request(c,2,c.arena.events.invite.id)
	request(e,2,e.arena.events.invite.id)
	await create_timer(.45).timeout
	town._open(118)
	await create_timer(.45).timeout
	arena.dialog.choose(1)
	arena.dialog.choose(0)
	await create_timer(.8).timeout
	if minimap.visible or not arena.watching or game.player.visible or not arena.camera.current or client.peers.size()!=2:
		return fail("Spectate")
	await create_timer(2.5).timeout
	b.move_to(Vector3(-.25,0,.25))
	c.move_to(Vector3(.75,0,.25))
	await create_timer(7.).timeout
	# Bind independent playback controllers to the two secondary WebSocket clients.
	var views := {}
	for net in [b,c]:
		net.combat_frames.clear()
		views[net] = load("res://tests/arena_fighter_view.gd").new()
		game.player = net.player
		game.add_child(views[net])
		game.player = client.player
	b.combat_intent(0,-c.self_id)
	c.combat_intent(0,-b.self_id)
	var seen := {}
	var animated := {}
	var impacts := {}
	var used := false
	for i in 240:
		await physics_frame
		if i == 42:
			b.combat_intent(1)
		var frame = game.combat.last_frame
		if not frame.events or seen.has(frame.tick):
			continue
		seen[frame.tick] = frame
		for ev in frame.events:
			if ev[0] == "cast" and client.peers[ev[1]]._attacking:
				animated[ev[1]] = true
				used = used or ev[3].begins_with("rend")
			if ev[0] == "duel_hit" and ev[4]>0 and not game.combat.hud.numbers.is_empty():
				impacts[ev[2]] = true
	if animated.size()!=2 or impacts.size()!=2 or not used:
		for frame in seen.values():
			print(frame.events)
		return fail("Spectator combat playback "+str([animated,impacts,used]))
	await create_timer(.25).timeout
	for net in [b,c]:
		if views[net].swings.size()!=2 or views[net].hits.size()!=2:
			return fail("Missing local or remote fighter playback")
	for tick in seen:
		for net in [b,c]:
			var snapshot = views[net].captured.get(tick)
			if not snapshot or snapshot.events!=seen[tick].events:
				return fail("Event mismatch "+str(tick))
			for id in [str(b.self_id),str(c.self_id)]:
				if snapshot.heroes[id]!=seen[tick].heroes[id]:
					return fail("Fighter state mismatch "+id)
	for net in [d,e]:
		if net.peers.size()!=1 or net.combat_frames.any(func(f): return not f.events.is_empty() or f.heroes.has(str(b.self_id))):
			return fail("Cross-match leakage")
	print("Matched fighter and observer frames ",seen.size())
	var click := InputEventMouseButton.new()
	click.position = arena.leave.get_global_rect().get_center()
	if not root.get_visible_rect().has_point(click.position):
		return fail("Spectator exit off screen")
	click.button_index = MOUSE_BUTTON_LEFT
	click.pressed = true
	root.push_input(click,true)
	click.pressed = false
	root.push_input(click,true)
	await create_timer(.6).timeout
	if minimap.region!="town" or not minimap.visible or arena.active or not game.player.visible or game.player.global_position.distance_to(home)>.05:
		return fail("Leave")
	print("ARENA LIVE PASS")
	for net in [client,b,c,d,e]:
		net.set_physics_process(false)
		net.socket.close()
	root.get_node("GameAudio").music.stop()
	await create_timer(.4).timeout
	unload_current_scene()
	await process_frame
	quit()
