extends "res://tests/test_online_boss.gd"
## Driven by tests/chest_live.py. One hero, six chests, one click each.
var deaths := {}
var swings := 0
var opened := 0
var returned := 0
var folder := ""


func record(frame: Dictionary) -> void:
	for ev in frame.events:
		if ev[0]=="death":
			deaths[ev[2]] = frame.tick
		elif ev[0] in ["hit","cast"]:
			swings += 1


# Combat frames can pause while nobody fights, so watch the clock instead.
func watch() -> void:
	if opened and not returned and first.clock>opened+50 and chest(1):
		returned = roundi(first.clock)


func shot(title: String) -> void:
	if folder:
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png(folder.path_join(title+".png"))


func chest(tier: int) -> PopulationActor:
	for actor in first.monsters.actors.values():
		if is_instance_valid(actor) and actor.species=="chest_t%d" % tier and actor.targetable():
			return actor
	return null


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
	physics_frame.connect(watch)
	for i in 400:
		await physics_frame
		if first.monsters.actors.size()==6 and not battle.last_frame.is_empty():
			break
	if first.monsters.actors.size()!=6:
		return fail("Expected six chests, got %d" % first.monsters.actors.size())
	await create_timer(1.2).timeout
	await shot("live_closed")
	battle.cycle_target()
	if battle.selection():
		return fail("Tab must skip chests")
	var inventory: Node = root.get_node("RegionState").inventory
	for tier in range(1,7):
		var actor := chest(tier)
		if not actor:
			return fail("Missing tier %d" % tier)
		var id: int = actor.get_meta("server_id")
		var gold: int = inventory.snapshot.gold
		var point: Vector2 = battle.camera.unproject_position(actor.global_position+Vector3.UP*.4)
		if battle.enemy_at(point)!=actor:
			return fail("Click misses tier %d" % tier)
		battle.click(point)
		for i in 360:
			await physics_frame
			if deaths.has(id): break
		if not deaths.has(id):
			return fail("Tier %d did not open: %s" % [tier,battle.hud.message])
		if tier==1: opened = deaths[id]
		if actor.targetable() or not actor.chest.opening:
			return fail("Tier %d is not opening" % tier)
		var hidden := false
		while actor.chest.age < actor.chest.burst_at()+.28:
			for drop in battle.drops:
				hidden = hidden or (is_instance_valid(drop) and not drop.visible)
			await physics_frame
		await shot("live_t%d_opening" % tier)
		while actor.chest.age < actor.chest.burst_at()+1.3:
			await physics_frame
		await shot("live_t%d_open" % tier)
		var loot := []
		for drop in battle.drops:
			if is_instance_valid(drop) and drop.visible: loot.append(drop)
		if not hidden or loot.is_empty():
			return fail("Tier %d loot hidden=%s shown=%d" % [tier,hidden,loot.size()])
		if loot[0].global_position.distance_to(actor.global_position)<.5:
			return fail("Loot stayed inside tier %d" % tier)
		print("CHEST ",tier," opened, loot ",loot[0].get_node("Caption").text," at ",snappedf(loot[0].global_position.distance_to(actor.global_position),.01)," m")
		battle.collect()
		for i in 200:
			await physics_frame
			if inventory.snapshot.gold>gold: break
		if inventory.snapshot.gold<=gold:
			return fail("Tier %d loot was not picked up" % tier)
	if swings:
		return fail("The hero swung at a chest")
	for i in 1500:
		await physics_frame
		if returned: break
	if not returned or absi(returned-opened-1600)>60:
		return fail("Tier 1 came back after %d ticks" % (returned-opened))
	print("CHEST respawn after ",(returned-opened)*.01," s")
	physics_frame.disconnect(watch)
	first.socket.close()
	unload_current_scene()
	await create_timer(.4).timeout
	print("CHEST_LIVE_OK")
	quit()
