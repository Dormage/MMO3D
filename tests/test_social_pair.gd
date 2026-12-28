extends "res://tests/test_online_boss.gd"
## Two accounts from CityFixture town. Only run with a disposable store.
func run() -> void:
	var observer := "--observer" in OS.get_cmdline_user_args()
	game=load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene=game
	await create_timer(.8).timeout
	first=game.player.network
	if not await login(first,"town"+str(int(observer))): return fail("Login")
	for i in 900:
		if first.peers.size()==1: break
		await physics_frame
	if first.peers.size()!=1: return fail("Missing peer")
	var actor=first.peers.values()[0]
	var chat=first.chat
	var dialog=chat.social
	var bag=first.state.inventory
	await create_timer(1).timeout
	var slot="0"
	var initial=bag.snapshot.slots[slot]
	if not observer:
		var tab=InputEventKey.new()
		tab.keycode=KEY_TAB
		tab.pressed=true
		root.push_input(tab,true)
		if game.combat.selection()!=actor or actor.get_meta("hostile",true): return fail("Tab ally")
		await create_timer(.5).timeout
		var click=InputEventMouseButton.new()
		click.pressed=true
		click.button_index=MOUSE_BUTTON_RIGHT
		click.position=game.combat.hud.target_frame().get_center()
		game.combat.hud._input(click)
		if not dialog.visible or dialog.options.size()<5: return fail("Target menu")
		dialog.choose(0)
		await create_timer(.6).timeout
		if not dialog.visible or dialog.mode!="inspect" or dialog.stack.find_children("*","SubViewport",true,false).is_empty(): return fail("Inspect")
		var slots = dialog.stack.find_children("*","Button",true,false).filter(func(node): return node.get_script() == preload("res://scripts/inventory_slot.gd"))
		if slots.size()!=11: return fail("Equipment only")
		for cell in slots:
			if not cell.disabled or cell.slot.is_valid_int() or cell._get_drag_data(Vector2.ZERO)!=null or cell._can_drop_data(Vector2.ZERO,{"uid":1,"src":"0"}): return fail("Read-only profile")
		dialog.cancel()
		click.position = game.camera.unproject_position(actor.global_position+Vector3.UP)
		root.push_input(click,true)
		if not dialog.visible or not dialog.popup_at.is_finite(): return fail("World player context")
		dialog.choose(4)
	else:
		for i in 600:
			if dialog.visible: break
			await physics_frame
		if dialog.mode!="invite": return fail("No invite")
		dialog.choose(0)
	await create_timer(.6).timeout
	if dialog.party.size()!=2: return fail("Party")
	if not observer:
		var enter=InputEventKey.new()
		enter.keycode=KEY_ENTER
		enter.pressed=true
		chat._input(enter)
		if chat.channel!="local": return fail("Enter did not open local chat")
		for line in ["hello","/party team","/whisper town1 secret","/global test"]:
			chat._submit(line)
		await create_timer(.7).timeout
		dialog.context(actor)
		dialog.choose(3)
	else:
		for i in 900:
			if dialog.mode=="trade_ask" and dialog.visible: break
			await physics_frame
		if dialog.mode!="trade_ask": return fail("No trade request")
		dialog.choose(0)
	for i in 400:
		if dialog.exchange and dialog.exchange.visible: break
		await physics_frame
	if not dialog.exchange or not dialog.exchange.visible: return fail("Trade")
	for channel in ["local","party","whisper","world"]:
		if not chat.history.any(func(m):return m.channel==channel): return fail("No "+channel+" "+str(chat.history))
	var ui=dialog.exchange
	if not observer:
		ui.activate("bag"+slot)
	for i in 300:
		await physics_frame
		if not ui.confirm.disabled: ui.confirm.pressed.emit()
		if not ui.swap.disabled: break
	if ui.swap.disabled: return fail("No locked offer")
	ui.swap.pressed.emit()
	await create_timer(1).timeout
	if not ui.trade.is_empty(): return fail("Trade unfinished")
	if observer and bag.snapshot.rev<1: return fail("Recipient unchanged")
	if not observer and bag.snapshot.slots.has(slot): return fail("Trade did not transfer")
	if not observer:
		dialog.context(actor)
		dialog.choose(1)
	else:
		for i in 300:
			if dialog.mode=="duel": break
			await physics_frame
		if dialog.mode!="duel": return fail("No duel")
		dialog.choose(0)
	await create_timer(1.5).timeout
	if game.combat.last_frame.duelReady <= first.clock or game.combat.hud.engagement: return fail("Duel countdown")
	await create_timer(3.5).timeout
	if not game.combat.last_frame.duel or not game.combat.hud.engagement: return fail("No duel damage")
	print("PASS social ",observer," ",initial.key)
	first.socket.close()
	unload_current_scene()
	await create_timer(.3).timeout
	quit()
