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
	menu.start(Goods.BENCH)
	menu._choice("craft")
	var seen := {}
	for grade in range(1,7):
		menu._choice("grade/"+str(grade))
		for group in menu.options.duplicate():
			if not group.id.begins_with("patterns/"):
				continue
			menu._choice(group.id)
			for key in menu.intents:
				seen[key] = true
		await process_frame
	assert(seen.size() == 324)
	for key in Goods.RECIPES:
		assert(seen.has(key))
		var recipe: Dictionary = Goods.RECIPES[key]
		var d: Dictionary = client.local.state.duplicate(true)
		d.slots = {"main_hand":d.slots.main_hand}
		for material in recipe.cost:
			var left: int = recipe.cost[material]
			while left > 0:
				var count := mini(left,99)
				var item: Dictionary = client.local._mint(d,material,Goods.grade(material),count)
				var stored: bool = client.local._store(d.slots,item)
				assert(stored)
				left -= count
		var error: String = client.local._commit(d)
		assert(error.is_empty(),error)
		client.receive_snapshot(client.local.state)
		if key == "arming_sword_t6":
			menu._choice("grade/6")
			menu._choice("patterns/Blades")
			assert(not menu.options[0].disabled)
			menu._choice(key)
			menu._choice("accept")
		else:
			error = client.trade({"action":"craft","offer":key,"rev":d.rev,"station":Goods.BENCH})
			assert(error.is_empty(),key+" "+error)
		var slots: Dictionary = client.snapshot.slots
		assert(slots.size()==2 and slots["0"].key==recipe.key and slots["0"].tier==recipe.tier and slots["0"].craftedBy=="You",key)
	print("CRAFTING passed ",seen.size()," menu entries and offline recipes")
	root.get_node("GameAudio").shutdown(0)
