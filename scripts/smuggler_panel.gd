extends "res://scripts/container_window.gd"
## Tobin and Qadir. Each sells one kind of goods and pays double for what the other sells.
var station := 0
var npc := ""
var speaker := ""
var selling := false
var amount := 1
var purse: Label
var wares: Label
var item_name: Label
var price: Label
var total: Label
var field := LineEdit.new()
var steps := {}
var action: Button

func _ready() -> void:
	super()
	purse = _label(Rect2(615,20,256,40),20)
	purse.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	wares = _label(Rect2(610,76,303,34),20)
	wares.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	var cell := Cell.new()
	window.add_child(cell)
	cell.position = Vector2(695,126)
	cell.setup(self,"goods",Vector2.ONE*136)
	cells.goods = cell
	item_name = _label(Rect2(605,278,316,32),22)
	price = _label(Rect2(605,310,316,28),17,true)
	window.add_child(field)
	field.position = Vector2(722,356)
	field.size = Vector2(82,46)
	field.alignment = HORIZONTAL_ALIGNMENT_CENTER
	field.max_length = 5
	RpgStyle.field(field)
	field.text_changed.connect(func(text): _set_amount(int(text),false))
	field.text_submitted.connect(func(_text): _set_amount(amount))
	for step in [[-10,604,54],[-1,664,50],[1,812,50],[10,868,54]]:
		steps[step[0]] = _button(Rect2(step[1],356,step[2],46),"%+d" % step[0],func(): _set_amount(amount+step[0]))
	steps.max = _button(Rect2(664,412,198,42),"All I can",func(): _set_amount(_most()))
	total = _label(Rect2(605,468,316,58),17,true)
	total.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	for label in [item_name,price,total]:
		label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	action = _button(Rect2(622,540,282,52),"Buy",_trade,true)
	var warning := _label(Rect2(45,436,510,148),17,true)
	warning.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	warning.text = "If another player kills you on the road, they can take all of these goods and sell them in your place.\nIf anything else kills you, the goods stay where you fell for an hour.\nBanks and teleporters do not take them."

func open(id: int, key: String, title: String, sell: bool) -> void:
	station = id
	npc = key
	speaker = title
	selling = sell
	amount = 1
	selected = "goods"
	heading.text = title
	status.text = "Right-click the goods in your bag to sell just those." if sell else "Choose how many you dare to carry."
	if not client.snapshot_changed.is_connected(_changed):
		client.snapshot_changed.connect(_changed)
	move_to_front()
	show()
	_layout()
	_set_amount(_most() if sell else 1)

func _changed() -> void:
	if visible:
		_set_amount(amount)

func _input(event: InputEvent) -> void:
	if visible and event is InputEventKey and event.pressed and event.keycode == KEY_ESCAPE:
		get_viewport().set_input_as_handled()
		cancel()

func _goods() -> String:
	return Goods.SMUGGLING.npcs[npc].buys if selling else Goods.SMUGGLING.npcs[npc].sells

func _each() -> int:
	return Goods.SMUGGLING.reward if selling else Goods.SMUGGLING.price

## The most the player can sell, or pay for and carry.
func _most() -> int:
	var slots: Dictionary = client.snapshot.slots
	var held := 0
	var used := 0
	var room := 0
	for id in slots:
		if not String(id).is_valid_int():
			continue
		used += 1
		if slots[id].key == _goods():
			held += slots[id].count
			room += Goods.SMUGGLING.stack-slots[id].count
	if selling:
		return held
	return mini(int(client.snapshot.gold)/_each(),room+(Catalog.CAPACITY-used)*Goods.SMUGGLING.stack)

func _set_amount(value: int, write := true) -> void:
	amount = clampi(value,1,maxi(1,_most()))
	if write or (field.text != "" and int(field.text) != amount):
		field.text = str(amount)
		field.caret_column = field.text.length()
	_refresh()

func _refresh() -> void:
	var snap: Dictionary = client.snapshot
	var item := {"key":_goods(),"tier":1,"count":1,"uid":-1}
	if not snap.slots.has(selected):
		selected = "goods"
	var used := 0
	for id in cells:
		var shown: Dictionary = item if id == "goods" else snap.slots.get(id,{})
		if id != "goods" and not shown.is_empty():
			used += 1
		cells[id].display(shown,id == selected,false)
	var title: String = client.catalog.row(item).name
	var most := _most()
	var sum := amount*_each()
	bag_title.text = "Inventory    %d / %d" % [used,Catalog.CAPACITY]
	purse.text = "%d gold" % snap.gold
	wares.text = "%s wants" % speaker if selling else "%s sells" % speaker
	item_name.text = title
	price.text = "%d gold each" % _each()
	action.text = "%s %d for %d gold" % ["Sell" if selling else "Buy",amount,sum]
	action.disabled = most < 1
	for step in steps:
		steps[step].disabled = most < 1
	if action.disabled:
		if selling:
			total.text = "You carry no %s." % title
		else:
			total.text = "You need %d gold." % _each() if snap.gold < _each() else "Your bag is full."
	else:
		total.text = "After the trade    %d gold" % (snap.gold+(sum if selling else -sum))
	inspect(selected)

func inspect(id: String) -> void:
	if not cells.has(id) or cells[id].item.is_empty():
		detail.text = ""
		return
	var item: Dictionary = cells[id].item
	detail.text = client.catalog.title(item)
	if item.key == _goods():
		detail.text += "   ·   %s for %dg each" % ["Sell" if selling else "Buy",_each()]

func select_slot(id: String) -> void:
	if not cells[id].item.is_empty():
		selected = id
		_refresh()

func activate(id: String) -> void:
	transfer(drag_intent(id),"")

func drag_intent(id: String) -> Dictionary:
	return {"src":id,"rev":client.snapshot.rev,"uid":cells[id].item.uid}

func transfer(intent: Dictionary, dest: String) -> void:
	if intent.rev != client.snapshot.rev:
		status.text = "Bag changed. Try again."
		return
	if intent.src == "goods":
		if not selling and dest != "goods":
			_trade()
		return
	if dest != "" and dest != "goods":
		client.move(intent,dest)
		_refresh()
		return
	var item: Dictionary = client.snapshot.slots.get(intent.src,{})
	if not selling or item.get("key") != _goods():
		status.text = "%s has no use for that." % speaker if selling else "%s is not buying right now." % speaker
		return
	_send(intent.merged({"action":"sell","amount":item.count}))

func _trade() -> void:
	if action.disabled:
		status.text = total.text
		return
	if not selling:
		_send({"action":"buy","offer":_goods(),"amount":amount})
		return
	for id in client.snapshot.slots:
		if String(id).is_valid_int() and client.snapshot.slots[id].key == _goods():
			_send(client.item_intent(id).merged({"action":"sell","amount":amount}))
			return

func _send(intent: Dictionary) -> void:
	intent.station = station
	intent.rev = client.snapshot.rev
	var error: String = client.trade(intent)
	if client.remote and error == "Waiting for server.":
		error = await client.remote.completed
	if error:
		status.text = error
	else:
		var sold: bool = intent.action == "sell"
		status.text = "%s %d for %d gold." % ["Sold" if sold else "Bought",intent.amount,intent.amount*(Goods.SMUGGLING.reward if sold else Goods.SMUGGLING.price)]
	_set_amount(amount)
