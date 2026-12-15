extends CanvasLayer

const Catalog := preload("res://scripts/item_catalog.gd")
const Cell := preload("res://scripts/inventory_slot.gd")
const RpgStyle := preload("res://scripts/rpg_skin.gd")
const GOLD := RpgStyle.GOLD
const PALE := RpgStyle.PALE
const MUTED := RpgStyle.MUTED
const DIM := Vector2(1096,694)
var player: CharacterBody3D
var client: Node
var toggle: Button
var journal_button: Button
var journal := preload("res://scripts/quest_log.gd").new()
var panel := Panel.new()
var loot := Panel.new()
var cells := {}
var selected := "main_hand"
var title: Label
var summary: Label
var stats: Label
var status: Label
var capacity: Label
var coins: Label
var action: Button
var split: Button
var discard: Button
var confirm := preload("res://scripts/rpg_dialog.gd").new()
var pending := {}
var preview: SubViewport
var mannequin: CharacterBody3D
var portrait := TextureRect.new()
var facing := -.37
var toast: Label
var until := 0
var loot_page := 0

func _put(parent: Node, control: Control, rect: Rect2) -> void:
	parent.add_child(control)
	control.position = rect.position
	control.size = rect.size

func _label(parent: Node, text: String, rect: Rect2, font := 16, color := PALE) -> Label:
	var label := Label.new()
	label.text = text
	label.add_theme_font_size_override("font_size",font)
	label.add_theme_color_override("font_color",color)
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_put(parent,label,rect)
	return label

func _button(parent: Node, text: String, rect: Rect2, fn: Callable) -> Button:
	var button := Button.new()
	button.text = text
	button.focus_mode = Control.FOCUS_NONE
	RpgStyle.gild(button)
	button.pressed.connect(fn)
	_put(parent,button,rect)
	return button

func _ready() -> void:
	layer = 90
	client = RegionState.inventory
	toggle = _button(self,"",Rect2(0,22,222,44),_toggle)
	toggle.add_theme_color_override("font_color",GOLD)
	journal_button = _button(self,"Q     Quests",Rect2(0,72,222,39),_open_journal)
	journal_button.add_theme_color_override("font_color",GOLD)
	add_child(panel)
	panel.size = DIM
	RpgStyle.frame(panel)
	RpgStyle.surface(panel,RpgStyle.Surface.NICHE,Rect2(24,70,452,482))
	RpgStyle.surface(panel,RpgStyle.Surface.PAPER,Rect2(24,562,452,105))
	RpgStyle.surface(panel,RpgStyle.Surface.LEATHER,Rect2(489,70,580,340))
	RpgStyle.surface(panel,RpgStyle.Surface.LEATHER,Rect2(489,420,580,143))
	RpgStyle.heading(_label(panel,"Equipment",Rect2(24,20,452,46),27)).horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	RpgStyle.heading(_label(panel,"Inventory",Rect2(501,20,179,46),27))
	capacity = _label(panel,"",Rect2(662,25,103,36),17,PALE)
	coins = RpgStyle.heading(_label(panel,"",Rect2(808,25,160,36),19,GOLD))
	coins.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	var coin := TextureRect.new()
	coin.texture = RpgStyle.atlas(preload("res://assets/ui/rpg/Icons.png"),Rect2(16,144,16,16))
	coin.texture_filter = Control.TEXTURE_FILTER_NEAREST
	_put(panel,coin,Rect2(973,27,30,30))
	_button(panel,"×",Rect2(1032,24,36,36),_toggle)
	_put(panel,portrait,Rect2(105,76,290,364))
	portrait.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	portrait.gui_input.connect(_spin)
	portrait.mouse_default_cursor_shape = Control.CURSOR_DRAG
	_label(panel,"Drag to rotate",Rect2(173,430,154,22),13,MUTED).horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_add_cells()
	stats = _label(panel,"",Rect2(40,578,420,71),16,RpgStyle.INK)
	stats.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	title = RpgStyle.heading(_label(panel,"",Rect2(510,429,540,32),21,GOLD))
	summary = _label(panel,"",Rect2(510,465,540,89),15)
	summary.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	summary.vertical_alignment = VERTICAL_ALIGNMENT_TOP
	action = _button(panel,"Equip",Rect2(491,577,221,45),func(): activate(selected))
	RpgStyle.gild(action,true)
	split = _button(panel,"Split stack",Rect2(723,577,177,45),_split)
	discard = _button(panel,"Drop",Rect2(911,577,157,45),_ask_drop)
	status = _label(panel,"",Rect2(494,627,575,40),15,MUTED)
	status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	panel.hide()
	loot.add_theme_stylebox_override("panel",RpgStyle.box(Color("351d10"),Color("c68a49"),3))
	add_child(loot)
	loot.hide()
	journal.client = client
	add_child(journal)
	add_child(confirm)
	confirm.chosen.connect(func(id):
		if id == "drop":
			client.drop(pending))
	toast = _label(self,"",Rect2(0,92,470,40),16,GOLD)
	toast.add_theme_stylebox_override("normal",RpgStyle.box(RpgStyle.INK,GOLD,8))
	toast.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	toast.hide()
	client.snapshot_changed.connect(_refresh)
	client.world_changed.connect(_loot)
	client.feedback.connect(_message)
	get_viewport().size_changed.connect(_layout)
	_refresh()
	_loot()
	_layout()

func _add_cells() -> void:
	var left := ["helmet","chest","gloves","legs","boots"]
	var right := ["neck","back","ring","ring2","off_hand"]
	for id in Catalog.SLOTS:
		var side := left if id in left else right
		var point := Vector2(39 if id in left else 396,82+side.find(id)*92)
		if id == "main_hand":
			point = Vector2(217,456)
		var cell := Cell.new()
		panel.add_child(cell)
		cell.position = point
		cell.setup(self,id,Vector2(66,84))
		cells[id] = cell
	for i in Catalog.CAPACITY:
		var cell := Cell.new()
		panel.add_child(cell)
		cell.position = Vector2(501+80*(i%7),80+80*floori(i/7.))
		cell.setup(self,str(i),Vector2(76,76))
		cells[str(i)] = cell

func _layout() -> void:
	var area := get_viewport().get_visible_rect().size
	var k := minf(1.,minf((area.x-32)/DIM.x,(area.y-44)/DIM.y))
	panel.scale = Vector2.ONE*k
	panel.position = ((area-DIM*k)*.5).round()
	journal_button.position.x = area.x-244
	toggle.position.x = area.x-244
	toggle.visible = not panel.visible
	journal_button.visible = toggle.visible
	toast.position.x = (area.x-toast.size.x)*.5
	loot.position = Vector2(22,area.y-loot.size.y-105)

func covers(point: Vector2) -> bool:
	return journal.visible or (journal_button.visible and journal_button.get_global_rect().has_point(point)) or confirm.visible or (toggle.visible and toggle.get_global_rect().has_point(point)) or (panel.visible and panel.get_global_rect().has_point(point)) or (loot.visible and loot.get_global_rect().has_point(point))

func _input(e: InputEvent) -> void:
	if e is InputEventKey and e.pressed and not e.echo and not get_tree().has_group("rpg_modal"):
		if e.keycode == KEY_Q and not get_parent().free_cam:
			_open_journal()
			get_viewport().set_input_as_handled()
		elif e.keycode in [KEY_I,KEY_O] or (panel.visible and e.keycode == KEY_ESCAPE):
			_toggle()
			get_viewport().set_input_as_handled()

func _open_journal() -> void:
	if panel.visible:
		_toggle()
	journal.open()

func _toggle() -> void:
	panel.visible = not panel.visible
	toggle.visible = not panel.visible
	journal_button.visible = toggle.visible
	if panel.visible and not mannequin:
		_portrait()
	if mannequin:
		mannequin.process_mode = Node.PROCESS_MODE_INHERIT if panel.visible else Node.PROCESS_MODE_DISABLED
		preview.render_target_update_mode = SubViewport.UPDATE_ALWAYS if panel.visible else SubViewport.UPDATE_DISABLED
	_loot()
	_refresh()
	if client.load_error != "":
		_message(client.load_error)

func _portrait() -> void:
	preview = SubViewport.new()
	preview.size = Vector2i(568,740)
	preview.own_world_3d = true
	preview.transparent_bg = true
	preview.msaa_3d = Viewport.MSAA_4X
	add_child(preview)
	portrait.texture = preview.get_texture()
	var cam := Camera3D.new()
	preview.add_child(cam)
	cam.fov = 34
	cam.look_at_from_position(Vector3(0,1.43,4.62),Vector3(0,1.08,0))
	var env := Environment.new()
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("eee3ff")
	env.ambient_light_energy = .95
	cam.environment = env
	for x in [-1,1]:
		var lamp := OmniLight3D.new()
		lamp.position = Vector3(1.6*x,2.4,x*1.6)
		lamp.omni_range = 5
		lamp.light_energy = 2.15
		lamp.light_color = Color("ffe6bf") if x>0 else Color("96bbff")
		preview.add_child(lamp)
	mannequin = preload("res://scripts/player_controller.gd").new()
	mannequin.preview_only = true
	preview.add_child(mannequin)
	mannequin.rotation.y = facing

func _spin(e: InputEvent) -> void:
	if e is InputEventMouseMotion and e.button_mask & MOUSE_BUTTON_MASK_LEFT:
		facing += e.relative.x*.015
		mannequin.rotation.y = facing

func _message(text: String) -> void:
	until = Time.get_ticks_msec()+3400
	status.text = text
	status.add_theme_color_override("font_color",GOLD)
	if not panel.visible and get_parent().get("combat") == null:
		toast.text = text
		toast.show()

func _process(_delta: float) -> void:
	if until and Time.get_ticks_msec() > until:
		until = 0
		toast.hide()
		_hint()

func _hint() -> void:
	status.text = "Drag to move or swap. Right-click to equip or remove."
	status.add_theme_color_override("font_color",MUTED)

func _refresh() -> void:
	var slots: Dictionary = client.snapshot.slots
	var worn: Dictionary = client.catalog.look(slots)
	var used := slots.size()-worn.size()
	toggle.text = "I     Inventory     %d / %d" % [used,Catalog.CAPACITY]
	var active := 0
	for state in client.snapshot.get("quests",{}).values():
		if state == preload("res://scripts/quests.gd").State.IN_PROGRESS:
			active += 1
	journal_button.text = "Q     Quests" + ("     %d" % active if active else "")
	coins.text = "%s gold" % client.snapshot.gold
	capacity.text = "%d / %d" % [used,Catalog.CAPACITY]
	if not panel.visible:
		return
	if mannequin:
		mannequin.apply_inventory(worn)
		# Keep long weapons inside the portrait when the player rotates the model.
		preview.get_camera_3d().fov = 39 if worn.main_hand[0] in ["scythe","long_spear","trident","great_bow"] else 34
	if not slots.has(selected):
		selected = "main_hand"
	var values := Catalog.stats(worn,client.catalog.rows)
	stats.text = "HP  %d     Attack  %d     Skill  %d     Defense  %d\nSpeed  +%d%%     Cooldown reduction  %d%%" % [values.max_hp,values.attack_power,values.skill_power,values.defense,values.combat_speed_percent,values.cooldown_reduction_percent]
	var blocked := not preload("res://scripts/equipment.gd").can_shield(worn.main_hand[0])
	for id in cells:
		cells[id].display(slots.get(id,{}),selected==id,blocked and id=="off_hand")
	var chosen: Dictionary = slots[selected]
	var equipped := Catalog.SLOTS.has(selected)
	action.text = "Unequip" if equipped else "Equip"
	action.disabled = selected == "main_hand" or client.catalog.rows[chosen.key].slot == "" or (blocked and client.catalog.rows[chosen.key].slot == "off_hand")
	split.disabled = chosen.count < 2
	discard.disabled = equipped
	inspect(selected)
	if not until:
		_hint()

func _number(value: float) -> String:
	return str(int(value)) if value == floorf(value) else String.num(value,2)

func explain_lock() -> void:
	title.text = "Off hand locked"
	title.add_theme_color_override("font_color",GOLD)
	summary.text = "Your main hand needs both hands. Equip a one-handed weapon to carry a shield."

func inspect(id: String) -> void:
	var slots: Dictionary = client.snapshot.slots
	if not slots.has(id):
		id = selected
	if not slots.has(id):
		return
	var item: Dictionary = slots[id]
	var row: Dictionary = client.catalog.row(item)
	var dest: String = client.catalog.target(item,slots)
	var equipped := Catalog.SLOTS.has(id)
	title.text = "T%d   %s" % [item.tier,client.catalog.title(item)]
	title.add_theme_color_override("font_color",Catalog.COLORS[item.tier-1].lerp(PALE,.27))
	if dest == "":
		summary.text = "Crafting material     ·     %d / 99 per stack\nDrag onto a matching stack to combine." % item.count
		return
	var other: Dictionary = {}
	var lines := PackedStringArray()
	if equipped:
		lines.append("Equipped   ·   "+Catalog.SLOTS[id])
	elif slots.has(dest):
		lines.append("Compare with  "+client.catalog.title(slots[dest]))
		other = client.catalog.row(slots[dest]).stats
	else:
		lines.append(Catalog.SLOTS[dest]+"   ·   Empty")
	var mods := PackedStringArray()
	for stat in other.merged(row.stats):
		var value: float = row.stats.get(stat,0)
		var diff: float = value-other.get(stat,0)
		var delta := " (" + ("+" if diff > 0 else "") + _number(diff) + ")" if not other.is_empty() and diff != 0 else ""
		mods.append("%s %s%s" % [str(stat).capitalize(),_number(value),delta])
	if mods.size():
		lines.append("    ·    ".join(mods))
	var passive := preload("res://scripts/accessory_passives.gd").description(str(row.get("skill","")).left(-3),item.tier)
	if not passive.is_empty():
		lines.append("Passive   "+passive)
	elif row.has("skill"):
		lines.append("Skill   "+str(row.skill).trim_suffix("_t%d"%item.tier).capitalize())
	summary.text = "\n".join(lines)

func select_slot(id: String) -> void:
	if client.snapshot.slots.has(id):
		selected = id
		_refresh()

func activate(id: String) -> void:
	if not client.snapshot.slots.has(id):
		return
	var data: Dictionary = client.item_intent(id)
	if Catalog.SLOTS.has(id):
		client.unequip(data)
	else:
		client.equip(data)

func transfer(data: Dictionary, dest: String) -> void:
	if Catalog.SLOTS.has(dest):
		client.equip(data,dest)
	elif Catalog.SLOTS.has(data.src):
		client.unequip(data,dest)
	else:
		client.move(data,dest)

func _split() -> void:
	client.split(client.item_intent(selected),floori(client.snapshot.slots[selected].count/2.0))

func _ask_drop() -> void:
	pending = client.item_intent(selected)
	confirm.present("Drop item", "Drop %s? You have 90 seconds to retrieve it. Stay nearby to pick it back up." % client.catalog.title(client.snapshot.slots[selected]),
		[{"id":"keep","text":"Keep item"},{"id":"drop","text":"Drop on the ground"}],490)

func _loot() -> void:
	for child in loot.get_children():
		loot.remove_child(child)
		child.queue_free()
	loot.visible = not panel.visible and not client.nearby.is_empty()
	if not loot.visible:
		return
	var n: int = client.nearby.size()
	loot_page = clampi(loot_page,0,floori((n-1)/3.))
	var ids: Array = client.nearby.slice(loot_page*3,loot_page*3+3)
	loot.size = Vector2(365,57+ids.size()*62)
	_label(loot,"NEARBY   ·   %d" % n,Rect2(14,7,128,36),15,GOLD)
	if n>3:
		_button(loot,"›",Rect2(148,7,38,33),func():
			loot_page = (loot_page+1)%ceili(n/3.)
			_loot())
	_button(loot,"L   Take all",Rect2(214,7,139,34),client.collect)
	for i in ids.size():
		var id: int = ids[i]
		var drop: Dictionary = client.ground[id]
		var button := _button(loot,"",Rect2(11,48+i*62,343,56),client.pickup.bind(id))
		var caption := _label(button,"",Rect2(48,2,286,52),14)
		caption.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		caption.clip_text = true
		caption.text = client.summary(drop)
		caption.size = Vector2(286,52)
		button.clip_text = true
		button.tooltip_text = client.summary(drop)
		if drop.items.size():
			button.icon = client.catalog.icon(drop.items.back())
			button.expand_icon = true
			button.add_theme_constant_override("icon_max_width",28)
	_layout()

func drag_intent(id: String) -> Dictionary:
	return client.item_intent(id)
