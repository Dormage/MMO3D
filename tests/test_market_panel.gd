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
	assert(panel.bag.get_child(19).disabled and not panel.bag.get_child(19).has_node("ItemIcon"))
	panel._page(0)
	assert(panel.page==1 and not panel.tabs[0].visible)
	var material = client.snapshot.slots["18"]
	assert(client.trade({"action":"sell","rev":client.snapshot.rev,"station":Goods.MARKET,"src":"18","uid":material.uid})!="")
	assert(client.trade({"action":"buy","rev":client.snapshot.rev,"station":Goods.MARKET,"offer":"straight_guard"})!="")
	var reward = Goods.value(client.snapshot.slots["1"])
	panel.bag.get_child(1).pressed.emit()
	panel._ask()
	panel.confirm.choose(1)
	assert(client.snapshot.gold==reward and not client.snapshot.slots.has("1") and client.snapshot.slots["18"]==material)
	if DisplayServer.get_name()!="headless":
		var audio = root.get_node("GameAudio")
		audio.enter("town")
		audio.music.volume_db=-80
		await create_timer(.4).timeout
		# A desktop test runner may already have taken focus from Godot.
		audio.notification(Node.NOTIFICATION_APPLICATION_FOCUS_IN)
		await create_timer(.2).timeout
		assert(audio.focused and audio.music.playing)
		var start = audio.music.get_playback_position()
		panel.category.show_popup()
		audio.notification(Node.NOTIFICATION_APPLICATION_FOCUS_OUT)
		await create_timer(.5).timeout
		assert(panel.category.get_popup().visible and audio.focused and audio.music.get_playback_position()>start)
		panel.category.get_popup().hide()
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
	# Selling starts with the whole stack, one gold below the cheapest offer.
	var stack := {}
	for i in 28:
		stack = panel._bag_item(str(i))
		if stack and client.snapshot.slots[str(i)].count>1: break
	var orders: Dictionary = client.snapshot.auction.orders
	var kept := orders.duplicate(true)
	for case in [[[],""],[[[9,false],[12,true]],"8"],[[[9,true],[12,false]],"9"],[[[9,true],[9,false]],"9"],[[[1,false]],"1"]]:
		orders.clear()
		for offer in case[0]:
			orders[90+orders.size()] = {"key":stack.key,"tier":stack.tier,"sell":true,"price":offer[0],"mine":offer[1],"count":3}
		orders[80] = {"key":stack.key,"tier":stack.tier,"sell":false,"price":2,"mine":false,"count":3}
		panel._select(stack,true)
		assert(panel.price.text==case[1] and int(panel.qty.text)==client.snapshot.slots[stack.src].count,str(case)+panel.price.text)
	orders.clear()
	orders.merge(kept)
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
	print("PASS gear-only dealer, auction filters, quantity, grade")
	root.get_node("GameAudio").shutdown(0)
