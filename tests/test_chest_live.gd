extends "res://tests/test_online_boss.gd"
## Driven by tests/chest_live.py. One hero loots six chests in every way.
var deaths := {}
var swings := 0
var folder := ""
var inventory: Node


func record(frame: Dictionary) -> void:
	for ev in frame.events:
		if ev[0]=="death":
			deaths[ev[2]] = frame.tick
		elif ev[0] in ["hit","cast"]:
			swings += 1


func shot(title: String) -> void:
	if folder:
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png(folder.path_join(title+".png"))


func chest(tier: int) -> PopulationActor:
	for actor in first.monsters.actors.values():
		if is_instance_valid(actor) and actor.species=="chest_t%d" % tier and actor.targetable():
			return actor
	return null


func until(ready: Callable, frames := 360) -> bool:
	for i in frames:
		if ready.call(): return true
		await physics_frame
	return ready.call()


func window() -> Control:
	return first.chat.social.loot


func press(button: Control, doubled := false) -> void:
	var event := InputEventMouseButton.new()
	event.button_index = MOUSE_BUTTON_LEFT
	event.position = button.get_global_rect().get_center()
	event.double_click = doubled
	# A button only accepts a press while the pointer is over it.
	var move := InputEventMouseMotion.new()
	move.position = event.position
	root.push_input(move,true)
	for down in [true,false]:
		event.pressed = down
		root.push_input(event.duplicate(),true)
		await process_frame


func drag(from: Control, to: Control) -> void:
	var start := from.get_global_rect().get_center()
	var goal := to.get_global_rect().get_center()
	var button := InputEventMouseButton.new()
	button.button_index = MOUSE_BUTTON_LEFT
	button.pressed = true
	button.position = start
	root.push_input(button,true)
	for pos in [start+Vector2(12,0),goal]:
		var move := InputEventMouseMotion.new()
		move.position = pos
		move.relative = pos-start
		move.button_mask = MOUSE_BUTTON_MASK_LEFT
		root.push_input(move,true)
		await process_frame
	button = button.duplicate()
	button.pressed = false
	button.position = goal
	root.push_input(button,true)


## Click the chest and wait for its window. Returns what went wrong.
func open(tier: int) -> String:
	var actor := chest(tier)
	if not actor: return "missing"
	var point: Vector2 = battle.camera.unproject_position(actor.global_position+Vector3.UP*.4)
	if battle.enemy_at(point)!=actor: return "click misses"
	battle.click(point)
	if not await until(func(): return actor.chest.opening): return "lid stays shut: "+battle.hud.message
	if window() and window().visible and actor.chest.age<actor.chest.burst_at(): return "window before the lid"
	if not await until(func(): return window() and window().visible): return "no window"
	if window().chest.tier!=tier: return "wrong window"
	return ""


func sword(tier: int) -> bool:
	return inventory.snapshot.slots.values().any(func(item): return item.get("instanceId","")=="live-%d" % tier)


func run() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--shots="):
			folder = arg.trim_prefix("--shots=")
	root.get_node("RegionState").select_by_id("wetlands")
	game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	await create_timer(.8).timeout
	first = game.player.network
	if not await login(first,"DeepScout0"):
		return fail("Login")
	battle = game.combat
	battle.frame_applied.connect(record)
	if not await until(func(): return first.monsters.actors.size()==6 and not battle.last_frame.is_empty(),400):
		return fail("Expected six chests, got %d" % first.monsters.actors.size())
	await create_timer(1.2).timeout
	await shot("live_closed")
	battle.cycle_target()
	if battle.selection():
		return fail("Tab must skip chests")
	inventory = root.get_node("RegionState").inventory

	# Tier 2 first: take the gold, close it, look again, and leave the rest.
	var problem := await open(2)
	if problem: return fail("Tier 2 "+problem)
	var left_id: int = chest(2).get_meta("server_id")
	var left_at: float = first.clock
	var ui := window()
	if ui.chest.items.size()!=2 or ui.chest.items[0].get("instanceId","")!="live-2" or ui.chest.gold!=5:
		return fail("Contents: %s" % ui.chest)
	await create_timer(.4).timeout
	await shot("live_window")
	var gold: int = inventory.snapshot.gold
	await press(ui.collect_gold)
	if not await until(func(): return inventory.snapshot.gold==gold+5 and ui.chest.gold==0 and not ui.pending):
		return fail("Gold")
	if not ui.collect_gold.disabled: return fail("Gold can be taken twice")
	ui.cancel()
	await create_timer(.5).timeout
	if ui.visible or not chest(2) or not chest(2).chest.opening: return fail("Closing must leave the chest open")
	problem = await open(2)
	if problem: return fail("Tier 2 again "+problem)
	if ui.chest.gold or ui.chest.items.size()!=2: return fail("Contents changed while closed")
	ui.cancel()

	# Tier 1: collect all. The empty chest leaves at once.
	problem = await open(1)
	if problem: return fail("Tier 1 "+problem)
	var actor := chest(1)
	var id: int = actor.get_meta("server_id")
	await press(ui.collect_all)
	if not await until(func(): return deaths.has(id) and not ui.visible and sword(1)):
		return fail("Collect all: %s" % ui.status.text)
	var emptied: int = deaths[id]
	print("CHEST collect all, chest despawned at once")

	# Tier 3: drag the sword, double-click the essence, press for the gold.
	problem = await open(3)
	if problem: return fail("Tier 3 "+problem)
	id = chest(3).get_meta("server_id")
	var free := 34
	while inventory.snapshot.slots.has(str(free)): free -= 1
	await drag(ui.cells.loot0,ui.cells["bag"+str(free)])
	if not await until(func(): return inventory.snapshot.slots.get(str(free),{}).get("instanceId","")=="live-3" and not ui.pending):
		return fail("Drag: %s" % ui.status.text)
	var essence := func() -> int:
		var total := 0
		for item in inventory.snapshot.slots.values():
			if item.key=="knowledge_essence": total += item.count
		return total
	var before: int = essence.call()
	await press(ui.cells.loot0,true)
	if not await until(func(): return essence.call()==before+1 and not ui.pending):
		return fail("Double-click: %s" % ui.status.text)
	if deaths.has(id): return fail("A chest with gold must stay")
	await press(ui.collect_gold)
	if not await until(func(): return deaths.has(id) and not ui.visible): return fail("Tier 3 did not despawn")
	print("CHEST drag, double-click and gold work")

	for tier in range(4,7):
		problem = await open(tier)
		if problem: return fail("Tier %d %s" % [tier,problem])
		await shot("live_t%d_window" % tier)
		id = chest(tier).get_meta("server_id")
		await press(ui.collect_all)
		if not await until(func(): return deaths.has(id) and not ui.visible and sword(tier)):
			return fail("Tier %d: pending %s, visible %s, bag has it %s, %s" % [tier,ui.pending,ui.visible,sword(tier),ui.status.text])
	if not first.monsters.actors.has(left_id) or deaths.has(left_id): return fail("Tier 2 left early")

	# Stay in front of the abandoned chest with its window open.
	problem = await open(2)
	if problem: return fail("Tier 2 later "+problem)
	if not await until(func(): return deaths.has(left_id) and not ui.visible,4200): return fail("Tier 2 never despawned")
	var lasted: float = (deaths[left_id]-left_at)*.01
	if lasted<55. or lasted>61.: return fail("Tier 2 lasted %.1f s" % lasted)
	if sword(2): return fail("The leftover sword survived")
	print("CHEST leftovers gone ",snappedf(lasted,.1)," s after the window opened")
	if swings: return fail("The hero swung at a chest")
	if not chest(1): return fail("Tier 1 did not come back after %.1f s" % ((first.clock-emptied)*.01))
	if chest(1).chest.opening: return fail("Tier 1 came back open")
	first.socket.close()
	unload_current_scene()
	await create_timer(.4).timeout
	print("CHEST_LIVE_OK")
	quit()
