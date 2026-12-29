extends CanvasLayer
const ItemIcon := preload("res://scripts/item_icon.gd")

const Gear := preload("res://scripts/equipment.gd")
const SLOTS := {
	"main_hand": "Main hand", "off_hand": "Off hand", "helmet": "Head",
	"chest": "Body", "legs": "Legs", "boots": "Feet", "back": "Back",
	"ring": "Ring I", "ring2": "Ring II", "neck": "Neck"
}
const RpgStyle := preload("res://scripts/rpg_skin.gd")
const GOLD := RpgStyle.GOLD
const INK := Color("311a10")
var title := preload("res://scripts/window_handle.gd").new()
var player: CharacterBody3D
var catalog: Dictionary
var slot := "main_hand"
var tier := 1
var panel := PanelContainer.new()
var toggle := Button.new()
var slots := GridContainer.new()
var grid := GridContainer.new()
var tiers := HBoxContainer.new()
var detail := Label.new()
var clear := Button.new()
var loot := Label.new()


func _ready() -> void:
	Controls.bindings_changed.connect(_refresh)
	layer = 90
	catalog = JSON.parse_string(FileAccess.get_file_as_string("res://data/equipment.json"))
	var capes := {}
	for i in range(1, 7):
		capes[str(i)] = {"name": "Cape  ·  Prototype", "stats": {}}
	catalog["cape"] = {"slot": "back", "tiers": capes}
	add_child(toggle)
	RpgStyle.gild(toggle)
	RpgStyle.gild(clear)
	toggle.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	toggle.offset_left = -296
	toggle.offset_top = 22
	toggle.offset_right = -22
	toggle.offset_bottom = 68
	toggle.custom_minimum_size = Vector2(248, 46)
	toggle.pressed.connect(_toggle)
	add_child(panel)
	panel.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	panel.offset_left = -470
	panel.offset_top = 80
	panel.offset_right = -22
	panel.custom_minimum_size.x = 448
	panel.add_theme_stylebox_override("panel", _box(INK, Color("#98794e"), 16))
	var stack := VBoxContainer.new()
	stack.add_theme_constant_override("separation", 10)
	panel.add_child(stack)
	title.attach(panel,"fitting_room","Equipment")
	title.custom_minimum_size.y = 42
	panel.resized.connect(_layout)
	get_viewport().size_changed.connect(_layout)
	stack.add_child(title)
	slots.columns = 3
	stack.add_child(slots)
	for id in SLOTS:
		var button := _button(SLOTS[id], 135)
		button.pressed.connect(_select_slot.bind(id))
		slots.add_child(button)
	stack.add_child(HSeparator.new())
	stack.add_child(tiers)
	for i in range(1, 7):
		var button := _button("T%d" % i, 65)
		button.pressed.connect(_select_tier.bind(i))
		tiers.add_child(button)
	grid.columns = 6
	stack.add_child(grid)
	detail.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	detail.custom_minimum_size = Vector2(410, 85)
	stack.add_child(detail)
	clear.text = "Unequip"
	clear.pressed.connect(func(): player.equip_item(slot, "", 1))
	stack.add_child(clear)
	loot.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	loot.add_theme_color_override("font_color", GOLD)
	stack.add_child(loot)
	loot.hide()
	panel.hide()
	player.equipment_changed.connect(_refresh)
	_refresh()


func _layout() -> void:
	var area := get_viewport().get_visible_rect().size
	panel.scale = Vector2.ONE*minf(1.,minf(area.x/panel.size.x,area.y/maxf(1,panel.size.y)))
	title.place(area,Vector2(area.x-panel.size.x*panel.scale.x-22,80))

func _box(fill: Color, edge: Color, padding: int) -> StyleBoxFlat:
	var style := StyleBoxFlat.new()
	style.bg_color = fill
	style.border_color = edge
	style.set_border_width_all(1)
	style.set_corner_radius_all(5)
	style.set_content_margin_all(padding)
	return style


func _button(label: String, width: int) -> Button:
	var button := Button.new()
	RpgStyle.gild(button)
	button.text = label
	button.custom_minimum_size = Vector2(width, 44)
	button.expand_icon = true
	button.add_theme_constant_override("icon_max_width", 32)
	button.add_theme_font_size_override("font_size", 14)
	button.focus_mode = Control.FOCUS_NONE
	return button


func _input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo:
		if event.keycode in [Controls.key(KEY_I), Controls.key(KEY_O)] or (panel.visible and event.keycode == KEY_ESCAPE):
			_toggle()
			get_viewport().set_input_as_handled()


func _toggle() -> void:
	GameAudio.cue("ui/menu_open")
	panel.visible = not panel.visible
	if panel.visible:
		refresh_loot()


func refresh_loot() -> void:
	loot.text = "Fitting room  ·  Temporary equipment"
	loot.show()
	panel.reset_size()


func covers(point: Vector2) -> bool:
	return toggle.get_global_rect().has_point(point) or (panel.visible and panel.get_global_rect().has_point(point))


func _select_slot(id: String) -> void:
	slot = id
	if player.equipment.has(slot):
		tier = player.equipment[slot][1]
	_refresh()


func _select_tier(value: int) -> void:
	tier = value
	_refresh()


func _icon(key: String) -> Texture2D:
	return RegionState.inventory.catalog.icon({"key":key})

func _description(key: String, level: int) -> String:
	var row: Dictionary = catalog[key].tiers[str(level)]
	var lines := PackedStringArray()
	for stat: String in row.stats:
		var value = row.stats[stat]
		var display := str(value)
		if value is float and value == floorf(value):
			display = str(int(value))
		lines.append(stat.capitalize() + " " + display)
	var summary := String(row.name) + "\n" + "   ·   ".join(lines)
	var passive := preload("res://scripts/accessory_passives.gd").summary(row,level)
	if not passive.is_empty():
		summary += "\nPassive   " + passive
	elif row.has("skill"):
		summary += "\nSkill   " + String(row.skill).trim_suffix("_t%d" % level).capitalize()
	return summary


func _refresh() -> void:
	var worn: Dictionary = player.equipment
	var main: Array = worn.get("main_hand",["",1])
	var armed := worn.has("main_hand")
	toggle.text = Controls.tag(KEY_I)+"    " + (String(catalog[main[0]].tiers[str(main[1])].name) if armed else "Bare hands")
	ItemIcon.button(toggle,_icon(main[0]) if armed else null,{"key":main[0],"tier":main[1]} if armed else {},32)
	toggle.expand_icon = true
	toggle.add_theme_constant_override("icon_max_width", 32)
	toggle.add_theme_font_size_override("font_size", 14)
	toggle.add_theme_stylebox_override("normal", _box(INK, Gear.Aura.COLORS[main[1] - 1], 6))
	for button: Button in slots.get_children():
		var id: String = SLOTS.keys()[button.get_index()]
		var equipped: Array = worn.get(id, [])
		var item := {} if equipped.is_empty() else {"key":equipped[0],"tier":equipped[1]}
		ItemIcon.button(button,null if item.is_empty() else _icon(item.key),item,32)
		button.text = SLOTS[id] + (" +" if not equipped.is_empty() and button.icon == null else "")
		button.add_theme_stylebox_override("normal", _box(Color("#77401c") if slot == id else Color("#522a17"), GOLD if slot == id else Color("#a2703d"), 5))
	for button: Button in tiers.get_children():
		var i := button.get_index()
		var color: Color = Gear.Aura.COLORS[i]
		button.add_theme_color_override("font_color", color)
		button.add_theme_stylebox_override("normal", _box(color.darkened(0.7) if tier == i + 1 else INK, color if tier == i + 1 else Color("#a2703d"), 5))
	for child in grid.get_children():
		grid.remove_child(child)
		child.queue_free()
	var blocked := slot == "off_hand" and not Gear.can_shield(main[0])
	for key: String in catalog:
		if not catalog[key].tiers.has(str(tier)):
			continue
		if catalog[key].slot != ("ring" if slot == "ring2" else slot):
			continue
		var icon := _icon(key)
		var button := _button(key.capitalize() if icon == null else "", 65)
		button.custom_minimum_size.y = 58
		button.icon_alignment = HORIZONTAL_ALIGNMENT_CENTER
		button.add_theme_constant_override("icon_max_width", 46)
		button.texture_filter = Control.TEXTURE_FILTER_NEAREST
		ItemIcon.button(button,icon,{"key":key,"tier":tier},46)
		var selected: bool = worn.get(slot, []) == [key, tier]
		button.add_theme_stylebox_override("normal", _box(Color("#77401c") if selected else Color("#522a17"), Gear.Aura.COLORS[tier - 1] if selected else Color("#a2703d"), 4))
		button.disabled = blocked
		button.pressed.connect(player.equip_item.bind(slot, key, tier))
		grid.add_child(button)
	clear.visible = worn.has(slot)
	detail.text = "Choose an item to equip"
	if blocked:
		detail.text = "Equip a one-handed weapon to carry a shield."
	elif worn.has(slot):
		detail.text = _description(worn[slot][0], worn[slot][1])
	panel.reset_size()
