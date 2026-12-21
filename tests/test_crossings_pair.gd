extends "res://tests/test_city_pair.gd"
## Run with CityFixture PORT pines|sobioor and one --observer.
var frames := []
var previous := 0
var report_at := 0
var counts := {}

func monitor() -> void:
	var before := restored
	var starting := initial.is_empty()
	super.monitor()
	if (starting and not initial.is_empty()) or (not before and restored):
		var actual := {}
		for actor in first.monsters.actors.values():
			actual[actor.species] = actual.get(actor.species,0)+1
		if actual != counts:
			fail("Unexpected species counts "+str(actual))

func trace_motion() -> void:
	if first.peers.size()!=1: return
	var peer_id: int = first.peers.keys()[0]
	for id in [first.self_id,peer_id]:
		var actor = game.player if id==first.self_id else first.peers[id]
		var pos: Vector3 = actor.global_position
		# Compare the two clients at a shared tick, and check the visible
		# local lead separately from the positions at that tick.
		var base: Vector3 = first.motion.playback if id == first.self_id else pos
		print("TRACE ",JSON.stringify([first.clock,id,pos.x,pos.y,pos.z,actor._current_clip,base.x,base.y,base.z]))

func sample() -> void:
	var now := Time.get_ticks_usec()
	if previous:
		frames.append(now-previous)
	previous = now
	if now > report_at and not first.peers.is_empty():
		report_at=now+5000000
		print("AT ",game.player.global_position," ",first.peers.values()[0].global_position," ",first.status.text," ",Engine.get_frames_per_second())

func run() -> void:
	var city:String = root.get_node("RegionState").current_id()
	counts = {"prismarch":1,"azure_dragon":1,"eclipse_seraph":1} if city=="pines" else {
		"vorrakh":1,"khepra":8,"siltmaw":8,"cindermaw":4,"pyre_herald":4,"slagback":6}
	for count in counts.values():
		expected += count
	game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	await create_timer(.8).timeout
	first = game.player.network
	physics_frame.connect(monitor)
	if not await login(first,city+str(int("--observer" in OS.get_cmdline_user_args()))):
		return fail("Login")
	for i in 2400:
		await physics_frame
		if first.peers.size()==1 and not initial.is_empty(): break
	if initial.is_empty() or first.peers.size()!=1: return fail("Missing roster or peer")
	await create_timer(2).timeout
	print("VIEW ",root.size," ",root.scaling_3d_scale)
	process_frame.connect(sample)
	if "--trace-motion" in OS.get_cmdline_user_args(): physics_frame.connect(trace_motion)
	var spans := []
	if city=="pines":
		for s in preload("res://scripts/island_crossings.gd").SPANS:
			spans.append([s[0]-s[1]*1.3,s[0]+s[1]*(s[2]+1.3)])
	else:
		for z in [-76,0,76]:
			var x := -87+7*sin(z*.069)+3*sin(z*.149)
			spans.append([Vector3(x-10,0,z),Vector3(x+10,0,z)])
	for pair in spans:
		for goal in [pair[0],pair[1],pair[0]]:
			if not await walk(goal):
				return fail("Failed at "+str(goal)+" from "+str(game.player.global_position)+" "+first.status.text)
	process_frame.disconnect(sample)
	if physics_frame.is_connected(trace_motion): physics_frame.disconnect(trace_motion)
	if DisplayServer.get_name() != "headless" and not frames.is_empty():
		frames.sort()
		print("FPS ",1e6*frames.size()/frames.reduce(func(a,b):return a+b)," p95 ms ",frames[int(frames.size()*.95)]/1000.)
	for i in 6600:
		if restored: break
		await physics_frame
	if not restored: return fail("Missing respawns")
	print("PASS ",city)
	first.socket.close()
	unload_current_scene()
	await create_timer(.5).timeout
	quit()
