extends SceneTree
## Replay the Java paths with the actual controller. Never accept a Godot repath.
func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	var game: Node3D = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	for i in 600:
		await physics_frame
		if game.links_ready and NavigationServer3D.map_get_iteration_id(game.nav.map_rid())>0:
			break
		OS.delay_msec(3)
	var region: String = game.nav.cache_id
	# Keep the service colliders. Ambient crowd animation is unrelated to these static routes.
	var crowd: Node = game.map.find_child("Townsfolk",true,false)
	if crowd:
		crowd.process_mode = Node.PROCESS_MODE_DISABLED
	var lines := FileAccess.get_file_as_string("res://server/build/"+region+".routes").split("\n",false)
	var failures := 0
	if lines.size()!=(24 if region=="town" else 22):
		push_error("Missing Java routes")
		quit(1)
		return
	for line in lines:
		var fields := line.split(" ")
		print("WALK ",fields[0])
		var path := PackedVector3Array()
		for i in range(1,fields.size()):
			var coords := fields[i].split(",")
			path.append(Vector3(float(coords[0]),float(coords[1]),float(coords[2]))/1000.0)
		game.player.cancel_path()
		game.debug_teleport(path[0]+Vector3.UP*0.08)
		for j in 8:
			await physics_frame
		var calls: int = game.player.movement_debug().repaths
		var ok: bool = game.player.global_position.distance_to(path[0])<0.35 and game.player.move_along(path)
		var ticks := 0
		while game.player.is_path_active() and ticks<4200:
			await physics_frame
			ticks+=1
			if ticks>15 and game.player.movement_debug().blocked>0.27:
				print("BLOCK ",fields[0]," ",game.player.global_position," idx=",game.player._nav_index)
				for k in game.player.get_slide_collision_count():
					print(game.player.get_slide_collision(k).get_collider().name)
				ok = false
		var pos: Vector3 = game.player.global_position
		var repaths: int = game.player.movement_debug().repaths-calls
		if not ok or pos.distance_to(path[-1])>0.45 or ticks>=4200 or repaths!=0:
			failures+=1
			print("BAD_ROUTE ",fields[0]," end=",pos," goal=",path[-1]," ticks=",ticks," repaths=",repaths)
	print("REPLAY ",region," routes=",lines.size()," failures=",failures)
	game.queue_free()
	var until := Time.get_ticks_msec()+250
	while Time.get_ticks_msec()<until:
		await process_frame
		OS.delay_msec(5)
	quit(1 if failures else 0)
