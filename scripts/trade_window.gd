extends "res://scripts/rpg_window.gd"

const Cell := preload("res://scripts/inventory_slot.gd")
const Catalog := preload("res://scripts/item_catalog.gd")
const LIMIT := 14
const DIM := Vector2(1140,646)
const LOCKED := Color("7fcf62")
var net: Node
var client: Node
var trade := {}
var cells := {}
var balance: Label
var status: Label
var peer_title: Label
var gold := LineEdit.new()
var peer_gold := LineEdit.new()
var confirm := Button.new()
var swap := Button.new()
var plates := {}
var picker := ColorRect.new()
var quantity := SpinBox.new()
var quantity_heading := Handle.new()
var source := ""
var debounce := Timer.new()
var pending := false
var closing := false

func _label(parent: Control, text: String, rect: Rect2, px := 19) -> Label:
	var label := Label.new()
	parent.add_child(label)
	RpgStyle.heading(label)
	label.add_theme_font_size_override("font_size",px)
	label.text = text
	label.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	label.position = rect.position
	label.size = rect.size
	return label

func _button(parent: Control, button: Button, text: String, at: Vector2, action: Callable, primary := false) -> void:
	parent.add_child(button)
	RpgStyle.gild(button,primary)
	button.text = text
	button.position = at
	button.size = Vector2(144,44)
	button.pressed.connect(action)

func _grid(prefix: String, at: Vector2, total: int, step: int) -> void:
	for i in total:
		var cell := Cell.new()
		window.add_child(cell)
		cell.position = at + Vector2(i%7,floori(i/7.0))*step
		var key := prefix+str(i)
		cell.setup(self,key,Vector2.ONE*(step-4),prefix=="peer")
		cells[key] = cell

## The state of one offer: a pill in its header and a frame around it.
func _plate(prefix: String, header: float, area: Rect2) -> void:
	var frame := Panel.new()
	frame.mouse_filter = MOUSE_FILTER_IGNORE
	window.add_child(frame)
	frame.position = area.position
	frame.size = area.size
	var pill := Label.new()
	window.add_child(pill)
	RpgStyle.heading(pill)
	pill.add_theme_font_size_override("font_size",16)
	pill.add_theme_constant_override("outline_size",0)
	pill.add_theme_color_override("font_shadow_color",Color.TRANSPARENT)
	pill.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	pill.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	pill.position = Vector2(886,header)
	pill.size = Vector2(184,32)
	plates[prefix] = {"frame":frame,"pill":pill,"stage":-1}

func _show_stage(prefix: String, offer: Dictionary, approved: bool) -> void:
	var plate: Dictionary = plates[prefix]
	var stage := 2 if approved else (1 if offer.frozen else 0)
	if plate.stage == stage: return
	var changed: bool = plate.stage >= 0 and stage > plate.stage
	plate.stage = stage
	var edge: Color = [Color("986332"),LOCKED,RpgStyle.GOLD][stage]
	plate.pill.text = ["Choosing…","CONFIRMED","WANTS TO TRADE" if prefix=="peer" else "TRADE PRESSED"][stage]
	plate.pill.add_theme_color_override("font_color",RpgStyle.MUTED if stage==0 else Color("1c1006"))
	plate.pill.add_theme_stylebox_override("normal",RpgStyle.box(Color("241108") if stage==0 else edge,edge))
	var border := RpgStyle.box(Color.TRANSPARENT if stage==0 else Color(edge,.1),edge)
	border.set_border_width_all(1 if stage==0 else 4)
	border.draw_center = stage > 0
	plate.frame.add_theme_stylebox_override("panel",border)
	if changed:
		for node in [plate.frame,plate.pill]:
			node.modulate = Color(2.2,2.2,2.2)
			create_tween().tween_property(node,"modulate",Color.WHITE,.7)

func _ready() -> void:
	super()
	window.size = DIM
	heading.text = "Inventory"
	heading.size = Vector2(1072,60)
	close.position = Vector2(1082,22)
	balance = _label(window,"",Rect2(312,20,280,40))
	balance.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	RpgStyle.surface(window,RpgStyle.Surface.LEATHER,Rect2(22,92,580,421))
	_grid("bag",Vector2(34,104),Catalog.CAPACITY,80)
	_label(window,"Drag items to your offer or right-click to move them.",Rect2(36,523,560,36),17)
	status = _label(window,"",Rect2(36,577,760,42))
	peer_title = _label(window,"",Rect2(628,20,250,40),20)
	_label(window,"Your offer",Rect2(628,298,250,40),22)
	for side in 2:
		var y := 66+side*276
		RpgStyle.surface(window,RpgStyle.Surface.LEATHER,Rect2(618,y,498,222))
		_grid("mine" if side else "peer",Vector2(631,y+12),LIMIT,68)
		_label(window,"Gold",Rect2(638,y+157,90,42))
		var field := gold if side else peer_gold
		window.add_child(field)
		field.position = Vector2(782,y+157)
		field.size = Vector2(312,42)
		field.alignment = HORIZONTAL_ALIGNMENT_RIGHT
		field.add_theme_font_size_override("font_size",19)
		RpgStyle.field(field)
		field.add_theme_color_override("font_uneditable_color",RpgStyle.GOLD)
		field.add_theme_stylebox_override("read_only",RpgStyle.box(Color("241108"),Color("986332"),7))
		field.editable = side == 1
		field.max_length = 19
		field.placeholder_text = "0"
	_plate("peer",24,Rect2(618,66,498,222))
	_plate("mine",302,Rect2(618,342,498,222))
	_button(window,confirm,"Confirm",Vector2(810,576),_send.bind("confirm"))
	_button(window,swap,"Trade",Vector2(962,576),_send.bind("exchange"),true)
	confirm.tooltip_text = "Lock your offer. You cannot change it afterwards."
	swap.tooltip_text = "Available once both players have confirmed. Both must press it."
	window.add_child(picker)
	picker.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	picker.color = Color("100804aa")
	var box := Panel.new()
	picker.add_child(box)
	RpgStyle.frame(box)
	box.position = Vector2(383,215)
	box.size = Vector2(374,212)
	box.add_child(quantity_heading)
	quantity_heading.attach(box,"trade_quantity","How many to offer?")
	quantity_heading.size = Vector2(339,60)
	quantity_heading.place(DIM,box.position)
	box.add_child(quantity)
	RpgStyle.field(quantity.get_line_edit())
	quantity.position = Vector2(36,74)
	quantity.size = Vector2(302,44)
	quantity.min_value = 1
	_button(box,Button.new(),"Cancel",Vector2(36,140),picker.hide)
	_button(box,Button.new(),"Add",Vector2(194,140),_add,true)
	picker.hide()
	add_child(debounce)
	debounce.one_shot = true
	debounce.timeout.connect(_publish_gold)
	gold.text_changed.connect(_gold_changed)
	client.snapshot_changed.connect(_refresh)

func _layout() -> void:
	if not visible: return
	var k := minf(1.,minf((size.x-24)/DIM.x,(size.y-24)/DIM.y))
	window.scale = Vector2.ONE*k
	_center()

func receive(data: Dictionary) -> void:
	if closing: return
	var opening := trade.is_empty()
	if opening or data.mine.frozen or data.mine.edited != trade.mine.edited or data.version == trade.version:
		pending = false
		if opening or data.mine.frozen or debounce.is_stopped():
			gold.text = str(data.mine.gold)
	if data.mine.frozen:
		debounce.stop()
		picker.hide()
	trade = data
	if opening:
		show()
		_layout()
	_refresh()

func finish() -> void:
	closing = false
	hide()
	picker.hide()
	debounce.stop()
	trade = {}
	pending = false
	for plate in plates.values():
		plate.stage = -1

func cancel() -> void:
	if picker.visible:
		picker.hide()
	elif not trade.is_empty():
		if net.social_request({"action":"cancel","id":trade.id}):
			closing = true
			debounce.stop()
			hide()
		else:
			finish()

func _input(event: InputEvent) -> void:
	if not visible or not event is InputEventKey or _chatting(): return
	if event.pressed and event.keycode == KEY_ESCAPE:
		get_viewport().set_input_as_handled()
		cancel()
	elif not get_viewport().gui_get_focus_owner() is LineEdit:
		get_viewport().set_input_as_handled()

func _refresh() -> void:
	if trade.is_empty(): return
	var locked: bool = trade.mine.frozen
	peer_title.text = trade.name + "’s offer"
	peer_gold.text = str(trade.theirs.gold)
	gold.editable = not locked
	balance.text = "%d gold" % (client.snapshot.gold-trade.mine.gold)
	var bag: Dictionary = client.snapshot.slots.duplicate(true)
	for row in trade.mine.items:
		if bag.has(row.slot):
			bag[row.slot].count -= row.item.count
			if bag[row.slot].count <= 0: bag.erase(row.slot)
	for i in Catalog.CAPACITY:
		_display("bag"+str(i),bag.get(str(i),{}),locked)
	for i in LIMIT:
		var mine: Array = trade.mine.items
		var peer: Array = trade.theirs.items
		_display("mine"+str(i),mine[i].item if i<mine.size() else {},locked)
		_display("peer"+str(i),peer[i].item if i<peer.size() else {},true,not trade.theirs.frozen and i<peer.size())
	_show_stage("mine",trade.mine,trade.ready)
	_show_stage("peer",trade.theirs,trade.peerReady)
	if locked and trade.theirs.frozen:
		if trade.ready:
			status.text = "Waiting for "+trade.name+" to press Trade…"
		elif trade.peerReady:
			status.text = trade.name+" pressed Trade. Check both offers, then press Trade."
		else:
			status.text = "Both offers are locked. Press Trade to finish."
	elif locked:
		status.text = "Your offer is locked. Waiting for "+trade.name+" to confirm…"
	elif trade.theirs.frozen:
		status.text = trade.name+" confirmed and can’t change their offer. Confirm yours."
	else:
		status.text = "Confirm locks your offer. Trade opens once both confirm."
	_buttons()

func _display(key: String, item: Dictionary, locked: bool, gray := false) -> void:
	var cell: Cell = cells[key]
	cell.read_only = locked
	cell.disabled = locked
	cell.mouse_default_cursor_shape = CURSOR_ARROW if locked else CURSOR_POINTING_HAND
	cell.view.shine.set_shader_parameter("preview_gray",gray)
	cell.view.rim.set_shader_parameter("preview_gray",gray)
	cell.view.modulate.a = .68 if gray else 1.
	cell.display(item,false,false)

func _buttons() -> void:
	var empty: bool = trade.mine.items.is_empty() and trade.theirs.items.is_empty() and trade.mine.gold+trade.theirs.gold == 0
	confirm.disabled = empty or pending or trade.mine.frozen or not debounce.is_stopped()
	confirm.text = "Confirmed" if trade.mine.frozen else "Confirm"
	swap.disabled = not (trade.mine.frozen and trade.theirs.frozen) or trade.ready or pending

func _gold_changed(text: String) -> void:
	if not text.is_empty() and (not text.is_valid_int() or text.to_int()<0 or text.to_int()>client.snapshot.gold):
		gold.text = str(client.snapshot.gold if text.is_valid_int() and text.to_int()>client.snapshot.gold else trade.mine.gold)
		gold.caret_column = gold.text.length()
	debounce.start(.25)
	_buttons()

func _publish_gold() -> void:
	if pending:
		debounce.start(.25)
	elif gold.text.to_int()!=trade.mine.gold:
		_send("offer")
	else:
		_buttons()

func _send(action: String, slot := "", count := 0) -> void:
	if trade.is_empty() or pending: return
	var data := {"action":action,"id":trade.id,"version":trade.version}
	if action == "offer":
		if trade.mine.frozen: return
		debounce.stop()
		data.gold = gold.text.to_int()
		if slot != "":
			data.slot = slot
			data.uid = client.snapshot.slots[slot].uid
			data.count = count
	pending = net.social_request(data)
	_buttons()

func select_slot(_key: String) -> void:
	pass

func drag_intent(key: String) -> Dictionary:
	return {"src":key,"uid":cells[key].item.uid,"version":trade.mine.edited}

func transfer(data: Dictionary, dest: String) -> void:
	if trade.is_empty() or data.get("version")!=trade.mine.edited or not cells.has(data.src): return
	if cells[data.src].item.get("uid")!=data.uid: return
	if dest.begins_with("mine") != data.src.begins_with("mine"):
		activate(data.src)

func activate(key: String) -> void:
	if pending or trade.mine.frozen or cells[key].item.is_empty(): return
	if key.begins_with("mine"):
		_send("offer",trade.mine.items[key.trim_prefix("mine").to_int()].slot,0)
		return
	source = key.trim_prefix("bag")
	var item: Dictionary = cells[key].item
	if client.catalog.forbids(item.key,"no_trade"):
		status.text = "This item cannot be traded."
		return
	if trade.mine.items.size()>=LIMIT and not trade.mine.items.any(func(row): return row.slot==source):
		status.text = "Your offer is full."
		return
	quantity.max_value = item.count
	quantity.value = item.count
	if item.count>1:
		picker.show()
		quantity.get_line_edit().grab_focus()
		quantity.get_line_edit().select_all()
	else:
		_add()

func _add() -> void:
	if not client.snapshot.slots.has(source) or trade.is_empty(): return
	quantity.apply()
	picker.hide()
	var total: int = client.snapshot.slots[source].count
	_send("offer",source,total-cells["bag"+source].item.count+int(quantity.value))
