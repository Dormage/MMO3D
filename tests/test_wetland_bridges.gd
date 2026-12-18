extends SceneTree
## --headless --fixed-fps 60 --script tests/test_wetland_bridges.gd -- --region=wetlands --temporary-bag
const Spans := preload("res://scripts/wetland_spans.gd")
func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	var game: Node3D = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	for i in 100:
		await physics_frame
	for i in 200:
		if NavigationServer3D.map_get_iteration_id(game.nav.map_rid())>0 and game.nav.path(game.player.global_position,Vector3(4,2,0)).size()>1:
			break
		OS.delay_msec(4)
		await physics_frame
	var failures := 0
	for span in Spans.SPANS:
		var axis: Vector2 = (span[1]-span[0]).normalized()
		var ends := []
		for p in [span[0]-axis*1.6,span[1]+axis*1.6]:
			ends.append(Vector3(p.x,game.map.region._ground_height(p.x,p.y),p.y))
		for rev in [0,1]:
			var a: Vector3 = ends[rev]
			var b: Vector3 = ends[1-rev]
			game.player.cancel_path()
			game.debug_teleport(a+Vector3.UP*0.1)
			for i in 10:
				await physics_frame
			var path: PackedVector3Array = game.nav.path(a,b)
			var ticks := 0
			var low := INF
			var high := -INF
			var crossed := false
			var middle: Vector2 = span[0].lerp(span[1],0.5)
			var walked: bool = game.player.move_along(path)
			while game.player.is_path_active() and ticks < 800:
				await physics_frame
				ticks+=1
				var feet: Vector3 = game.player.global_position
				if Vector2(feet.x,feet.z).distance_to(middle)<1.5 and absf(feet.y-span[2][6])<0.35:
					crossed = true
				low = minf(low,game.player.global_position.y)
				high = maxf(high,game.player.global_position.y)
			var pos: Vector3 = game.player.global_position
			print("WET ",a," -> ",b," ticks=",ticks," end=",pos," y=",low,"..",high," points=",path.size())
			if not crossed or not walked or pos.distance_to(b)>0.75 or low<0.015 or high>2.3 or ticks>=800:
				failures+=1
	print("WET_DONE failures=",failures)
	root.get_node("GameAudio").music.stop()
	game.queue_free()
	var until := Time.get_ticks_msec()+250
	while Time.get_ticks_msec()<until:
		await process_frame
		OS.delay_msec(5)
	quit(1 if failures else 0)
