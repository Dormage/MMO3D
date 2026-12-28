extends SceneTree
## Exercise real GUI capture, including scaled windows and containers that refresh in place.
const Style := preload("res://scripts/rpg_skin.gd")
var failures := 0

class Game extends Node:
	var free_cam := false
	func toggle_fullscreen() -> void: pass

func _initialize() -> void:
	_run.call_deferred()

func _check(ok: bool, message: String) -> void:
	if not ok:
		failures += 1
		push_error(message)

func _mouse(point: Vector2, down: bool) -> void:
	var event := InputEventMouseButton.new()
	event.button_index = MOUSE_BUTTON_LEFT
	event.button_mask = MOUSE_BUTTON_MASK_LEFT if down else 0
	event.position = point
	event.global_position = point
	event.pressed = down
	root.push_input(event,true)

func _drag(handle: Control, delta: Vector2) -> void:
	var start := handle.get_global_rect().get_center()
	_mouse(start,true)
	var event := InputEventMouseMotion.new()
	event.position = start+delta
	event.global_position = event.position
	event.button_mask = MOUSE_BUTTON_MASK_LEFT
	event.relative = delta
	root.push_input(event,true)
	_mouse(event.position,false)

func _exercise(ui: Control) -> void:
	await process_frame
	var panel: Control = ui.window
	var start := panel.position
	_drag(ui.heading,Vector2(7,8))
	var name: String = ui.get_script().resource_path
	_check(panel.position.distance_to(start+Vector2(7,8))<1.,name+" drag")
	var moved := panel.position
	ui._layout()
	_check(panel.position==moved,name+" relayout")
	_drag(ui.heading,Vector2(2000,2000))
	_check(panel.get_global_rect().end.is_equal_approx(ui.get_global_rect().end),name+" lower edge")
	_drag(ui.heading,Vector2(-2000,-2000))
	_check(panel.position==Vector2.ZERO,name+" upper edge")
	_check(not ui.heading.dragging,name+" release")
	for b in ui.window.find_children("*","Button",true,false):
		if b.is_visible_in_tree() and not b.text.is_empty():
			_check(b.has_meta("rpg_glow"),name+" style "+b.text)

func _run() -> void:
	var settings := root.get_node("Controls")
	var original_positions: Dictionary = settings.window_positions.duplicate()
	settings.window_positions.clear()
	var game := Game.new()
	root.add_child(game)
	var client = root.get_node("RegionState").inventory
	for kind in ["bank_panel","smith_panel","crafting_panel","refining_panel","auction_panel","trade_window","game_menu"]:
		var ui = load("res://scripts/"+kind+".gd").new()
		if kind=="game_menu": ui.game = game
		else: ui.client = client
		game.add_child(ui)
		ui.set_anchors_and_offsets_preset(Control.PRESET_TOP_LEFT)
		ui.size = Vector2(940,530)
		match kind:
			"game_menu": ui._show("Game menu")
			"refining_panel": ui.open(ui.recipe.first)
			"auction_panel": ui.open("browse")
			"trade_window":
				ui.receive({"id":1,"version":1,"name":"Scout","ready":false,"peerReady":false,
					"mine":{"items":[],"gold":0,"frozen":false},"theirs":{"items":[],"gold":12,"frozen":false}})
			_: ui.open()
		await _exercise(ui)
		if kind=="game_menu":
			var saved := ConfigFile.new()
			_check(saved.load(settings.FILE)==OK and saved.get_value("windows","game_menu",null)==Vector2.ZERO,"Position saved on release")
			ui._show("Controls")
			await process_frame
			_check(ui.window.position==Vector2.ZERO,"Controls retains position")
			_check(ui.window.get_global_rect().encloses(ui.pages.Controls.get_global_rect()),"Controls fits")
			ui._show("Nameplate settings")
			await process_frame
			_check(ui.window.get_global_rect().encloses(ui.pages["Nameplate settings"].get_global_rect()),"Nameplates fit")
			ui._show("Game settings")
			for button in ui.pages["Game settings"].get_children():
				if button is Button and button.text=="Reset window positions":
					button.pressed.emit()
			_check(settings.window_positions.is_empty() and ui.window.position.x>0,"Reset recentres active window")
			saved.clear()
			_check(saved.load(settings.FILE)==OK and not saved.has_section("windows"),"Reset persisted")
		if kind=="trade_window":
			ui.activate("bag18")
			var box = ui.quantity.get_parent()
			_drag(ui.quantity_heading,Vector2(-42,14))
			_check(box.position.x < 350 and ui.window.position==Vector2.ZERO,"Quantity popup moves independently")
		if kind=="auction_panel":
			var tab: Button = ui.tabs[0]
			var effect := Style.highlight(tab)
			ui._page(1)
			ui._page(0)
			_check(effect==Style.highlight(tab),"One effect across tab refreshes")
			tab.grab_focus()
			await create_timer(.22).timeout
			_check(effect.intensity()>.95,"Focus glow")
			tab.disabled = true
			_check(effect.intensity()==0,"No glow while disabled")
		ui.queue_free()
		await process_frame
	var bag = load("res://scripts/inventory_panel.gd").new()
	game.add_child(bag)
	bag.panel.show()
	bag._layout()
	_drag(bag.heading,Vector2(-2000,-2000))
	bag._toggle_stats()
	_check(bag.drawer.get_global_rect().position.is_zero_approx(),"Stats visible after drag")
	_check(bag.panel.position.y==0 and bag.heading.placed.is_finite(),"Inventory moves")
	bag.queue_free()
	await process_frame
	var chat = load("res://scripts/chat.gd").new()
	game.add_child(chat)
	chat.set_process_input(false)
	await process_frame
	var start: Vector2 = chat.panel.position
	_drag(chat.grip,Vector2(18,-22))
	chat._collapse(true)
	chat._collapse(false)
	_check(chat.panel.position==start+Vector2(18,-22),"Chat retains position")
	game.queue_free()
	await process_frame
	print("WINDOW_DRAG failures=",failures)
	settings.window_positions = original_positions
	settings.save()
	root.get_node("GameAudio").shutdown(1 if failures else 0)
