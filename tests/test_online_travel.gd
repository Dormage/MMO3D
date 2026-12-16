extends "res://tests/test_online_inventory.gd"
const Goods := preload("res://scripts/town_goods.gd")
var registry: Node
var hero: int
func _ready_at(id: String) -> bool:
	for i in 1600:
		await physics_frame
		if current_scene and current_scene._region_switch_ready() and registry.current_id() == id and current_scene.player.network.self_id == hero and current_scene.town_services.bodies.has(Goods.PORTAL) and registry.inventory.snapshot.rev >= 1:
			return true
	push_error("Region not ready: "+id)
	return false

func _visit(destination: String) -> bool:
	for i in 3:
		await process_frame
	var game = current_scene
	var town = game.town_services
	var gate = town.bodies[Goods.PORTAL]
	print("TRAVEL from=",registry.current_id()," spawn=",game.player.global_position," gate=",gate.global_position)
	var input := InputEventMouseButton.new()
	input.position = town.labels[Goods.PORTAL].get_global_rect().get_center()
	input.button_index = MOUSE_BUTTON_LEFT
	input.pressed = true
	if not town.handle(input):
		push_error("Could not select gate")
		return false
	for i in 300:
		await physics_frame
		if town.menu.visible:
			break
	if not town.menu.visible or town.menu.station != Goods.PORTAL:
		push_error("Gate unreachable from "+str(game.player.global_position))
		return false
	for i in town.menu.options.size():
		if town.menu.options[i].id == "travel/"+destination:
			town.menu.choose(i)
			if not await _ready_at(destination):
				return false
			if registry.inventory.snapshot.rev != 1:
				push_error("Travel changed the character snapshot")
				return false
			var expected: int = {"wetlands":61, "island":45, "graveyard":38, "desert":41, "ruins2":47, "pines":3}.get(destination, 0)
			var stream = current_scene.player.network.monsters
			for wait_frame in 180:
				if stream.actors.size() == expected:
					break
				await physics_frame
			if stream.actors.size() != expected:
				push_error("Wrong population in %s, got %d" % [destination, stream.actors.size()])
				return false
			print("ARRIVED ",destination," monsters=",expected)
			return true
	push_error("Missing route "+destination)
	return false

func run() -> void:
	registry = root.get_node("RegionState")
	var game: Node = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	if not await login(game,true):
		return fail("Registration failed")
	hero = game.player.network.self_id
	var bag: Node = registry.inventory
	bag.equip(bag.item_intent("0"))
	if await bag.remote.completed != "":
		return fail("Equip failed")
	if not game.player.network.travel("town","island"):
		return fail("Request failed")
	for i in 200:
		await physics_frame
		if game.player.network.travel_sequence == -1:
			break
	if current_scene != game or game.player.network.travel_sequence != -1:
		return fail("Expected distance rejection")
	for destination in ["wetlands","island","graveyard","desert","ruins2","pines"]:
		if not await _visit(destination):
			return fail(destination)
		if destination == "wetlands":
			var gate: Vector3 = registry.portal_position
			# Simulate a fresh launch with the default town scene.
			registry.select_by_id("town")
			current_scene.player.network.logout()
			await scene_changed
			var client: Node = current_scene.player.network
			for i in 900:
				if client.connected and current_scene.links_ready:
					break
				await physics_frame
			client.lobby.user.text = username
			client.lobby.password.text = password
			client.lobby.submit(false)
			for i in 300:
				if not client.busy:
					break
				await physics_frame
			if client.lobby.heroes.is_empty():
				return fail("Missing saved character")
			client.lobby.enter(0)
			if not await _ready_at(destination) or registry.portal_position != gate:
				return fail("Reconnect failed")
		if not await _visit("town"):
			return fail("Return from "+destination)
	print("Online travel passed")
	quit()
