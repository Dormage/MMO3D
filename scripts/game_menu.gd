extends "res://scripts/rpg_window.gd"

const PAGE_HEIGHT := {
	"Game menu":416, "Game settings":379, "Nameplate settings":470, "Graphics settings":414,
	"Sound settings":354, "Controls":615, "Leave the game?":191
}
## The running world, or nothing on the login screens, where lobby is set.
var game: Node
var lobby: Control
var pages := {}
var leather: ColorRect
var capture := 0
var buttons := {}
var note := Label.new()
var page := ""
var fps := LineEdit.new()
var graphics := OptionButton.new()
var nameplate_buttons := {}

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
	b.custom_minimum_size.y = 35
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
	leather = RpgStyle.surface(window,RpgStyle.Surface.LEATHER,Rect2(19,58,10,10))
	var main := _page("Game menu")
	_button(main,"Resume" if game else "Close",cancel,true)
	add_to_group("game_menu")
	for title in ["Game settings","Graphics settings","Sound settings","Controls"]:
		_button(main,title,_show.bind(title))
	if game:
		if RegionState.inventory.remote:
			_button(main,"Switch character",_switch_character)
		_button(main,"Exit to menu",_exit_menu)
	_button(main,"Quit game",_show.bind("Leave the game?"))
	var confirm := _page("Leave the game?")
	_button(confirm,"Return to game" if game else "Stay",cancel,true)
	_button(confirm,"Quit to desktop",GameAudio.shutdown)
	var prefs := _page("Game settings")
	_scale_setting(prefs)
	_option(prefs,"Effects above health bars","bar_effects")
	_button(prefs,"Nameplates",_show.bind("Nameplate settings"))
	_button(prefs,"Reset window positions",Controls.reset_window_positions)
	_button(prefs,"Back",_show.bind("Game menu"))
	var plates := _page("Nameplate settings")
	_nameplate_page(plates)
	var settings := _page("Sound settings")
	for bus in Controls.volumes:
		var row := HBoxContainer.new()
		settings.add_child(row)
		_label(row,bus,150)
		var slider := HSlider.new()
		row.add_child(slider)
		RpgStyle.slider(slider)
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
	graphics.item_selected.connect(func(i): _set_quality(graphics.get_item_id(i)))
	var limit := HBoxContainer.new()
	settings.add_child(limit)
	_label(limit,"Max FPS",150)
	limit.add_child(fps)
	RpgStyle.field(fps)
	fps.accessibility_name = "Max FPS"
	fps.text = str(Controls.max_fps)
	fps.virtual_keyboard_type = LineEdit.KEYBOARD_TYPE_NUMBER
	fps.select_all_on_focus = true
	fps.custom_minimum_size = Vector2(92,36)
	fps.text_submitted.connect(func(_value): fps.release_focus())
	fps.focus_exited.connect(_apply_fps)
	_label(limit,"   10–1000 or 0 for no cap").add_theme_font_size_override("font_size",14)
	_option(settings,"Particle effects","particles")
	_option(settings,"Camera shake","camera_shake")
	_option(settings,"Hit flashes","hit_flash")
	_button(settings,"Toggle fullscreen / windowed",Controls.toggle_fullscreen)
	_button(settings,"Back",_show.bind("Game menu"))
	var controls := _page("Controls")
	controls.add_child(note)
	note.add_theme_font_size_override("font_size",14)
	note.custom_minimum_size.x = 436
	note.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	note.add_theme_color_override("font_color",RpgStyle.PALE)
	var scroll := ScrollContainer.new()
	scroll.custom_minimum_size.y = 350
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	controls.add_child(scroll)
	RpgStyle.scrollbar(scroll.get_v_scroll_bar())
	var list := VBoxContainer.new()
	list.size_flags_horizontal = SIZE_EXPAND_FILL
	scroll.add_child(list)
	for id in Controls.ACTIONS:
		var row := HBoxContainer.new()
		list.add_child(row)
		_label(row,Controls.ACTIONS[id]).size_flags_horizontal = SIZE_EXPAND_FILL
		var b := _button(row,Controls.tag(id),_capture.bind(id))
		b.custom_minimum_size.x = 190
		buttons[id] = b
		row.visible = Controls.gm or id not in Controls.GM_ONLY
		Controls.gm_changed.connect(func() -> void: row.visible = Controls.gm or id not in Controls.GM_ONLY)
	_button(controls,"Restore default keys",_reset)
	_button(controls,"Back",_show.bind("Game menu"))
	_layout()

func _layout() -> void:
	var dim := Vector2(720 if page=="Nameplate settings" else 500,PAGE_HEIGHT.get(page,416))
	if page=="Game menu" and not game:
		dim.y -= 45 # No "Exit to menu" there.
	elif page=="Game menu" and RegionState.inventory.remote:
		dim.y += 45
	leather.size = dim-Vector2(38,77)
	for title in pages:
		pages[title].visible = title==page
		pages[title].size = Vector2(dim.x-64,dim.y-110)
	window.size = dim
	var factor := minf(1.0,minf(size.x/(dim.x+24),size.y/(dim.y+24)))
	window.scale = Vector2.ONE*factor
	_center()
	heading.size = Vector2(dim.x-63,58)
	close.position = Vector2(dim.x-55,21)

func _show(title: String) -> void:
	_refresh_keys()
	page = title
	heading.text = title
	graphics.select(graphics.get_item_index(Controls.quality))
	if title == "Nameplate settings":
		_sync_nameplate_buttons()
	_layout()
	show()

func _set_quality(level: int) -> void:
	if game:
		game.set_quality(level)
	else:
		Controls.quality = level
		Controls.save()

func _apply_fps() -> void:
	var value := fps.text.strip_edges()
	if value.is_valid_int() and value.length() <= 4:
		Controls.set_max_fps(value.to_int())
	fps.text = str(Controls.max_fps)

func _volume(value: float,bus: String,percent: Label) -> void:
	Controls.volume(bus,int(value))
	percent.text = "%d%%" % value
	Controls.save()

func _refresh_keys() -> void:
	capture = 0
	note.text = "Click a key to change it. Keys in use will swap."
	for id in buttons:
		buttons[id].text = Controls.tag(id)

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
	if not e is InputEventKey or not e.pressed or e.echo or _chatting():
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
		elif _escape_taken():
			return
		else:
			_show("Game menu")
	else:
		return
	get_viewport().set_input_as_handled()

## Escape closes whatever else is open first.
func _escape_taken() -> bool:
	if not game:
		return not lobby.is_visible_in_tree() or lobby.origins.visible
	return get_tree().has_group("rpg_modal") or (game.equipment_panel and game.equipment_panel.panel.visible)

func _scale_setting(box: Control) -> void:
	var row := HBoxContainer.new()
	box.add_child(row)
	_label(row,"UI scale",150)
	var slider := HSlider.new()
	row.add_child(slider)
	RpgStyle.slider(slider)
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

func _nameplate_page(box: Control) -> void:
	var grid := GridContainer.new()
	grid.columns = 4
	grid.add_theme_constant_override("h_separation", 10)
	grid.add_theme_constant_override("v_separation", 8)
	box.add_child(grid)
	for title in ["Category","Name","Subtitle","Health bar"]:
		var header := _label(grid,title,90 if title=="Category" else 160)
		header.add_theme_color_override("font_color",RpgStyle.GOLD)
	var names := ["Self","Players","Mobs","NPCs","Target"]
	for category in Nameplates.CATEGORIES:
		_label(grid,names[category],90)
		grid.add_child(_nameplate_dropdown(category,"name",Nameplates.VISIBILITY_LABELS))
		if category == Nameplates.Category.MOB:
			var unused := OptionButton.new()
			RpgStyle.gild(unused)
			unused.add_item("Not used")
			unused.disabled = true
			unused.custom_minimum_size.x = 160
			grid.add_child(unused)
		else:
			grid.add_child(_nameplate_dropdown(category,"subtitle",Nameplates.VISIBILITY_LABELS))
		grid.add_child(_nameplate_dropdown(category,"hp",Nameplates.HP_BAR_LABELS))
	var bottom := HBoxContainer.new()
	bottom.add_theme_constant_override("separation",10)
	box.add_child(bottom)
	_button(bottom,"Defaults",_reset_nameplates)
	var spacer := Control.new()
	spacer.size_flags_horizontal = SIZE_EXPAND_FILL
	bottom.add_child(spacer)
	_button(bottom,"Back",_show.bind("Game settings"))

func _nameplate_dropdown(category: int, field: String, labels: Array) -> OptionButton:
	var button := OptionButton.new()
	RpgStyle.gild(button)
	button.custom_minimum_size.x = 160
	for title in labels:
		button.add_item(title)
	button.select(int(Nameplates.settings[category][field]))
	button.item_selected.connect(func(index): Nameplates.change(category,field,index))
	if not nameplate_buttons.has(category):
		nameplate_buttons[category] = {}
	nameplate_buttons[category][field] = button
	return button

func _sync_nameplate_buttons() -> void:
	for category in nameplate_buttons:
		for field in nameplate_buttons[category]:
			nameplate_buttons[category][field].select(int(Nameplates.settings[category][field]))

func _reset_nameplates() -> void:
	Nameplates.reset_to_defaults()
	_sync_nameplate_buttons()

func _option(box: Control, title: String, option: String) -> void:
	var check := CheckButton.new()
	RpgStyle.gild(check,false,12.,12.)
	check.custom_minimum_size.y = 35
	check.add_theme_color_override("button_checked_color",RpgStyle.GOLD)
	check.add_theme_color_override("button_unchecked_color",RpgStyle.MUTED)
	check.text = title
	check.button_pressed = Controls.options[option]
	check.toggled.connect(func(on): Controls.change(option,on))
	box.add_child(check)

func _switch_character() -> void:
	if game.player.network and game.player.network.switch_character():
		cancel()

func _exit_menu() -> void:
	cancel()
	if game.player.network:
		game.player.network.logout()
	else:
		RegionState.reload_game_scene("res://boot.tscn")
