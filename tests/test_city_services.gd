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
	if city == "town":
		failed += _check_residents(game,"greenmarch_crowd",14)
	elif city == "desert":
		failed += _check_residents(game,"bazaar_crowd",12)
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

func _check_residents(game, group: String, expected: int) -> int:
	var actors := get_nodes_in_group(group)
	if actors.size() != expected:
		push_error("Expected %d in %s, got %d" % [expected,group,actors.size()])
		return 1
	var space: PhysicsDirectSpaceState3D = game.get_world_3d().direct_space_state
	var query := PhysicsShapeQueryParameters3D.new()
	query.shape = CylinderShape3D.new()
	query.shape.height = 2.3
	query.shape.radius = 0.55
	query.collision_mask = 2
	var failures := 0
	for actor in actors:
		var pos: Vector3 = actor.global_position
		var anim := actor.find_child("AnimationPlayer",true,false) as AnimationPlayer
		query.transform.origin = pos + Vector3.UP * 1.3
		var ground := space.intersect_ray(PhysicsRayQueryParameters3D.create(pos + Vector3.UP * 0.65, pos - Vector3.UP * 0.6, 3))
		if (not anim or not anim.is_playing() or anim.current_animation_length < 10.
				or not actor.find_children("*","CollisionObject3D",true,false).is_empty()
				or game.nav.closest(pos).distance_to(pos) > 0.5
				or not space.intersect_shape(query,1).is_empty()
				or not ground or absf(ground.position.y - pos.y) > 0.04):
			push_error("Check resident %s at %s" % [actor.name,pos])
			failures += 1
	print(group," residents=",actors.size()," failures=",failures)
	return failures
