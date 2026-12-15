extends SceneTree
## Run server/test.sh first. Read its real binary snapshots, without a network or local bag.
class Connection:
	extends "res://scripts/movement_client.gd"
	var request := {}
	func _send(kind: int, body := PackedByteArray()) -> bool:
		if kind != Port.REQUEST:
			return false
		sequence += 1
		request = Port.integers(JSON.parse_string(body.get_string_from_utf8()))
		return true

func _initialize() -> void:
	run.call_deferred()

func fail(reason: String) -> void:
	push_error(reason)
	quit(1)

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
	if not transport._receive(FileAccess.get_file_as_bytes("res://server/build/items-1.bin")):
		return fail("Missing starter snapshot")
	if bag.snapshot.rev != 0 or bag.snapshot.slots.size() != 21 or not bag.snapshot.auction.orders.is_empty():
		return fail("Starter snapshot")
	bag.equip(bag.item_intent("1"))
	if transport.request.uid != 3 or transport.request.rev != 0 or bag.snapshot.slots.main_hand.uid != 1:
		return fail("Client changed ownership before acknowledgement")
	if not transport._receive(FileAccess.get_file_as_bytes("res://server/build/items-2.bin")):
		return fail("Inventory packet")
	bag.remote.receive_nearby([23])
	if bag.remote.pending != -1 or bag.ground[23].items[0].key != "scythe" or bag.nearby != [23]:
		return fail("Ground recovery")
	if game.player.equipment.main_hand[0] != "great_bow" or game.player.equipment.ring[1] != 3:
		return fail("Equipment appearance")
	if not transport._receive(FileAccess.get_file_as_bytes("res://server/build/items-1.bin")) or bag.snapshot.rev != 16:
		return fail("Stale reply")
	bag.remote.receive_nearby([23])
	if not bag.ground.has(23):
		return fail("Stale reply cleared ground")
	game.queue_free()
	await create_timer(.4).timeout
	print("INVENTORY_PROTOCOL_OK")
	quit()
