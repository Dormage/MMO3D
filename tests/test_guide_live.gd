extends "res://tests/test_guild_live.gd"
## Run with tests/test_guide_live.py.

func bad(line: String) -> void:
	print("GUIDE FAIL ",line)
	quit(1)

func run() -> void:
	root.mode = Window.MODE_WINDOWED
	var game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	await create_timer(1.).timeout
	var host = game.player.network
	var state = root.get_node("RegionState")
	if not await register(host) or not await until(func(): return host.self_id!=0,10.): return bad("Login")
	var desert: bool = state.current_id()=="desert"
	var guide := 1502 if desert else 105
	var quest := "joining_the_world"+("_desert" if desert else "")
	var town = game.town_services
	if not await until(func(): return town.bodies.has(guide),10.): return bad("No guide in "+state.current_id())
	if not await until(func(): return town.bodies.has(107),5.): return bad("No blacksmith")
	var bag = state.inventory
	var client = town.menu.client
	if not await until(func(): return client.quest_data.get("states",{}).has(quest),10.): return bad("No quest "+str(client.quest_data.get("states")))
	await shot("guide_arrival")
	town.interact(guide)
	var dialog = town.quest_menu
	if not await until(func(): return dialog.visible,25.): return bad("Did not reach the guide")
	ok("walked to the guide")
	await shot("guide_dialogue")
	var gold: int = bag.snapshot.gold
	dialog.choose(0)
	if not await until(func(): return bag.snapshot.gold==gold+5000,5.): return bad("No reward "+str(bag.snapshot.gold))
	# The market of a new server is empty, so there is only a plain weapon.
	var got: Array = bag.snapshot.slots.values().map(func(item): return item.key)
	if got.size()!=1 or got[0] not in ["arming_sword","pickaxe","woodcutting_axe"]: return bad("Items "+str(got))
	ok("5000 gold and "+got[0])
	await shot("guide_done")
	dialog.cancel()
	var key := InputEventKey.new()
	key.physical_keycode = KEY_Q
	key.keycode = KEY_Q
	key.pressed = true
	Input.parse_input_event(key)
	await shot("guide_log")
	print("GUIDE PASS")
	quit()
