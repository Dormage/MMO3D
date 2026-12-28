extends "res://scripts/rpg_window.gd"
## Loot window of an opened treasure chest: the bag on the left, the chest on
## the right, laid out like the trade window. The server owns the contents and
## the despawn timer. This only shows them and asks for items.

const Cell := preload("res://scripts/inventory_slot.gd")
const Catalog := preload("res://scripts/item_catalog.gd")
const Chest := preload("res://scripts/treasure_chest.gd")
const DIM := Vector2(1140,646)
const LIMIT := 14
## The server allows this much more than the opening reach while looting.
const SLACK := 1.0

var net: Node
var client: Node
var chest := {}
var cells := {}
var balance: Label
var status: Label
var title: Label
var gold: Label
var collect_gold := Button.new()
var collect_all := Button.new()
var pending := false
# The lid opens first, then the window. Seconds spent waiting for it.
var waiting := -1.0


func _label(text: String, rect: Rect2, px := 19) -> Label:
	var label := Label.new()
	window.add_child(label)
	RpgStyle.heading(label)
	label.add_theme_font_size_override("font_size",px)
	label.text = text
	label.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	label.position = rect.position
	label.size = rect.size
	return label

func _button(button: Button, text: String, rect: Rect2, action: Callable, primary := false) -> void:
	window.add_child(button)
	RpgStyle.gild(button,primary)
	button.text = text
	button.position = rect.position
	button.size = rect.size
	button.pressed.connect(action)

func _grid(prefix: String, at: Vector2, total: int, step: int) -> void:
	for i in total:
		var cell := Cell.new()
		window.add_child(cell)
		cell.position = at+Vector2(i%7,floori(i/7.0))*step
		var key := prefix+str(i)
		cell.setup(self,key,Vector2.ONE*(step-4))
		cells[key] = cell

func _ready() -> void:
	super()
	window.size = DIM
	heading.text = "Inventory"
	heading.size = Vector2(1072,60)
	close.position = Vector2(1082,22)
	balance = _label("",Rect2(312,20,280,40))
	balance.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	RpgStyle.surface(window,RpgStyle.Surface.LEATHER,Rect2(22,92,580,421))
	_grid("bag",Vector2(34,104),Catalog.CAPACITY,80)
	_label("Drag items to your bag, double-click or right-click them.",Rect2(36,523,560,36),17)
	status = _label("",Rect2(36,577,760,42))
	title = _label("",Rect2(628,20,420,40),20)
	RpgStyle.surface(window,RpgStyle.Surface.LEATHER,Rect2(618,92,498,222))
	_grid("loot",Vector2(631,104),LIMIT,68)
	_label("Gold",Rect2(638,249,90,42))
	gold = _label("",Rect2(782,249,190,42))
	gold.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_button(collect_gold,"Collect",Rect2(990,249,104,42),_take.bind(0))
	_button(collect_all,"Collect all",Rect2(922,576,184,44),_take_all,true)
	client.snapshot_changed.connect(_refresh)
	client.remote.completed.connect(_completed)
	client.feedback.connect(func(message: String): if visible and message: status.text = message)
	set_process(false)

func _layout() -> void:
	if not visible: return
	var k := minf(1.,minf((size.x-24)/DIM.x,(size.y-24)/DIM.y))
	window.scale = Vector2.ONE*k
	_center()

func receive(data: Dictionary) -> void:
	if data.closed:
		if chest.get("id",0) == data.id:
			finish()
			if data.message: client.feedback.emit(data.message)
		return
	# A refresh can cross the request to close. Only an opening starts a window.
	if chest.get("id",0) != data.id:
		_leave()
		waiting = 0.
		status.text = ""
	chest = data
	set_process(true)
	_refresh()

func finish() -> void:
	chest = {}
	pending = false
	waiting = -1.
	set_process(false)
	hide()

func _leave() -> void:
	if not chest.is_empty():
		client.remote.leave_chest(chest.id)

func cancel() -> void:
	_leave()
	finish()

func _actor() -> PopulationActor:
	var actor = net.monsters.actors.get(chest.id)
	return actor if is_instance_valid(actor) else null

func _process(delta: float) -> void:
	var actor := _actor()
	var player: CharacterBody3D = net.player
	if waiting >= 0.:
		waiting += delta
		if not actor and waiting < 2.5:
			return
	# The chest is gone, or the player walked or fell away from it.
	if not actor or player.defeated or player.global_position.distance_to(actor.global_position) > Chest.REACH+SLACK+actor.body_radius+.5:
		cancel()
		return
	if waiting < 0.:
		return
	var lid: bool = actor.chest.opening and actor.chest.age >= actor.chest.burst_at()+.25
	if (lid or waiting > 2.5) and not window_open(get_tree()):
		waiting = -1.
		show()
		_layout()
		_refresh()

func _input(event: InputEvent) -> void:
	if not visible or not event is InputEventKey or _chatting(): return
	if event.pressed and event.keycode == KEY_ESCAPE:
		cancel()
	get_viewport().set_input_as_handled()

func _refresh() -> void:
	if chest.is_empty(): return
	title.text = "Chest tier %d" % chest.tier
	balance.text = "%d gold" % client.snapshot.gold
	gold.text = str(chest.gold)
	for i in Catalog.CAPACITY:
		cells["bag"+str(i)].display(client.snapshot.slots.get(str(i),{}),false,false)
	for i in LIMIT:
		cells["loot"+str(i)].display(chest.items[i] if i < chest.items.size() else {},false,false)
	collect_gold.disabled = pending or chest.gold == 0
	collect_all.disabled = pending

func _send(intent: Dictionary) -> void:
	if chest.is_empty() or pending: return
	intent.merge({"id":chest.id,"rev":client.snapshot.rev})
	status.text = ""
	pending = client.trade(intent) == "Waiting for server."
	_refresh()

func _completed(_message: String) -> void:
	pending = false
	_refresh()

func _take(uid: int, dest := "") -> void:
	_send({"action":"chest_take","uid":uid,"dest":dest})

func _take_all() -> void:
	_send({"action":"chest_take_all"})

# ---- cell host

func select_slot(_key: String) -> void:
	pass

func drag_intent(key: String) -> Dictionary:
	return {"src":key,"uid":cells[key].item.uid}

func transfer(data: Dictionary, dest: String) -> void:
	if not cells.has(data.src) or cells[data.src].item.get("uid") != data.uid or not dest.begins_with("bag"):
		return
	var slot := dest.trim_prefix("bag")
	if data.src.begins_with("loot"):
		_take(data.uid,slot)
	elif not pending:
		client.move(client.item_intent(data.src.trim_prefix("bag")),slot)

func activate(key: String) -> void:
	if key.begins_with("loot") and not cells[key].item.is_empty():
		_take(cells[key].item.uid)
