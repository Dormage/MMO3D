extends "res://scripts/rpg_window.gd"
const ItemIcon := preload("res://scripts/item_icon.gd")
## Shared exchange window. Dealer quotes and player orders use separate intents.
const Catalog := preload("res://scripts/item_catalog.gd")
const Market := preload("res://scripts/local_auction.gd")
const DIM := Vector2(1190,742)
const PAGES := ["Listings","Sell order","Buy order","My orders"]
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

func _label(parent: Control, rect: Rect2, text: String, pt := 17, plain := false) -> Label:
	var label := Label.new()
	parent.add_child(label)
	label.position = rect.position
	label.size = rect.size
	label.text = text
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	label.mouse_filter = MOUSE_FILTER_IGNORE
	label.add_theme_font_size_override("font_size",pt)
	if plain:
		label.add_theme_color_override("font_color",RpgStyle.PALE)
	else:
		RpgStyle.heading(label)
	return label

func _button(parent: Control, rect: Rect2, text: String, fn: Callable, primary := false) -> Button:
	var button := Button.new()
	parent.add_child(button)
	RpgStyle.gild(button,primary)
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
	RpgStyle.field(field)

func _list(rect: Rect2) -> VBoxContainer:
	var scroll := ScrollContainer.new()
	window.add_child(scroll)
	scroll.position = rect.position
	scroll.size = rect.size
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	scroll.follow_focus = true
	RpgStyle.scrollbar(scroll.get_v_scroll_bar())
	var rows := VBoxContainer.new()
	scroll.add_child(rows)
	rows.size_flags_horizontal = SIZE_EXPAND_FILL
	rows.add_theme_constant_override("separation",1)
	return rows

const Goods := preload("res://scripts/town_goods.gd")
var dealer := false
var category := OptionButton.new()
var tier := OptionButton.new()
var sort_by := OptionButton.new()
var direction := OptionButton.new()
var slider := HSlider.new()
var bag := GridContainer.new()
var order_book := preload("res://scripts/order_book.gd").new()
var chart := preload("res://scripts/auction_history.gd").new()
var history_toggle: Button
var section_label: Label
var depth: Label
var results: Label
var refreshing := false
var stale := false
## What only a player order needs. The dealer sets the price itself.
var order_fields: Array[Control] = []
var amount_label: Label
var refresh: Button
var previous: Button
var next_page: Button
var categories := [""]

func _filter(field: OptionButton,x:int,width:int,options:Array) -> void:
	window.add_child(field)
	for option in options:
		field.add_item(option)
	field.fit_to_longest_item = false
	field.position = Vector2(x,119)
	field.size = Vector2(width,36)
	RpgStyle.gild(field)
	field.add_theme_font_size_override("font_size",16)
	field.item_selected.connect(func(_i): _browse())

func _ready() -> void:
	super()
	window.size = DIM
	heading.size = Vector2(1120,62)
	close.position = Vector2(1130,23)
	purse = _label(window,Rect2(795,20,295,40),"",21)
	purse.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	RpgStyle.surface(window,RpgStyle.Surface.LEATHER,Rect2(24,166,686,499))
	RpgStyle.surface(window,RpgStyle.Surface.LEATHER,Rect2(723,68,442,307))
	RpgStyle.surface(window,RpgStyle.Surface.NICHE,Rect2(723,385,442,280))
	for i in PAGES.size():
		tabs.append(_button(window,Rect2(25+i*122,70,117,39),PAGES[i],_page.bind(i)))
	refresh = _button(window,Rect2(270,70,200,39),"Refresh quotes",_quotes)
	_field(search,Rect2(516,70,194,39),"Search items…",40)
	search.clear_button_enabled = true
	search.text_changed.connect(func(_text): _browse())
	var names := ["All categories"]
	for slot in Catalog.SLOTS:
		if slot == "ring2": continue
		categories.append(slot)
		names.append({"main_hand":"Weapons","ring":"Rings"}.get(slot,Catalog.SLOTS[slot]))
	categories.append("materials")
	names.append("Materials")
	_filter(category,25,176,names)
	_filter(tier,207,104,["All tiers","Tier 1","Tier 2","Tier 3","Tier 4","Tier 5","Tier 6"])
	_filter(direction,317,119,["All sides","Sellers","Buyers"])
	_filter(sort_by,442,179,["Default order","Price · lowest","Price · highest","Item · A to Z"])
	_button(window,Rect2(627,119,83,36),"Reset",_reset)
	for col in [[42,300,"Item"],[374,90,"Quantity"],[474,120,"Unit price"],[600,90,"Action"]]:
		var label := _label(window,Rect2(col[0],172,col[1],32),col[2],16,true)
		label.add_theme_font_override("font",RpgStyle.font())
		if col[2] == "Quantity": amount_label = label
	public_rows = _list(Rect2(36,207,665,410))
	own_rows = _list(Rect2(36,207,665,410))
	results = _label(window,Rect2(44,621,408,35),"",16,true)
	previous = _button(window,Rect2(464,620,114,34),"Previous",func(): _browse(maxi(0,listing_offset-PAGE_SIZE)))
	next_page = _button(window,Rect2(585,620,103,34),"Next",func(): _browse(listing_offset+PAGE_SIZE))
	title = _label(window,Rect2(743,77,400,34),"",21)
	item_button = _button(window,Rect2(742,119,403,50),"Choose an item",_pick)
	item_button.set_drag_forwarding(Callable(),_can_drop,_drop)
	item_button.add_theme_constant_override("icon_max_width",38)
	item_button.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	for i in 3:
		order_fields.append(_label(window,Rect2(743+i*132,172,140,26),["Action","Quantity","Gold per item"][i],15))
	side = _button(window,Rect2(742,200,125,37),"Sell",_toggle)
	_field(qty,Rect2(875,200,122,37),"Amount",2)
	_field(price,Rect2(1006,200,139,37),"Unit price",10)
	for field in [qty,price]:
		field.add_theme_color_override("font_uneditable_color",RpgStyle.PALE)
		field.add_theme_stylebox_override("read_only",RpgStyle.box(RpgStyle.INK,Color("946c38"),7))
		field.text_changed.connect(func(_text): _summary())
	for button in [item_button,side]:
		button.add_theme_color_override("font_disabled_color",RpgStyle.PALE)
		button.add_theme_color_override("icon_disabled_color",Color.WHITE)
	window.add_child(slider)
	RpgStyle.slider(slider)
	slider.position = Vector2(744,245)
	slider.size = Vector2(399,19)
	slider.min_value = 1
	slider.value_changed.connect(func(v):
		qty.text = str(int(v))
		_summary())
	depth = _label(window,Rect2(744,265,402,30),"",16)
	total = _label(window,Rect2(743,298,231,65),"",16)
	total.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	order_fields.append_array([side,qty,price,slider])
	submit = _button(window,Rect2(980,309,165,44),"Confirm",_ask,true)
	section_label = _label(window,Rect2(745,391,242,32),"Inventory",17)
	history_toggle = _button(window,Rect2(988,390,157,33),"Price history",_toggle_chart)
	window.add_child(chart)
	chart.position = Vector2(742,433)
	chart.size = Vector2(404,220)
	chart.hide()
	window.add_child(bag)
	bag.columns = 7
	bag.position = Vector2(742,424)
	bag.add_theme_constant_override("h_separation",6)
	bag.add_theme_constant_override("v_separation",3)
	status = _label(window,Rect2(37,672,1112,49),"",17)
	status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	window.add_child(order_book)
	order_book.position = Vector2(24,166)
	order_book.size = Vector2(686,499)
	order_book.hide()
	order_book.back.connect(func(): order_book.hide())
	order_book.selected.connect(_quote)
	add_child(confirm)
	confirm.chosen.connect(func(id):
		if id == "yes": _execute())

func _reset() -> void:
	order_book.hide()
	for field in [category,tier,direction,sort_by]: field.select(0)
	search.clear()
	_browse()

func _layout() -> void:
	if not visible or minf(size.x,size.y) < 32:
		return
	window.scale = Vector2.ONE*minf(1.,minf((size.x-26)/DIM.x,(size.y-26)/DIM.y))
	_center()

func _input(event: InputEvent) -> void:
	if visible and not confirm.visible and event is InputEventKey and event.pressed and event.keycode == KEY_ESCAPE:
		get_viewport().set_input_as_handled()
		if order_book.visible: order_book.hide()
		else: cancel()

## Players and shops change orders all the time. Draw them a few times a second
## at most, and not at all for the dealer, who has nothing to do with them.
func _orders_changed() -> void:
	if dealer or stale or not visible: return
	stale = true
	await get_tree().create_timer(.2).timeout
	stale = false
	if not dealer: _changed()

func _changed() -> void:
	if not visible:
		return
	var scroller := (own_rows if page == 3 else public_rows).get_parent() as ScrollContainer
	var scroll := scroller.scroll_vertical
	_browse(listing_offset,true)
	scroller.scroll_vertical = scroll
	_mine()
	if dealer:
		_requote()
		return
	if draft.get("action") in ["auction_fill","auction_edit"] and (not client.snapshot.auction.orders.has(draft.id) or
			(draft.action=="auction_edit" and client.snapshot.auction.orders[draft.id].count!=draft.old_count)):
		confirm.hide()
		draft = {"sell":true}
		_form()
		status.text = "This order changed. Select it again."
	else:
		# A passive fill of another order can change the bag while composing.
		# Keep the draft, but never silently approve a different inventory revision.
		if draft.has("rev") and draft.rev!=client.snapshot.rev:
			draft.rev = client.snapshot.rev
			if confirm.visible:
				confirm.hide()
				status.text = "Your inventory changed. Review the order again."
		if order_book.visible: _book(false)
		_summary()

## Keep the chosen item when the bag or its price changes.
func _requote() -> void:
	if not draft.has("uid"): return
	var item := _bag_item(draft.src)
	if item.get("uid") != draft.uid:
		confirm.hide()
		draft = {"sell":true}
		_form()
		return
	draft.rev = client.snapshot.rev
	if confirm.visible: pending.rev = draft.rev
	if item.price != draft.price:
		draft.price = item.price
		status.text = "The price changed to %s gold." % _gold(item.price)
		if confirm.visible: confirm.hide()
	_form()

static func _gold(amount: int) -> String:
	var text := str(amount)
	var at := text.length()-3
	while at > 0:
		text = text.insert(at," ")
		at -= 3
	return text

## How many more of this the dealer takes before it pays less than usual.
## Below zero when the server did not say.
func _wanted(item: Dictionary) -> int:
	if not client.remote: return -1
	return client.remote.wanted.get("%s/%d" % [item.key,item.tier],-1)

func _restored() -> void:
	if not visible or dealer: return
	# A fill during the outage may have changed history without changing our bag.
	if chart.visible and draft.has("key"): chart.select(client.remote,draft)

func open(mode: String) -> void:
	dealer = mode.begins_with("market_")
	refresh.visible = dealer and client.remote != null
	heading.text = "Black Market" if dealer else "Auction House"
	client.catalog.warm_icons()
	for control in order_fields: control.visible = not dealer
	amount_label.text = "Wanted" if dealer else "Quantity"
	depth.position.y = 178 if dealer else 265
	total.position.y = 214 if dealer else 298
	total.size = Vector2(402,88) if dealer else Vector2(231,65)
	for i in tabs.size():
		tabs[i].visible = not dealer or i == 1
		tabs[i].text = "Sell gear" if dealer else PAGES[i]
		tabs[i].position.x = 25 if dealer else 25+i*122
	var sides := ["All offers","In your bag"] if dealer else ["All sides","Sellers","Buyers"]
	direction.clear()
	for side_name in sides: direction.add_item(side_name)
	if dealer and category.item_count == categories.size():
		category.remove_item(category.item_count-1)
	elif not dealer and category.item_count < categories.size():
		category.add_item("Materials")
	if client.remote and not client.market_changed.is_connected(_orders_changed):
		client.remote.market_restored.connect(_restored)
		client.market_changed.connect(_orders_changed)
		client.snapshot_changed.connect(_changed)
		client.remote.offers_changed.connect(_changed)
	if catalogue.is_empty():
		for key in client.catalog.rows:
			for t in client.catalog.rows[key].tiers:
				if Goods.SPECIAL.has(key):
					if int(t) == 6: continue
				elif Catalog.MATERIALS.has(key) and int(t) != Goods.grade(key):
					continue
				catalogue.append({"key":key,"tier":int(t)})
	move_to_front()
	show()
	_layout()
	page = 1 if dealer else 0
	_reset()
	_page(3 if mode=="orders" else (1 if mode in ["submit","market_sell"] else 0))
	_mine()
	if dealer: await _quotes()

func _quotes() -> void:
	if not client.remote or refreshing: return
	refresh.disabled = true
	refreshing = true
	var error: String = client.trade({"action":"market_quotes","rev":client.snapshot.rev})
	if error == "Waiting for server.": error = await client.remote.completed
	refresh.disabled = false
	refreshing = false
	if visible and dealer:
		_changed()
		if error: status.text = error

func _name(item: Dictionary) -> String:
	return "T%d  %s" % [item.tier,client.catalog.row(item).name]

func _page(index: int) -> void:
	page = 1 if dealer else index
	draft = {"sell":page==1}
	_form()
	for i in tabs.size():
		RpgStyle.gild(tabs[i],i == page)
	direction.disabled = not dealer and page in [1,2]
	if direction.disabled: direction.select(0)
	public_rows.get_parent().visible = page != 3
	own_rows.get_parent().visible = page == 3
	status.text = ("The dealer buys all gear and sets the price. It wants a number of each item every day. After that the price drops a little with every sale. What nobody sells gets dearer every day." if dealer else [
		"Buy from sellers or sell to buyers. Select a listing to review the total.",
		"Choose an item from your bag and set your asking price.",
		"Choose an item to place a bid. Gold is reserved until the order fills or you cancel.",
		"Cancel an order to recover the remaining items or gold."][page])
	_browse()

func _clear(rows: VBoxContainer) -> void:
	for child in rows.get_children():
		rows.remove_child(child)
		child.queue_free()
	rows.get_parent().scroll_vertical = 0
	rows.remove_meta("shown")

func _row(rows: VBoxContainer, item: Dictionary, note: String, action: String, fn: Callable) -> void:
	var row := Control.new()
	rows.add_child(row)
	row.custom_minimum_size.y = 67
	var stripe := ColorRect.new()
	row.add_child(stripe)
	stripe.color = Color("7a491c14") if row.get_index()%2 else Color("fff7de0e")
	stripe.size = Vector2(642,66)
	var icon := ItemIcon.new()
	row.add_child(icon)
	icon.mouse_filter = MOUSE_FILTER_STOP
	icon.follow_hover(icon)
	icon.display(client.catalog.icon(item),item)
	icon.position = Vector2(7,6)
	icon.size = Vector2(51,51)
	var name_label := _label(row,Rect2(68,6,260,25),_name(item),16,true)
	name_label.add_theme_font_override("font",RpgStyle.font())
	name_label.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	name_label.set_meta("inspect_item",item)
	name_label.mouse_filter = MOUSE_FILTER_PASS
	_label(row,Rect2(68,31,264,24),note,14,true)
	var amount := str(item.get("count","—"))
	if dealer:
		var left := _wanted(item)
		amount = str(left) if left >= 0 else "—"
	_label(row,Rect2(341,0,85,62),amount,16,true)
	_label(row,Rect2(436,0,114,62),_gold(item.price) if item.has("price") else "—",16,true)
	if rows==own_rows:
		_button(row,Rect2(542,12,62,38),"Edit",_edit.bind(item.order_id),true)
		_button(row,Rect2(606,12,36,38),"×",fn).tooltip_text = "Cancel order"
	elif action:
		_button(row,Rect2(550,12,91,38),action,fn)
	if page == 1 and item.has("src"): icon.set_drag_forwarding(_drag_item.bind(item),Callable(),Callable())

func _drag_item(_pos: Vector2, item: Dictionary) -> Variant:
	var ghost := ItemIcon.new()
	ghost.size = Vector2.ONE*51
	ghost.display(client.catalog.icon(item),item)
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

func _bag_item(src: String) -> Dictionary:
	var item: Dictionary = client.snapshot.slots.get(src,{})
	if item.is_empty() or (client.catalog.forbids(item.key,"no_sell") if dealer else not client.catalog.auctionable(item.key)): return {}
	var ref := item.merged({"src":src})
	if dealer:
		if client.catalog.rows[item.key].slot == "": return {}
		ref.price = Goods.value(item) if client.remote else client.local.local_offer(item)
		if client.remote:
			var quote: int = client.snapshot.get("marketQuotes",{}).get(src,0)
			if quote > 0: ref.price = quote
			elif item.has("instanceId"): return {}
	return ref

## Everything the dealer buys, with your own gear ready to sell. Prices of
## gear you do not carry come from the server.
func _dealer_entries() -> Array:
	var entries := {}
	for i in Catalog.CAPACITY:
		var item := _bag_item(str(i))
		if item.is_empty(): continue
		var id := "%s/%d/%d" % [item.key,item.tier,item.price]
		if entries.has(id): entries[id].count += item.count
		else: entries[id] = item
	if direction.selected == 1 or not client.remote: return entries.values()
	for kind: String in client.remote.offers:
		var price_now: int = client.remote.offers[kind]
		var key := kind.get_slice("/",0)
		if price_now <= 0 or entries.has("%s/%d" % [kind,price_now]): continue
		if client.catalog.rows.has(key) and not client.catalog.forbids(key,"no_sell"):
			entries[kind] = {"key":key,"tier":int(kind.get_slice("/",1)),"price":price_now}
	return entries.values()

func _browse(offset := 0, keep_book := false) -> void:
	if not keep_book: order_book.hide()
	var rows := own_rows if page == 3 else public_rows
	var entries := []
	if dealer:
		entries = _dealer_entries()
	elif page == 1:
		for i in Catalog.CAPACITY:
			var item := _bag_item(str(i))
			if item: entries.append(item)
	elif page == 2:
		entries = catalogue.filter(func(entry): return client.catalog.auctionable(entry.key))
	else:
		var book: Dictionary = client.snapshot.auction.orders
		for id in book:
			var order: Dictionary = book[id]
			if order.mine != (page == 3): continue
			if direction.selected and order.sell != (direction.selected == 1): continue
			entries.append(order.merged({"order_id":id}))
	var query := search.text.strip_edges().to_lower()
	# Show the best competing price when writing a new order.
	if not dealer and page in [1,2]:
		var best := {}
		for order in client.snapshot.auction.orders.values():
			if order.sell != (page==1) or order.mine: continue
			var key := "%s/%d" % [order.key,order.tier]
			var old: int = best.get(key,order.price)
			best[key] = mini(old,order.price) if order.sell else maxi(old,order.price)
		for index in entries.size():
			var item: Dictionary = entries[index]
			var key := "%s/%d" % [item.key,item.tier]
			if best.has(key): entries[index] = item.merged({"price":best[key]})
	var filtered := []
	for item in entries:
		if tier.selected and tier.selected != int(item.tier): continue
		var slot: String = client.catalog.rows[item.key].slot
		if category.selected and categories[category.selected] != ("materials" if slot.is_empty() else slot): continue
		if query and not _name(item).to_lower().contains(query): continue
		filtered.append(item)
	match sort_by.selected:
		0 when dealer: filtered.sort_custom(func(a,b): return a.price>b.price if a.price!=b.price else _name(a)<_name(b))
		1: filtered.sort_custom(func(a,b): return a.get("price",INF)<b.get("price",INF))
		2: filtered.sort_custom(func(a,b): return a.get("price",0)>b.get("price",0))
		3: filtered.sort_custom(func(a,b): return client.catalog.row(a).name<client.catalog.row(b).name)
	while offset>0 and offset>=filtered.size(): offset -= PAGE_SIZE
	previous.disabled = offset == 0
	next_page.disabled = offset+PAGE_SIZE >= filtered.size()
	listing_offset = offset
	results.text = "%d results     ·     Page %d of %d" % [filtered.size(),1+floori(float(offset)/PAGE_SIZE),maxi(1,ceili(float(filtered.size())/PAGE_SIZE))]
	var visible_rows := filtered.slice(offset,offset+PAGE_SIZE)
	# Leave the list alone when nothing in it changed. A rebuilt button also
	# loses the click that is on it.
	var shown := [dealer,page,visible_rows]
	if dealer: shown.append(visible_rows.map(_wanted))
	if rows.has_meta("shown") and rows.get_meta("shown") == shown:
		if not keep_book: rows.get_parent().scroll_vertical = 0
		return
	_clear(rows)
	rows.set_meta("shown",shown.duplicate(true))
	for o in visible_rows:
		if dealer:
			var owned: bool = o.has("src")
			_row(rows,o,("In your bag   ·   %d" % o.count) if owned else "Dealer offer","Sell" if owned else "",_select.bind(o,true))
		elif page == 3:
			_row(rows,o,"Sell order" if o.sell else "Buy order","Cancel",_cancel_order.bind(o.order_id))
		elif page == 0:
			_row(rows,o,"For sale" if o.sell else "Wanted","Buy" if o.sell else "Sell",_fill.bind(o.order_id))
		else:
			var note := "In your bag" if page==1 else "Place a bid"
			if o.has("price"): note = "Lowest ask" if page==1 else "Highest bid"
			_row(rows,o,note,"Select",_select.bind(o,page==1))
	if filtered.is_empty():
		_empty(rows,"No matching open orders." if page==3 else "No matching items. Try resetting the filters.")

func _mine() -> void:
	purse.text = "%s gold" % _gold(client.snapshot.gold)
	var shown := [dealer,client.snapshot.slots,client.snapshot.get("marketQuotes",{}) if dealer else {}]
	if bag.has_meta("shown") and bag.get_meta("shown") == shown: return
	bag.set_meta("shown",shown.duplicate(true))
	for old in bag.get_children():
		bag.remove_child(old)
		old.queue_free()
	for i in Catalog.CAPACITY:
		var b := Button.new()
		RpgStyle.highlight(b)
		bag.add_child(b)
		b.custom_minimum_size = Vector2(52,44)
		b.expand_icon = true
		b.icon_alignment = HORIZONTAL_ALIGNMENT_CENTER
		b.texture_filter = TEXTURE_FILTER_NEAREST
		var item: Dictionary = client.snapshot.slots.get(str(i),{})
		var edge: Color = Color("755232") if item.is_empty() else Catalog.COLORS[int(item.tier)-1]
		for state in ["normal","disabled","hover","pressed","focus"]:
			b.add_theme_stylebox_override(state,RpgStyle.box(Color("291b18") if state in ["normal","disabled"] else Color("81532d"),edge,4))
		b.disabled = true
		if item.is_empty() or (dealer and client.catalog.rows[item.key].slot == ""): continue
		ItemIcon.button(b,client.catalog.icon(item),item,40)
		var ref := _bag_item(str(i))
		if ref:
			b.disabled = false
			b.pressed.connect(_select.bind(ref,true))
			b.set_drag_forwarding(_drag_item.bind(ref),Callable(),Callable())
		if item.count>1:
			var amount := _label(b,Rect2(1,22,47,21),str(item.count),15)
			amount.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT

func _pick() -> void:
	if draft.has("key") and not dealer:
		_book(true)
		return
	_page(1 if draft.sell else (0 if dealer else 2))

func _toggle() -> void:
	_new(not draft.sell)

func _new(sell: bool) -> void:
	_page(1 if sell else 2)
	status.text = "Select a bag item or drag its icon onto the order slot." if sell else "Choose an item and tier from the catalogue."

func _select(item: Dictionary, sell: bool) -> void:
	if dealer:
		if not sell or not item.has("src") or _bag_item(item.src).get("uid")!=item.uid:
			status.text = "Your bag changed. Select the item again."
			return
		draft = {"action":"sell","station":Goods.MARKET,"sell":true,
			"key":item.key,"tier":item.tier,"price":item.price,"rev":client.snapshot.rev}
		draft.merge(client.item_intent(item.src))
		_form()
		status.text = "Press Sell to trade one item for this price."
		return
	draft = {"action":"auction_create","key":item.key,"tier":item.tier,"sell":sell,"rev":client.snapshot.rev}
	if sell:
		draft.merge({"uid":item.uid,"src":item.src})
	_form()
	if sell:
		qty.text = str(_available())
		var asking := _asking(item)
		if asking: price.text = str(asking)
		_summary()
	elif item.has("price"):
		price.text = str(item.price)
		_summary()
	status.text = "Matching listings trade first. The remainder stays open until cancelled."

## One gold below the cheapest offer, or the same when that one is yours.
## Zero when nobody sells the item.
func _asking(item: Dictionary) -> int:
	var lowest := 0
	var mine := false
	for order in client.snapshot.auction.orders.values():
		if not order.sell or order.key != item.key or order.tier != item.tier: continue
		if lowest == 0 or order.price < lowest:
			lowest = order.price
			mine = order.mine
		elif order.price == lowest:
			mine = mine or order.mine
	return lowest if mine or lowest == 0 else maxi(1,lowest-1)

func _fill(id: int) -> void:
	var o: Dictionary = client.snapshot.auction.orders[id]
	draft = {"action":"auction_fill","key":o.key,"tier":o.tier,"id":id,"sell":not o.sell,"rev":client.snapshot.rev}
	_form()
	status.text = "Review the quantity and total before confirming."

func _edit(id: int) -> void:
	var o: Dictionary = client.snapshot.auction.orders.get(id,{})
	if not o.get("mine",false): return
	draft = {"action":"auction_edit","key":o.key,"tier":o.tier,"id":id,"sell":o.sell,
		"old_price":o.price,"old_count":o.count,"rev":client.snapshot.rev}
	_form()
	status.text = "Edit the remaining quantity and unit price. Saving replaces the order with new time priority."

func _book(reset: bool) -> void:
	order_book.show()
	order_book.refresh(client.snapshot.auction.orders,draft,_name(draft),reset)

func _quote(id: int) -> void:
	var order: Dictionary = client.snapshot.auction.orders.get(id,{})
	if order.is_empty(): return
	if price.editable:
		price.text = str(order.price)
		_summary()
	elif order.mine: _edit(id)
	else: _fill(id)

func _toggle_chart() -> void:
	_show_chart(not chart.visible)

func _show_chart(enabled: bool) -> void:
	chart.visible = enabled
	bag.visible = not enabled
	history_toggle.text = "Inventory" if enabled else "Price history"
	section_label.text = "Sale price & volume" if enabled else "Inventory"
	if enabled: chart.select(client.remote,draft)

func _form() -> void:
	var editing: bool = draft.get("action")=="auction_edit"
	if not dealer and draft.has("key"): _book(true)
	else: order_book.hide()
	history_toggle.visible = not dealer and client.remote != null and draft.has("key")
	_show_chart(history_toggle.visible)
	var fill: bool = draft.get("action") == "auction_fill"
	title.text = "Sell to the dealer" if dealer else ("Instant trade" if fill else "Place an order")
	qty.editable = not dealer
	side.text = "Sell" if draft.sell else "Buy"
	side.disabled = fill or dealer or editing
	item_button.disabled = dealer
	item_button.text = _name(draft) if draft.has("key") else "Choose an item"
	ItemIcon.button(item_button,client.catalog.icon(draft) if draft.has("key") else null,draft,38)
	qty.text = "1"
	price.editable = not fill and not dealer
	price.text = str(client.snapshot.auction.orders[draft.id].price) if fill else ""
	if dealer: price.text = str(draft.get("price",""))
	submit.text = side.text if fill or dealer else "Place order"
	if editing:
		title.text = "Edit sell order" if draft.sell else "Edit buy order"
		price.text = str(draft.old_price)
		qty.text = str(draft.old_count)
		submit.text = "Save changes"
	_summary()

func _available() -> int:
	if not draft.has("key"):
		return 0
	if dealer:
		return int(client.snapshot.slots.get(draft.src,{}).get("uid")==draft.uid)
	if draft.action == "auction_create":
		if not draft.sell:
			return Market.limit(draft.key)
		var item: Dictionary = client.snapshot.slots.get(draft.src,{})
		return item.count if item.get("uid") == draft.uid else 0
	if not client.snapshot.auction.orders.has(draft.id):
		return 0
	if draft.action=="auction_edit" and not draft.sell: return Market.limit(draft.key)
	var count: int = client.snapshot.auction.orders[draft.id].count
	if draft.sell:
		var held := 0
		for src in client.snapshot.slots:
			var item: Dictionary = client.snapshot.slots[src]
			if src.is_valid_int() and item.key == draft.key and item.tier == draft.tier:
				held += item.count
		count = mini(Market.limit(draft.key),count+held) if draft.action=="auction_edit" else mini(count,held)
	return count

func _summary() -> void:
	submit.disabled = true
	var available := _available()
	slider.max_value = maxi(1,available)
	slider.editable = available>1
	slider.set_value_no_signal(qty.text.to_int())
	depth.text = "The dealer pays" if dealer else "Select a listing or an inventory item"
	if not draft.has("key"):
		total.text = "Choose gear from your bag, or press Sell in the list." if dealer else "Choose an item first."
		return
	if dealer:
		if not available: return
		var left := _wanted(draft)
		total.add_theme_font_size_override("font_size",19)
		total.text = "%s gold" % _gold(draft.price)
		if client.remote and not client.snapshot.get("marketQuotes",{}).has(draft.src):
			total.text += "\nThis comes from a shop. The full price is only for crafted or found gear."
		elif left > 0:
			total.text += "\nIn demand. Pays well for %d more, a bit less each time." % left if left > 1 else "\nPays the usual price. It drops with every sale."
		elif left == 0:
			total.text += "\nHas plenty of these. Other gear pays better."
		submit.disabled = false
		return
	total.add_theme_font_size_override("font_size",16)
	if not dealer:
		var bid := 0
		var ask := 0
		for order in client.snapshot.auction.orders.values():
			if order.mine or order.key!=draft.key or order.tier!=draft.tier: continue
			if order.sell: ask = mini(ask,order.price) if ask else int(order.price)
			else: bid = maxi(bid,order.price)
		depth.text = "Best bid   %s      ·      Best ask   %s" % [str(bid) if bid else "—",str(ask) if ask else "—"]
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
	if draft.action=="auction_edit":
		var delta: int = qty.text.to_int()-draft.old_count if draft.sell else cost-draft.old_count*draft.old_price
		var note := "Reservation unchanged" if delta==0 else "%s %d %s" % ["Reserve" if delta>0 else "Return",absi(delta),("unit" if absi(delta)==1 else "units") if draft.sell else "gold"]
		if not draft.sell and delta>client.snapshot.gold: note = "Not enough gold."
		total.text = "Total   %d gold\n%s" % [cost,note]
		submit.disabled = (not draft.sell and delta>client.snapshot.gold) or (qty.text.to_int()==draft.old_count and price.text.to_int()==draft.old_price)
		return
	var shortfall: bool = not draft.sell and cost > client.snapshot.gold
	total.text = "Total   %d gold\n%s" % [cost,"Not enough gold." if shortfall else "Available   %d" % available]
	submit.disabled = shortfall

func _ask() -> void:
	if submit.disabled:
		return
	pending = draft.merged({"count":qty.text.to_int(),"price":price.text.to_int()})
	var message := "%s %d × %s for %s gold?" % [side.text,pending.count,_name(draft),_gold(pending.count*pending.price)]
	if draft.action == "auction_create":
		message += "\nOpen orders reserve your items or gold."
	if draft.action == "auction_edit":
		message = "%s   ·   %s\n%d at %d gold → %d at %d gold\n%s\nNew queue position. Matching orders may fill immediately." % [
			side.text,_name(draft),draft.old_count,draft.old_price,pending.count,pending.price,total.text]
	confirm.present("Confirm trade",message,[{"id":"no","text":"Go back"},{"id":"yes","text":"Confirm"}])

## Offer the next one of a kind right after a sale.
func _next_alike(sold: Dictionary) -> void:
	for i in Catalog.CAPACITY:
		var item := _bag_item(str(i))
		if item and item.key == sold.key and item.tier == sold.tier:
			_select(item,true)
			return

func _cancel_order(id: int) -> void:
	var o: Dictionary = client.snapshot.auction.orders[id]
	pending = {"action":"auction_cancel","id":id,"rev":client.snapshot.rev}
	var refund := "%d × %s" % [o.count,_name(o)] if o.sell else "%d gold" % (o.count*o.price)
	confirm.present("Cancel order","Return %s to your bag?" % refund,[{"id":"no","text":"Keep order"},{"id":"yes","text":"Cancel order"}])

func _execute() -> void:
	var old: Dictionary = client.snapshot
	var submitted := pending.duplicate()
	if dealer:
		# The first prices may still be on their way.
		if refreshing: await client.remote.completed
		var cmd := {"station":Goods.MARKET,"rev":submitted.rev,"action":"sell",
			"src":submitted.src,"uid":submitted.uid,"price":submitted.price}
		var result: String = client.trade(cmd)
		if client.remote and result == "Waiting for server.": result = await client.remote.completed
		if not visible or not dealer: return
		draft = {"sell":true}
		_form()
		_changed()
		if not result: _next_alike(submitted)
		status.text = result if result else "Sold %s for %s gold." % [_name(submitted),_gold(submitted.price)]
		if result: await _quotes()
		return
	var error: String = client.auction(submitted)
	if client.remote and error == "Waiting for server.":
		error = await client.remote.completed
		if not visible or dealer: return
		if error == preload("res://scripts/server_port.gd").INTERRUPTED:
			# Never turn an uncertain outcome into a new order with a fresh revision.
			pending.clear()
			confirm.hide()
			_page(3)
			_reset()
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
				paid = old.gold-client.snapshot.gold-left*submitted.price
				if submitted.action=="auction_edit": paid += submitted.old_count*submitted.old_price
			message = "%s %d × %s for %d gold.  " % ["Sold" if submitted.sell else "Bought",filled,_name(submitted),paid]
		if left:
			message += "%s for %d × %s at %d gold each." % ["Sale" if submitted.sell else "Bid",left,_name(submitted),submitted.price]
	_page(page)
	_mine()
	status.text = message
