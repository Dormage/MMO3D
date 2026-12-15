extends "res://tests/test_online_inventory.gd"
## Launch two copies on an empty test server, one with --seller and one without.
func walk_to(goal: Vector3, station: int) -> bool:
	current_scene.player.move_to(goal)
	for i in 900:
		await physics_frame
		if not current_scene.player.is_path_active():
			break
	return current_scene.town_services._near(station)

func run() -> void:
	var game: Node = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	if not await login(game,true):
		return fail("Registration failed")
	var bag: Node = root.get_node("RegionState").inventory
	var seller := OS.get_cmdline_user_args().has("--seller")
	if not seller:
		if not await walk_to(Vector3(2.25,0,10.75),106):
			return fail("Could not reach Hunter")
		for accept in [true,false]:
			bag.quest(106,"wolf_pelts_for_hunter",accept,bag.snapshot.rev)
			if await bag.remote.completed != "":
				return fail("Hunter payment failed")
	if not await walk_to(Vector3(6.75,0,2.25),104):
		return fail("Could not reach auctioneer")
	var panel: Node = game.town_services.auction
	panel.open("browse")
	if seller:
		var item: Dictionary = bag.snapshot.slots["18"].merged({"src":"18"})
		panel._select(item,true)
		panel.price.text = "5"
		panel.qty.text = "3"
		panel._summary()
		panel._ask()
		panel.confirm.hide()
		await panel._execute()
		var id: int = bag.snapshot.auction.last
		if not bag.snapshot.auction.orders.has(id) or not bag.snapshot.auction.orders[id].mine:
			return fail("Missing own listing "+panel.status.text+str(panel.pending))
		for i in 2400:
			if bag.snapshot.gold == 10:
				break
			await physics_frame
		if bag.snapshot.gold != 10 or bag.snapshot.auction.orders[id].count != 1:
			return fail("Missing sale proceeds")
		panel._cancel_order(id)
		panel.confirm.hide()
		await panel._execute()
		if bag.snapshot.auction.orders.has(id) or bag.snapshot.slots["18"].count != 7:
			return fail("Remainder not returned")
	else:
		for i in 2400:
			if not bag.snapshot.auction.orders.is_empty():
				break
			await physics_frame
		var id: int = bag.snapshot.auction.last
		if not bag.snapshot.auction.orders.has(id) or bag.snapshot.auction.orders[id].mine:
			return fail("Missing public listing")
		panel._fill(id)
		panel.qty.text = "2"
		panel._summary()
		panel._ask()
		panel.confirm.hide()
		await panel._execute()
		if bag.snapshot.gold != 15 or bag.snapshot.slots["18"].count != 6:
			return fail("Buyer delivery failed "+panel.status.text)
		for i in 600:
			if not bag.snapshot.auction.orders.has(id):
				break
			await physics_frame
		if bag.snapshot.auction.orders.has(id):
			return fail("Stale public listing")
	print("SHARED_AUCTION_OK seller=",seller," gold=",bag.snapshot.gold)
	game.queue_free()
	await create_timer(.4).timeout
	quit()
