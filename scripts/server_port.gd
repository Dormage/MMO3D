extends RefCounted
## Online character state is supplied only by the authenticated Java session.
signal inventory_received(snapshot: Dictionary)
signal ground_received(entities: Dictionary, nearby: Array)
signal rejected(reason: String)
signal completed(message: String)
signal auction_traded(key: String,tier: int)
signal history_received(history: Dictionary)
signal market_restored
signal offers_changed
signal market_changed(book: Dictionary)
signal quests_received(view: Dictionary)

const Wire := preload("res://scripts/wire.gd")
const REQUEST := 0x020f
const OPEN_NPC := 0x0301
const QUEST_ACCEPT := 0x0303
const QUEST_COMPLETE := 0x0304
var connection: Node
var pending := -1
var revision := -1
var drops := {}
var market := {"last":0,"orders":{}}
var receipt := {}
## What the Black Market pays right now, by "key/tier". Sent at the market.
var offers := {}
## How many more of each the Black Market takes today before the price drops.
var wanted := {}
var restoring_market := false
const INTERRUPTED := "Connection interrupted. Check your inventory and orders before trying again."

func bind(client: Node) -> void:
	# A resumed socket cannot complete a wait for a sequence on the old socket.
	var interrupted := pending >= 0
	restoring_market = connection == client
	connection = client
	revision = -1
	pending = -1
	drops.clear()
	market = {"last":0,"orders":{}}
	receipt.clear()
	offers = {}
	wanted = {}
	if interrupted:
		completed.emit(INTERRUPTED)

func request_inventory() -> void:
	if is_instance_valid(connection) and connection.self_id:
		connection._send(REQUEST)

func subscribe_world(_region_id: String) -> void:
	# Entering a session automatically subscribes to owner-only ground updates.
	pass

func open_npc(npc: int) -> bool:
	return is_instance_valid(connection) and bool(connection.self_id) and connection._send(OPEN_NPC, Wire.open_npc(npc))

func accept_quest(quest: String, npc: int, revision: int) -> bool:
	return is_instance_valid(connection) and bool(connection.self_id) and connection._send(QUEST_ACCEPT, Wire.quest(quest,npc,revision))

func complete_quest(quest: String, npc: int, revision: int) -> bool:
	return is_instance_valid(connection) and bool(connection.self_id) and connection._send(QUEST_COMPLETE, Wire.quest(quest,npc,revision))

func receive_offers(prices: Dictionary, left: Dictionary = {}) -> void:
	offers = prices
	wanted = left
	offers_changed.emit()

func receive_quests(view: Dictionary) -> void:
	quests_received.emit(view)

func send_inventory(intent: Dictionary) -> String:
	if pending >= 0:
		return "Waiting for the previous request."
	if not is_instance_valid(connection) or not connection.self_id:
		return "Inventory unavailable."
	var body = Wire.inventory_request(intent)
	if body == null:
		return "Unsupported inventory request."
	if not connection._send(REQUEST, body):
		return "Could not send inventory request."
	pending = connection.sequence
	return "Waiting for server."

## Closing changes no bag and gets no reply, so it must not wait for one.
func leave_chest(id: int) -> void:
	if is_instance_valid(connection) and connection.self_id:
		connection._send(REQUEST, Wire.inventory_request({"action":"chest_close","id":id,"rev":revision}))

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
		if restoring_market:
			restoring_market = false
			market_restored.emit()
		# All changes in one settlement belong to the same item and tier.
		if update.get("traded",false) and not update.rows.is_empty():
			var product: Dictionary = update.rows[0]
			auction_traded.emit(product.key,product.tier)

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
