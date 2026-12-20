extends SceneTree
const Goods := preload("res://scripts/town_goods.gd")
class Trader extends CharacterBody3D:
	var defeated := false

func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	var actor := Trader.new()
	root.add_child(actor)
	var client := preload("res://scripts/inventory_client.gd").new()
	root.add_child(client)
	client.start("")
	client.enter_region(actor,"ruins2")
	client.local.stations[Goods.MARKET] = Vector3.ZERO
	var panel := preload("res://scripts/auction_panel.gd").new()
	root.add_child(panel)
	panel.client = client
	panel.open("market_sell")
	panel.bag.get_child(19).pressed.emit()
	assert(panel.draft.key=="razor_fang" and not panel.slider.editable)
	panel._ask()
	panel.confirm.choose(1)
	assert(client.snapshot.gold==4 and client.snapshot.slots["19"].count==3)
	panel.tabs[0].pressed.emit()
	panel.search.text = "straight guard"
	panel._browse()
	assert(panel.public_rows.get_child_count()==1)
	panel.public_rows.get_child(0).get_child(-1).pressed.emit()
	panel._ask()
	panel.confirm.choose(1)
	assert(client.snapshot.gold==0 and client.snapshot.slots["18"].count==10)
	panel.cancel()
	panel.open("browse")
	panel.direction.select(1)
	panel.tier.select(1)
	panel.sort_by.select(1)
	panel._browse()
	panel.public_rows.get_child(0).get_child(-1).pressed.emit()
	assert(panel.draft.key=="straight_guard" and panel.price.text=="4")
	panel.slider.value=5
	assert(panel.qty.text=="5" and panel.submit.disabled)
	panel._reset()
	panel._new(false)
	panel.tier.select(6)
	panel.search.text="primordial wood"
	panel._browse()
	panel.public_rows.get_child(0).get_child(-1).pressed.emit()
	assert(panel.draft.key=="primordial_wood" and panel.draft.tier==6)
	var draft = panel.item_button.get_node("ItemIcon")
	assert(draft.shine.get_shader_parameter("tier")==6)
	assert(draft.art.texture==client.catalog.icon(panel.draft))
	panel.tier.select(0)
	panel.search.text="arming sword"
	panel._browse()
	assert(panel.public_rows.get_child_count()==6)
	for row in panel.public_rows.get_children():
		var icon = row.get_child(1)
		var item = icon.get_meta("inspect_item")
		assert(icon.art.texture==client.catalog.icon(item))
		assert(icon.frame.texture==icon.FRAMES[int(item.tier)-1])
		assert(icon.shine.get_shader_parameter("tier")==int(item.tier))
		assert(icon.rim.get_shader_parameter("tint")==client.catalog.COLORS[int(item.tier)-1])
	assert(panel.bag.get_child(0).get_node("ItemIcon").art.texture!=null)
	print("PASS dealer sale, purchase, auction filters, quantity, grade")
	root.get_node("GameAudio").shutdown(0)
