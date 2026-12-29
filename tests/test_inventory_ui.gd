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
	var menu = get_first_node_in_group("game_menu")
	var controls = root.get_node("Controls")
	var original: Dictionary = controls.keys.duplicate()
	if OS.get_environment("UI_MATRIX"): await _screen_matrix(game,panel,menu,controls)
	var scale_slider = menu.pages["Game settings"].find_children("*","HSlider",true,false)[0]
	var initial_scale = scale_slider.value
	var original_width = root.get_visible_rect().size.x
	scale_slider.value = 75
	await process_frame
	_check(root.get_visible_rect().size.x > original_width and controls.ui_scale == 75,"Smaller UI increases logical area")
	scale_slider.value = initial_scale
	await process_frame
	for page in ["Game menu","Game settings","Graphics settings","Sound settings","Controls","Nameplate settings"]:
		menu._show(page)
		await process_frame
		_check(menu.window.get_global_rect().encloses(menu.pages[page].get_global_rect()),page+" fits")
	menu._show("Graphics settings")
	var saved_fps: int = controls.max_fps
	var engine_limit := Engine.max_fps
	menu.fps.grab_focus()
	menu.fps.text = "144"
	menu.fps.text_submitted.emit(menu.fps.text)
	_check(Engine.max_fps == 144 and controls.max_fps == 144,"FPS cap applied")
	menu.fps.grab_focus()
	menu.fps.text = "oops"
	menu.fps.release_focus()
	_check(menu.fps.text == "144" and Engine.max_fps == 144,"Invalid FPS ignored")
	menu.fps.grab_focus()
	menu.fps.text = str(saved_fps)
	menu.fps.release_focus()
	Engine.max_fps = engine_limit
	menu._show("Controls")
	menu._capture(KEY_I)
	await _pointer(Vector2(640,360),MOUSE_BUTTON_XBUTTON1,true)
	_check(controls.label(KEY_I)=="Mouse 4","Mouse capture")
	menu.cancel()
	await _move(Vector2(640,360),0)
	await _pointer(Vector2(640,360),MOUSE_BUTTON_XBUTTON1,true)
	_check(panel.panel.visible,"Mouse binding opens inventory")
	if panel.panel.visible: panel._toggle()
	controls.keys = original
	controls.save()
	controls.bindings_changed.emit()
	var mob = get_nodes_in_group("island_enemies").filter(func(actor): return actor.species=="aetherling")[0]
	mob._home = game.player.global_position+Vector3(4,0,1)
	mob.global_position = mob._home
	mob._wait = 60.0
	mob._has_target = false
	mob.velocity = Vector3.ZERO
	await physics_frame
	var combat = game.combat
	var center: Vector3 = mob.global_position+Vector3.UP*mob.model_height*.5
	var near_miss: Vector2 = game.camera.unproject_position(center+game.camera.global_basis.x*mob.body_radius)+Vector2(6,0)
	_check(combat.enemy_at(near_miss)==mob,"Forgiving click around mob")
	combat.inspect_node(mob,mob.display_name)
	await physics_frame
	await physics_frame
	_check(combat.hud.rings.has(mob),"World selection ring")
	await _move(combat.hud._hotbar_origin()+Vector2(104,32),0)
	await process_frame
	_check("[img=" in combat.hud.hover.get("text",""),"Inline effect art")
	if OS.get_environment("HUD_CAPTURE"):
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png("/tmp/hud-test.png")
		await _move(Vector2(640,360),0)
		var saved_actions = combat.skills.actions.duplicate()
		combat.skills.actions[4] = "tower_bubble"
		combat.skills.actions[5] = "guardian_shield"
		combat.skills.global_cd = .5
		for i in [1,4,5]:
			combat.skills.cooldowns[combat.skills.actions[i]] = {1:2.5,4:4.5,5:6.5}[i]
		combat.hud.queue_redraw()
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png("/tmp/cooldowns.png")
		combat.skills.cooldowns.clear()
		combat.skills.actions = saved_actions
		combat.skills.global_cd = 0
	combat.cancel()
	var c = panel.client
	var key := InputEventKey.new()
	key.pressed = true
	key.keycode = KEY_I
	root.push_input(key,true)
	await process_frame
	_check(panel.panel.visible and not panel.toggle.visible,"Open inventory")
	_check(not panel.drawer.visible,"Stats start collapsed")
	panel.tab.pressed.emit()
	await process_frame
	_check(panel.drawer.visible and root.get_visible_rect().encloses(panel.drawer.get_global_rect()) and panel.figures.size()==11,"Stats drawer")
	if OS.get_environment("HUD_CAPTURE"):
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png("/tmp/bag-preview.png")
	panel.tab.pressed.emit()
	await process_frame
	var a: Vector2 = panel.cells["0"].get_global_rect().get_center()
	var b: Vector2 = panel.cells["34"].get_global_rect().get_center()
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
	root.grab_focus()
	await process_frame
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
	_check(inspector.panel.visible and inspector.item.instanceId=="sample","New instance refreshes without a second hover delay")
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
	_check(c.snapshot.slots.get("34",{}).get("uid") == uid,"Mouse drag to empty slot")
	await _pointer(b,MOUSE_BUTTON_RIGHT,true)
	await _pointer(b,MOUSE_BUTTON_RIGHT,false)
	_check(c.snapshot.slots.get("off_hand",{}).get("uid") == uid,"Right-click equip")
	for id in ["7","8","9","10","11","12","13","14"]:
		panel.activate(id)
	_check(game.player.equipment.size() == 10 and panel.mannequin.equipment == game.player.equipment,"Character preview matches")
	_check(panel.cells["off_hand"].state == panel.cells["off_hand"].State.OCCUPIED,"Shield frame")
	_check(panel.cells["34"].state == panel.cells["34"].State.FREE,"Free bag frame")
	panel.activate("2")
	_check(panel.cells["off_hand"].state == panel.cells["off_hand"].State.OCCUPIED,"Occupied frame")
	_check(game.player.equipment.has("off_hand") and c.snapshot.slots.off_hand.uid == uid,"Scythe retains shield")
	var stack: Vector2 = panel.cells["17"].get_global_rect().get_center()
	var click := InputEventMouseButton.new()
	click.button_index = MOUSE_BUTTON_LEFT
	click.shift_pressed = true
	click.position = stack
	click.pressed = true
	root.push_input(click,true)
	await _pointer(stack,MOUSE_BUTTON_LEFT,false)
	_check(c.snapshot.slots["17"].count==5,"Shift-click split")
	await _move(stack,0)
	await _pointer(stack,MOUSE_BUTTON_LEFT,true)
	await _move(stack+Vector2(23,0),MOUSE_BUTTON_MASK_LEFT)
	await _move(Vector2(15,350),MOUSE_BUTTON_MASK_LEFT)
	await _pointer(Vector2(15,350),MOUSE_BUTTON_LEFT,false)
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
	audio.shutdown(1 if failures else 0)

func _screen_matrix(game, panel, menu, controls) -> void:
	var chat = load("res://scripts/chat.gd").new()
	chat.process_mode = Node.PROCESS_MODE_DISABLED
	game.add_child(chat)
	var hud = game.combat.hud
	var initial = controls.ui_scale
	var before = root.size
	var design = root.content_scale_size
	root.content_scale_size = Vector2i(1600,900)
	for resolution in [Vector2i(1024,600),Vector2i(1280,720),Vector2i(1366,768),Vector2i(1440,900),Vector2i(1920,1080)]:
		root.size = resolution
		await process_frame
		await process_frame
		_check(root.size == resolution,"Window size %s actual %s"%[resolution,root.size])
		for percent in range(65,126,5):
			controls.set_ui_scale(percent)
			await process_frame
			await process_frame
			var screen := root.get_visible_rect()
			var tag := "%s %d%% " % [resolution,percent]
			if resolution == Vector2i(1024,600) and percent == 125:
				await RenderingServer.frame_post_draw
				root.get_texture().get_image().save_png("/tmp/laptop-hud.png")
			var boxes := {
				"chat":chat.panel.get_global_rect(),"arrow":chat.collapse.get_global_rect(),
				"dock":panel.dock.get_global_rect(),"map":hud.get_node("Minimap").get_global_rect(),
				"player":Rect2(16,16,294,78),"party":Rect2(16,128,212,239),
				"target":hud.target_frame().grow(12),"buffs":Rect2(hud.size.x-406,18,170,168),
				"hotbar":Rect2(hud._hotbar_origin()-Vector2(6,6),Vector2(502,80))}
			for a in boxes:
				_check(screen.encloses(boxes[a]),tag+"clipped "+a+str(boxes[a]))
				for b in boxes:
					if a < b: _check(not boxes[a].intersects(boxes[b]),tag+a+" overlaps "+b)
			panel._toggle()
			panel._toggle_stats()
			_check(screen.encloses(panel.panel.get_global_rect().merge(panel.drawer.get_global_rect())),tag+"bag with stats")
			panel._toggle_stats()
			panel._toggle()
			var bench = game.town_services.bench
			bench.open()
			_check(screen.encloses(bench.window.get_global_rect()),tag+"bench")
			bench.cancel()
			for page in menu.pages:
				menu._show(page)
				await process_frame
				_check(screen.encloses(menu.window.get_global_rect()),tag+page)
				_check(menu.window.get_global_rect().encloses(menu.pages[page].get_global_rect()),tag+page+" content")
			menu.cancel()
			print("LAYOUT ",tag,screen.size)
	chat.queue_free()
	root.size = before
	root.content_scale_size = design
	controls.set_ui_scale(initial)
	await process_frame
	await process_frame
