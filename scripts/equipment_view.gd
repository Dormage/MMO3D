extends RefCounted
const Catalog := preload("res://scripts/item_catalog.gd")
const Cell := preload("res://scripts/inventory_slot.gd")
const RpgStyle := preload("res://scripts/rpg_skin.gd")

const METRICS := ["Max HP","Attack power","Skill power","Defense","Move speed","Combat speed","Cooldown reduction","Base regen","Bonus regen","Attack bonus","Defense bonus"]
const GOLD := RpgStyle.GOLD
const PALE := RpgStyle.PALE

static func _put(parent: Node, control: Control, rect: Rect2) -> void:
	parent.add_child(control)
	control.position = rect.position
	control.size = rect.size

static func _label(parent: Node, text: String, rect: Rect2, font := 16, color := PALE) -> Label:
	var label := Label.new()
	label.text = text
	label.add_theme_font_size_override("font_size",font)
	label.add_theme_color_override("font_color",color)
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_put(parent,label,rect)
	return label

static func build_stats(panel: Control, drawer: Panel, figures: Dictionary, toggle: Callable) -> Button:
	_put(panel,drawer,Rect2(-292,0,292,panel.size.y))
	RpgStyle.frame(drawer)
	drawer.hide()
	RpgStyle.heading(_label(drawer,"Character stats",Rect2(26,24,200,40),20))
	for i in METRICS.size():
		var y := 76+i*38
		_label(drawer,METRICS[i],Rect2(26,y,172,34),16,PALE)
		var value := _label(drawer,"",Rect2(198,y,68,34),16,GOLD)
		value.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		figures[METRICS[i]] = value
	var tab := Button.new()
	tab.focus_mode = Control.FOCUS_NONE
	RpgStyle.gild(tab)
	tab.pressed.connect(toggle)
	_put(panel,tab,Rect2(-86,12,86,44))
	set_open(drawer,tab,false)
	return tab

static func set_open(drawer: Panel, tab: Button, expanded: bool) -> void:
	drawer.visible = expanded
	tab.text = "›" if drawer.visible else "‹ Stats"
	tab.size.x = 42 if drawer.visible else 86
	tab.position.x = -66 if drawer.visible else -86

static func show_stats(figures: Dictionary, worn: Dictionary, rows: Dictionary, reported := {}) -> void:
	var values := Catalog.stats(worn,rows)
	values.merge(reported,true)
	values.max_hp = reported.get("maximum_health",values.max_hp)
	var amounts := [values.max_hp,values.attack_power,values.skill_power,values.defense,
		"%d%%"%(100+values.move_speed_percent),"%d%%"%(100+values.combat_speed_percent),
		"%d%%"%values.cooldown_reduction_percent,10,values.base_regen,
		"%d%%"%values.attack_power_percent,"%d%%"%values.defense_percent]
	for i in METRICS.size():
		figures[METRICS[i]].text = str(amounts[i])

static func build(panel: Control, host: Node, portrait: Control, cells: Dictionary, read_only: bool) -> void:
	RpgStyle.surface(panel,RpgStyle.Surface.NICHE,Rect2(24,26,452,482))
	panel.add_child(portrait)
	portrait.position = Vector2(105,32)
	portrait.size = Vector2(290,364)
	var hint := Label.new()
	panel.add_child(hint)
	hint.position = Vector2(173,386)
	hint.size = Vector2(154,22)
	hint.text = "Drag to rotate"
	hint.add_theme_font_size_override("font_size",13)
	hint.add_theme_color_override("font_color",RpgStyle.MUTED)
	hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	var left := ["helmet","chest","gloves","legs","boots"]
	var right := ["neck","back","ring","ring2","off_hand"]
	for id in Catalog.SLOTS:
		var side := left if id in left else right
		var point := Vector2(39 if id in left else 396,38+side.find(id)*92)
		if id == "main_hand":
			point = Vector2(217,412)
		var cell := Cell.new()
		panel.add_child(cell)
		cell.position = point
		cell.setup(host,id,Vector2(66,84),read_only)
		cells[id] = cell
