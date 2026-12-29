extends "res://tests/test_weapon_duels.gd"
## Run with --online --server=127.0.0.1:PORT against a disposable server.
const Style := preload("res://scripts/hero_style.gd")

func _settled(net: Node) -> void:
	for tick in 600:
		await physics_frame
		if not net.busy:
			break

func _create_hero(net: Node, title: String, frame: int) -> int:
	var w: Control = net.lobby
	w.user.text = title
	w.password.text = "creator-test"
	w.submit(true,true)
	await _settled(net)
	if not w.origins.visible or not w.heroes.is_empty():
		return -1
	w.origins.pins.town.button.pressed.emit()
	await w.origins.transition.finished
	if not w.creator.visible:
		return -1
	var c: Control = w.creator
	c._choose(Style.HAIR,5)
	c.frames[frame].pressed.emit()
	c._choose(Style.EXTRA,1)
	c._step(Style.BUILD,1)
	c.palettes[Style.SKIN][frame].pressed.emit()
	var code: int = c.code
	if Style.value(code,Style.HAIR)!=5 or w.portrait.mannequin.look!=code:
		return -1
	c.create.pressed.emit()
	await _settled(net)
	if w.heroes.size()!=1 or w.heroes[0].look!=code or c.visible:
		return -1
	w._begin()
	w.origins.pins.desert.button.pressed.emit()
	await w.origins.transition.finished
	c.character.text = title
	c._preset(2)
	var draft: int = c.code
	w._create()
	await _settled(net)
	if not c.visible or c.create.disabled or c.code!=draft or w.heroes.size()!=1:
		return -1
	w._back()
	w.origins.back.pressed.emit()
	if not w.select.visible or w.select.portrait.mannequin.look!=code:
		return -1
	w.enter(0)
	return code

func run() -> void:
	change_scene_to_file("res://boot.tscn")
	await scene_changed
	var state := root.get_node("RegionState")
	var a: Node
	for tick in 1200:
		await physics_frame
		a = state.inventory.remote.connection
		if a and a.connected:
			break
	if not a or not a.connected:
		return fail("Login screen unavailable")
	var first := await _create_hero(a,"Fern"+str(randi()),1)
	if first<0:
		return fail("First character creation or duplicate handling")
	for tick in 1800:
		await physics_frame
		if current_scene and current_scene.has_node("Map") and current_scene.links_ready:
			a = current_scene.player.network
			if a.self_id and current_scene.player.look==first and state.inventory.snapshot.rev>=0 and not state.splash:
				break
	if not a or not a.self_id or a.player.look!=first:
		return fail("Appearance lost entering world from login")
	var bag: Node = current_scene.equipment_panel
	if not bag: # game_controller skips the HUD on headless builds.
		bag = load("res://scripts/inventory_panel.gd").new()
		bag.player = current_scene.player
		current_scene.add_child(bag)
	bag._toggle()
	if bag.mannequin.look!=first:
		return fail("Wrong inventory model")
	bag._toggle()
	var b := client()
	for tick in 600:
		await physics_frame
		if b.net.connected:
			break
	var second_name := "Oak"+str(randi())
	var second := await _create_hero(b.net,second_name,2)
	if second<0:
		return fail("Second character creation")
	for tick in 600:
		await physics_frame
		if a.peers.has(b.net.self_id) and b.net.peers.has(a.self_id) and a.peers[b.net.self_id].look==second and b.net.peers[a.self_id].look==first:
			break
	if not a.peers.has(b.net.self_id) or not b.net.peers.has(a.self_id):
		return fail("Missing peer")
	var actor = b.net.peers[a.self_id]
	if a.peers[b.net.self_id].look!=second or actor.look!=first or b.player.look!=second:
		return fail("Appearance mismatch between observers")
	var inventory: Node = state.inventory
	inventory.equip(inventory.item_intent("1"))
	for tick in 300:
		await physics_frame
		if actor.equipment.main_hand[0]=="great_bow":
			break
	if actor.look!=first or actor.equipment.main_hand[0]!="great_bow":
		return fail("Equipment change lost appearance")
	var hair: MeshInstance3D = actor._sk.get_node("Hair")
	if hair.material_override==b.player._sk.get_node("Hair").material_override:
		return fail("Dyes shared between actors")
	actor.apply_inventory({"main_hand":["arming_sword",1],"helmet":["mail_coif",3],"chest":["plate_chest",4]})
	if hair.visible:
		return fail("Hair clipping through helmet")
	actor.apply_inventory({"main_hand":["arming_sword",1]})
	if not hair.visible or hair.mesh!=Style.pieces.Hair5:
		return fail("Lost braids when removing helmet")
	b.queue_free()
	await create_timer(.6).timeout
	var again := client()
	for tick in 600:
		await physics_frame
		if again.net.connected:
			break
	var w: Control = again.net.lobby
	w.user.text = second_name
	w.password.text = "creator-test"
	w.submit(false)
	await _settled(again.net)
	if w.heroes.size()!=1 or w.select.portrait.mannequin.look!=second:
		return fail("Appearance lost on logout")
	w._begin()
	w.origins.pins.desert.button.pressed.emit()
	await w.origins.transition.finished
	w.creator.character.text = "Classic"
	w._create()
	await _settled(again.net)
	if w.heroes.size()!=2 or w.heroes[0].look!=second or w.heroes[1].region!=5 or w.heroes[1].look!=0 or w.select.portrait.mannequin.look!=0:
		return fail("Mixed roster")
	print("CREATOR_OK boot, registration, duplicates, inventory, two players, equipment, relogin, classic")
	again.queue_free()
	await process_frame
	root.get_node("GameAudio").shutdown()
