extends SceneTree
## Run graphical Godot --fixed-fps 60 --script tests/test_town_services.gd -- --temporary-bag
const Goods := preload("res://scripts/town_goods.gd")
var game
var town
var menu
var failures := 0

func _initialize() -> void:
	_run.call_deferred()

func check(ok: bool, label: String) -> void:
	if not ok:
		failures += 1
		push_error(label)

func choose(id: String) -> void:
	for i in menu.options.size():
		if menu.options[i].id == id:
			menu.choose(i)
			return
	check(false,"Missing option "+id)

func _pointer(pos: Vector2, button: MouseButton, down: bool) -> void:
	var event := InputEventMouseButton.new()
	event.position = pos
	event.global_position = pos
	event.button_index = button
	event.pressed = down
	event.button_mask = MOUSE_BUTTON_MASK_LEFT if down and button == MOUSE_BUTTON_LEFT else 0
	root.push_input(event,true)
	await process_frame

func _move(pos: Vector2, mask: int) -> void:
	var event := InputEventMouseMotion.new()
	event.position = pos
	event.global_position = pos
	event.relative = Vector2(45,0)
	event.button_mask = mask
	root.push_input(event,true)
	await process_frame

func _drag(a: Vector2, b: Vector2) -> void:
	await _move(a,0)
	await _pointer(a,MOUSE_BUTTON_LEFT,true)
	await _move(a+Vector2(23,0),MOUSE_BUTTON_MASK_LEFT)
	await _move(b,MOUSE_BUTTON_MASK_LEFT)
	await _pointer(b,MOUSE_BUTTON_LEFT,false)

func visit(id: int, via_label: bool) -> bool:
	# Counters now occupy different districts. Approach the storefront until
	# it is in view, then exercise the actual click and walk-to interaction.
	var body: StaticBody3D = town.bodies[id]
	var panel: Control = town.bank if id == Goods.BANKER else (town.auction if id == Goods.AUCTIONEER else menu)
	if game.player.global_position.distance_to(body.global_position)>7:
		# Start in the lane, clear of the smelter directly opposite the bench.
		var offset: Vector3 = Vector3(1.95,0,2.85) if id == Goods.BENCH else body.global_basis.z*4.25
		var start: Vector3 = game.nav.closest(body.global_position + offset)
		game.debug_teleport(start)
		for i in 6:
			await physics_frame
	for i in 3:
		await process_frame
	var point: Vector2 = game.camera.unproject_position(town.bodies[id].global_position+Vector3.UP*.8)
	if via_label:
		point = town.labels[id].get_global_rect().get_center()
	await _pointer(point,MOUSE_BUTTON_LEFT,true)
	await _pointer(point,MOUSE_BUTTON_LEFT,false)
	check(game.combat.selection()==town.bodies[id] and not menu.visible,"First click selects service")
	for down in [true,false]:
		var click := InputEventMouseButton.new()
		click.position = point
		click.global_position = point
		click.button_index = MOUSE_BUTTON_LEFT
		click.pressed = down
		root.push_input(click,true)
		await process_frame
	for i in 210:
		if panel.visible:
			break
		await physics_frame
	var ok: bool = panel.visible and (panel != menu or menu.station == id) and town._near(id)
	check(ok,"Walk to %d at %s from %s" % [id,point,game.player.global_position])
	return ok

func _run() -> void:
	var settings := root.get_node("Controls")
	var original_positions: Dictionary = settings.window_positions.duplicate()
	settings.window_positions.clear()
	if not OS.get_cmdline_user_args().has("--temporary-bag"):
		quit(1)
		return
	root.mode = Window.MODE_WINDOWED
	root.size = Vector2i(1280,720)
	root.content_scale_size = root.size
	game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	for j in 240:
		await physics_frame
		if game.equipment_panel:
			break
	town = game.town_services
	check(game.map.find_child("Townsfolk",true,false)==null,"No retired crowd")
	check(town.bodies.keys().filter(func(id): return id < 1000).size()==18,"Eight NPCs, crafting bench, nine refining stations")
	for role in town.bodies:
		if role!=Goods.BENCH and role<Goods.MILL:
			check(not town.bodies[role].find_children("*","AnimationPlayer",true,false).is_empty(),"NPC rig "+str(role))
	menu = town.menu
	var client = menu.client
	for id in town.bodies:
		if id >= 1000:
			continue
		var pos: Vector3 = town.bodies[id].global_position
		check(pos.distance_to(game.nav.closest(pos)) > .45,"Walk mesh avoids furniture")
	if OS.get_cmdline_user_args().has("--smith-only"):
		await _smith(client)
	elif OS.get_cmdline_user_args().has("--quests-only"):
		await _quests(client)
	elif OS.get_cmdline_user_args().has("--auction-only"):
		await _auction(client)
	else:
		await _services(client)
	for audio in root.find_children("*","AudioStreamPlayer",true,false):
		audio.stop()
	game.queue_free()
	var until := Time.get_ticks_msec()+250
	while Time.get_ticks_msec()<until:
		await process_frame
		OS.delay_msec(5)
	print("TOWN_SERVICES failures=",failures)
	settings.window_positions = original_positions
	settings.save()
	quit(1 if failures else 0)

func _click(control: Control) -> void:
	await process_frame
	var point := control.get_global_rect().get_center()
	await _move(point,0)
	await _pointer(point,MOUSE_BUTTON_LEFT,true)
	await _pointer(point,MOUSE_BUTTON_LEFT,false)

func _auction(client: Node) -> void:
	if await visit(Goods.AUCTIONEER,false):
		var ah = town.auction
		await process_frame
		check(ah.visible and ah.public_rows.get_child_count() > 5,"Auction listings opened")
		await _click(ah.public_rows.get_child(0).get_child(-1))
		ah.qty.text = "2"
		ah._summary()
		await _click(ah.submit)
		for i in 5: await process_frame
		await _click(ah.confirm.stack.get_child(-1))
		check(client.snapshot.gold == 14 and client.snapshot.slots["18"].count == 2,"Fill buyer")
		ah._fill(2)
		ah._ask()
		ah.confirm.choose(1)
		check(client.snapshot.gold == 10 and client.snapshot.slots["17"].count == 10,"Buy a guard")
		ah._new(true)
		await process_frame
		var icon = ah.public_rows.get_child(0).get_child(1)
		await _move(icon.get_global_rect().get_center(),0)
		# The tooltip delay uses wall time, independent of fixed simulation FPS.
		var inspector = root.get_node("ItemInspector")
		var timeout := Time.get_ticks_msec()+1500
		while not inspector.panel.visible and Time.get_ticks_msec()<timeout:
			await process_frame
		check(inspector.panel.visible and inspector.item.get("key")=="round_shield","Inspect auction bag")
		await _drag(icon.get_global_rect().get_center(),ah.item_button.get_global_rect().get_center())
		check(ah.draft.get("key") == "round_shield","Drag from auction bag")
		ah.price.text = "26"
		ah._summary()
		ah._ask()
		ah.confirm.choose(1)
		check(not client.snapshot.slots.has("0"),"Create sale")
		ah._new(false)
		ah.search.text = "straight guard"
		ah._browse()
		await _click(ah.public_rows.get_child(0).get_child(-1))
		ah.price.text = "2"
		ah.qty.text = "3"
		ah._summary()
		ah._ask()
		ah.confirm.choose(1)
		await _click(ah.tabs[3])
		ah._reset()
		check(client.snapshot.gold == 4 and ah.own_rows.get_child_count() == 2,"Create bid")
		for i in 2:
			ah.own_rows.get_child(0).get_child(-1).pressed.emit()
			ah.confirm.choose(1)
		check(client.snapshot.gold == 10 and client.snapshot.slots.has("0"),"Cancel sale and bid")
		ah.cancel()
		if await visit(Goods.AUCTIONEER,true):
			await _click(ah.tabs[1])
			check(ah.page == 1 and ah.visible,"Submit opens bag selector")
			ah.cancel()

func _services(client: Node) -> void:
	if await visit(Goods.MARKET,false):
		choose("sell")
		choose("18")
		choose("cancel")
		check(client.snapshot.gold == 0,"Cancelled sale")
		choose("18")
		choose("accept")
		check(client.snapshot.gold == 4 and client.snapshot.slots["18"].count == 3,"Sell one fang")
		choose("back")
		choose("buy")
		choose("guard")
		choose("accept")
		check(client.snapshot.gold == 0 and client.snapshot.slots["17"].count == 10,"Buy one guard")
		choose("back")
		choose("sell")
		choose("16")
		choose("accept")
		menu.cancel()
		var key := InputEventKey.new()
		key.keycode = KEY_E
		key.pressed = true
		root.push_input(key,true)
		check(menu.visible,"E to reopen")
		menu.cancel()
	if await visit(Goods.BENCH,true):
		var serial: int = client.snapshot.serial
		var inputs: Dictionary = client.local.state.duplicate(true)
		for material in Goods.RECIPES.leather_boots_t2.cost:
			client.local._store(inputs.slots,client.local._mint(inputs,material,2,6))
		check(client.local._commit(inputs) == "","Supply boots recipe")
		client.receive_snapshot(client.local.state)
		choose("craft")
		var bench = town.bench
		bench.tier.select(2)
		bench.tier.item_selected.emit(2)
		bench.search.text = client.catalog.row(Goods.RECIPES.leather_boots_t2).name
		bench.search.text_changed.emit(bench.search.text)
		check(bench.visible and bench.selected=="leather_boots_t2","Filter boots on the crafting bench")
		await _click(bench.action)
		var crafted: bool = client.snapshot.slots.values().any(func(item):
			return item.key == "leather_boots" and item.tier == 2 and item.uid > serial)
		check(Goods.count(client.snapshot.slots,"knowledge_fragment") == 0 and crafted,"Craft boots")
		await _click(bench.close)
		check(not bench.visible,"Close the crafting window")
		town.interact(Goods.BENCH)
		check(menu.visible and menu.station == Goods.BENCH,"Reopen the same station for refining")
		choose("refine")
		choose("spine")
		choose("accept")
		check(Goods.count(client.snapshot.slots,"longblade_spine") == 1,"Refine")
		menu.cancel()
	if await visit(Goods.BANKER,false):
		var bank = town.bank
		await process_frame
		check(bank.visible and bank.cells.size() == Goods.BANK_CAPACITY+client.catalog.CAPACITY,"Bank and bag opened")
		var title: Vector2 = bank.heading.get_global_rect().get_center()
		var initial: Vector2 = bank.window.position
		await _drag(title,title+Vector2(70,0))
		check(bank.window.position.x == initial.x+70,"Move bank before transferring items")
		var a: Vector2 = bank.cells["0"].get_global_rect().get_center()
		var b: Vector2 = bank.cells["v0"].get_global_rect().get_center()
		var c: Vector2 = bank.cells["v44"].get_global_rect().get_center()
		var uid: int = client.snapshot.slots["0"].uid
		await _drag(a,b)
		check(client.snapshot.vault.get("0",{}).get("uid") == uid,"Deposit by dragging")
		await _drag(b,c)
		check(client.snapshot.vault.get("44",{}).get("uid") == uid,"Rearrange vault")
		await _pointer(c,MOUSE_BUTTON_RIGHT,true)
		await _pointer(c,MOUSE_BUTTON_RIGHT,false)
		check(client.snapshot.slots.get("0",{}).get("uid") == uid,"Quick withdraw")
		var purse: int = client.snapshot.gold
		check(purse >= 3,"Spare tool funded gold test")
		var field: Vector2 = bank.amount.get_global_rect().get_center()
		await _pointer(field,MOUSE_BUTTON_LEFT,true)
		await _pointer(field,MOUSE_BUTTON_LEFT,false)
		var digit := InputEventKey.new()
		digit.pressed = true
		digit.keycode = KEY_3
		digit.unicode = 51
		root.push_input(digit,true)
		await process_frame
		check(bank.amount.text == "3","Type gold amount")
		var button: Vector2 = bank.deposit.get_global_rect().get_center()
		await _pointer(button,MOUSE_BUTTON_LEFT,true)
		await _pointer(button,MOUSE_BUTTON_LEFT,false)
		check(client.snapshot.gold == purse-3 and client.snapshot.bank_gold == 3,"Deposit gold")
		bank._all(false)
		button = bank.withdraw.get_global_rect().get_center()
		await _pointer(button,MOUSE_BUTTON_LEFT,true)
		await _pointer(button,MOUSE_BUTTON_LEFT,false)
		check(client.snapshot.gold == purse and client.snapshot.bank_gold == 0,"Withdraw all gold")
		bank.cancel()

func _press(code: Key) -> void:
	var event := InputEventKey.new()
	event.keycode = code
	for down in [true,false]:
		event.pressed = down
		root.push_input(event,true)
		await process_frame

func _quests(client: Node) -> void:
	var journal = game.equipment_panel.journal
	await _press(KEY_Q)
	check(journal.visible and journal.body.text.contains("No quests"),"Open empty journal")
	await _press(KEY_Q)
	check(not journal.visible,"Close with Q")
	if await visit(Goods.GUIDE,true):
		await _press(KEY_1)
		check(menu.page == "newbie_guide_page_2" and menu.body.text.contains("Hunter"),"Guide follow-up")
		choose("leave")
	if await visit(Goods.HUNTER,false):
		choose("quest_accept")
		check(menu.visible and town.hunter_title.begins_with("?"),"Ready marker")
		choose("leave")
		await _click(game.equipment_panel.journal_button)
		check(journal.visible and journal.stack.get_child_count() > 4,"Quest log with objective")
		await _press(KEY_ESCAPE)
		await _press(KEY_N)
		check(menu.visible and menu.station == Goods.HUNTER,"Nearby Hunter")
		var guards := Goods.count(client.snapshot.slots,"straight_guard")
		var fangs := Goods.count(client.snapshot.slots,"razor_fang")
		choose("quest_complete")
		check(client.snapshot.gold == 25 and Goods.count(client.snapshot.slots,"straight_guard") == guards-5 and Goods.count(client.snapshot.slots,"razor_fang") == fangs+1,"Turn in")
		check(town.hunter_title == "Hunter","Remove quest marker")
		choose("leave")
		await _press(KEY_Q)
		check(journal.visible and journal.stack.get_child(2).text == "Completed","Complete log")
		journal.cancel()

func _smith(client: Node) -> void:
	if await visit(Goods.SMITH,true):
		choose("shop")
		var shop = town.smith
		await process_frame
		check(shop.visible and shop.cells.size() == 63 and shop.action.disabled,"Shop with empty purse")
		var bag: Vector2 = shop.cells["2"].get_global_rect().get_center()
		var target: Vector2 = shop.cells["s30"].get_global_rect().get_center()
		await _drag(bag,target)
		check(shop.confirm.visible,"Confirm sale")
		shop.confirm.choose(0)
		check(client.snapshot.gold == 0 and client.snapshot.slots["2"].key == "scythe","Cancel sale")
		await _drag(bag,target)
		shop.confirm.choose(1)
		check(client.snapshot.gold == 25 and not client.snapshot.slots.has("2"),"Sell gear")
		await _drag(shop.cells["s1"].get_global_rect().get_center(),bag)
		check(shop.confirm.visible,"Confirm purchase")
		shop.confirm.choose(1)
		check(client.snapshot.gold == 13 and client.snapshot.slots.get("2",{}).get("key") == "arming_sword","Buy into chosen slot")
		shop.cancel()
		await _press(KEY_N)
		choose("browse")
		check(town.auction.visible,"Blacksmith opens auction")
		town.auction.cancel()
	if await visit(Goods.PORTAL,true):
		choose("leave")
		check(not menu.visible and current_scene == game,"Stay in town")
