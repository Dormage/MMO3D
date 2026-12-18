extends "res://scripts/rpg_window.gd"
## The 2D AuctionPanel, AddOrderPanel and MyOrdersPanel share a movable frame.
const Catalog := preload("res://scripts/item_catalog.gd")
const Market := preload("res://scripts/local_auction.gd")
const DIM := Vector2(1110,690)
const PAGES := ["Listings","My bag","Catalogue"]
const GREEN := "315839"
const AMBER := "934319"
const RED := "752721"
var client: Node
var page := 0
var listing_offset := 0
var tabs: Array[Button] = []
var search := LineEdit.new()
var public_rows: VBoxContainer
var own_rows: VBoxContainer
var title: Label
var purse: Label
var status: Label
var total: Label
var item_button: Button
var side: Button
var submit: Button
var qty := LineEdit.new()
var price := LineEdit.new()
var confirm := preload("res://scripts/rpg_dialog.gd").new()
var pending := {}
var draft := {}
var catalogue := []
const PAGE_SIZE := 28

func _label(parent: Control, rect: Rect2, text: String, pt := 17, paper := false) -> Label:
	var label := Label.new()
	parent.add_child(label)
	label.position = rect.position
	label.size = rect.size
	label.text = text
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	label.mouse_filter = MOUSE_FILTER_IGNORE
	label.add_theme_font_size_override("font_size",pt)
	if paper:
		label.add_theme_color_override("font_color",RpgStyle.INK)
	else:
		RpgStyle.heading(label)
	return label

func _button(parent: Control, rect: Rect2, text: String, fn: Callable, color := "") -> Button:
	var button := Button.new()
	parent.add_child(button)
	RpgStyle.gild(button)
	if color:
		button.add_theme_stylebox_override("normal",RpgStyle.box(Color(color),Color("c3914e"),5))
	button.text = text
	button.position = rect.position
	button.size = rect.size
	button.pressed.connect(fn)
	return button

func _field(field: LineEdit, rect: Rect2, hint: String, length: int) -> void:
	window.add_child(field)
	field.position = rect.position
	field.size = rect.size
	field.placeholder_text = hint
	field.max_length = length
	field.add_theme_stylebox_override("normal",RpgStyle.box(RpgStyle.INK,RpgStyle.GOLD,7))
	field.add_theme_color_override("font_color",RpgStyle.PALE)
	field.add_theme_color_override("font_placeholder_color",RpgStyle.MUTED)

func _list(rect: Rect2) -> VBoxContainer:
	var scroll := ScrollContainer.new()
	window.add_child(scroll)
	scroll.position = rect.position
	scroll.size = rect.size
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	scroll.follow_focus = true
	var rows := VBoxContainer.new()
	scroll.add_child(rows)
	rows.size_flags_horizontal = SIZE_EXPAND_FILL
	rows.add_theme_constant_override("separation",1)
	return rows

func _ready() -> void:
	super()
	window.size = DIM
	heading.text = "Auction House"
	heading.size = Vector2(720,42)
	close.position = Vector2(1050,23)
	purse = _label(window,Rect2(742,20,288,40),"",20)
	purse.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	RpgStyle.surface(window,RpgStyle.Surface.PAPER,Rect2(23,118,541,488))
	RpgStyle.surface(window,RpgStyle.Surface.LEATHER,Rect2(578,68,509,292))
	RpgStyle.surface(window,RpgStyle.Surface.PAPER,Rect2(578,414,509,192))
	for i in PAGES.size():
		tabs.append(_button(window,Rect2(25+i*107,70,102,39),PAGES[i],_page.bind(i)))
	_field(search,Rect2(351,70,212,39),"Find an item",40)
	search.text_changed.connect(func(_text): _browse(0))
	public_rows = _list(Rect2(35,128,518,468))
	title = _label(window,Rect2(600,82,302,35),"New order",22)
	_button(window,Rect2(926,82,140,34),"New order",_new.bind(true))
	item_button = _button(window,Rect2(599,127,466,54),"Choose an item",_pick)
	item_button.set_drag_forwarding(Callable(),_can_drop,_drop)
	item_button.add_theme_constant_override("icon_max_width",40)
	item_button.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	for i in 3:
		_label(window,Rect2(602+i*159,186,145,27),["Action","Quantity","Gold per item"][i],16)
	side = _button(window,Rect2(600,215,146,42),"Sell",_toggle)
	_field(qty,Rect2(759,215,146,42),"Amount",2)
	_field(price,Rect2(918,215,146,42),"Unit price",10)
	price.add_theme_color_override("font_uneditable_color",RpgStyle.PALE)
	price.add_theme_stylebox_override("read_only",RpgStyle.box(RpgStyle.INK,Color("946c38"),7))
	for button in [item_button,side]:
		button.add_theme_color_override("font_disabled_color",RpgStyle.PALE)
		button.add_theme_color_override("icon_disabled_color",Color.WHITE)
	for field in [qty,price]:
		field.text_changed.connect(func(_text): _summary())
	total = _label(window,Rect2(601,269,270,72),"",16)
	total.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	submit = _button(window,Rect2(879,281,185,48),"Confirm",_ask,GREEN)
	_label(window,Rect2(589,366,455,40),"My Orders",21)
	own_rows = _list(Rect2(591,423,482,174))
	status = _label(window,Rect2(37,612,1030,56),"",17)
	status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	add_child(confirm)
	confirm.chosen.connect(func(id):
		if id == "yes":
			_execute())

func _layout() -> void:
	if not visible or minf(size.x,size.y) < 32:
		return
	window.scale = Vector2.ONE*minf(1.,minf((size.x-26)/DIM.x,(size.y-26)/DIM.y))
	window.position = ((size-DIM*window.scale)*.5).round()

func _input(event: InputEvent) -> void:
	if visible and not confirm.visible and event is InputEventKey and event.pressed and event.keycode == KEY_ESCAPE:
		get_viewport().set_input_as_handled()
		cancel()

func _changed() -> void:
	if not visible:
		return
	if page != 2:
		var scroll := int(public_rows.get_parent().scroll_vertical)
		_browse(listing_offset if page == 0 else 0)
		public_rows.get_parent().scroll_vertical = scroll
	_mine()
	if draft.get("action") == "auction_fill" and not client.snapshot.auction.orders.has(draft.id):
		draft = {"sell":true}
		_form()
		status.text = "This listing has closed."
	else:
		_summary()

func open(mode: String) -> void:
	if client.remote and not client.market_changed.is_connected(_changed):
		client.market_changed.connect(_changed)
		client.snapshot_changed.connect(_changed)
	if catalogue.is_empty():
		for key in client.catalog.rows:
			for t in client.catalog.rows[key].tiers:
				if Catalog.MATERIALS.has(key) and int(t) != {"prism_shard":4,"azure_scale":5,"solar_thread":6}.get(key,1):
					continue
				catalogue.append({"key":key,"tier":int(t)})
	move_to_front()
	show()
	_layout()
	if mode == "submit":
		_new(true)
	else:
		draft = {"sell":true}
		_form()
		_page(0)
		status.text = "Buy from sellers or sell to buyers. Select a listing to review the total."
	_mine()
	if mode == "orders":
		status.text = "Your open orders are shown on the right. Cancel an order to recover its remaining items or gold."
		if own_rows.get_child(0) is not Label:
			own_rows.get_child(0).get_child(-1).grab_focus()

func _name(item: Dictionary) -> String:
	return "T%d  %s" % [item.tier,client.catalog.row(item).name]

func _page(index: int) -> void:
	page = index
	for i in tabs.size():
		RpgStyle.gild(tabs[i],i == index)
	search.clear()
	_browse()

func _clear(rows: VBoxContainer) -> void:
	for child in rows.get_children():
		rows.remove_child(child)
		child.queue_free()
	rows.get_parent().scroll_vertical = 0

func _row(rows: VBoxContainer, item: Dictionary, note: String, action: String, color: String, fn: Callable) -> void:
	var row := Control.new()
	rows.add_child(row)
	var mine := rows == own_rows
	var h := 57 if mine else 66
	row.custom_minimum_size.y = h
	var line := ColorRect.new()
	row.add_child(line)
	line.color = Color("7a491c60")
	line.position.y = h-1
	line.size = Vector2(461 if mine else 498,1)
	var icon := TextureRect.new()
	row.add_child(icon)
	icon.texture = client.catalog.icon(item)
	icon.set_meta("inspect_item",item)
	icon.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	icon.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	icon.texture_filter = TEXTURE_FILTER_NEAREST
	icon.position = Vector2(3,5)
	icon.size = Vector2.ONE*(h-11)
	var x := 363 if mine else 399
	var name_label := _label(row,Rect2(h,4,x-h-4,25),_name(item),17,true)
	name_label.add_theme_font_override("font",RpgStyle.font())
	name_label.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	name_label.set_meta("inspect_item",item)
	name_label.mouse_filter = MOUSE_FILTER_PASS
	_label(row,Rect2(h,28,x-h,22),note,15,true)
	_button(row,Rect2(x,(h-36)*.5,97,36),action,fn,color)
	if page == 1 and not mine:
		icon.set_drag_forwarding(_drag_item.bind(item),Callable(),Callable())

func _drag_item(_pos: Vector2, item: Dictionary) -> Variant:
	var ghost := TextureRect.new()
	ghost.texture = client.catalog.icon(item)
	set_drag_preview(ghost)
	return {"auction_item":item}

func _can_drop(_pos: Vector2, data: Variant) -> bool:
	return data is Dictionary and data.has("auction_item")

func _drop(_pos: Vector2, data: Variant) -> void:
	_select(data.auction_item,true)

func _empty(rows: VBoxContainer, message: String) -> void:
	var label := _label(rows,Rect2(),message,17,true)
	label.custom_minimum_size.y = 90
	label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER

func _browse(offset := 0) -> void:
	_clear(public_rows)
	var query := search.text.strip_edges().to_lower()
	var orders: Dictionary = client.snapshot.auction.orders
	if page == 0:
		var listings := []
		for id in orders:
			var order: Dictionary = orders[id]
			if not order.mine and (query.is_empty() or _name(order).to_lower().contains(query)):
				listings.append(id)
		while offset > 0 and offset >= listings.size():
			offset -= PAGE_SIZE
		listing_offset = offset
		if offset > 0:
			_button(public_rows,Rect2(),"Previous listings",_browse.bind(offset-PAGE_SIZE))
		for id in listings.slice(offset,offset+PAGE_SIZE):
			var o: Dictionary = orders[id]
			_row(public_rows,o,"%d %s   ·   %d gold each" % [o.count,"available" if o.sell else "wanted",o.price],"Buy" if o.sell else "Sell",GREEN if o.sell else AMBER,_fill.bind(id))
		if listings.size() > offset+PAGE_SIZE:
			_button(public_rows,Rect2(),"More listings",_browse.bind(offset+PAGE_SIZE))
	elif page == 1:
		for src in client.snapshot.slots:
			var item: Dictionary = client.snapshot.slots[src]
			if src.is_valid_int() and (query.is_empty() or _name(item).to_lower().contains(query)):
				var ref := item.merged({"src":src})
				_row(public_rows,ref,"%d in bag" % item.count,"Select",AMBER,_select.bind(ref,true))
	else:
		var filtered := catalogue.filter(func(item): return query.is_empty() or _name(item).to_lower().contains(query))
		if offset > 0:
			_button(public_rows,Rect2(),"Previous items",_browse.bind(offset-PAGE_SIZE))
		for item in filtered.slice(offset,offset+PAGE_SIZE):
			_row(public_rows,item,"Place a buy order","Select",GREEN,_select.bind(item,false))
		if filtered.size() > offset+PAGE_SIZE:
			_button(public_rows,Rect2(),"More items",_browse.bind(offset+PAGE_SIZE))
	if public_rows.get_child_count() == 0:
		_empty(public_rows,"No items found.")

func _mine() -> void:
	purse.text = "%d gold" % client.snapshot.gold
	_clear(own_rows)
	var orders: Dictionary = client.snapshot.auction.orders
	for id in orders:
		var o: Dictionary = orders[id]
		if o.mine:
			var note := "%s   ·   %d left   ·   %d gold each" % ["Sell" if o.sell else "Buy",o.count,o.price]
			_row(own_rows,o,note,"Cancel",RED,_cancel_order.bind(id))
	if own_rows.get_child_count() == 0:
		_empty(own_rows,"You have no open orders.")

func _pick() -> void:
	_page(1 if draft.sell else 2)

func _toggle() -> void:
	_new(not draft.sell)

func _new(sell: bool) -> void:
	draft = {"sell":sell}
	_form()
	_pick()
	status.text = "Select a bag item or drag its icon onto the order slot." if sell else "Choose an item and tier from the catalogue."

func _select(item: Dictionary, sell: bool) -> void:
	draft = {"action":"auction_create","key":item.key,"tier":item.tier,"sell":sell,"rev":client.snapshot.rev}
	if sell:
		draft.merge({"uid":item.uid,"src":item.src})
	_form()
	status.text = "Matching listings trade first. The remainder stays open until cancelled."

func _fill(id: int) -> void:
	var o: Dictionary = client.snapshot.auction.orders[id]
	draft = {"action":"auction_fill","key":o.key,"tier":o.tier,"id":id,"sell":not o.sell,"rev":client.snapshot.rev}
	_form()
	status.text = "Review the quantity and total before confirming."

func _form() -> void:
	var fill: bool = draft.get("action") == "auction_fill"
	title.text = "Trade listing" if fill else "Place an order"
	side.text = "Sell" if draft.sell else "Buy"
	side.disabled = fill
	side.add_theme_stylebox_override("normal",RpgStyle.box(Color(AMBER if draft.sell else GREEN),RpgStyle.GOLD,4))
	item_button.disabled = fill
	item_button.text = _name(draft) if draft.has("key") else "Choose an item"
	item_button.set_meta("inspect_item",draft)
	item_button.icon = client.catalog.icon(draft) if draft.has("key") else null
	qty.text = "1"
	price.editable = not fill
	price.text = str(client.snapshot.auction.orders[draft.id].price) if fill else ""
	submit.text = side.text if fill else "Place order"
	submit.add_theme_stylebox_override("normal",RpgStyle.box(Color(AMBER if draft.sell else GREEN),RpgStyle.GOLD,5))
	_summary()

func _available() -> int:
	if not draft.has("key"):
		return 0
	if draft.action == "auction_create":
		if not draft.sell:
			return Market.limit(draft.key)
		var item: Dictionary = client.snapshot.slots.get(draft.src,{})
		return item.count if item.get("uid") == draft.uid else 0
	if not client.snapshot.auction.orders.has(draft.id):
		return 0
	var count: int = client.snapshot.auction.orders[draft.id].count
	if draft.sell:
		var held := 0
		for src in client.snapshot.slots:
			var item: Dictionary = client.snapshot.slots[src]
			if src.is_valid_int() and item.key == draft.key and item.tier == draft.tier:
				held += item.count
		count = mini(count,held)
	return count

func _summary() -> void:
	submit.disabled = true
	if not draft.has("key"):
		total.text = "Choose an item first."
		return
	var available := _available()
	if not available:
		total.text = "No matching items in your bag."
		return
	if not qty.text.is_valid_int() or qty.text.to_int() < 1 or qty.text.to_int() > available:
		total.text = "Choose 1 to %d." % available
		return
	if not price.text.is_valid_int() or price.text.to_int() < 1 or price.text.to_int() > Market.MAX_PRICE:
		total.text = "Up to %d   ·   Set a unit price." % available
		return
	var cost := qty.text.to_int()*price.text.to_int()
	var shortfall: bool = not draft.sell and cost > client.snapshot.gold
	total.text = "Total   %d gold\n%s" % [cost,"Not enough gold." if shortfall else "Available   %d" % available]
	submit.disabled = shortfall

func _ask() -> void:
	if submit.disabled:
		return
	pending = draft.merged({"count":qty.text.to_int(),"price":price.text.to_int()})
	var message := "%s %d × %s for %d gold?" % [side.text,pending.count,_name(draft),pending.count*pending.price]
	if draft.action == "auction_create":
		message += "\nOpen orders reserve your items or gold."
	confirm.present("Confirm trade",message,[{"id":"no","text":"Go back"},{"id":"yes","text":"Confirm"}])

func _cancel_order(id: int) -> void:
	var o: Dictionary = client.snapshot.auction.orders[id]
	pending = {"action":"auction_cancel","id":id,"rev":client.snapshot.rev}
	var refund := "%d × %s" % [o.count,_name(o)] if o.sell else "%d gold" % (o.count*o.price)
	confirm.present("Cancel order","Return %s to your bag?" % refund,[{"id":"no","text":"Keep order"},{"id":"yes","text":"Cancel order"}])

func _execute() -> void:
	var old: Dictionary = client.snapshot
	var submitted := pending.duplicate()
	var error: String = client.auction(submitted)
	if client.remote and error == "Waiting for server.":
		error = await client.remote.completed
	if error:
		status.text = error
		return
	var message := "Order cancelled. Reserved items or gold returned."
	if submitted.action != "auction_cancel":
		var book: Dictionary = client.snapshot.auction
		var left := 0
		if client.remote:
			left = client.remote.receipt.left
		elif book.last > old.auction.last:
			left = book.orders[book.last].count
		var filled: int = submitted.count-left
		message = ""
		if filled:
			var paid := absi(client.snapshot.gold-old.gold)
			if client.remote:
				paid = client.remote.receipt.paid
			elif not submitted.sell:
				paid -= left*submitted.price
			message = "%s %d × %s for %d gold.  " % ["Sold" if submitted.sell else "Bought",filled,_name(submitted),paid]
		if left:
			message += "%s for %d × %s at %d gold each." % ["Sale" if submitted.sell else "Bid",left,_name(submitted),submitted.price]
	draft = {"sell":true}
	_form()
	_page(0)
	_mine()
	status.text = message
