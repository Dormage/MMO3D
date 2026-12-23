extends SceneTree
## Exercise the online bag with synthetic binary requests and snapshots, without a socket.
class Connection:
	extends "res://scripts/movement_client.gd"
	var request := {}
	func _send(kind: int, body := PackedByteArray()) -> bool:
		if kind != Port.REQUEST:
			return false
		sequence += 1
		if body.is_empty():
			request = {"action":"refresh"}
			return true
		var reader := StreamPeerBuffer.new()
		reader.big_endian = true
		reader.data_array = body
		var tag := reader.get_u8()
		var rev := reader.get_64()
		var src := reader.get_utf8_string(reader.get_u16())
		var dest := reader.get_utf8_string(reader.get_u16())
		var uid := reader.get_64()
		if reader.get_available_bytes() != 0 or tag != 14:
			return false
		request = {"rev":rev,"src":src,"dest":dest,"uid":uid}
		return true

func _initialize() -> void:
	run.call_deferred()

func fail(reason: String) -> void:
	push_error(reason)
	quit(1)

func item(uid: int, key: String, tier: int, definition: int) -> Dictionary:
	return {"uid":uid,"key":key,"tier":tier,"count":1,"definition":definition}

func snapshot(rev: int, serial: int, slots: Dictionary, drops := {}) -> Dictionary:
	return {"state":{"rev":rev,"serial":serial,"gold":0,"bank_gold":0,"milledAt":0,
		"slots":slots,"vault":{},"drops":drops},"message":"","receipt":{}}

func run() -> void:
	var region := root.get_node("RegionState")
	region.inventory.queue_free()
	region.inventory = preload("res://scripts/inventory_client.gd").new()
	region.add_child(region.inventory)
	region.inventory.reset_online()
	region.inventory.start("",preload("res://scripts/server_port.gd").new())
	var game: Node3D = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	for i in 100:
		if game.links_ready:
			break
		await physics_frame
	var transport := Connection.new()
	game.add_child(transport)
	transport.set_physics_process(false)
	transport.add_child(transport.hud)
	transport.hud.add_child(transport.status)
	var bag: Node = root.get_node("RegionState").inventory
	transport.state = root.get_node("RegionState")
	transport.primary = true
	transport.self_id = 1
	transport.sequence = 1
	if bag.local != null or not bag.snapshot.slots.is_empty():
		return fail("Online bag initialized from local state")
	bag.remote.bind(transport)
	var starter := {"main_hand":item(1,"arming_sword",1,11000)}
	for i in 20:
		starter[str(i)] = item(i+2,"scythe",5,11174)
	starter["1"] = item(3,"great_bow",3,11232)
	starter["13"] = item(15,"ashen_oath_ring",3,15002)
	bag.remote.receive_inventory(1,snapshot(0,21,starter))
	if bag.snapshot.rev != 0 or bag.snapshot.slots.size() != 21 or not bag.snapshot.auction.orders.is_empty():
		return fail("Starter snapshot")
	bag.equip(bag.item_intent("1"))
	if transport.request.uid != 3 or transport.request.rev != 0 or transport.request.src != "1" or transport.request.dest != "" or bag.snapshot.slots.main_hand.uid != 1:
		return fail("Client changed ownership before acknowledgement")
	var drop := {"item":item(4,"scythe",5,11174),"region":"town",
		"point":{"horizontal":{"x":0,"y":0},"height":0},
		"anchor":{"horizontal":{"x":0,"y":0},"height":0},"expires":0,"gold":0}
	var equipped := {"main_hand":item(3,"great_bow",3,11232),"1":item(1,"arming_sword",1,11000),
		"ring":item(15,"ashen_oath_ring",3,15002)}
	bag.remote.receive_inventory(2,snapshot(17,23,equipped,{23:drop}))
	bag.remote.receive_nearby([23])
	if bag.remote.pending != -1 or bag.ground[23].items[0].key != "scythe" or bag.nearby != [23]:
		return fail("Ground recovery")
	if game.player.equipment.main_hand[0] != "great_bow" or game.player.equipment.ring[1] != 3:
		return fail("Equipment appearance")
	bag.remote.receive_inventory(1,snapshot(0,21,starter))
	if bag.snapshot.rev != 17:
		return fail("Stale reply")
	bag.remote.receive_nearby([23])
	if not bag.ground.has(23):
		return fail("Stale reply cleared ground")
	game.queue_free()
	await create_timer(.4).timeout
	print("INVENTORY_PROTOCOL_OK")
	quit()
