extends "res://scripts/rpg_window.gd"

var game: Node
var pages := {}
var capture := 0
var buttons := {}
var note := Label.new()
var page := ""
var graphics := OptionButton.new()

func _page(title: String) -> VBoxContainer:
	var box := VBoxContainer.new()
	box.position = Vector2(32,74)
	box.add_theme_constant_override("separation",10)
	window.add_child(box)
	pages[title] = box
	return box

func _button(box: Control, title: String, action: Callable, primary := false) -> Button:
	var b := Button.new()
	b.text = title
	RpgStyle.gild(b,primary)
	b.pressed.connect(action)
	box.add_child(b)
	return b

func _label(box: Control, title: String, width := 0) -> Label:
	var l := Label.new()
	l.text = title
	l.custom_minimum_size.x = width
	l.add_theme_color_override("font_color",RpgStyle.PALE)
	box.add_child(l)
	return l

func _ready() -> void:
	super()
	var main := _page("Game menu")
	_button(main,"Resume",cancel,true)
	add_to_group("game_menu")
	for title in ["Game settings","Graphics settings","Sound settings","Controls"]:
		_button(main,title,_show.bind(title))
	_button(main,"Exit to menu",_exit_menu)
	_button(main,"Quit game",_show.bind("Leave the game?"))
	var confirm := _page("Leave the game?")
	_button(confirm,"Return to game",cancel,true)
	_button(confirm,"Quit to desktop",GameAudio.shutdown)
	var prefs := _page("Game settings")
	_scale_setting(prefs)
	_option(prefs,"NPC nameplates","npcs")
	_option(prefs,"Enemy nameplates","enemies")
	_option(prefs,"Effects above health bars","bar_effects")
	_button(prefs,"Back",_show.bind("Game menu"))
	var settings := _page("Sound settings")
	for bus in Controls.volumes:
		var row := HBoxContainer.new()
		settings.add_child(row)
		_label(row,bus,150)
		var slider := HSlider.new()
		row.add_child(slider)
		slider.size_flags_horizontal = SIZE_EXPAND_FILL
		slider.custom_minimum_size.y = 42
		slider.value = Controls.volumes[bus]
		var percent := _label(row,"%d%%" % slider.value,64)
		percent.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		slider.value_changed.connect(_volume.bind(bus,percent))
	_button(settings,"Back",_show.bind("Game menu"))
	settings = _page("Graphics settings")
	var line := HBoxContainer.new()
	settings.add_child(line)
	_label(line,"Graphics",150)
	line.add_child(graphics)
	graphics.size_flags_horizontal = SIZE_EXPAND_FILL
	RpgStyle.gild(graphics)
	graphics.add_item("Low",1)
	graphics.add_item("Medium",0)
	graphics.add_item("High",2)
	graphics.item_selected.connect(func(i): game.set_quality(graphics.get_item_id(i)))
	_option(settings,"Particle effects","particles")
	_button(settings,"Toggle fullscreen / windowed",game.toggle_fullscreen)
	_button(settings,"Back",_show.bind("Game menu"))
	var controls := _page("Controls")
	controls.add_child(note)
	note.add_theme_color_override("font_color",RpgStyle.PALE)
	var scroll := ScrollContainer.new()
	scroll.custom_minimum_size.y = 377
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	controls.add_child(scroll)
	var list := VBoxContainer.new()
	list.size_flags_horizontal = SIZE_EXPAND_FILL
	scroll.add_child(list)
	for id in Controls.ACTIONS:
		var row := HBoxContainer.new()
		list.add_child(row)
		_label(row,Controls.ACTIONS[id]).size_flags_horizontal = SIZE_EXPAND_FILL
		var b := _button(row,Controls.label(id),_capture.bind(id))
		b.custom_minimum_size.x = 190
		buttons[id] = b
	_button(controls,"Restore default keys",_reset)
	_button(controls,"Back",_show.bind("Game menu"))
	_layout()

func _layout() -> void:
	var dim := Vector2(560,610 if page=="Controls" else 470)
	for title in pages:
		pages[title].visible = title==page
		pages[title].size.x = dim.x-64
	window.size = dim
	var factor := minf(1.0,minf(size.x/(dim.x+24),size.y/(dim.y+24)))
	window.scale = Vector2.ONE*factor
	window.position = (size-dim*factor)*.5
	heading.size = Vector2(dim.x-100,40)
	close.position = Vector2(dim.x-55,21)

func _show(title: String) -> void:
	_refresh_keys()
	page = title
	heading.text = title
	graphics.select(graphics.get_item_index(Controls.quality))
	_layout()
	show()

func _volume(value: float,bus: String,percent: Label) -> void:
	Controls.volume(bus,int(value))
	percent.text = "%d%%" % value
	Controls.save()

func _refresh_keys() -> void:
	capture = 0
	note.text = "Click a key to change it. Keys in use will swap."
	for id in buttons:
		buttons[id].text = Controls.label(id)

func _capture(id: int) -> void:
	_refresh_keys()
	capture = id
	buttons[id].text = "Press a key…"
	note.text = "Esc cancels. Press a key or right, middle or side mouse button."

func _reset() -> void:
	Controls.keys.clear()
	Controls.bindings_changed.emit()
	Controls.save()
	_refresh_keys()

func _input(e: InputEvent) -> void:
	if e is InputEventMouseButton and Controls.MOUSE.has(e.button_index):
		var code: int = Controls.MOUSE_BASE+e.button_index
		if visible and capture and e.pressed:
			var action := capture
			_refresh_keys()
			note.text = Controls.bind_key(action,code)
			get_viewport().set_input_as_handled()
		elif not visible and Controls.original(code) and not get_tree().has_group("rpg_modal") and not get_viewport().gui_get_hovered_control():
			var key := InputEventKey.new()
			key.keycode = code
			key.pressed = e.pressed
			get_viewport().set_input_as_handled()
			get_viewport().push_input(key)
		return
	if not e is InputEventKey or not e.pressed or e.echo:
		return
	if visible and capture:
		var id := capture
		_refresh_keys()
		if e.keycode!=KEY_ESCAPE:
			note.text = Controls.bind_key(id,e.keycode)
	elif e.keycode==KEY_ESCAPE:
		if visible:
			if page=="Game menu":
				cancel()
			else:
				_show("Game menu")
		elif get_tree().has_group("rpg_modal") or (game.equipment_panel and game.equipment_panel.panel.visible):
			return
		else:
			_show("Game menu")
	else:
		return
	get_viewport().set_input_as_handled()

func _scale_setting(box: Control) -> void:
	var row := HBoxContainer.new()
	box.add_child(row)
	_label(row,"UI scale",150)
	var slider := HSlider.new()
	row.add_child(slider)
	slider.size_flags_horizontal = SIZE_EXPAND_FILL
	slider.custom_minimum_size.y = 42
	slider.min_value = 65
	slider.max_value = 125
	slider.step = 5
	slider.value = Controls.ui_scale
	var percent := _label(row,"%d%%" % slider.value,64)
	percent.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	# Keep the slider under the pointer until the drag finishes.
	var apply := func():
		Controls.set_ui_scale(int(slider.value))
		Controls.save()
	slider.value_changed.connect(func(value):
		percent.text = "%d%%" % value
		if not Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT): apply.call())
	slider.drag_ended.connect(func(_changed): apply.call())

func _option(box: Control, title: String, option: String) -> void:
	var check := CheckButton.new()
	check.text = title
	check.button_pressed = Controls.options[option]
	check.toggled.connect(func(on): Controls.change(option,on))
	box.add_child(check)

func _exit_menu() -> void:
	cancel()
	if game.player.network:
		game.player.network.logout()
	else:
		RegionState.reload_game_scene("res://boot.tscn")
