extends SceneTree
## Run with a graphical Godot instance and --script tests/test_inventory_ui.gd -- --region=island --temporary-bag
var failures := 0

func _initialize() -> void:
	call_deferred("_run")

func _check(ok: bool, label: String) -> void:
	if not ok:
		push_error(label)
		failures += 1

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

func _run() -> void:
	if DisplayServer.get_name() == "headless" or not OS.get_cmdline_user_args().has("--temporary-bag"):
		push_error("Use graphical Godot with -- --region=island --temporary-bag")
		quit(1)
		return
	root.mode = Window.MODE_WINDOWED
	root.size = Vector2i(1280,720)
	root.content_scale_size = root.size
	var game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	for i in 200:
		await physics_frame
		if game.equipment_panel:
			break
	var panel = game.equipment_panel
	var c = panel.client
	var key := InputEventKey.new()
	key.pressed = true
	key.keycode = KEY_I
	root.push_input(key,true)
	await process_frame
	_check(panel.panel.visible and not panel.toggle.visible,"Open inventory")
	var a: Vector2 = panel.cells["0"].get_global_rect().get_center()
	var b: Vector2 = panel.cells["27"].get_global_rect().get_center()
	var uid: int = c.snapshot.slots["0"].uid
	var mannequin = panel.mannequin
	var pose: Vector3 = mannequin.position
	# Near the world origin, the distance check used to wake the preview in its floorless viewport.
	game._throttle_actors(.51)
	await create_timer(.65).timeout
	print("Portrait height ",pose.y," -> ",mannequin.position.y)
	_check(not mannequin.is_physics_processing() and mannequin.position.is_equal_approx(pose),"Stationary inventory portrait")
	panel._toggle()
	game._throttle_actors(.51)
	panel._toggle()
	await physics_frame
	_check(mannequin.position.is_equal_approx(pose) and mannequin._ap.is_playing(),"Reopened portrait idle")
	var inspector = root.get_node("ItemInspector")
	await _move(panel.cells["main_hand"].get_global_rect().get_center(),0)
	# The inspector uses wall time, independent of simulation and rendering rate.
	var deadline := Time.get_ticks_msec()+2500
	while not inspector.panel.visible and Time.get_ticks_msec()<deadline:
		await _move(panel.cells["main_hand"].get_global_rect().get_center(),0)
	_check(inspector.panel.visible and inspector.item.get("key")==c.snapshot.slots.main_hand.key,"Inspect equipped weapon")
	_check(root.get_visible_rect().encloses(inspector.panel.get_global_rect()),"Card fits viewport")
	var plain_height: float = inspector.panel.size.y
	var crafted: Dictionary = inspector.item.merged({"instanceId":"sample","craftedBy":"A23456789012345678901234"})
	inspector._track(panel.cells["main_hand"],crafted)
	_check(not inspector.panel.visible,"New instance must refresh the card")
	inspector.since -= 501
	inspector._track(panel.cells["main_hand"],crafted)
	_check(inspector.panel.size.y>plain_height,"Credit beneath stats")
	var inspected := 0
	for id in c.catalog.rows:
		for tier in c.catalog.rows[id].tiers:
			var sample := {"key":id,"tier":int(tier),"count":99}
			inspector._track(panel,sample)
			inspector.since -= 501
			inspector._track(panel,sample)
			_check(inspector.panel.visible and inspector.panel.size.y>=72,"Inspect "+id+" T"+tier)
			var badge = inspector.badge
			_check(badge.art.texture != null and badge.shine.get_shader_parameter("tier") == int(tier)
					and badge.frame.texture == badge.FRAMES[int(tier)-1],"Icon "+id+" T"+tier)
			inspected += 1
	print("Inspected ",inspected," catalog entries")
	await _move(b,0)
	await process_frame
	_check(not inspector.panel.visible,"Hide on empty slot")
	await _move(a,0)
	await _pointer(a,MOUSE_BUTTON_LEFT,true)
	await _move(a+Vector2(23,0),MOUSE_BUTTON_MASK_LEFT)
	await _move(b,MOUSE_BUTTON_MASK_LEFT)
	await _pointer(b,MOUSE_BUTTON_LEFT,false)
	_check(c.snapshot.slots.get("27",{}).get("uid") == uid,"Mouse drag to empty slot")
	await _pointer(b,MOUSE_BUTTON_RIGHT,true)
	await _pointer(b,MOUSE_BUTTON_RIGHT,false)
	_check(c.snapshot.slots.get("off_hand",{}).get("uid") == uid,"Right-click equip")
	for id in ["7","8","9","10","11","12","13","14","15"]:
		panel.activate(id)
	_check(game.player.equipment.size() == 11 and panel.mannequin.equipment == game.player.equipment,"Character preview matches")
	_check(panel.cells["off_hand"].state == panel.cells["off_hand"].State.OCCUPIED,"Shield frame")
	_check(panel.cells["27"].state == panel.cells["27"].State.FREE,"Free bag frame")
	panel.activate("2")
	_check(panel.cells["off_hand"].state == panel.cells["off_hand"].State.LOCKED,"Locked frame")
	_check(not game.player.equipment.has("off_hand") and c.snapshot.slots["0"].uid == uid,"Scythe stows shield")
	panel.select_slot("18")
	panel._split()
	panel._ask_drop()
	_check(panel.confirm.visible and c.ground.is_empty(),"Wait for confirmation")
	key.keycode = KEY_1
	root.push_input(key,true)
	_check(not panel.confirm.visible and c.ground.is_empty(),"Keep item")
	panel._ask_drop()
	key.keycode = KEY_2
	root.push_input(key,true)
	_check(not has_group("rpg_modal"),"Modal input released")
	_check(c.ground.size() == 1,"One drop")
	c.collect()
	panel._toggle()
	c.local.defeat("eclipse_seraph",game.player.global_position+Vector3(1.7,0,0))
	c._sync_ground()
	await process_frame
	var pos: Vector2 = panel.loot.get_child(-1).get_global_rect().get_center()
	await _move(pos,0)
	await _pointer(pos,MOUSE_BUTTON_LEFT,true)
	await _pointer(pos,MOUSE_BUTTON_LEFT,false)
	_check(c.snapshot.gold == 120 and c.ground.is_empty(),"Click nearby boss reward")
	var audio = root.get_node("GameAudio")
	audio.music.stop()
	for voice in audio.voices:
		voice.stop()
	await create_timer(.3).timeout
	game.queue_free()
	for j in 4:
		await process_frame
	print("INVENTORY_UI failures=",failures)
	quit(1 if failures else 0)
