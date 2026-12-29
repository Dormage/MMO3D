extends "res://tests/test_online_arena_queue.gd"
## Run with tests/test_team_arena_live.py.
class Crew extends Probe:
	var log := []
	func receive(data):
		super(data)
		log.append(data)

func ok(line: String) -> void:
	print("OK ",line)

func shot(name: String) -> void:
	var out := OS.get_environment("OUT")
	if out:
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png(out+"/team_"+name+".png")

func join_game(game: Node) -> Node:
	var body = load("res://player.tscn").instantiate()
	body.preview_only = true
	body.collision_layer = 0
	game.add_child(body)
	var net := preload("res://scripts/movement_client.gd").new()
	game.add_child(net)
	net.start(body,server_url(),"town")
	net.arena = Crew.new()
	if not await register(net) or not await until(func(): return net.self_id!=0,10.):
		return null
	return net

func run() -> void:
	root.mode = Window.MODE_WINDOWED
	var game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	await create_timer(1.).timeout
	var host = game.player.network
	if not await register(host): return fail("Login")
	var town = game.town_services
	if not await until(func(): return town.approaches.has(118),10.): return fail("No arena manager")
	var crew := []
	var watch := OS.get_environment("WATCH")!=""
	for i in 6 if watch else 3:
		var net = await join_game(game)
		if not net: return fail("Login of player %d" % i)
		crew.append(net)
	var desk: Vector3 = town.approaches[118]
	for net in [host]+crew:
		net.move_to(desk)
	if not await until(func(): return town._near(118),20.): return fail("Desk unreachable")
	await create_timer(1.5).timeout
	if watch:
		await spectate(host,town,crew)
		return
	var mate = crew[0]
	host.social_request({"action":"invite","id":mate.self_id})
	await create_timer(.4).timeout
	mate.social_request({"action":"accept","id":host.self_id})
	if not await until(func(): return host.chat.social.party.size()==2,3.): return fail("No party")
	var arena = host.arena
	town._open(118)
	if not await until(func(): return arena.dialog.visible and not arena.crowds.is_empty(),3.): return fail("Desk menu")
	await create_timer(.3).timeout
	await shot("desk")
	var ids: Array = arena.dialog.options.map(func(row): return row.id)
	if ids.slice(0,5)!=["join","solo2","party2","solo3","party3"]: return fail("Menu %s" % [ids])
	arena.dialog.choose(ids.find("party2"))
	if not await until(func(): return arena.queued and arena.queue_party and arena.queue_size==2,3.): return fail("Party not queued")
	ok("a party queues together")
	for net in crew.slice(1):
		ask(net,9,2)
	if not await until(func(): return not arena.invite.is_empty(),4.): return fail("No popup")
	await create_timer(.9).timeout
	await shot("popup")
	arena.dialog.choose(0)
	for net in crew:
		ask(net,2,int(net.arena.events.invite.id))
	if not await until(func(): return arena.active,4.): return fail("No match")
	ok("everyone confirmed and the match began")
	if arena.mates().map(func(row): return row.id)!=[mate.self_id]: return fail("Team %s" % [arena.mates()])
	await create_timer(1.5).timeout
	await shot("countdown")
	await create_timer(2.).timeout
	var foes := crew.slice(1)
	for i in 2:
		foes[i].move_to(Vector3(i*2-1,0,3))
	host.move_to(Vector3(5,0,-3))
	mate.move_to(Vector3(0,0,-1))
	await create_timer(4.5).timeout
	if host.peers[mate.self_id].get_meta("hostile") or not host.peers[foes[0].self_id].get_meta("hostile"): return fail("Hostility")
	await shot("fight")
	# The mate dies and stays down. The match goes on without them.
	var body = host.peers[mate.self_id]
	var down := func():
		for net in foes: net.combat_intent(0,-mate.self_id)
		return body.get_meta("inspect_hp",1)<=0
	var end := Time.get_ticks_msec()+40000
	while not down.call():
		if Time.get_ticks_msec()>end: return fail("Mate still has %s" % body.get_meta("inspect_hp"))
		await create_timer(.3).timeout
	await create_timer(4.5).timeout
	if not arena.active or body.get_meta("inspect_hp")>0: return fail("A fallen player came back or the match ended")
	await shot("mate_down")
	ok("a fallen player stays down and the match goes on")
	foes[0]._send(9)
	await create_timer(1.).timeout
	if not arena.active: return fail("One player leaving ended the match")
	foes[1]._send(9)
	if not await until(func(): return not arena.active,5.): return fail("No return")
	if not arena.status.text.ends_with(" win"): return fail("Result "+arena.status.text)
	ok("result: names of both winners")
	await create_timer(1.).timeout
	if game.player.global_position.distance_to(desk)>4. or arena.queued: return fail("Not back at the desk")
	town._open(118)
	await until(func(): return arena.dialog.visible,3.)
	arena.dialog.choose(arena.dialog.options.map(func(row): return row.id).find("ranking"))
	await create_timer(.6).timeout
	arena.dialog.choose(0)
	if not await until(func(): return "1016" in arena.dialog.body.text,3.): return fail("Leaderboard "+arena.dialog.body.text)
	await shot("ladder")
	await finish(host)

func finish(host: Node) -> void:
	print("TEAM LIVE PASS")
	host.set_physics_process(false)
	host.socket.close()
	root.get_node("GameAudio").music.stop()
	await create_timer(.3).timeout
	quit()

## A party of three against three who queued alone, seen by a spectator.
func spectate(host: Node, town: Node, crew: Array) -> void:
	for net in crew.slice(1,3):
		crew[0].social_request({"action":"invite","id":net.self_id})
		await create_timer(.4).timeout
		net.social_request({"action":"accept","id":crew[0].self_id})
		await create_timer(.4).timeout
	ask(crew[0],9,13)
	for net in crew.slice(3):
		ask(net,9,3)
	if not await until(func(): return crew.all(func(net): return net.arena.events.has("invite")),5.): return fail("Not all six invited")
	for net in crew:
		ask(net,2,int(net.arena.events.invite.id))
	if not await until(func(): return crew.all(func(net): return net.arena.events.has("enter")),5.): return fail("No match")
	var sides: Array = crew[0].arena.events.enter.teams.map(func(team): return team.map(func(row): return int(row.id)))
	var party: Array = crew.slice(0,3).map(func(net): return net.self_id)
	for side in sides: side.sort()
	party.sort()
	if sides[0].size()!=3 or sides[1].size()!=3 or not party in sides: return fail("Teams %s party %s" % [sides,party])
	ok("a party of three meets three solo players")
	var arena = host.arena
	town._open(118)
	if not await until(func(): return arena.dialog.visible and arena.roster.matches.size()==1,3.): return fail("Match not listed")
	arena._choose(int(arena.roster.matches[0].id))
	if not await until(func(): return arena.active and arena.watching,4.): return fail("Not watching")
	await create_timer(3.).timeout
	for i in 6:
		crew[i].move_to(Vector3(i%3*3-3,0,-2 if i<3 else 2))
	await create_timer(5.).timeout
	if not "1500 HP" in arena.status.text: return fail("Team health "+arena.status.text)
	var view := root.get_visible_rect()
	for net in crew:
		var at: Vector3 = host.peers[net.self_id].global_position
		if not view.has_point(arena.camera.unproject_position(at)): return fail("A fighter is out of view")
	await shot("watch")
	for net in crew.slice(3):
		net._send(9)
	if not await until(func(): return not arena.active,5.): return fail("No return")
	ok("spectator saw everyone and came back")
	await finish(host)
