extends "res://tests/test_network_movement.gd"

func run() -> void:
	var game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	await create_timer(1).timeout
	var client = game.player.network
	if not await register(client):
		return fail("Registration failed")
	await create_timer(1).timeout
	var town = game.town_services
	var origin: Vector3 = game.player.global_position
	var bag = root.get_node("RegionState").inventory
	bag.drop(bag.item_intent("2"))
	await create_timer(.4).timeout
	if game.loot_view.markers.is_empty():
		return fail("Missing ground drop")
	var drop = game.loot_view.markers.values()[0]
	game.player.move_to(town.approaches[104])
	game.preview_interaction(town.approaches[104])
	for i in 180:
		await physics_frame
		if origin.distance_to(game.player.global_position)>4:
			break
	var loot_point = game.camera.unproject_position(drop.global_position+Vector3.UP*.45)
	if not game.player.walking_route() or not bag.nearby.is_empty() or game.combat.enemy_at(loot_point)!=drop:
		return fail("Expected distant drop during walk")
	for down in [true,false]:
		var event := InputEventMouseButton.new()
		event.position = loot_point
		event.global_position = loot_point
		event.button_index = MOUSE_BUTTON_LEFT
		event.pressed = down
		root.push_input(event,true)
	if not game._route_active or game._route_path[-1].distance_to(drop.global_position)>1:
		return fail("Loot click left stale route pins")
	for i in 300:
		await physics_frame
		if bag.ground.is_empty():
			break
	if not bag.ground.is_empty():
		return fail("Loot pickup failed")
	print("PASS automatic pickup")
	origin = game.player.global_position
	game.player.move_to(town.approaches[104])
	for i in 180:
		await physics_frame
		if origin.distance_to(game.player.global_position) > 1:
			break
	game.preview_interaction(town.approaches[104])
	var id := 105
	print("WALK ",game.player.global_position," guide ",town.bodies[id].global_position)
	if not game.player.is_path_active() or origin.distance_to(game.player.global_position)<.1 or town._near(id):
		return fail("Need active walk outside NPC reach")
	var point = town.labels[id].get_global_rect().get_center()
	if not town.labels[id].visible or town.pick(point)!=id:
		return fail("NPC label not visible")
	for down in [true,false]:
		var click := InputEventMouseButton.new()
		click.position = point
		click.global_position = point
		click.button_index = MOUSE_BUTTON_LEFT
		click.pressed = down
		root.push_input(click,true)
	if town.target!=id or game.player._nav_target!=town.approaches[id]:
		return fail("First click did not replace the walking destination")
	if not game._route_active or game._route_path[-1].distance_to(town.approaches[id])>1:
		return fail("NPC click left stale route pins")
	for i in 480:
		await physics_frame
		if town.quest_menu.visible or town.menu.visible:
			break
	if not town._near(id) or not (town.quest_menu.visible or town.menu.visible):
		return fail("No dialogue at NPC")
	print("NPC REDIRECT PASS ",game.player.global_position)
	client.socket.close()
	unload_current_scene()
	await create_timer(.25).timeout
	root.get_node("GameAudio").shutdown(0)
