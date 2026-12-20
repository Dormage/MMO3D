extends SceneTree

func _initialize():
	run.call_deferred()

func run():
	var game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	for i in 600:
		await physics_frame
		if game.links_ready and NavigationServer3D.map_get_iteration_id(game.nav.map_rid())>0:
			break
		OS.delay_msec(3)
	var guards := get_nodes_in_group("city_guards")
	var ok := guards.size()==8
	for guard in guards:
		var pos: Vector3 = guard.global_position
		var goal: Vector3 = game.nav.closest(pos)
		var q := PhysicsShapeQueryParameters3D.new()
		var shape := CylinderShape3D.new()
		shape.radius = .49
		shape.height = 1.94
		q.shape = shape
		q.transform.origin = pos + Vector3.UP*1.08
		q.collision_mask = 2
		var hits = game.get_world_3d().direct_space_state.intersect_shape(q)
		var path = game.nav.path(game.player.global_position,goal)
		print("WATCH ",guard.name," ",pos," nearest ",goal," collisions ",hits.size()," route ",path.size())
		ok = ok and hits.is_empty() and pos.distance_to(goal)<.55 and path.size()>1 and guard.find_child("AnimationPlayer",true,false).is_playing()
	for audio in root.find_children("*","AudioStreamPlayer",true,false):
		audio.stop()
	unload_current_scene()
	var until := Time.get_ticks_msec()+450
	while Time.get_ticks_msec()<until:
		await process_frame
		OS.delay_msec(5)
	quit(0 if ok else 1)
