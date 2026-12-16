extends "res://scripts/rpg_window.gd"

var client: Node
var column := VBoxContainer.new()
var notice := Label.new()
var server := LineEdit.new()
var pending_login := -1
var user := LineEdit.new()
var password := LineEdit.new()
var character := LineEdit.new()
var region := OptionButton.new()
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
	_button(login, "Create account", submit.bind(true))
	window.add_child(gallery)
	gallery.position = Vector2(464, 28)
	gallery.size = Vector2(340, 434)
	gallery.add_theme_stylebox_override("panel", RpgStyle.box(Color("1d1420"), RpgStyle.GOLD, 10))
	gallery.hide()
	gallery.add_child(portrait)
	portrait.position = Vector2(25, 45)
	portrait.size = Vector2(290, 364)
	var hint := Label.new()
	for label_node in [hero_name, hint]:
		gallery.add_child(label_node)
		label_node.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		label_node.size.x = 340
		label_node.add_theme_color_override("font_color", RpgStyle.GOLD)
	hero_name.position.y = 14
	hero_name.add_theme_font_size_override("font_size", 22)
	hero_name.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	hint.text = "‹   Drag to rotate   ›"
	hint.position.y = 391
	roster.item_selected.connect(_preview)
	selection.add_child(roster)
	roster.custom_minimum_size.y = 115
	roster.item_activated.connect(enter)
	_button(selection, "Enter world", _choose, true)
	_field(selection, character, "New character name", 24)
	var row := HBoxContainer.new()
	selection.add_child(row)
	row.add_child(region)
	region.add_item("Walled Town", 1)
	region.add_item("Living Wetlands", 2)
	region.select(1 if client.region_code == 2 else 0)
	region.size_flags_horizontal = SIZE_EXPAND_FILL
	_button(row, "Create character", _create)
	_button(selection, "Switch account", client.logout)
	_layout()
	show()
	user.grab_focus.call_deferred()

func _layout() -> void:
	window.size = Vector2(832, 490) if gallery.visible else Vector2(490, 409)
	var factor := minf(1.0, minf(size.x / (window.size.x + 32), size.y / 522.0))
	window.scale = Vector2.ONE * factor
	window.position = (size - window.size * factor) / 2.0
	if size.x > 1250:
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
		var register := pending_login == 1
		pending_login = -1
		submit(register)

func submit(register: bool) -> void:
	if user.text.is_empty() or password.text.is_empty():
		notice.text = "Enter your account name and password."
		return
	if client.busy or not login.visible:
		return
	if not client.connected or client.server_url(server.text) != client.endpoint:
		pending_login = int(register)
		client.connect_server(server.text)
		return
	if client.authenticate(user.text.strip_edges(), password.text, register):
		password.clear()
		notice.text = "Checking account…"

func show_roster(message: String, entries: Array) -> void:
	heading.text = "Choose your character"
	notice.text = message
	login.hide()
	selection.show()
	heroes = entries
	roster.clear()
	for hero in heroes:
		var registry := get_node("/root/RegionState")
		var index: int = registry.index_of(client.REGIONS.find_key(hero.region))
		var place: String = registry.regions[index].name if index >= 0 else "Unavailable"
		roster.add_item("%s   ·   %s" % [hero.name, place])
	if not heroes.is_empty():
		roster.select(heroes.size() - 1)
	_preview(heroes.size() - 1)
	roster.grab_focus()

func _preview(index: int) -> void:
	gallery.show()
	_layout()
	if not portrait.mannequin:
		portrait.build()
	hero_name.text = heroes[index].name if index >= 0 else "New character"
	portrait.dress(heroes[index].worn if index >= 0 else {"main_hand": ["arming_sword", 1]})
	portrait.facing = -.37
	portrait.mannequin.rotation.y = portrait.facing

func _create() -> void:
	if client.create_character(character.text.strip_edges(), region.get_selected_id()):
		character.clear()

func _choose() -> void:
	if roster.is_anything_selected():
		enter(roster.get_selected_items()[0])

func enter(index: int) -> void:
	client.enter_character(heroes[index].id, heroes[index].region)
