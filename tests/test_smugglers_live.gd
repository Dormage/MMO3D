extends "res://tests/test_guild_live.gd"
## Run with tests/test_smugglers_live.py.
const Goods := preload("res://scripts/town_goods.gd")

func bad(line: String) -> void:
	print("SMUGGLERS FAIL ",line)
	quit(1)

func run() -> void:
	root.mode = Window.MODE_WINDOWED
	var game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	await create_timer(1.).timeout
	var host = game.player.network
	var bag = root.get_node("RegionState").inventory
	if not await register(host) or not await until(func(): return host.self_id!=0,10.): return bad("Login")
	var town = game.town_services
	if not await until(func(): return town.bodies.has(1500),10.): return bad("No Tobin")
	print("GOLD ",host.self_id," 200")
	print("GIVE ",host.self_id," white_powder 5")
	var count := func(key: String): return Goods.count(bag.snapshot.slots,key)
	if not await until(func(): return count.call("white_powder")==5 and bag.snapshot.gold>=200,10.): return bad("No goods "+str(bag.snapshot))
	var gold: int = bag.snapshot.gold
	town.interact(1500)
	if not await until(func(): return town.menu.visible,25.): return bad("Did not reach Tobin")
	ok("walked to Tobin")
	await shot("dialogue")
	var panel = town.smuggler
	town.menu.choose(0)
	if not panel.visible or panel.selling: return bad("No window")
	panel._set_amount(7)
	await shot("buy")
	panel.action.pressed.emit()
	if not await until(func(): return count.call("green_spice")==7 and bag.snapshot.gold==gold-70,5.): return bad("Not bought "+panel.status.text)
	ok("bought 7 for 70")
	panel.cancel()
	town._open(1500)
	town.menu.choose(1)
	if panel.amount!=5: return bad("Amount")
	await shot("sell")
	panel.action.pressed.emit()
	if not await until(func(): return count.call("white_powder")==0 and bag.snapshot.gold==gold+30,5.): return bad("Not sold "+panel.status.text)
	ok("sold 5 for 100")
	await create_timer(.3).timeout
	var slot: String = bag.snapshot.slots.keys().filter(func(id): return bag.snapshot.slots[id].key=="green_spice")[0]
	for node in root.find_children("*","",true,false):
		if node.get_script() and node.get_script().resource_path=="res://scripts/item_inspector.gd":
			node.set_process(false)
			for i in 90:
				node._track(panel.cells[slot],bag.snapshot.slots[slot])
				await process_frame
	await shot("card")
	print("SMUGGLERS PASS")
	quit()
