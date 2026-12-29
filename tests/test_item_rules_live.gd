extends "res://tests/test_guild_live.gd"
## Run with tests/test_item_rules_live.py.
func bad(line: String) -> void:
	print("RULES FAIL ",line)
	quit(1)

func run() -> void:
	root.mode = Window.MODE_WINDOWED
	var game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	await create_timer(1.).timeout
	var host = game.player.network
	var bag = root.get_node("RegionState").inventory
	bag.catalog.rules = {}
	if not await register(host) or not await until(func(): return host.self_id!=0,10.): return bad("Login")
	if not await until(func(): return bag.catalog.forbids("relic_kharoz","no_destroy"),5.): return bad("No rules from the server")
	if bag.catalog.forbids("relic_kharoz","no_trade") or not bag.catalog.forbids("relic_kharoz","no_sell") or bag.catalog.auctionable("venom_extractor"): return bad("Wrong rules")
	ok("rules arrived")
	print("GIVE ",host.self_id)
	var wings := func(): return bag.snapshot.slots.keys().filter(func(slot): return bag.snapshot.slots[slot].key=="relic_kharoz")
	if not await until(func(): return wings.call().size()==1,8.): return bad("No wings")
	var slot: String = wings.call()[0]
	var said := []
	bag.feedback.connect(func(text): said.append(text))
	var before: int = bag.snapshot.rev
	bag.drop(bag.item_intent(slot))
	if not await until(func(): return said.any(func(text): return "cannot be destroyed" in text),4.): return bad("Drop not refused "+str(said))
	if bag.snapshot.rev!=before or wings.call().size()!=1: return bad("Wings gone")
	ok("server refuses the drop")
	await key(KEY_I)
	var panel = game.find_child("*",true,false)
	for node in root.find_children("*","",true,false):
		if node.get_script() and node.get_script().resource_path=="res://scripts/inventory_panel.gd": panel = node
	await create_timer(.5).timeout
	var cell: Control = panel.cells[slot]
	# The real mouse may be anywhere, so show the card without hovering.
	for node in root.find_children("*","",true,false):
		if node.get_script() and node.get_script().resource_path=="res://scripts/item_inspector.gd":
			node.set_process(false)
			for i in 90:
				node._track(cell,bag.snapshot.slots[slot])
				await process_frame
	await shot("inspect")
	print("EDIT")
	if not await until(func(): return bag.catalog.forbids("relic_kharoz","no_trade"),6.): return bad("Panel edit did not arrive")
	if not bag.catalog.forbids("relic_kharoz","no_destroy") or bag.catalog.auctionable("relic_kharoz"): return bad("Wrong edit")
	ok("panel edit arrives while playing")
	print("RULES PASS")
	quit()
