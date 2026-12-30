extends SceneTree
const Client := preload("res://scripts/inventory_client.gd")
const Goods := preload("res://scripts/town_goods.gd")

class Artisan extends CharacterBody3D:
	var defeated := false

func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	var actor := Artisan.new()
	root.add_child(actor)
	var client := Client.new()
	root.add_child(client)
	client.start("")
	client.enter_region(actor,"town")
	client.local.stations[Goods.BENCH] = Vector3.ZERO
	var menu = load("res://scripts/town_menu.gd").new()
	root.add_child(menu)
	menu.client = client
	var bench = load("res://scripts/crafting_panel.gd").new()
	bench.client = client
	root.add_child(bench)
	menu.craft_requested.connect(bench.open)
	menu.start(Goods.BENCH)
	menu.choose(0)
	assert(bench.visible)
	assert(bench.lines.is_empty() and bench.empty.visible,"Hide recipes without materials")
	bench.show_all.button_pressed = true
	var seen := {}
	for grade in range(1,7):
		bench.tier.select(grade)
		bench.tier.item_selected.emit(grade)
		for id: String in bench.lines:
			assert(Goods.RECIPES[id].tier==grade)
			seen[id] = true
		await process_frame
	assert(seen.size() == 318)
	for key in Goods.RECIPES:
		assert(seen.has(key))
		var recipe: Dictionary = Goods.RECIPES[key]
		var d: Dictionary = client.local.state.duplicate(true)
		d.slots = {"main_hand":d.slots.main_hand}
		for material in recipe.cost:
			var left: int = recipe.cost[material]
			while left > 0:
				var count := mini(left,99)
				var item: Dictionary = client.local._mint(d,material,Goods.part_tier(material,recipe.tier),count)
				var stored: bool = client.local._store(d.slots,item)
				assert(stored)
				left -= count
		var error: String = client.local._commit(d)
		assert(error.is_empty(),error)
		client.receive_snapshot(client.local.state)
		if key == "arming_sword_t6":
			bench.search.text = client.catalog.row(recipe).name
			bench.search.text_changed.emit(bench.search.text)
			assert(bench.selected == key and not bench.action.disabled)
			assert(bench.lines[key].get_text(0).ends_with("(1)"))
			var parts: Array = [bench.lines[key].get_parent().get_text(0),bench.lines[key].get_parent().get_parent().get_text(0)]
			assert(parts==["Arming Sword","Weapons & tools"],str(parts))
			# Closing the window stops the work and keeps the materials.
			var gold_rev: int = client.snapshot.rev
			bench.action.pressed.emit()
			for i in 30: await process_frame
			assert(bench.busy and bench.progress.visible and bench.action.disabled)
			bench.cancel()
			for i in 5: await process_frame
			assert(not bench.busy and client.snapshot.rev==gold_rev)
			bench.open()
			bench.show_all.button_pressed = false
			assert(bench.lines.keys()==[key])
			var began := Time.get_ticks_msec()
			bench.action.pressed.emit()
			while bench.busy: await process_frame
			assert(Time.get_ticks_msec()-began >= 9900,"Ten seconds of work")
			assert(bench.lines.has(key) and bench.status.text == "Crafted  ×1","The finished recipe stays")
			bench.show_all.button_pressed = true
		else:
			error = client.trade({"action":"craft","offer":key,"rev":d.rev,"station":Goods.BENCH})
			assert(error.is_empty(),key+" "+error)
		var slots: Dictionary = client.snapshot.slots
		assert(slots.size()==2 and slots["0"].key==recipe.key and slots["0"].tier==recipe.tier and slots["0"].craftedBy=="You",key)
	print("CRAFTING passed ",seen.size()," menu entries and offline recipes")
	root.get_node("GameAudio").shutdown(0)
