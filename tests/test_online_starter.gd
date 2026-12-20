extends "res://tests/test_online_inventory.gd"
## Dedicated server with the shipped quest catalog and disposable accounts.
func run() -> void:
	var game: Node = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	if not await login(game,true):
		return fail("Registration failed")
	var town: Node = game.town_services
	var bag: Node = root.get_node("RegionState").inventory
	for i in 600:
		await physics_frame
		if town.bodies.has(1014) and not bag.quest_data.is_empty():
			break
	assert(town.bodies.has(1014))
	assert(town._quest_mark(105) == Color("ffcd37"))
	for id in town.bodies:
		if id != 105:
			assert(town._quest_mark(id).a == 0)
	town.target = 105
	game.player.move_to(town.approaches[105])
	for i in 300:
		await physics_frame
		if town.quest_menu.visible:
			break
	assert(town.quest_menu.current.stage == "turnin")
	town.quest_menu.choose(0)
	for i in 180:
		await physics_frame
		if town.quest_menu.current.stage == "done":
			break
	assert(bag.snapshot.gold == 10 and town.quest_menu.body.text.contains("Jernej"))
	town.quest_menu.cancel()
	assert(town._quest_mark(1009) == Color("67ef79"))
	town._open(105)
	town.quest_menu.choose(0)
	if town.quest_menu.current.stage == "offer":
		town.quest_menu.choose(0)
	await create_timer(.5).timeout
	assert(town._quest_mark(103) == Color("54b8ff"))
	town.quest_menu.cancel()
	for id in [103,1014]:
		assert(game.player.move_to(town.approaches[id]))
		for i in 600:
			await physics_frame
			if town._near(id) and not game.player.is_path_active():
				break
		print("REACH ",id,game.player.global_position,town.approaches[id],town.bodies[id].global_position)
		assert(town._near(id))
		town._open(id)
		await create_timer(.35).timeout
		if id == 103:
			assert(town._quest_mark(id) == Color("ffcd37"))
			town.quest_menu.cancel()
			town._open(id)
			town.quest_menu.choose(0)
			await create_timer(.4).timeout
			assert(bag.snapshot.gold == 15)
			town.quest_menu.cancel()
		else:
			assert(town.menu.visible and town.menu.heading.text.contains("Blaž"))
	print("STARTER_OK gold=",bag.snapshot.gold)
	root.get_node("GameAudio").shutdown()
