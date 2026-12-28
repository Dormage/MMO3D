extends "res://tests/test_network_movement.gd"
## Run by tests/test_player_menu_live.py: two players in First City.
## Really right-clicks the other player, then trades and chats with windows open.
var game: Node
var net: Node
var chat: Node
var folder := ""
var problems := 0

func option(name: String) -> String:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--"+name+"="): return arg.get_slice("=",1)
	return ""

func check(what: String, ok: bool, detail := "") -> void:
	print("OK   " if ok else "BAD  ",what,"" if ok else "  "+detail)
	if not ok: problems += 1

func frames(n: int) -> void:
	for i in n: await physics_frame

func until(test: Callable, limit := 600) -> bool:
	for i in limit:
		if test.call(): return true
		await physics_frame
	return false

func press(code: int, text := "") -> void:
	var event := InputEventKey.new()
	event.keycode = code
	event.unicode = text.unicode_at(0) if text else 0
	event.pressed = true
	root.push_input(event)
	event = event.duplicate()
	event.pressed = false
	root.push_input(event)
	await process_frame

func type(line: String) -> void:
	for letter in line:
		await press(OS.find_keycode_from_string(letter.to_upper()) if letter != " " else KEY_SPACE,letter)

func click(at: Vector2, button := MOUSE_BUTTON_LEFT) -> void:
	var event := InputEventMouseButton.new()
	event.button_index = button
	event.position = at
	event.global_position = at
	event.pressed = true
	root.push_input(event,true)
	event = event.duplicate()
	event.pressed = false
	root.push_input(event,true)
	await process_frame

## Files are how the two clients tell each other what to do next.
func tell(word: String, data := "") -> void:
	var file := FileAccess.open(folder+"/"+word,FileAccess.WRITE)
	file.store_string(data+"\n")

func told(word: String) -> bool:
	return FileAccess.file_exists(folder+"/"+word)

func enter() -> bool:
	game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	if not await until(func(): return game.player.network and game.player.network.connected and game.links_ready,1500): return false
	net = game.player.network
	net.lobby.user.text = option("hero")
	net.lobby.password.text = str(randi())
	net.lobby.submit(true)
	await until(func(): return not net.busy)
	if net.lobby.heroes.is_empty(): return false
	net.lobby.enter(0)
	if not await until(func(): return net.self_id and game.combat and not game.combat.last_frame.is_empty(),1500): return false
	chat = net.chat
	return true

func run() -> void:
	folder = option("folder")
	if not await enter(): return fail("Could not enter")
	if option("hero") == "Guest": await guest()
	else: await host()

func guest() -> void:
	var dialog = chat.social
	tell("guest")
	var step := 0
	while not told("trade"):
		if told("go%d" % step):
			var at := FileAccess.get_file_as_string(folder+"/go%d" % step).split_floats(" ")
			net.move_to(Vector3(at[0],at[1],at[2]))
			step += 1
		await physics_frame
	if not await until(func(): return dialog.visible and dialog.mode=="trade_ask",1800): return fail("No trade request")
	# Chatting while the question is open must not answer it.
	await press(KEY_ENTER)
	check("Enter opens chat over a question",chat.entry.has_focus() and dialog.visible)
	await type("1 moment")
	check("typed keys stay in chat",chat.entry.text=="1 moment" and dialog.visible,"'%s'" % chat.entry.text)
	await press(KEY_ENTER)
	check("question is still open",dialog.visible and dialog.mode=="trade_ask")
	dialog.choose(0)
	if not await until(func(): return dialog.exchange and dialog.exchange.visible): return fail("Guest trade")
	if not await until(func(): return chat.history.any(func(m): return m.text=="deal or no deal"),1800): return fail("Guest did not get the chat line")
	await press(KEY_ENTER)
	await type("deal")
	await press(KEY_ENTER)
	await until(func(): return told("done"),6000)
	print("GUEST problems=",problems)
	quit(1 if problems else 0)

func place(at: Vector3, step: int) -> Node3D:
	tell("go%d" % step,"%f %f %f" % [at.x,at.y,at.z])
	var peer: Node3D = net.peers.values()[0]
	await until(func(): return peer.global_position.distance_to(at) < 1.2,900)
	await frames(40)
	return peer

func right(what: String, peer: Node3D, up := 1.0) -> void:
	var dialog = chat.social
	var at: Vector2 = game.camera.unproject_position(peer.global_position+Vector3.UP*up)
	await click(at,MOUSE_BUTTON_RIGHT)
	var npc = game.town_services.actions
	check("right-click "+what,dialog.visible and dialog.mode=="context" and dialog.peer==int(peer.get_meta("peer_id")),
		"at %s npc menu=%s menu=%s modal=%s" % [at.round(),npc.visible,dialog.visible,get_nodes_in_group("rpg_modal")])
	if npc.visible: npc.cancel()
	if dialog.visible: dialog.cancel()
	await frames(4)

func host() -> void:
	var controls = root.get_node("Controls")
	if not await until(func(): return told("guest") and net.peers.size()==1,1800): return fail("No guest")
	var npc: Node3D = game.town_services.bodies[118]
	# Stand on the camera side of the NPC, so whoever stands between is in front.
	var toward: Vector3 = (game.camera.global_position-game.player.global_position)*Vector3(1,0,1)
	toward = toward.normalized()
	net.move_to(npc.global_position+toward*5)
	await until(func(): return game.player.global_position.distance_to(npc.global_position) < 6,1800)
	await frames(60)
	var side: Vector3 = toward.cross(Vector3.UP)
	var peer := await place(npc.global_position+toward*3.5+side*4,0)
	print("hero ",game.player.global_position," guest ",peer.global_position," npc ",npc.global_position)
	for percent in [65,100,125]:
		controls.set_ui_scale(percent)
		await frames(5)
		for up in [.2,1.0,1.6]:
			await right("at UI scale %d, height %.1f" % [percent,up],peer,up)
	controls.set_ui_scale(100)
	await frames(5)
	for distance in [game.CAM_MIN_DIST,game.CAM_MAX_DIST]:
		game.cam_dist = distance
		await frames(90)
		await right("with the camera at %d m" % distance,peer)
	game.cam_dist = game.CAM_START_DIST
	await frames(60)
	await press(KEY_ENTER)
	await right("while typing in chat",peer)
	chat.entry.release_focus()
	await press(controls.key(KEY_I))
	await frames(10)
	if game.equipment_panel.covers(game.camera.unproject_position(peer.global_position+Vector3.UP)):
		print("OK   the bag lies over the other player") # Then the click is for the bag.
	else:
		await right("with the bag open",peer)
	if game.equipment_panel.panel.visible: await press(controls.key(KEY_I))
	await right("again after that",peer)
	peer = await place(npc.global_position+toward*1.2,1)
	for up in [.4,1.0,1.6]:
		await right("in front of an NPC, height %.1f" % up,peer,up)
	peer = await place(game.player.global_position,2)
	await right("on the same spot",peer)
	tell("go3","%f %f %f" % [npc.global_position.x+side.x*9,npc.global_position.y,npc.global_position.z+side.z*9])
	await frames(50)
	await right("while walking",peer)
	await frames(200)
	if option("only")=="menu":
		tell("done")
		print("HOST problems=",problems)
		return quit(1 if problems else 0)
	peer = await place(game.player.global_position+side*2,4)
	# The menu's own trade entry, then chat with the trade window open.
	var dialog = chat.social
	var at: Vector2 = game.camera.unproject_position(peer.global_position+Vector3.UP)
	await click(at,MOUSE_BUTTON_RIGHT)
	if not dialog.visible: dialog.context(peer)
	dialog.choose(3)
	tell("trade")
	if not await until(func(): return dialog.exchange and dialog.exchange.visible,1800): return fail("No trade")
	var ui = dialog.exchange
	await frames(30)
	await press(KEY_ENTER)
	check("Enter opens chat during a trade",chat.entry.has_focus())
	await type("deal or no deal")
	check("typing works during a trade",chat.entry.text=="deal or no deal","'%s'" % chat.entry.text)
	await press(KEY_ENTER)
	check("own line arrives",await until(func(): return chat.history.any(func(m): return m.text=="deal or no deal"),300))
	check("answer arrives during the trade",await until(func(): return chat.history.any(func(m): return m.text=="deal"),900) and ui.visible)
	check("a new line shows over the trade",chat.layer==chat.FRONT and not chat.entry.has_focus())
	if option("shots"):
		await frames(10)
		root.get_texture().get_image().save_png(option("shots")+"/trade_peek.png")
	await click(chat.entry.get_global_rect().get_center())
	check("clicking the chat during a trade",chat.entry.has_focus(),str(root.gui_get_focus_owner()))
	if option("shots"):
		await frames(10)
		root.get_texture().get_image().save_png(option("shots")+"/trade_chat.png")
	await press(KEY_ESCAPE)
	check("Esc leaves chat, not the trade",not chat.entry.has_focus() and ui.visible and not ui.closing)
	await click(chat.tabs.party.get_global_rect().get_center())
	check("chat tabs work during a trade",chat.channel=="party" and chat.entry.has_focus(),chat.channel)
	await click(ui.gold.get_global_rect().get_center())
	check("the gold field still takes focus",ui.gold.has_focus() and not chat.entry.has_focus())
	await press(KEY_ENTER)
	check("Enter in the gold field stays there",not chat.entry.has_focus())
	ui.gold.release_focus()
	await press(KEY_ESCAPE)
	check("Esc closes the trade",await until(func(): return not ui.visible,300))
	await frames(30)
	# Every other window that covers the screen.
	var town = game.town_services
	var windows := {"game menu":KEY_ESCAPE,"world map":KEY_M,"quest log":KEY_Q}
	for name in windows:
		await press(windows[name] if windows[name]==KEY_ESCAPE else controls.key(windows[name]))
		await frames(10)
		var open := get_nodes_in_group("rpg_modal").filter(func(node): return node != chat.entry)
		if open.is_empty():
			check(name+" opens",false)
			continue
		await over(name,open[0])
	var settings: Control = game.find_children("*","Control",true,false).filter(func(node): return node.get("capture") != null)[0]
	settings.show()
	settings._capture(KEY_G)
	await press(KEY_ENTER)
	check("Enter can still be bound to an action",not chat.entry.has_focus() and controls.key(KEY_G)==KEY_ENTER,str(controls.key(KEY_G)))
	settings._reset()
	settings._capture(KEY_G)
	await click(Vector2(5,5),MOUSE_BUTTON_RIGHT)
	check("the right button is not Tab",controls.label(KEY_G)=="RMB" and controls.label(KEY_TAB)=="Tab",controls.label(KEY_G)+" "+controls.label(KEY_TAB))
	settings._reset()
	settings.hide()
	for name in ["bank","auction","smith","bench","quest_menu"]:
		var panel: Control = town.get(name)
		if panel == null: continue
		panel.show()
		await frames(5)
		await over(name,panel)
		panel.hide()
	tell("done")
	print("HOST problems=",problems)
	quit(1 if problems else 0)

func over(name: String, window: Control) -> void:
	await press(KEY_ENTER)
	check("chat over "+name,chat.entry.has_focus() and window.is_visible_in_tree())
	await type("m1 b")
	check("typing over "+name,chat.entry.text.ends_with("m1 b") and window.is_visible_in_tree(),"'%s'" % chat.entry.text)
	await press(KEY_ESCAPE)
	check("Esc over "+name+" leaves only chat",not chat.entry.has_focus() and window.is_visible_in_tree())
	await click(chat.entry.get_global_rect().get_center())
	check("clicking chat over "+name,chat.entry.has_focus() and window.is_visible_in_tree())
	await press(KEY_ESCAPE)
	await press(KEY_ESCAPE)
	if name == "game menu" and window.is_visible_in_tree(): window.cancel()
	await frames(5)
	check("Esc then closes "+name,not window.is_visible_in_tree() or name in ["bank","auction","smith","bench","quest_menu"])
