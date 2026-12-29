extends SceneTree
## Run once with --region=town and once with --region=desert, --offline --temporary-bag.
const Goods := preload("res://scripts/town_goods.gd")

func _initialize() -> void:
	_run.call_deferred()

func _run() -> void:
	var args := OS.get_cmdline_user_args()
	if not ("--offline" in args and "--temporary-bag" in args):
		quit(1)
		return
	var game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	for i in 480:
		await physics_frame
		if game.links_ready and game.equipment_panel:
			break
	var city: String = root.get_node("RegionState").current_id()
	var town = game.town_services
	var spawn: Vector3 = game.player.global_position
	var failed := 0
	var stations := [Goods.BANKER,Goods.AUCTIONEER] + range(Goods.MILL,Goods.ARENA)
	if city == "town":
		stations.append(Goods.BENCH)
	for id in stations:
		if not town.bodies.has(id):
			push_error("Missing station %d" % id)
			failed += 1
			continue
		var panel: Control
		match id:
			Goods.BANKER: panel = town.bank
			Goods.AUCTIONEER: panel = town.auction
			Goods.BENCH: panel = town.menu
			_: panel = town.extractor if id >= Goods.EXTRACTOR else (town.smelter if id >= Goods.SMELTER else town.mill)
		game.player.cancel_path()
		game.debug_teleport(spawn)
		for j in 3: await physics_frame
		town.interact(id)
		for j in 1200:
			await physics_frame
			if panel.visible or town.target == 0:
				break
		var ok: bool = panel.visible and town._near(id)
		if id in [Goods.BANKER,Goods.AUCTIONEER]:
			ok = ok and town.bodies[id].has_node("Officer")
		else:
			ok = ok and panel.station == id
		print("CITY_SERVICE ",city," ",id," ",game.player.global_position," ok=",ok)
		if not ok:
			failed += 1
			push_error("Could not reach %s %d from spawn" % [city,id])
		if panel.has_method("cancel"):
			panel.cancel()
		else:
			panel.hide()
		await process_frame
	for audio in root.find_children("*","AudioStreamPlayer",true,false):
		audio.stop()
	unload_current_scene()
	var until := Time.get_ticks_msec()+250
	while Time.get_ticks_msec()<until:
		await process_frame
		OS.delay_msec(5)
	print("CITY_SERVICES ",city," failures=",failed)
	quit(1 if failed else 0)
