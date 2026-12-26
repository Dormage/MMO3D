extends "res://scripts/container_window.gd"
## 2D MerchantPanel uses five columns, seven rows, and a separate inventory grid.
const HINT := "Drag between grids or right-click an item to trade."
var confirm := preload("res://scripts/rpg_dialog.gd").new()
var pending := {}
var stock := {}
var purse: Label
var item_title: Label
var summary: Label
var action: Button

func _ready() -> void:
	super()
	heading.text = "Starter Blacksmith"
	purse = _label(Rect2(615,20,256,40),20)
	purse.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_label(Rect2(610,72,303,34),20).text = "Blacksmith’s wares"
	_grid("s",35,5,Vector2(610,112),62)
	for i in Goods.SMITH_STOCK.size():
		var key: String = Goods.SMITH_STOCK.keys()[i]
		var item: Dictionary = Goods.SMITH_STOCK[key].merged({"offer":key,"count":1,"uid":-1-i})
		stock["s"+str(i)] = item
		var cell = cells["s"+str(i)]
		var price := _label(Rect2(cell.position.x,cell.position.y+38,58,18),13)
		price.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		price.add_theme_constant_override("outline_size",4)
		price.add_theme_color_override("font_outline_color",RpgStyle.INK)
		price.text = "%dg" % item.price
	var note := _label(Rect2(612,552,302,107),16)
	note.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	note.text = "Prices are per item. Drag an item from your bag to this grid to sell one."
	item_title = _label(Rect2(45,434,510,37),19,true)
	item_title.add_theme_font_override("font",RpgStyle.font())
	summary = _label(Rect2(45,475,510,36),17,true)
	action = _button(Rect2(45,526,505,46),"Buy",_selected,true)
	add_child(confirm)
	confirm.chosen.connect(func(id):
		if id == "yes":
			var error: String = client.trade(pending)
			if client.remote and error == "Waiting for server.":
				error = await client.remote.completed
			status.text = error if error else ("Purchase complete." if pending.action == "buy" else "Sale complete.")
			_refresh())

func open() -> void:
	selected = "s0"
	status.text = HINT
	move_to_front()
	show()
	_layout()
	_refresh()

func _input(event: InputEvent) -> void:
	if visible and not confirm.visible and event is InputEventKey and event.pressed and event.keycode == KEY_ESCAPE:
		get_viewport().set_input_as_handled()
		cancel()

func _refresh() -> void:
	var snap: Dictionary = client.snapshot
	if not stock.has(selected) and not snap.slots.has(selected):
		selected = "s0"
	var used := 0
	for id in cells:
		var item: Dictionary = stock.get(id,{}) if id.begins_with("s") else snap.slots.get(id,{})
		if not id.begins_with("s") and not item.is_empty():
			used += 1
		cells[id].display(item,id == selected,false)
	bag_title.text = "Inventory    %d / %d" % [used,Catalog.CAPACITY]
	purse.text = "%d gold" % snap.gold
	var chosen: Dictionary = cells[selected].item
	var buying := stock.has(selected)
	var value: int = chosen.price if buying else Goods.value(chosen)
	item_title.text = "T%d    %s" % [chosen.tier,client.catalog.row(chosen).name]
	action.text = "%s one for %d gold" % ["Buy" if buying else "Sell",value]
	action.disabled = buying and value > snap.gold
	summary.text = "You need %d more gold." % (value-snap.gold) if action.disabled else "After trade    %d gold" % (snap.gold+(-value if buying else value))
	inspect(selected)

func inspect(id: String) -> void:
	if not cells.has(id) or cells[id].item.is_empty():
		detail.text = ""
		return
	var item: Dictionary = cells[id].item
	detail.text = "%s   ·   %s" % [client.catalog.title(item),"Buy for %dg" % item.price if stock.has(id) else "Sell for %dg each" % Goods.value(item)]

func select_slot(id: String) -> void:
	if not cells[id].item.is_empty():
		selected = id
		_refresh()

func _selected() -> void:
	activate(selected)

func activate(id: String) -> void:
	transfer(drag_intent(id),"")

func drag_intent(id: String) -> Dictionary:
	return {"src":id,"rev":client.snapshot.rev,"uid":cells[id].item.uid}

func transfer(intent: Dictionary, dest: String) -> void:
	var src: String = intent.src
	var buying := stock.has(src)
	if intent.rev != client.snapshot.rev:
		status.text = "Bag changed. Try again."
		return
	if dest != "" and dest.begins_with("s") == buying:
		if not buying:
			client.move(intent,dest)
			_refresh()
		return
	select_slot(src)
	if action.disabled:
		status.text = summary.text
		return
	var item: Dictionary = cells[src].item
	if buying:
		pending = {"action":"buy","offer":item.offer,"dest":dest,"rev":intent.rev}
	else:
		pending = intent.merged({"action":"sell"})
	pending.station = Goods.SMITH
	pending.shop = Goods.SHOP_ID
	var verb := "Buy" if buying else "Sell"
	var value: int = item.price if buying else Goods.value(item)
	confirm.present("Confirm trade","%s one %s for %d gold?" % [verb,client.catalog.row(item).name,value],
		[{"id":"no","text":"Go back"},{"id":"yes","text":verb,"item":item,"icon":client.catalog.icon(item)}])
