extends SceneTree
## Run once per city with -- --offline --temporary-bag --region=town or --region=desert.
const Goods := preload("res://scripts/town_goods.gd")

func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	var game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	var region: String = root.get_node("RegionState").current_id()
	var id := 1500 if region == "town" else 1501
	var key := "tobin" if region == "town" else "qadir"
	var sells := "green_spice" if region == "town" else "white_powder"
	var buys := "white_powder" if region == "town" else "green_spice"
	for frame in 300:
		await physics_frame
		if game.links_ready and game.town_services and game.town_services.bodies.has(id):
			break
	var town = game.town_services
	var client = town.menu.client
	var panel = town.smuggler
	game.debug_teleport(town.bodies[id].global_position+Vector3(0,0,1.6))
	for frame in 4:
		await physics_frame
	client.local.state.slots.clear()
	client.local.state.gold = 95
	client.local.state.rev += 1
	client.receive_snapshot(client.local.state)

	# The dialogue offers both ways of trading.
	town._open(id)
	assert(town.menu.visible and town.menu.options.size() == 3)
	town.menu.choose(0)
	assert(panel.visible and not town.menu.visible and not panel.selling)
	assert(panel.cells.goods.item.key == sells and panel.cells.goods.art.texture)
	panel.steps.max.pressed.emit()
	assert(panel.amount == 9)
	panel.field.text = "4"
	panel.field.text_changed.emit("4")
	assert(panel.amount == 4 and panel.action.text == "Buy 4 for 40 gold")
	panel.action.pressed.emit()
	assert(client.snapshot.gold == 55 and Goods.count(client.snapshot.slots,sells) == 4)
	panel.field.text = "800"
	panel.field.text_changed.emit("800")
	assert(panel.amount == 5 and panel.field.text == "5")
	# He does not buy his own goods back.
	panel.activate("0")
	assert(client.snapshot.gold == 55)
	panel.cancel()

	town._open(id)
	town.menu.choose(1)
	assert(panel.visible and panel.selling and panel.action.disabled)
	assert(panel.cells.goods.item.key == buys)
	for i in 6:
		client.local._store(client.local.state.slots,client.local._mint(client.local.state,buys,1))
	client.local.state.rev += 1
	client.receive_snapshot(client.local.state)
	panel.steps.max.pressed.emit()
	assert(panel.amount == 6)
	panel.steps[-1].pressed.emit()
	panel.action.pressed.emit()
	assert(client.snapshot.gold == 155 and Goods.count(client.snapshot.slots,buys) == 1)
	for slot in client.snapshot.slots:
		if client.snapshot.slots[slot].key == buys:
			panel.activate(slot)
			break
	assert(client.snapshot.gold == 175 and Goods.count(client.snapshot.slots,buys) == 0)
	assert(Goods.count(client.snapshot.slots,sells) == 4 and panel.action.disabled)
	panel.cancel()
	# Nobody else takes them, and the bank does not either.
	for intent in [{"action":"sell","station":Goods.SMITH,"shop":Goods.SHOP_ID},{"action":"bank_item","bank":Goods.BANK_ID,"from":0,"to":1}]:
		assert(client.trade(client.item_intent("0").merged(intent)) != "")
	print("SMUGGLER OK ",key)
	for audio in root.find_children("*","AudioStreamPlayer",true,false):
		audio.stop()
	unload_current_scene()
	for frame in 70:
		await process_frame
		OS.delay_msec(4)
	quit()
