extends "res://tests/test_network_movement.gd"

func key(code: int) -> void:
	var event := InputEventKey.new()
	event.keycode = code
	event.pressed = true
	root.push_input(event)
	event.pressed = false
	root.push_input(event)

func click_log(log_view: RichTextLabel, paragraph: int, x: float) -> void:
	var mouse := InputEventMouseButton.new()
	mouse.button_index = MOUSE_BUTTON_LEFT
	mouse.position = log_view.global_position + Vector2(x,log_view.get_paragraph_offset(paragraph)-log_view.get_v_scroll_bar().value+9)
	mouse.pressed = true
	root.push_input(mouse,true)
	mouse.pressed = false
	root.push_input(mouse,true)

func run() -> void:
	var game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	await create_timer(1.0).timeout
	var client = game.player.network
	if not await register(client):
		return fail("Registration failed")
	for i in 600:
		if client.self_id and game.links_ready:
			break
		await physics_frame
	var other = load("res://player.tscn").instantiate()
	other.preview_only = true
	game.add_child(other)
	var observer := preload("res://scripts/movement_client.gd").new()
	game.add_child(observer)
	observer.start(other,server_url(),"town")
	if not await register(observer):
		return fail("Observer failed")
	await create_timer(.8).timeout
	observer.chat = preload("res://scripts/chat.gd").new()
	observer.chat.net = observer
	observer.add_child(observer.chat)
	observer.chat.hide()
	var chat = client.chat
	if not chat.visible or not chat.handles.has(observer.self_id):
		return fail("Missing peer username")
	var click := InputEventMouseButton.new()
	click.button_index = MOUSE_BUTTON_LEFT
	click.position = chat.tabs.trade.get_global_rect().get_center()
	click.pressed = true
	root.push_input(click,true)
	click.pressed = false
	root.push_input(click,true)
	await process_frame
	if chat.channel!="trade" or not chat.entry.has_focus() or game.player.is_path_active():
		return fail("Channel click failed")
	key(KEY_ESCAPE)
	await process_frame
	key(KEY_ENTER)
	await process_frame
	if chat.channel!="trade" or not chat.entry.has_focus() or not has_group("rpg_modal"):
		return fail("Chat input focus")
	chat.entry.text = "/local hello [b]friends[/b]"
	key(KEY_ENTER)
	await process_frame
	if chat.entry.has_focus() or has_group("rpg_modal"):
		return fail("Chat focus not released")
	await create_timer(.35).timeout
	if chat.bubbles.size()!=1 or observer.chat.bubbles.size()!=1 or not chat.log_view.get_parsed_text().contains("[b]friends[/b]"):
		return fail("Local bubble or escaping")
	assert(chat.log_view.get_parsed_text().contains("[Local]["+chat.history[0].sender+"]: hello"))
	observer.chat._collapse(true)
	game.combat.inspect_node(client.peers[observer.self_id],"Player",-observer.self_id)
	if chat.channel!="whisper" or chat.entry.text!="@"+chat.handles[observer.self_id]+" ":
		return fail("Whisper selection")
	chat._submit(chat.entry.text+"private")
	chat._submit('/world "hello everyone"')
	chat._submit('/trade selling ore')
	chat._submit('/trade again')
	await create_timer(.5).timeout
	if observer.chat.history.size()!=4 or observer.chat.history[1].text!="private" or observer.chat.history[2].text!="hello everyone":
		return fail("Delivery")
	if chat.history.size()!=5 or not chat.history.back().text.contains("Wait") or client.moving:
		return fail("Rate limit or movement ack")
	assert(observer.chat.unread.visible and not observer.chat.panel.visible)
	observer.chat.collapse.pressed.emit()
	assert(observer.chat.feed=="all" and not observer.chat.unread.visible)
	chat.tabs.all.pressed.emit()
	assert(chat.channel=="trade" and chat.log_view.get_parsed_text().contains("hello everyone"))
	await process_frame
	click_log(chat.log_view,3,18)
	await process_frame
	assert(chat.channel=="world" and chat.entry.has_focus())
	chat.tabs.all.pressed.emit()
	await process_frame
	click_log(chat.log_view,2,100)
	await process_frame
	assert(chat.channel=="whisper" and chat.entry.text=="@"+chat.handles[observer.self_id]+" ")
	print("CHAT PASS ",chat.panel.get_global_rect())
	observer.socket.close()
	client.socket.close()
	unload_current_scene()
	await process_frame
	await create_timer(.25).timeout
	root.get_node("GameAudio").shutdown(0)
