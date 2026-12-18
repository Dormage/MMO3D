extends SceneTree
# --headless --fixed-fps 60 --script tests/test_smuggler_camp.gd -- --region=ruins2 --temporary-bag
const Goods = preload("res://scripts/town_goods.gd")
func _initialize():
	run.call_deferred()

func run():
	var game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	for i in 120: await physics_frame
	var services = game.town_services
	var crew := get_nodes_in_group("smugglers")
	var chief = services.bodies[Goods.MARKET]
	var ok: bool = crew.size()==10 and not services.bodies.has(Goods.BANKER) and chief.has_node("marra")
	for actor in crew:
		var pos: Vector3 = actor.global_position
		var goal: Vector3 = game.nav.closest(pos)
		var q := PhysicsShapeQueryParameters3D.new()
		var shape := CylinderShape3D.new()
		shape.radius = .42
		shape.height = 1.94
		q.shape = shape
		q.transform.origin = pos + Vector3.UP*1.08
		q.collision_mask = 2
		var hits = game.get_world_3d().direct_space_state.intersect_shape(q)
		print("CREW ",actor.name," ",pos," nearest ",goal," collisions ",hits.size())
		ok = ok and hits.is_empty() and pos.distance_to(goal)<.55
	var approach: Vector3 = game.nav.closest(chief.global_position+Vector3.BACK*1.72)
	var route = game.nav.path(game.player.global_position,approach)
	print("APPROACH ",approach," points ",route.size())
	ok = ok and route.size()>1 and route[-1].distance_to(approach)<.5
	game.debug_teleport(approach)
	services._open(Goods.MARKET)
	var menu = services.menu
	ok = ok and menu.visible and services._near(Goods.MARKET)
	var before: int = menu.client.snapshot.gold
	menu._choice("sell")
	menu._choice("0")
	menu._choice("accept")
	print("TRADE ",before," -> ",menu.client.snapshot.gold)
	ok = ok and menu.client.snapshot.gold>before
	menu.cancel()
	for audio in root.find_children("*","AudioStreamPlayer",true,false):
		audio.stop()
	unload_current_scene()
	for i in 80:
		await process_frame
		OS.delay_msec(5)
	quit(0 if ok else 1)
