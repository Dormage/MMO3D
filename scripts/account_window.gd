extends "res://scripts/rpg_window.gd"

var client: Node
var column := VBoxContainer.new()
var notice := Label.new()
var server := LineEdit.new()
var pending_login := -1
var user := LineEdit.new()
var password := LineEdit.new()
var creator := preload("res://scripts/hero_creator.gd").new()
var hint := Label.new()
var zoom := Button.new()
var backdrop := ColorRect.new()
var roster := ItemList.new()
var gallery := Panel.new()
var portrait := preload("res://scripts/hero_portrait.gd").new()
var hero_name := Label.new()
var heroes: Array = []
var login := VBoxContainer.new()
var selection := VBoxContainer.new()

func _ready() -> void:
	super()
	close.hide()
	window.size = Vector2(490, 490)
	window.add_child(column)
	column.position = Vector2(34, 74)
	column.size.x = 422
	column.add_theme_constant_override("separation", 13)
	column.add_child(notice)
	notice.add_theme_color_override("font_color", RpgStyle.PALE)
	notice.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	notice.custom_minimum_size.y = 46
	for page in [login, selection]:
		column.add_child(page)
		page.add_theme_constant_override("separation", 10)
	selection.hide()
	heading.text = "Welcome, traveller"
	notice.text = "Sign in or create a local account. Choose a name with 3–24 letters, numbers or underscores."
	var address_row := HBoxContainer.new()
	login.add_child(address_row)
	var label := Label.new()
	label.text = "Server"
	label.add_theme_color_override("font_color",RpgStyle.PALE)
	address_row.add_child(label)
	_field(address_row, server, "LAN IP or host:port", 256)
	server.size_flags_horizontal = SIZE_EXPAND_FILL
	server.text_changed.connect(func(_value): pending_login = -1)
	server.text_submitted.connect(func(_value): _connect_server())
	_button(address_row, "Connect", _connect_server)
	_field(login, user, "Account name", 24)
	_field(login, password, "Password", 128)
	password.secret = true
	password.text_submitted.connect(func(_value): submit(false))
	user.text_submitted.connect(func(_value): password.grab_focus())
	_button(login, "Sign in", submit.bind(false), true)
	_button(login, "Create account", submit.bind(true,true))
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
	roster.item_selected.connect(_preview)
	selection.add_child(roster)
	roster.custom_minimum_size.y = 167
	roster.add_theme_stylebox_override("panel",RpgStyle.box(Color("23140e"),Color("bc8e52"),8))
	roster.add_theme_stylebox_override("selected",RpgStyle.box(Color("315048"),RpgStyle.GOLD))
	roster.add_theme_color_override("font_color",RpgStyle.PALE)
	roster.add_theme_constant_override("v_separation",7)
	roster.item_activated.connect(enter)
	_button(selection, "Enter world", _choose, true)
	_button(selection, "New character", _begin)
	_button(selection, "Switch account", client.logout)
	_layout()
	show()
	user.grab_focus.call_deferred()

func _layout() -> void:
	window.size = Vector2(832, 490) if gallery.visible else Vector2(490, 409)
	if creator.visible:
		window.size = Vector2(944,680)
	if gallery.visible:
		gallery.position = Vector2(520,32) if creator.visible else Vector2(464,28)
		gallery.size = Vector2(392,616) if creator.visible else Vector2(340,434)
		portrait.size = Vector2(368,480) if creator.visible else Vector2(266,346)
		portrait.position = (gallery.size-portrait.size)*.5
		hero_name.size.x = gallery.size.x-30
		hero_name.position = Vector2(15,18 if creator.visible else 12)
		hint.size.x = gallery.size.x*.54
		hint.position = Vector2(4,gallery.size.y-44)
		zoom.size = Vector2(134,35)
		zoom.position = Vector2(gallery.size.x*.75-67,gallery.size.y-51)
	var factor := minf(1.0, minf(size.x / (window.size.x + 32), size.y / (window.size.y+32)))
	window.scale = Vector2.ONE * factor
	window.position = (size - window.size * factor) / 2.0
	if size.x > 1250 and not creator.visible:
		window.position.y = maxf(10, size.y * .96 - window.size.y * factor)
	if not gallery.visible and size.x > 1250:
		window.position.x = size.x * .045
		window.position.y = maxf(10, size.y * .94 - window.size.y * factor)
	heading.size = Vector2(422, 40)

func _field(parent: Control, field: LineEdit, hint: String, limit: int) -> void:
	parent.add_child(field)
	field.placeholder_text = hint
	field.max_length = limit
	field.custom_minimum_size.y = 40
	field.add_theme_stylebox_override("normal", RpgStyle.box(Color("23140e"), Color("bc8e52"), 8))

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
	creator.hide()
	column.show()
	gallery.hide()
	_layout()
	heroes.clear()
	roster.clear()
	selection.hide()
	login.show()
	heading.text = "Welcome, traveller"
	notice.text = message

func server_ready() -> void:
	notice.text = "Connected. Sign in or create a test account."
	if not client.endpoint.begins_with("wss://"):
		notice.text += " Use a test password. Traffic is unencrypted."
	if pending_login >= 0:
		var mode := pending_login
		pending_login = -1
		submit(mode>0,mode==2)

func submit(register: bool, choose_first := false) -> void:
	if user.text.is_empty() or password.text.is_empty():
		notice.text = "Enter your account name and password."
		return
	if client.busy or not login.visible:
		return
	if not client.connected or client.server_url(server.text) != client.endpoint:
		pending_login = 2 if choose_first else int(register)
		client.connect_server(server.text)
		return
	if client.authenticate(user.text.strip_edges(), password.text, register, choose_first):
		password.clear()
		notice.text = "Checking account…"

func show_roster(message: String, entries: Array) -> void:
	if creator.visible and entries.size() == heroes.size():
		creator.feedback.text = message
		creator.create.disabled = false
		creator.back.disabled = false
		return
	creator.hide()
	column.show()
	heading.text = "Choose your character"
	notice.text = "%d of 8 characters" % entries.size() if message == heading.text else message
	login.hide()
	selection.show()
	heroes = entries
	roster.clear()
	for hero in heroes:
		var registry := get_node("/root/RegionState")
		var index: int = registry.index_of(client.REGIONS.find_key(hero.region))
		var place: String = registry.regions[index].name if index >= 0 else "Unavailable"
		roster.add_item("%s   ·   %s" % [hero.name, place])
	if heroes.is_empty():
		_begin()
		return
	roster.select(heroes.size() - 1)
	_preview(heroes.size() - 1)
	roster.grab_focus()

func _preview(index: int) -> void:
	gallery.show()
	_layout()
	if not portrait.mannequin:
		portrait.build()
	hero_name.text = heroes[index].name
	portrait.mannequin.set_look(heroes[index].look)
	portrait.dress(heroes[index].worn)
	zoom.set_pressed_no_signal(false)
	_zoom(false)
	portrait.facing = -.37
	portrait.mannequin.rotation.y = portrait.facing

func _zoom(close_up: bool) -> void:
	zoom.text = "Full view" if close_up else "Face view"
	backdrop.material.set_shader_parameter("close_up",close_up)
	portrait.focus_face(close_up)

func _begin() -> void:
	if client.busy:
		return
	if heroes.size()>=8:
		notice.text = "Your roster is full. You can have up to eight characters."
		return
	heading.text = "Create your character"
	column.hide()
	creator.show()
	gallery.show()
	_layout()
	if not portrait.mannequin:
		portrait.build()
	portrait.dress({"main_hand":["arming_sword",1]})
	portrait.facing = -.18
	portrait.mannequin.rotation.y = portrait.facing
	zoom.set_pressed_no_signal(false)
	_zoom(false)
	creator.begin(heroes.is_empty(),client.region_code,user.text if heroes.is_empty() else "")
	_title(creator.character.text)

func _title(value: String) -> void:
	hero_name.text = value if not value.is_empty() else "New adventurer"

func _change_look(code: int) -> void:
	portrait.mannequin.set_look(code)

func _back() -> void:
	if client.busy:
		return
	if heroes.is_empty():
		client.logout()
		return
	creator.hide()
	column.show()
	heading.text = "Choose your character"
	if not roster.is_anything_selected():
		roster.select(0)
	_preview(roster.get_selected_items()[0])
	roster.grab_focus()

func _create() -> void:
	var title := creator.character.text.strip_edges()
	if title.length()<3 or title.length()>24 or not ("a"+title).is_valid_ascii_identifier():
		creator.feedback.text = "Use 3–24 letters, numbers or underscores."
		return
	if client.create_character(title,creator.region.get_selected_id(),creator.code):
		creator.feedback.text = "Creating character…"
		creator.create.disabled = true
		creator.back.disabled = true

func _choose() -> void:
	if roster.is_anything_selected():
		enter(roster.get_selected_items()[0])

func enter(index: int) -> void:
	client.enter_character(heroes[index].id, heroes[index].region)
