extends "res://tests/test_online_inventory.gd"
## Run two clients on the same isolated server, one with --rounds.
## Use -Dmmo.quests=../tests/fixtures/greenmarch_quests.json on that server.
const STOPS := {1010:"thommy",1011:"stefan",1008:"grip",1009:"jernej",1012:"woodcutter_skinny",1013:"woodcutter_fat"}
const QUEST := "greenmarch_rounds"
var game: Node
var client: Node
var town: Node
var bag: Node
var partner: int
var rounds := OS.get_cmdline_user_args().has("--rounds")

func fail(reason: String) -> void:
	push_error(reason)
	root.get_node("GameAudio").shutdown(1)

func run() -> void:
	game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	if not await login(game,true):
		return fail("Registration failed")
	client = game.player.network
	town = game.town_services
	bag = root.get_node("RegionState").inventory
	for i in 1800:
		await physics_frame
		if client.peers.size()==1 and town.bodies.has(1013) and not bag.quest_data.is_empty():
			break
	if client.peers.size()!=1 or bag.quest_definition(QUEST).is_empty():
		return fail("Need two players and the test quest catalog")
	partner = client.peers.keys()[0]
	var gold: int = bag.snapshot.gold
	print("JOINED ",client.self_id," peer=",partner," rounds=",rounds)
	for id in STOPS:
		if not town.bodies.has(id) or town.bodies[id].get_meta("person")!=STOPS[id]:
			return fail("Missing or incorrect NPC "+str(id))
	if rounds:
		if not await visit(105):
			return fail("Could not accept the test quest")
		# The first talk objective must not count from the city center.
		bag.open_quest_npc(1010)
		for i in 180:
			await physics_frame
			if not bag.quest_data.get("message","").is_empty():
				break
		if bag.quest_data.get("message","")!="Move closer to that NPC." or completed(1010):
			return fail("Out-of-range talk check failed")
	for id in STOPS:
		if not await visit(id):
			return fail("Visit failed for %d at %s, target %d, status %s, notice %s"%[
				id,game.player.global_position,town.target,client.status.text,bag.quest_data.get("message","")])
	if bag.snapshot.gold!=gold+(7 if rounds else 0) or (not rounds and not bag.quest_state(QUEST).is_empty()):
		return fail("Quest reward or progress crossed sessions")
	print("GREENMARCH_OK player=",client.self_id," stops=",STOPS.size()," rounds=",rounds," gold=",bag.snapshot.gold-gold)
	root.get_node("GameAudio").shutdown()

func completed(id: int) -> bool:
	return bag.quest_state(QUEST).get("objectives",{}).get("visit"+str(id),{}).get("complete",false)

func visit(id: int) -> bool:
	var goal: Vector3 = town.approaches[id]
	var body: Node3D = town.bodies[id]
	var dialog: Control = town.quest_menu if rounds else town.menu
	print("WALK ",id," to ",goal)
	if game.player.global_position.distance_to(goal)>6:
		if not game.player.move_to(goal):
			return false
		var deadline := Time.get_ticks_msec()+110000
		while game.player.global_position.distance_to(goal)>6:
			await physics_frame
			if Time.get_ticks_msec()>deadline or not game.player.is_path_active():
				return false
	# First click selects the NPC, second click approaches and opens dialogue.
	await process_frame
	await process_frame
	var tag: Label = town.labels[id]
	if not tag.visible:
		return false
	var click := InputEventMouseButton.new()
	click.button_index = MOUSE_BUTTON_LEFT
	click.pressed = true
	for i in 2:
		click.position = tag.get_global_rect().get_center()
		if town.pick(click.position)!=id or not town.handle(click):
			return false
		if town.target==id or dialog.visible:
			break
		await physics_frame
	for i in 360:
		await physics_frame
		if dialog.visible:
			break
	print("ARRIVE ",id," dialog=", dialog.visible," heading=",dialog.heading.text," pos=",game.player.global_position," near=",town._near(id)," note=",bag.quest_data.get("message",""))
	if not dialog.visible or not town._near(id) or dialog.heading.text!=town._caption(id) or dialog.body.text.is_empty():
		return false
	if rounds:
		var step := "offer" if id==105 else ("turnin" if id==1013 else "objective")
		if dialog.npc!=id or dialog.current.get("stage")!=step:
			return false
		if step!="objective":
			dialog.choose(0)
		for i in 180:
			await physics_frame
			if step=="objective" and completed(id):
				break
			if step!="objective" and not dialog.busy:
				break
		if step=="objective" and not completed(id):
			return false
		if step!="objective" and dialog.current.get("stage")!=("progress" if id==105 else "done"):
			return false
	else:
		if dialog.station!=id or dialog.body.text!=town.roster[STOPS[id]].line or dialog.options[0].id!="leave":
			return false
	dialog.cancel()
	if id==105:
		return true
	# Wait at the post until the other client has also arrived.
	for i in 1200:
		await physics_frame
		if not client.peers.has(partner):
			return false
		var peer: Node3D = client.peers[partner]
		if peer.global_position.distance_to(body.global_position)<2.6 and not game.player.is_path_active():
			print("TALK ",id," ",town._caption(id)," peer=",peer.global_position," self=",game.player.global_position)
			await create_timer(.65).timeout
			return true
	return false
