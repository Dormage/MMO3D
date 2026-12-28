extends "res://tests/test_network_movement.gd"
const Wire := preload("res://scripts/wire.gd")

func near_npc(game: Node, id: int) -> bool:
	var town: Node = game.town_services
	if not town.approaches.has(id):
		return false
	if not game.player.move_to(town.approaches[id]):
		return false
	for i in 1200:
		await physics_frame
		if town._near(id) and not game.player.is_path_active():
			return true
	return town._near(id)

func run() -> void:
	var game: Node3D = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	await create_timer(1.0).timeout
	var client: Node = game.player.network
	if client == null:
		return fail("Launch with --server=ws://127.0.0.1:8088")
	if not await register(client):
		return fail("Registration failed")
	for i in 600:
		if client.self_id and game.links_ready:
			break
		await physics_frame
	if not client.self_id:
		return fail("No initial snapshot")
	var other: CharacterBody3D = load("res://player.tscn").instantiate()
	other.preview_only = true
	other.collision_layer = 0
	game.add_child(other)
	var observer := preload("res://scripts/movement_client.gd").new()
	game.add_child(observer)
	observer.start(other, server_url(), root.get_node("RegionState").current_id())
	if not await register(observer):
		return fail("Secondary account failed")
	for i in 600:
		if observer.peers.has(client.self_id) and client.peers.has(observer.self_id):
			break
		await physics_frame
	if not observer.peers.has(client.self_id) or not client.peers.has(observer.self_id):
		return fail("Players missing from region")
	var bag: Node = root.get_node("RegionState").inventory
	var chat: Node = client.chat
	var social: Node = chat.social
	print("SMOKE_START ", client.self_id, " ", observer.self_id)
	# Inspect: SocialUpdate::Inspect with player, stats, and gear.
	social.mode = "await_inspect"
	social.peer = observer.self_id
	if not client.social_request({"action": "inspect", "id": -observer.self_id}):
		return fail("Inspect request failed")
	for i in 300:
		await physics_frame
		if social.mode == "inspect":
			break
	if social.mode != "inspect" or social.profile_id != observer.self_id:
		return fail("Inspect update missing " + str([social.mode, social.profile_id]))
	var hero_name: String = social.heading.text
	print("SMOKE_INSPECT ", hero_name, " ", social.profile_id)
	# Party invitation and roster update.
	if not client.social_request({"action": "invite", "id": observer.self_id}):
		return fail("Invite request failed")
	await create_timer(.35).timeout
	if not observer.social_request({"action": "accept", "id": client.self_id}):
		return fail("Accept request failed")
	for i in 300:
		if social.party.size() == 2:
			break
		await physics_frame
	if social.party.size() != 2:
		return fail("Party roster missing " + str(social.party))
	print("SMOKE_PARTY ", social.party)
	# Local, party, and whisper chat messages.
	if not client._send(0x0601, Wire.chat_request("local smoke")):
		return fail("Local chat send failed")
	await create_timer(.9).timeout
	if not client._send(0x0601, Wire.chat_request("party smoke")):
		return fail("Party chat send failed")
	await create_timer(.9).timeout
	if not client._send(0x0601, Wire.chat_request("whisper " + hero_name + " secret smoke")):
		return fail("Whisper send failed")
	await create_timer(.9).timeout
	var local := false
	var party := false
	var whisper := false
	for item in chat.history:
		if item.channel == "local" and str(item.text).contains("smoke"):
			local = true
		if item.channel == "party" and str(item.text).contains("smoke"):
			party = true
		if item.channel == "whisper" and str(item.text).contains("secret smoke") and str(item.get("recipient", "")) != "":
			whisper = true
	if not local or not party or not whisper:
		return fail("Chat decode missing " + str([local, party, whisper]))
	print("SMOKE_CHAT ok")
	social.hide()
	await create_timer(.15).timeout
	# Trade update with an item offer, then cancel.
	if not client.social_request({"action": "trade", "id": observer.self_id}):
		return fail("Trade request failed")
	await create_timer(.5).timeout
	if not observer.social_request({"action": "trade", "id": client.self_id}):
		return fail("Trade accept failed")
	for i in 300:
		if social.exchange and not social.exchange.trade.is_empty():
			break
		await physics_frame
	if not social.exchange or social.exchange.trade.is_empty():
		return fail("Trade update missing")
	var version: int = int(social.exchange.trade.version)
	var offer_slot := ""
	var offer_item := {}
	for slot in bag.snapshot.slots:
		if str(slot).is_valid_int():
			offer_slot = str(slot)
			offer_item = bag.snapshot.slots[slot]
			break
	if offer_slot == "" or offer_item.is_empty():
		return fail("No bag item for trade offer")
	if not client.social_request({"action": "offer", "id": observer.self_id, "slot": offer_slot,
			"uid": int(offer_item.uid), "gold": 0, "version": version}):
		return fail("Offer request failed")
	for i in 300:
		if not social.exchange.trade.is_empty() and int(social.exchange.trade.version) != version:
			break
		await physics_frame
	if social.exchange.trade.is_empty() or int(social.exchange.trade.version) == version:
		print("TRADE_DEBUG ", social.exchange.trade, " version=", version)
		for entry in chat.history:
			print("HISTORY ", entry)
		return fail("Offer update missing")
	var offered: Array = social.exchange.trade.mine.items
	if offered.size()!=1 or offered[0].slot != offer_slot or offered[0].item.is_empty():
		return fail("Offer decode missing " + str(social.exchange.trade.mine))
	if not client.social_request({"action": "cancel", "id": observer.self_id, "version": int(social.exchange.trade.version)}):
		return fail("Cancel request failed")
	for i in 300:
		if social.exchange.trade.is_empty():
			break
		await physics_frame
	if not social.exchange.trade.is_empty():
		return fail("Trade did not close")
	print("SMOKE_TRADE ok")
	# Leave party.
	if not client.social_request({"action": "leave"}):
		return fail("Leave request failed")
	for i in 300:
		if social.party.is_empty():
			break
		await physics_frame
	if not social.party.is_empty():
		return fail("Party did not clear")
	# Auction listing creation and history at the auctioneer.
	if not await near_npc(game, 104):
		return fail("Could not reach auctioneer")
	var create_slot := ""
	var create_item := {}
	for slot in bag.snapshot.slots:
		if str(slot).is_valid_int():
			create_slot = str(slot)
			create_item = bag.snapshot.slots[slot]
			break
	if create_slot == "" or create_item.is_empty():
		return fail("No bag item for auction")
	var error := str(bag.auction({"action": "auction_create", "key": create_item.key, "tier": int(create_item.tier),
		"sell": true, "rev": int(bag.snapshot.rev), "uid": int(create_item.uid), "src": create_slot,
		"count": 1, "price": 25}))
	if error == "Waiting for server.":
		error = str(await bag.remote.completed)
	if error != "":
		return fail("Auction create failed: " + error)
	for i in 300:
		if not bag.snapshot.auction.orders.is_empty():
			break
		await physics_frame
	if bag.snapshot.auction.orders.is_empty():
		return fail("Auction listing update missing")
	var order: Dictionary = {}
	for candidate in bag.snapshot.auction.orders.values():
		if candidate.get("mine", false) and int(candidate.count) == 1 and int(candidate.price) == 25:
			order = candidate
			break
	if order.is_empty() or order.get("craftedBy", "") != "":
		return fail("Auction listing decode mismatch " + str(bag.snapshot.auction.orders))
	print("SMOKE_LISTING ", order.key, " ", order.tier)
	# Price history response.
	var histories := []
	bag.remote.history_received.connect(func(reply): histories.append(reply))
	if not client.request_history(str(create_item.key), int(create_item.tier), 7):
		return fail("History request failed")
	for i in 300:
		if not histories.is_empty():
			break
		await physics_frame
	if histories.is_empty():
		return fail("History response missing")
	var reply: Dictionary = histories[0]
	if reply.key != str(create_item.key) or int(reply.tier) != int(create_item.tier) or int(reply.days) != 7:
		return fail("History decode mismatch " + str(reply))
	print("SMOKE_HISTORY ", reply.key, " points=", reply.points.size())
	# Arena roster response at the arena manager.
	if not await near_npc(game, 118):
		return fail("Could not reach arena manager")
	client.arena.request("list")
	for i in 600:
		if client.arena.roster.get("type", "") == "list":
			break
		await physics_frame
	if client.arena.roster.get("type", "") != "list" or client.arena.roster.get("players", []).is_empty():
		return fail("Arena roster missing " + str(client.arena.roster))
	print("SMOKE_ARENA players=", client.arena.roster.players.size(), " matches=", client.arena.roster.matches.size())
	print("WIRE_SMOKE_OK")
	client.socket.close()
	observer.socket.close()
	unload_current_scene()
	await create_timer(.35).timeout
	quit()
