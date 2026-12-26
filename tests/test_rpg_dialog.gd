extends SceneTree

var failures := 0

func _initialize() -> void:
	_run.call_deferred()

func _check(ok: bool, message: String) -> void:
	if not ok:
		failures += 1
		push_error(message)

func _key(code: Key) -> void:
	var event := InputEventKey.new()
	event.keycode = code
	event.pressed = true
	root.push_input(event,true)
	event.pressed = false
	root.push_input(event,true)

func _pointer(point: Vector2, down: bool) -> void:
	var event := InputEventMouseButton.new()
	event.button_index = MOUSE_BUTTON_LEFT
	event.button_mask = MOUSE_BUTTON_MASK_LEFT if down else 0
	event.position = point
	event.global_position = point
	event.pressed = down
	root.push_input(event,true)

func _drag(dialog: Control, delta: Vector2) -> void:
	var start: Vector2 = dialog.heading.get_global_rect().get_center()
	_pointer(start,true)
	var motion := InputEventMouseMotion.new()
	motion.position = start+delta
	motion.global_position = motion.position
	motion.relative = delta
	motion.button_mask = MOUSE_BUTTON_MASK_LEFT
	root.push_input(motion,true)
	_pointer(motion.position,false)
	for i in 3:
		await process_frame

func _run() -> void:
	var settings := root.get_node("Controls")
	var original_positions: Dictionary = settings.window_positions.duplicate()
	settings.window_positions.clear()
	var gallery = load("res://tests/dialog_gallery.tscn").instantiate()
	root.add_child(gallery)
	var dialog = gallery.dialog
	for frame in 5:
		await process_frame
	_check(has_group("rpg_modal") and dialog.visible,"Open Black Market")
	_check(dialog.window.size.x<=430 and dialog.body.get_theme_font_size("font_size")<=15,"Compact dialogue")
	var expected: Vector2 = dialog.window.position+Vector2(-55,35)
	await _drag(dialog,Vector2(-55,35))
	_check(dialog.window.position==expected and not dialog.heading.dragging,"Drag from header")
	_key(KEY_1)
	for i in 4:
		await process_frame
	_check(dialog.window.position==expected,"New page retains dragged position")
	_check(gallery.page == "buy","Number maps to option ID 11")
	_key(KEY_1)
	_check(dialog.visible and gallery.page == "buy","Disabled purchase")
	_key(KEY_TAB)
	_key(KEY_ENTER)
	_check(gallery.page == "market","Tab skips disabled options")
	_key(KEY_2)
	_check(gallery.page == "sell","Back to market and sell")
	_key(KEY_ESCAPE)
	_check(not has_group("rpg_modal") and not dialog.visible,"Dismiss")
	gallery.open("bench")
	_key(KEY_2)
	_check(gallery.page == "refine","Open refining")
	var entries := []
	for i in 12:
		entries.append({"id":i+1,"text":"A long option that wraps on small screens"})
	dialog.present("Station","Take a seat by the forge. ".repeat(20),entries,600)
	for bounds in [Vector2(320,210),Vector2(800,600)]:
		dialog.set_anchors_and_offsets_preset(Control.PRESET_TOP_LEFT)
		dialog.size = bounds
		for frame in 8:
			await process_frame
		_check(Rect2(Vector2.ZERO,bounds).encloses(Rect2(dialog.window.position,dialog.window.size*dialog.window.scale)),"Menu fits")
		_check(dialog.scroll.get_v_scroll_bar().visible,"Long page scrolls")
		await _drag(dialog,Vector2(900,900))
		var limit: Vector2 = bounds-dialog.window.size*dialog.window.scale
		_check(dialog.window.position.is_equal_approx(limit),"Drag stays within screen")
		await _drag(dialog,Vector2(-900,-900))
		_check(dialog.window.position==Vector2.ZERO,"Drag to top left")
		await _drag(dialog,Vector2(10,12))
		_check(dialog.window.position.distance_to(Vector2(10,12)) < 1.,"Scaled drag tracks mouse")
	dialog.present("Trader","",[{ "id":1, "text":"Interact" }],225,Vector2(790,590))
	for i in 4:
		await process_frame
	_check(dialog.window.get_global_rect().end.is_equal_approx(dialog.size),"Context menu anchored to click")
	_check(not dialog.heading.visible and not dialog.close.visible,"Context menu hides header")
	_key(KEY_TAB)
	_check(root.gui_get_focus_owner()==dialog.stack.get_child(1),"Context menu keyboard navigation")
	dialog.cancel()
	gallery.queue_free()
	await process_frame
	print("RPG_DIALOG failures=",failures)
	settings.window_positions = original_positions
	settings.save()
	quit(1 if failures else 0)
