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
	var ok: bool = crew.size()==22 and not services.bodies.has(Goods.BANKER) and chief.has_node("marra")
	# Compare the crown of the common rig before hats, hoods or plumes.
	for actor in crew + [chief.get_node("marra")]:
		var head := actor.find_child("Face*",true,false) as Node3D
		var height := head.global_basis.get_scale().y * 1.771
		print("SIZE ",actor.name," ",height)
		ok = ok and absf(height - 2.316) < .01
	for actor in crew:
		var pos: Vector3 = actor.global_position
		var goal: Vector3 = game.nav.closest(pos)
		var q := PhysicsShapeQueryParameters3D.new()
		var shape := CylinderShape3D.new()
		shape.radius = .42
		shape.height = 2.32
		q.shape = shape
		q.transform.origin = pos + Vector3.UP*1.22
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
	var panel = services.auction
	ok = ok and panel.visible and panel.dealer
	panel.bag.get_child(1).pressed.emit()
	panel._ask()
	panel.confirm.choose(1)
	print("TRADE ",before," -> ",menu.client.snapshot.gold)
	ok = ok and menu.client.snapshot.gold>before
	menu.cancel()
	var actors := [{"id":101,"key":"service_101","pos":[4000,2450,-21000],"yaw":0,"approach":[4000,2450,-19250]}]
	var posts = JSON.parse_string(FileAccess.get_file_as_string(services.camp.POSTS))
	for row in posts:
		actors.append({"id":row.id,"key":row.key,"pos":[row.x*1000,row.height*1000,row.z*1000],"yaw":row.yaw*1000})
	services._apply_layout({"region":"ruins2","actors":actors})
	var guard = services.camp.crew[1110]
	ok = ok and services.camp.crew.size()==22 and guard.find_children("*","CollisionObject3D",true,false).is_empty()
	for row in posts:
		ok = ok and not services.bodies.has(int(row.id)) and not services.labels.has(int(row.id))
	var changed := actors.duplicate(true)
	changed[0].pos = [4000,2450,-24250]
	changed[11].pos = [2250,2450,-24250]
	changed[11].yaw = -48000
	changed[15].pos = [-6250,2450,-15750]
	changed[15].yaw = 87000
	changed.remove_at(14) # entrance guard 1113
	services._apply_layout({"region":"ruins2","actors":changed})
	await physics_frame
	ok = ok and services.camp.crew.size()==21 and not services.camp.crew.has(1113)
	var player := services.camp.crew[1114] as Node3D
	ok = ok and player.global_position.is_equal_approx(Vector3(-6.25,2.45,-15.75)) and is_equal_approx(player.rotation_degrees.y,87)
	ok = ok and player.find_child("IvoryDie*",true,false)!=null
	ok = ok and guard.global_position.is_equal_approx(Vector3(2.25,3.05,-24.25)) and is_equal_approx(guard.rotation_degrees.y,-48)
	ok = ok and is_equal_approx(chief.get_node("marra").global_position.y,3.05)
	services._apply_layout({"region":"ruins2","actors":[actors[0]]})
	await physics_frame
	ok = ok and services.camp.crew.is_empty() and is_zero_approx(chief.get_node("marra").position.y)
	print("SYNC ",ok)
	for audio in root.find_children("*","AudioStreamPlayer",true,false):
		audio.stop()
	unload_current_scene()
	for i in 80:
		await process_frame
		OS.delay_msec(5)
	quit(0 if ok else 1)
