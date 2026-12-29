extends CanvasLayer
const ItemIcon := preload("res://scripts/item_icon.gd")

const Catalog := preload("res://scripts/item_catalog.gd")
const Cell := preload("res://scripts/inventory_slot.gd")
const RpgStyle := preload("res://scripts/rpg_skin.gd")
const GOLD := RpgStyle.GOLD
const PALE := RpgStyle.PALE
const MUTED := RpgStyle.MUTED
const DIM := Vector2(1096,576)
const MENU := {
	"Guild":preload("res://assets/ui/menu/guild.svg"), "Quests":preload("res://assets/ui/menu/quests.svg"),
	"Bag":preload("res://assets/ui/menu/bag.svg"), "Wiki":preload("res://assets/ui/menu/wiki.svg"),
	"Menu":preload("res://assets/ui/menu/menu.svg")
}
var player: CharacterBody3D
var client: Node
var dock := HBoxContainer.new()
var toggle: Button
var journal_button: Button
var journal := preload("res://scripts/quest_log.gd").new()
const Handle := preload("res://scripts/window_handle.gd")
var heading := Handle.new()
var nearby := Handle.new()
var loot_surface: ColorRect
var panel := Panel.new()
var loot := Panel.new()
var cells := {}
var selected := "main_hand"
var drawer := Panel.new()
var tab: Button
var figures := {}
var outside := Control.new()
const EquipmentView := preload("res://scripts/equipment_view.gd")
var capacity: Label
var coins: Label
var confirm := preload("res://scripts/rpg_dialog.gd").new()
var pending := {}
var preview: SubViewport
var mannequin: CharacterBody3D
var portrait := preload("res://scripts/hero_portrait.gd").new()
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
	Controls.bindings_changed.connect(_refresh)
	add_child(dock)
	dock.add_theme_constant_override("separation",4)
	for title in MENU:
		var button := _button(dock,title,Rect2(0,0,58,42),_shortcut.bind(title))
		button.custom_minimum_size = Vector2(58,42)
		button.add_theme_font_size_override("font_size",13)
		button.icon = MENU[title]
		button.add_theme_constant_override("icon_max_width",20)
		button.add_theme_constant_override("h_separation",4)
		button.add_theme_color_override("icon_disabled_color",Color(.72,.66,.6,.55))
		button.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
		button.disabled = title == "Wiki"
		_key_line(button,title)
		if title=="Guild": button.add_to_group("guild_button")
		if title=="Quests": journal_button = button
		if title=="Bag": toggle = button
	dock.resized.connect(_place_dock)
	add_child(outside)
	outside.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	outside.set_drag_forwarding(Callable(),_can_discard,_discard_drag)
	outside.hide()
	add_child(panel)
	panel.size = DIM
	RpgStyle.frame(panel)
	panel.add_child(heading)
	heading.attach(panel,"inventory","Inventory")
	heading.size = Vector2(1022,65)
	RpgStyle.surface(panel,RpgStyle.Surface.LEATHER,Rect2(489,118,580,421))
	tab = EquipmentView.build_stats(panel,drawer,figures,_toggle_stats)
	capacity = RpgStyle.heading(_label(panel,"",Rect2(503,74,280,36),18))
	coins = RpgStyle.heading(_label(panel,"",Rect2(808,25,160,36),19,GOLD))
	coins.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	var coin := TextureRect.new()
	coin.mouse_filter = Control.MOUSE_FILTER_IGNORE
	coin.texture = RpgStyle.atlas(preload("res://assets/ui/rpg/Icons.png"),Rect2(16,144,16,16))
	coin.texture_filter = Control.TEXTURE_FILTER_NEAREST
	_put(panel,coin,Rect2(973,27,30,30))
	_button(panel,"×",Rect2(1032,24,36,36),_toggle)
	var equipment := Control.new()
	equipment.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_put(panel,equipment,Rect2(0,42,500,534))
	EquipmentView.build(equipment,self,portrait,cells,false)
	_add_cells()
	panel.hide()
	loot_surface = RpgStyle.surface(loot,RpgStyle.Surface.LEATHER)
	add_child(loot)
	loot.add_child(nearby)
	nearby.attach(loot,"loot","Nearby",true)
	nearby.size = Vector2(145,48)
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
	if client.remote:
		client.quests_changed.connect(func(_view): _refresh())
	_refresh()
	_loot()
	_layout()

func _add_cells() -> void:
	for i in Catalog.CAPACITY:
		var cell := Cell.new()
		panel.add_child(cell)
		cell.position = Vector2(501+80*(i%7),130+80*floori(i/7.))
		cell.setup(self,str(i),Vector2(76,76))
		cells[str(i)] = cell

func _layout() -> void:
	var area := get_viewport().get_visible_rect().size
	var extra := drawer.size.x if drawer.visible else -tab.position.x
	var k := minf(1.,minf((area.x-32)/(DIM.x+extra),(area.y-44)/DIM.y))
	panel.scale = Vector2.ONE*k
	heading.place(area,(area-DIM*k+Vector2(extra*k,0))*.5,extra*k)
	_place_dock()
	dock.visible = not panel.visible
	toggle.visible = not panel.visible
	journal_button.visible = toggle.visible
	toast.position.x = (area.x-toast.size.x)*.5
	if loot.visible:
		loot.scale = Vector2.ONE*minf(1.,minf(area.x/loot.size.x,area.y/loot.size.y))
		nearby.place(area,Vector2(22,area.y-loot.size.y-105))

func covers(point: Vector2) -> bool:
	return (panel.visible and (tab.get_global_rect().has_point(point) or (drawer.visible and drawer.get_global_rect().has_point(point)))) or (dock.visible and dock.get_global_rect().has_point(point)) or journal.visible or (journal_button.visible and journal_button.get_global_rect().has_point(point)) or confirm.visible or (toggle.visible and toggle.get_global_rect().has_point(point)) or (panel.visible and panel.get_global_rect().has_point(point)) or (loot.visible and loot.get_global_rect().has_point(point))

func _input(e: InputEvent) -> void:
	if e is InputEventKey and e.pressed and not e.echo and not get_tree().has_group("rpg_modal"):
		if e.keycode == Controls.key(KEY_Q) and not get_parent().free_cam:
			_open_journal()
			get_viewport().set_input_as_handled()
		elif e.keycode == Controls.key(KEY_U):
			_open_guild()
			get_viewport().set_input_as_handled()
		elif e.keycode in [Controls.key(KEY_I),Controls.key(KEY_O)] or (panel.visible and e.keycode == KEY_ESCAPE):
			_toggle()
			get_viewport().set_input_as_handled()

func _open_guild() -> void:
	var window := get_tree().get_first_node_in_group("guild_window")
	if not window:
		client.feedback.emit("Guilds need an online character.")
		return
	if panel.visible:
		_toggle()
	GameAudio.cue("ui/menu_open")
	window.open()

func _open_journal() -> void:
	if panel.visible:
		_toggle()
	GameAudio.cue("ui/menu_open")
	journal.open()

func _toggle() -> void:
	GameAudio.cue("ui/menu_open")
	panel.visible = not panel.visible
	if panel.visible:
		panel.add_to_group("open_inventory")
	else:
		panel.remove_from_group("open_inventory")
	dock.visible = not panel.visible
	toggle.visible = not panel.visible
	journal_button.visible = toggle.visible
	if panel.visible and not mannequin:
		_portrait()
	if mannequin:
		mannequin.process_mode = Node.PROCESS_MODE_INHERIT if panel.visible else Node.PROCESS_MODE_DISABLED
		preview.render_target_update_mode = SubViewport.UPDATE_ALWAYS if panel.visible else SubViewport.UPDATE_DISABLED
	_loot()
	_layout()
	_refresh()
	if client.load_error != "":
		_message(client.load_error)

func _portrait() -> void:
	portrait.build()
	preview = portrait.preview
	mannequin = portrait.mannequin
	player.look_changed.connect(_refresh)

func _message(text: String) -> void:
	until = Time.get_ticks_msec()+3400
	if panel.visible or get_parent().get("combat") == null:
		toast.text = text
		toast.show()

func _process(_delta: float) -> void:
	if until and Time.get_ticks_msec() > until:
		until = 0
		toast.hide()

func _toggle_stats() -> void:
	EquipmentView.set_open(drawer,tab,not drawer.visible)
	_layout()

func _notification(what: int) -> void:
	if what == NOTIFICATION_DRAG_BEGIN and panel.visible:
		outside.show()
	elif what == NOTIFICATION_DRAG_END:
		outside.hide()

func _can_discard(point: Vector2, data: Variant) -> bool:
	return panel.visible and not covers(point) and data is Dictionary and data.has("uid") and str(data.get("src","")).is_valid_int() and client.snapshot.slots.get(data.src,{}).get("uid")==data.uid and not client.catalog.forbids(client.snapshot.slots[data.src].key,"no_destroy")

func _discard_drag(_point: Vector2, data: Dictionary) -> void:
	selected = data.src
	_ask_drop(data)

func _refresh() -> void:
	var slots: Dictionary = client.snapshot.slots
	var worn: Dictionary = client.catalog.look(slots)
	var used := slots.size()-worn.size()
	for i in dock.get_child_count():
		_key_line(dock.get_child(i),MENU.keys()[i])
	toggle.tooltip_text = "%s     Inventory     %d / %d" % [Controls.tag(KEY_I),used,Catalog.CAPACITY]
	var active := 0
	if client.remote:
		for state in client.quest_data.get("states", {}).values():
			if state.get("state", "") == "active":
				active += 1
	else:
		for state in client.snapshot.get("quests",{}).values():
			if state == preload("res://scripts/quests.gd").State.IN_PROGRESS:
				active += 1
	journal_button.tooltip_text = Controls.tag(KEY_Q)+"     Quests" + ("     %d" % active if active else "")
	coins.text = "%s gold" % client.snapshot.gold
	capacity.text = "Bag    %d / %d" % [used,Catalog.CAPACITY]
	if not panel.visible:
		return
	if mannequin:
		mannequin.set_look(player.look)
		portrait.dress(worn)
	if not slots.has(selected):
		selected = "main_hand"
	EquipmentView.show_stats(figures,worn,client.catalog.rows)
	var blocked := not preload("res://scripts/equipment.gd").can_shield(worn.main_hand[0])
	for id in cells:
		var item: Dictionary = slots.get(id,{})
		cells[id].display(item,selected==id,blocked and id=="off_hand")
		if item.is_empty(): continue
		var hints := PackedStringArray()
		if id.is_valid_int():
			if client.catalog.rows[item.key].slot: hints.append("Shift-click to equip")
			if item.count>1: hints.append("Shift-click to split")
			if not client.catalog.forbids(item.key,"no_destroy"): hints.append("Drag outside to drop")
		elif id!="main_hand":
			hints.append("Right-click to remove")
		cells[id].set_meta("inventory_hint","  ·  ".join(hints))

## Shift-click puts gear on and splits a stack.
func quick_slot(id: String) -> void:
	if not id.is_valid_int(): return
	if client.catalog.rows[client.snapshot.slots[id].key].slot:
		activate(id)
	elif client.snapshot.slots.get(id,{}).get("count",0)>1:
		selected = id
		_split()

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

func _ask_drop(intent := {}) -> void:
	if client.catalog.forbids(client.snapshot.slots[selected].key,"no_destroy"):
		client.feedback.emit("This item cannot be destroyed, so it cannot be dropped.")
		return
	pending = client.item_intent(selected) if intent.is_empty() else intent
	confirm.present("Drop item", "Drop %s? You have 90 seconds to retrieve it. Stay nearby to pick it back up." % client.catalog.title(client.snapshot.slots[selected]),
		[{"id":"keep","text":"Keep item"},{"id":"drop","text":"Drop on the ground"}],490)

func _loot() -> void:
	for child in loot.get_children():
		if child == nearby or child == loot_surface: continue
		loot.remove_child(child)
		child.queue_free()
	loot.visible = not panel.visible and not client.nearby.is_empty()
	if not loot.visible:
		return
	var n: int = client.nearby.size()
	loot_page = clampi(loot_page,0,floori((n-1)/3.))
	var ids: Array = client.nearby.slice(loot_page*3,loot_page*3+3)
	loot.size = Vector2(365,57+ids.size()*62)
	nearby.text = "Nearby  ·  %d" % n
	if n>3:
		_button(loot,"›",Rect2(148,7,38,33),func():
			loot_page = (loot_page+1)%ceili(n/3.)
			_loot())
	_button(loot,Controls.tag(KEY_L)+"   Take all",Rect2(214,7,139,34),client.collect)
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
			ItemIcon.button(button,client.catalog.icon(drop.items.back()),drop.items.back(),32)
			button.tooltip_text = ""
	_layout()

func drag_intent(id: String) -> Dictionary:
	return client.item_intent(id)

## The key that opens the window, on a second line. The wiki has none yet.
func _key_line(button: Button, title: String) -> void:
	var keys := {"Guild":KEY_U,"Quests":KEY_Q,"Bag":KEY_I}
	var tag := "[Esc]" if title=="Menu" else Controls.tag(keys[title]) if keys.has(title) else ""
	button.text = title+"\n"+tag if tag else title

func _place_dock() -> void:
	var area := get_viewport().get_visible_rect().size
	dock.position = area-dock.size-Vector2(12,104 if area.x<dock.size.x*2+530 else 14)

func _shortcut(title: String) -> void:
	match title:
		"Quests": _open_journal()
		"Guild": _open_guild()
		"Bag": _toggle()
		"Menu":
			var menu := get_tree().get_first_node_in_group("game_menu")
			if menu: menu._show("Game menu")
