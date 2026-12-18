extends RefCounted
## Online character state is supplied only by the authenticated Java session.
signal inventory_received(snapshot: Dictionary)
signal ground_received(entities: Dictionary, nearby: Array)
signal rejected(reason: String)
signal completed(message: String)
signal market_changed(book: Dictionary)

const REQUEST := 0x020f
var connection: Node
var pending := -1
var revision := -1
var drops := {}
var market := {"last":0,"orders":{}}
var receipt := {}

func bind(client: Node) -> void:
	connection = client
	revision = -1
	pending = -1
	drops.clear()
	market = {"last":0,"orders":{}}
	receipt.clear()

func request_inventory() -> void:
	if is_instance_valid(connection) and connection.self_id:
		connection._send(REQUEST)

func subscribe_world(_region_id: String) -> void:
	# Entering a session automatically subscribes to owner-only ground updates.
	pass

func send_inventory(intent: Dictionary) -> String:
	if pending >= 0:
		return "Waiting for the previous request."
	if not is_instance_valid(connection) or not connection.self_id:
		return "Inventory unavailable."
	if not connection._send(REQUEST, JSON.stringify(intent).to_utf8_buffer()):
		return "Could not send inventory request."
	pending = connection.sequence
	return "Waiting for server."

static func integers(value: Variant) -> Variant:
	# JSON decodes even whole ticks and IDs as floats. Keep fractional world
	# distances intact, in particular the reach of a monster's windup.
	if value is float and value == floorf(value):
		return int(value)
	if value is Dictionary:
		for key in value:
			value[key] = integers(value[key])
	if value is Array:
		for i in value.size():
			value[i] = integers(value[i])
	return value

func receive_inventory(seq: int, reply: Dictionary) -> void:
	var bag: Dictionary = reply.state
	if bag.rev < revision:
		return
	revision = bag.rev
	bag.auction = market
	drops = {}
	for key in bag.drops:
		var drop: Dictionary = bag.drops[key]
		if connection.region_code and connection.REGIONS.get(drop.region) != connection.region_code:
			continue
		var point: Dictionary = drop.point
		var pos := Vector3(point.horizontal.x,point.height,point.horizontal.y) / 1000.0
		drops[int(key)] = {"pos":pos,"items":[drop.item] if drop.has("item") else [],"gold":drop.get("gold",0),"expires":drop.expires}
	bag.erase("drops")
	inventory_received.emit(bag)
	if pending != seq and reply.message != "":
		rejected.emit(reply.message)
	if pending == seq:
		receipt = reply.get("receipt",{})
		pending = -1
		if reply.message != "":
			rejected.emit(reply.message)
		completed.emit(reply.message)

func receive_listings(update: Dictionary) -> void:
	if update.reset:
		market = {"last":0,"orders":{}}
	for order in update.rows:
		market.last = maxi(market.last, order.id)
		if order.count == 0:
			market.orders.erase(order.id)
		else:
			market.orders[order.id] = order
	if update.last:
		market_changed.emit(market.duplicate(true))

func receive_nearby(ids: Array) -> void:
	ground_received.emit(drops, ids)

func move_to(_destination: Vector3) -> void:
	# TODO(server): send a movement intent and reconcile the authoritative path and position.
	rejected.emit("Movement requests are offline.")

func interact(_entity_id: int, _action: String) -> void:
	# TODO(server): resolve NPC, resource and station interactions by world entity ID.
	rejected.emit("World interactions are offline.")

func use_skill(_slot: int, _target_id: int) -> void:
	# TODO(server): resolve attacks, cooldowns, status, death and loot from authoritative ticks.
	rejected.emit("Combat requests are offline.")

func choose_dialog(_entity_id: int, _dialog_id: String, _option_id: int) -> void:
	# TODO(server): validate NPC range and active menu, resolve the option and send the next page or snapshot.
	rejected.emit("Dialogue choices are offline.")

func travel(origin: String, destination: String) -> void:
	if not is_instance_valid(connection) or not connection.travel(origin,destination):
		rejected.emit("Cannot travel right now. Try again.")
