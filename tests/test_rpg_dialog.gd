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

func _run() -> void:
	var gallery = load("res://tests/dialog_gallery.tscn").instantiate()
	root.add_child(gallery)
	var dialog = gallery.dialog
	for frame in 5:
		await process_frame
	_check(has_group("rpg_modal") and dialog.visible,"Open Black Market")
	_key(KEY_1)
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
	dialog.cancel()
	gallery.queue_free()
	await process_frame
	print("RPG_DIALOG failures=",failures)
	quit(1 if failures else 0)
