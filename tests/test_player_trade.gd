extends "res://tests/test_network_movement.gd"
## Start two clients with --role=0 and 1 on an empty test server.
const NAMES := ["SmokeScout","SmokeFriend","SmokeVisitor"]

func run() -> void:
	var role := 0
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--role="): role = int(arg.trim_prefix("--role="))
	var game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	var net: Node
	for i in 900:
		await physics_frame
		net = game.player.network
		if net and net.connected and game.links_ready: break
	if not net or not net.connected: return fail("No connection")
	net.lobby.user.text = NAMES[role]
	net.lobby.password.text = str(randi())
	net.lobby.submit(true)
	for i in 600:
		await physics_frame
		if not net.busy: break
	if net.lobby.heroes.is_empty(): return fail(net.lobby.notice.text)
	net.lobby.enter(0)
	var ids := {}
	for i in 900:
		await physics_frame
		for id in net.peers:
			ids[net.peers[id].get_meta("inspect_name","")] = id
		if ids.has(NAMES[1-role]): break
	if not ids.has(NAMES[1-role]): return fail("Missing peer")
	var social = net.chat.social
	var bag = net.state.inventory
	if role == 0:
		net.social_request({"action":"trade","id":ids[NAMES[1]]})
		for i in 90: await physics_frame
		if social.exchange and social.exchange.visible: return fail("Opened before the answer")
	else:
		for i in 480:
			await physics_frame
			if social.visible and social.mode=="trade_ask": break
		if not social.visible or social.mode!="trade_ask": return fail("No trade request")
		await shot("ask")
		for i in 120: await physics_frame
		if social.exchange: return fail("Opened without accepting")
		social.choose(0)
	for i in 1500:
		await physics_frame
		if social.exchange and social.exchange.visible: break
	if not social.exchange or not social.exchange.visible: return fail("Trade unavailable")
	var ui = social.exchange
	if not ui.swap.disabled or not ui.confirm.disabled: return fail("Empty offer")
	var rev: int = bag.snapshot.rev
	var key := "bag"+str(role)
	await drag(ui.cells[key],ui.cells.mine0)
	for i in 480:
		await physics_frame
		if not ui.pending and ui.trade.theirs.items.size()==1: break
	if ui.trade.mine.items.size()!=1 or ui.cells.peer0.item.is_empty(): return fail("Concurrent offers")
	if not ui.cells.peer0.view.shine.get_shader_parameter("preview_gray"): return fail("Preview")
	if role==0:
		ui.transfer(ui.drag_intent("mine0"),"bag0")
		for i in 300:
			await physics_frame
			if not ui.pending: break
		if ui.cells.bag0.item.is_empty(): return fail("Return")
		ui.activate("bag0")
		for i in 300:
			await physics_frame
			if not ui.pending: break
		ui.activate("bag2")
		for i in 300:
			await physics_frame
			if not ui.pending: break
		ui.activate("bag17")
		if not ui.picker.visible: return fail("Quantity picker")
		ui.quantity.get_line_edit().text = "2"
		ui._add()
	for i in 480:
		await physics_frame
		if ui.trade.mine.items.size()+ui.trade.theirs.items.size()==4: break
	if ui.trade.mine.items.size()+ui.trade.theirs.items.size()!=4: return fail("Second item")
	if role==0 and ui.cells.bag17.item.count!=7: return fail("Stack remainder")
	await shot("open")
	# The second player confirms first; the first still edits and cannot trade.
	if role==1: ui.confirm.pressed.emit()
	for i in 480:
		await physics_frame
		if ui.trade.theirs.frozen if role==0 else ui.trade.mine.frozen: break
	if ui.trade.mine.frozen==ui.trade.theirs.frozen: return fail("One-sided confirm")
	for i in 45: await physics_frame
	await shot("one_confirmed")
	if role==0:
		if not ui.swap.disabled or ui.confirm.disabled or not ui.gold.editable or ui.cells.mine0.read_only: return fail("Peer lock leaked")
		if ui.plates.peer.stage!=1 or ui.plates.peer.pill.text!="CONFIRMED" or ui.plates.mine.stage!=0: return fail("Peer confirm not shown")
		net.social_request({"action":"exchange","id":ui.trade.id,"version":ui.trade.version})
		for i in 90: await physics_frame
		if ui.trade.ready or not ui.visible: return fail("Traded before both confirmed")
		ui.confirm.pressed.emit()
	else:
		if not ui.swap.disabled or ui.confirm.text!="Confirmed" or ui.gold.editable: return fail("Own lock")
	for i in 480:
		await physics_frame
		if not ui.swap.disabled: break
	if ui.swap.disabled or not ui.cells.mine0.read_only or ui.gold.editable or ui.cells.peer0.view.shine.get_shader_parameter("preview_gray"): return fail("Lock")
	if role==1:
		for i in 480:
			await physics_frame
			if ui.trade.peerReady: break
		if not ui.trade.peerReady or bag.snapshot.rev!=rev: return fail("Premature exchange")
		for i in 45: await physics_frame
		await shot("peer_pressed")
	ui.swap.pressed.emit()
	for i in 480:
		await physics_frame
		if not ui.visible and bag.snapshot.rev>rev: break
	if ui.visible or bag.snapshot.rev!=rev+1 or bag.snapshot.slots.size()!=(19 if role==0 else 21): return fail("Settlement")
	if bag.snapshot.slots["17"].count!=(7 if role==0 else 11): return fail("Stack settlement")
	print("PASS trade role ",role)
	await create_timer(.6).timeout
	net.socket.close()
	unload_current_scene()
	await create_timer(.3).timeout
	root.get_node("GameAudio").shutdown(0)

func shot(title: String) -> void:
	if DisplayServer.get_name()!="headless":
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png(OS.get_environment("XDG_DATA_HOME")+"/"+title+".png")

func drag(from: Control, to: Control) -> void:
	var start := from.get_global_rect().get_center()
	var dest := to.get_global_rect().get_center()
	var press := InputEventMouseButton.new()
	press.button_index = MOUSE_BUTTON_LEFT
	press.pressed = true
	press.position = start
	root.push_input(press,true)
	for pos in [start+Vector2(12,0),dest]:
		var move := InputEventMouseMotion.new()
		move.position = pos
		move.relative = pos-start
		move.button_mask = MOUSE_BUTTON_MASK_LEFT
		root.push_input(move,true)
		await process_frame
	press.pressed = false
	press.position = dest
	root.push_input(press,true)
