extends SceneTree
## Use a dedicated test database. Run with -- --online in Walled Town.
var username := "Bag" + str(randi())
var password := str(randi()) + str(randi())

func _initialize() -> void:
	run.call_deferred()

func fail(reason: String) -> void:
	push_error(reason)
	quit(1)

func login(game: Node, register: bool) -> bool:
	var client: Node = game.player.network
	for i in 900:
		if client.connected and game.links_ready:
			break
		await physics_frame
	if not client.connected:
		return false
	client.lobby.user.text = username
	client.lobby.password.text = password
	client.lobby.submit(register)
	for i in 300:
		if not client.busy:
			break
		await physics_frame
	if client.lobby.heroes.is_empty():
		return false
	client.lobby.enter(0)
	for i in 300:
		if client.self_id and client.state.inventory.snapshot.rev >= 0:
			return true
		await physics_frame
	return false

func run() -> void:
	var game: Node = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	if not await login(game,true):
		return fail("Registration failed")
	var bag: Node = root.get_node("RegionState").inventory
	bag.equip(bag.item_intent("0"))
	if await bag.remote.completed != "":
		return fail("Equip failed")
	var stale: Dictionary = bag.item_intent("18")
	bag.split(stale,3)
	if await bag.remote.completed != "":
		return fail("Split failed")
	bag.move(stale,"23")
	if await bag.remote.completed == "" or bag.snapshot.rev != 2:
		return fail("Stale request accepted")
	game.player.move_to(Vector3(-2.75,0,10.25))
	for i in 500:
		await physics_frame
		if not game.player.is_path_active():
			break
	var services: Node = game.town_services
	if not services._near(103):
		return fail("Banker out of range")
	services._open(103)
	if not services.menu.visible and not services.bank.visible:
		return fail("Bank dialog unavailable")
	services.menu.hide()
	services.bank.open()
	await services.bank.transfer(services.bank.drag_intent("18"),"v2")
	if not bag.snapshot.vault.has("2") or bag.snapshot.vault["2"].count != 6:
		return fail("Bank transfer failed")
	services.bank.hide()
	var saved: Dictionary = bag.snapshot.duplicate(true)
	game.player.network.logout()
	await scene_changed
	if not await login(current_scene,false):
		return fail("Sign-in failed")
	if bag.snapshot != saved or current_scene.player.equipment.off_hand[0] != "round_shield":
		return fail("Inventory, vault or worn gear changed on reconnect")
	print("ONLINE_INVENTORY_OK revision=",bag.snapshot.rev)
	current_scene.queue_free()
	await create_timer(.4).timeout
	quit()
