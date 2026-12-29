extends "res://scripts/rpg_window.gd"

var client: Node
var column := VBoxContainer.new()
var notice := Label.new()
var server := LineEdit.new()
var pending_login := -1
var user := LineEdit.new()
var password := LineEdit.new()
var origins := preload("res://scripts/origin_picker.gd").new()
var draft := false
var entrance: Tween
var creator := preload("res://scripts/hero_creator.gd").new()
var hint := Label.new()
var zoom := Button.new()
var backdrop := ColorRect.new()
var gallery := Panel.new()
var portrait := preload("res://scripts/hero_portrait.gd").new()
var hero_name := Label.new()
var heroes: Array = []
var login := VBoxContainer.new()
var select := preload("res://scripts/hero_select.gd").new()
var address_row := HBoxContainer.new()
var connection := Label.new()
var inset: ColorRect
var reveal := Button.new()
var proceed := Button.new()
var switch_mode := LinkButton.new()
var prompt := Label.new()
var registering := false
var unavailable := false
var menu: Control
var settings := Button.new()

func _ready() -> void:
	super()
	select.client = client
	add_child(select)
	move_child(select,window.get_index())
	select.entered.connect(enter)
	select.create_requested.connect(_begin)
	select.switch_requested.connect(client.logout)
	add_child(origins)
	move_child(origins,window.get_index())
	origins.chosen.connect(_customize)
	origins.cancelled.connect(_cancel_creation)
	close.hide()
	window.size = Vector2(490, 490)
	inset = RpgStyle.surface(window, RpgStyle.Surface.LEATHER, Rect2(21, 62, 448, 328))
	window.add_child(column)
	column.position = Vector2(34, 74)
	column.size.x = 422
	column.add_theme_constant_override("separation", 13)
	column.add_child(notice)
	notice.add_theme_color_override("font_color", RpgStyle.PALE)
	notice.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	notice.custom_minimum_size.y = 46
	notice.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	column.add_child(login)
	login.add_theme_constant_override("separation", 10)
	_build_login()
	window.add_child(creator)
	creator.position = Vector2(34,66)
	creator.size = Vector2(464,585)
	creator.hide()
	creator.changed.connect(_change_look)
	creator.create_requested.connect(_create)
	creator.back_requested.connect(_back)
	creator.character.text_changed.connect(_title)
	window.add_child(gallery)
	gallery.position = Vector2(464, 28)
	gallery.size = Vector2(340, 434)
	gallery.add_theme_stylebox_override("panel", RpgStyle.box(Color("1d1420"), RpgStyle.GOLD, 10))
	gallery.hide()
	gallery.add_child(backdrop)
	backdrop.mouse_filter = MOUSE_FILTER_IGNORE
	backdrop.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	backdrop.material = ShaderMaterial.new()
	backdrop.material.shader = preload("res://shaders/hero_gallery.gdshader")
	gallery.add_child(portrait)
	portrait.position = Vector2(25, 45)
	portrait.size = Vector2(290, 364)
	for label_node in [hero_name, hint]:
		gallery.add_child(label_node)
		label_node.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		label_node.size.x = 340
		label_node.add_theme_color_override("font_color", RpgStyle.GOLD)
		label_node.mouse_filter = MOUSE_FILTER_IGNORE
	RpgStyle.heading(hero_name)
	hero_name.position.y = 14
	hero_name.add_theme_font_size_override("font_size", 22)
	hero_name.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	hint.text = "Drag to rotate"
	gallery.add_child(zoom)
	RpgStyle.gild(zoom)
	zoom.toggle_mode = true
	zoom.toggled.connect(_zoom)
	add_child(settings)
	settings.text = "Settings"
	settings.tooltip_text = "Settings and controls  ·  Esc"
	RpgStyle.gild(settings)
	# Loaded here: tests preload this window before the autoloads exist.
	menu = load("res://scripts/game_menu.gd").new()
	menu.lobby = self
	add_child(menu)
	settings.pressed.connect(menu._show.bind("Game menu"))
	menu.dismissed.connect(_refocus)
	_layout()
	show()
	user.grab_focus.call_deferred()

func _refocus() -> void:
	if login.is_visible_in_tree():
		(user if user.text.is_empty() else password).grab_focus()
	else:
		select.focus_card()

func _build_login() -> void:
	window.add_child(connection)
	connection.position = Vector2(274, 21)
	connection.size = Vector2(148, 32)
	connection.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	connection.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	connection.mouse_filter = MOUSE_FILTER_IGNORE
	connection.add_theme_font_size_override("font_size", 16)
	login.add_child(address_row)
	address_row.visible = get_node("/root/RegionState").developer_mode()
	address_row.add_theme_constant_override("separation", 8)
	_field(address_row, server, "Server address", 256)
	server.size_flags_horizontal = SIZE_EXPAND_FILL
	server.text_changed.connect(func(_value): pending_login = -1)
	server.text_submitted.connect(func(_value): _connect_server())
	_button(address_row, "Connect", _connect_server)
	_labeled_field(user, "Account name", 24)
	_labeled_field(password, "Password", 128)
	password.secret = true
	password.text_submitted.connect(func(_value): _proceed())
	user.text_submitted.connect(func(_value): password.grab_focus())
	login.add_child(proceed)
	RpgStyle.gild(proceed, true)
	proceed.custom_minimum_size.y = 46
	proceed.add_theme_font_size_override("font_size", 20)
	for state in ["normal", "hover", "pressed"]:
		var face := proceed.get_theme_stylebox(state) as StyleBoxFlat
		face.bg_color = Color("c88b42") if state == "pressed" else Color("efbd69")
		proceed.add_theme_color_override("font_color" if state == "normal" else "font_" + state + "_color", RpgStyle.INK)
	proceed.add_theme_color_override("font_focus_color", RpgStyle.INK)
	proceed.pressed.connect(_proceed)
	var footer := HBoxContainer.new()
	login.add_child(footer)
	footer.alignment = BoxContainer.ALIGNMENT_CENTER
	footer.custom_minimum_size.y = 31
	footer.add_theme_constant_override("separation", 8)
	footer.add_child(prompt)
	prompt.add_theme_color_override("font_color", RpgStyle.MUTED)
	footer.add_child(switch_mode)
	switch_mode.add_theme_color_override("font_color", RpgStyle.GOLD)
	switch_mode.underline = LinkButton.UNDERLINE_MODE_ON_HOVER
	switch_mode.pressed.connect(func():
		if client.busy:
			return
		registering = not registering
		pending_login = -1
		_mask_password()
		_update_form()
		if not unavailable and client.connected:
			_instructions()
		user.grab_focus()
	)
	connecting()

func _labeled_field(field: LineEdit, title: String, limit: int) -> void:
	var group := VBoxContainer.new()
	login.add_child(group)
	var label := Label.new()
	group.add_child(label)
	label.text = title
	label.add_theme_color_override("font_color", RpgStyle.GOLD)
	var row := HBoxContainer.new()
	group.add_child(row)
	_field(row, field, "", limit)
	field.accessibility_name = title
	field.size_flags_horizontal = SIZE_EXPAND_FILL
	if field == password:
		row.add_child(reveal)
		RpgStyle.gild(reveal)
		reveal.custom_minimum_size.x = 68
		reveal.text = "Show"
		reveal.toggle_mode = true
		reveal.toggled.connect(func(on):
			password.secret = not on
			reveal.text = "Hide" if on else "Show"
		)

func _mask_password() -> void:
	reveal.button_pressed = false
	password.secret = true

func _update_form() -> void:
	heading.text = "Create account" if registering else "Welcome back"
	proceed.text = "Create account" if registering else "Sign in"
	if unavailable:
		proceed.text = "Retry connection"
	prompt.text = "Already registered?" if registering else "New to MMOBPG?"
	switch_mode.text = "Sign in" if registering else "Create account"
	proceed.disabled = client.busy
	server.editable = not client.busy
	user.editable = not client.busy
	password.editable = not client.busy
	switch_mode.disabled = client.busy

func _proceed() -> void:
	if unavailable:
		_connect_server()
	else:
		submit(registering, registering)

func _status(title: String, color: Color) -> void:
	connection.text = "●  " + title
	connection.add_theme_color_override("font_color", color)

func _instructions() -> void:
	notice.modulate = Color.WHITE
	if not client.endpoint.begins_with("wss://"):
		notice.text = "Unencrypted test server. Use a test password."
	elif registering:
		notice.text = "Choose a name with 3–24 letters, numbers or underscores."
	else:
		notice.text = "Sign in to choose your character."

func connecting() -> void:
	unavailable = false
	_update_form()
	_status("Connecting…", RpgStyle.GOLD)
	notice.modulate = Color.WHITE
	notice.text = "Connecting to the game server…"

func auth_response(message: String, success: bool) -> void:
	_update_form()
	notice.text = message
	notice.modulate = Color.WHITE if success else Color("ffae99")
	if not success:
		password.grab_focus()

func _layout() -> void:
	settings.size = Vector2(112,38)
	settings.position = Vector2(size.x-settings.size.x-20,20)
	connection.visible = login.visible
	inset.visible = login.visible
	heading.add_theme_font_size_override("font_size", 25 if login.visible else 20)
	window.size = Vector2(490, 462 if address_row.visible else 412)
	inset.size.y = window.size.y - 83
	if creator.visible:
		window.size = Vector2(944,680)
		gallery.position = Vector2(520,32)
		gallery.size = Vector2(392,616)
		portrait.size = Vector2(368,480)
		portrait.position = (gallery.size-portrait.size)*.5
		hero_name.size.x = gallery.size.x-30
		hero_name.position = Vector2(15,18)
		hint.size.x = gallery.size.x*.54
		hint.position = Vector2(4,gallery.size.y-44)
		zoom.size = Vector2(134,35)
		zoom.position = Vector2(gallery.size.x*.75-67,gallery.size.y-51)
	var factor := minf(1.0, minf(size.x / (window.size.x + 32), size.y / (window.size.y+32)))
	if login.visible:
		# Keep the fields readable on small displays without obscuring the hero.
		var pixels := get_viewport().get_screen_transform().get_scale().x
		var preferred := clampf(1.0 / maxf(.1, pixels), 1.0, 1.3)
		factor = minf(preferred, minf(size.x * .41 / window.size.x, size.y * .56 / window.size.y))
	window.scale = Vector2.ONE * factor
	var initial := (size - window.size * factor) / 2.0
	if creator.visible:
		# Leave more of the city visible on the right, especially on ultrawide.
		initial.x = minf(initial.x, size.x * .06)
	if login.visible:
		initial.x = size.x * .045
		initial.y = size.y * .94 - window.size.y * factor
	heading.size = Vector2(445, 60)
	heading.place(size,initial)

func _field(parent: Control, field: LineEdit, hint: String, limit: int) -> void:
	parent.add_child(field)
	field.placeholder_text = hint
	field.max_length = limit
	field.custom_minimum_size.y = 40
	RpgStyle.field(field)

func _button(parent: Control, title: String, action: Callable, primary := false) -> void:
	var button := Button.new()
	parent.add_child(button)
	button.text = title
	RpgStyle.gild(button, primary)
	button.pressed.connect(action)

func _connect_server() -> void:
	pending_login = -1
	client.connect_server(server.text)

func connection_error(message: String) -> void:
	pending_login = -1
	unavailable = true
	_mask_password()
	_reset_creation()
	column.show()
	gallery.hide()
	heroes = []
	select.hide()
	login.show()
	_update_form()
	_layout()
	_status("Offline", Color("ffad94"))
	notice.modulate = Color("ffbfad")
	notice.text = message
	if not menu.visible:
		proceed.grab_focus()

func server_ready() -> void:
	unavailable = false
	_update_form()
	_status("Online", Color("96e9bd"))
	_instructions()
	if proceed.has_focus():
		user.grab_focus()
	if pending_login >= 0:
		var mode := pending_login
		pending_login = -1
		submit(mode>0,mode==2)

func submit(register: bool, choose_first := false) -> void:
	if client.busy or not login.visible:
		return
	var account := user.text.strip_edges()
	if account.is_empty() or password.text.strip_edges().is_empty():
		notice.text = "Enter your account name and password."
		(user if account.is_empty() else password).grab_focus()
		return
	if register and (account.length() < 3 or not ("a" + account).is_valid_ascii_identifier()):
		notice.text = "Use 3–24 letters, numbers or underscores for your account name."
		user.grab_focus()
		return
	if not client.connected or client.server_url(server.text) != client.endpoint:
		pending_login = 2 if choose_first else int(register)
		if unavailable or client.server_url(server.text) != client.endpoint:
			client.connect_server(server.text)
		return
	if client.authenticate(account, password.text, register, choose_first):
		password.clear()
		_mask_password()
		_update_form()
		notice.modulate = Color.WHITE
		notice.text = "Creating account…" if register else "Signing in…"

func show_roster(message: String, entries: Array) -> void:
	if creator.visible and entries.size() == heroes.size():
		creator.feedback.text = message
		creator.create.disabled = false
		creator.back.disabled = false
		return
	_reset_creation()
	notice.text = message
	login.hide()
	window.hide()
	heroes = entries
	if heroes.is_empty():
		select.hide()
		_begin()
		return
	select.open(heroes,message)

func _zoom(close_up: bool) -> void:
	zoom.text = "Full view" if close_up else "Face view"
	backdrop.material.set_shader_parameter("close_up",close_up)
	portrait.focus_face(close_up)

func _begin() -> void:
	if client.busy:
		return
	if heroes.size()>=8:
		return
	window.hide()
	var focused := get_viewport().gui_get_focus_owner()
	if focused:
		focused.release_focus()
	origins.open(heroes.is_empty())
	# The map fades in over the hero, then hides them.
	origins.transition.finished.connect(select.hide)

func _customize(city: String) -> void:
	select.hide()
	window.show()
	heading.text = "Create your character"
	column.hide()
	creator.show()
	gallery.show()
	_layout()
	if not portrait.mannequin:
		portrait.build()
	portrait.dress({})
	portrait.facing = -.18
	portrait.mannequin.rotation.y = portrait.facing
	zoom.set_pressed_no_signal(false)
	_zoom(false)
	creator.home.text = origins.CITIES[city].title
	if not draft:
		creator.begin(user.text if heroes.is_empty() else "")
		draft = true
	else:
		creator.character.grab_focus()
	window.modulate.a = 0.
	entrance = create_tween().set_pause_mode(Tween.TWEEN_PAUSE_PROCESS)
	entrance.tween_property(window,"modulate:a",1.,.32)
	_title(creator.character.text)

func _title(value: String) -> void:
	hero_name.text = value if not value.is_empty() else "New adventurer"

func _change_look(code: int) -> void:
	portrait.mannequin.set_look(code)

func _back() -> void:
	if client.busy:
		return
	window.hide()
	creator.hide()
	origins.open(heroes.is_empty(),true)

func _reset_creation() -> void:
	if entrance:
		entrance.kill()
	window.modulate.a = 1.
	draft = false
	origins.reset()
	creator.hide()
	window.show()

func _cancel_creation() -> void:
	if client.busy or origins.selected:
		return
	if heroes.is_empty():
		client.logout()
		return
	_reset_creation()
	window.hide()
	select.show()
	select.focus_card()

func _create() -> void:
	if not creator.visible or not origins.selected or client.busy:
		return
	var title := creator.character.text.strip_edges()
	if title.length()<3 or title.length()>24 or not ("a"+title).is_valid_ascii_identifier():
		creator.feedback.text = "Use 3–24 letters, numbers or underscores."
		return
	if client.create_character(title,client.REGIONS[origins.selected],creator.code):
		creator.feedback.text = "Creating character…"
		creator.create.disabled = true
		creator.back.disabled = true

func enter(index: int) -> void:
	client.enter_character(heroes[index].id, heroes[index].region)
