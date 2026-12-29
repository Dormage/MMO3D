extends SceneTree

func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	var game = load("res://game.tscn").instantiate()
	root.add_child(game)
	var path := PackedVector3Array([Vector3.ZERO,Vector3.RIGHT,Vector3(10,0,0),Vector3(10,0,2),Vector3(0,0,2)])
	game._show_route(path,path[-1])
	game._trim_route(Vector3(5,0,1.8))
	var dots: MultiMesh = game._route_root.get_node("RouteDots").multimesh
	var pins: MultiMesh = game._route_root.get_node("WaypointGems").multimesh
	var ok: bool = dots.visible_instance_count == dots.instance_count-10 and pins.visible_instance_count == pins.instance_count-2
	# The headless dummy renderer returns identity for every instance.
	if DisplayServer.get_name() != "headless":
		ok = ok and pins.get_instance_transform(pins.visible_instance_count-1).origin.x > 5
	game._trim_route(Vector3(4,0,0))
	ok = ok and game._route_distance == 5
	game._trim_route(Vector3(10,0,1))
	game._trim_route(path[-1])
	ok = ok and dots.visible_instance_count == 0 and pins.visible_instance_count == 0 and game._route_root.has_node("DestinationPin")
	game._show_route(path,path[-1])
	ok = ok and game._route_distance == 0 and game._route_batches.size() == 4
	ok = ok and dots.visible_instance_count == -1 and pins.visible_instance_count == -1
	# A short redirect must not inherit pins, dots or a destination from the long path.
	var short := PackedVector3Array([Vector3.ZERO, Vector3.LEFT])
	game._show_route(short, short[-1])
	ok = ok and pins.instance_count == 0 and dots.instance_count == 2
	ok = ok and game._route_root.get_node("DestinationPin").global_position.x == -1.0
	game._clear_route()
	ok = ok and not game._route_root.visible
	game._show_route(path,path[-1])
	ok = ok and game._route_root.visible and game._route_root.get_node("RouteDots").multimesh == dots
	ok = ok and pins.instance_count > 0 and dots.instance_count > 2
	game._clear_route()
	print("Route trimming passed: ",ok)
	game.free()
	quit(0 if ok else 1)
