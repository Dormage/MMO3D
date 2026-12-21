extends "res://tests/test_online_boss.gd"

var folder := ""
var observer := false
var previous_tick := -1

func trace() -> void:
	if first.peers.size()!=1 or first.frames.is_empty(): return
	var snapshot: Dictionary = first.frames.back()
	if snapshot.tick!=previous_tick:
		previous_tick=snapshot.tick
		for id in snapshot.points:
			var p:Vector3=snapshot.points[id]
			print("POS %d %d %d %d %d" % [previous_tick,id,roundi(p.x*1000),roundi(p.y*1000),roundi(p.z*1000)])
	for id in [first.self_id,first.peers.keys()[0]]:
		var actor=game.player if id==first.self_id else first.peers[id]
		var pos: Vector3 = actor.global_position
		# Compare the two clients at a shared tick, and check the visible
		# local lead separately from the positions at that tick.
		var base: Vector3 = first.motion.playback if id == first.self_id else pos
		print("TRACE ",JSON.stringify([first.clock,id,pos.x,pos.y,pos.z,actor._current_clip,base.x,base.y,base.z]))

func wait_pair(goal:Vector3) -> bool:
	for i in 2700:
		await physics_frame
		if first.peers.size()!=1: return false
		if game.player.global_position.distance_to(goal)<.08 and first.peers.values()[0].global_position.distance_to(goal)<.08:
			return true
	return false

func run() -> void:
	var city:String=root.get_node("RegionState").current_id()
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--folder="): folder=arg.trim_prefix("--folder=")
	observer="--observer" in OS.get_cmdline_user_args()
	game=load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene=game
	await create_timer(.8).timeout
	first=game.player.network
	if not await login(first,city+str(int(observer))): return fail("Login "+city)
	for i in 1800:
		if first.peers.size()==1: break
		await physics_frame
	if first.peers.size()!=1: return fail("Peer missing")
	await create_timer(.5).timeout
	for line in FileAccess.get_file_as_string(folder+"/legs").split("\n",false):
		var fields=line.split(" ")
		var points: Array[Vector3]=[]
		for field in [fields[1],fields[-1]]:
			var xyz=field.split(",")
			points.append(Vector3(float(xyz[0]),float(xyz[1]),float(xyz[2]))*.001)
		if not observer:
			var file=FileAccess.open(folder+"/next",FileAccess.WRITE)
			file.store_string(fields[1])
			file.close()
			DirAccess.rename_absolute(folder+"/next",folder+"/stage")
		if not await wait_pair(points[0]): return fail("Staging "+fields[0]+" "+str(game.player.global_position))
		await create_timer(.3).timeout
		physics_frame.connect(trace)
		for index in [1,0]:
			print("GO ",fields[0]," ",points[index])
			if not game.player.move_to(points[index]) or not await wait_pair(points[index]):
				return fail("Stuck "+fields[0]+" "+str(game.player.global_position)+" "+first.status.text)
			print("BOTH ",fields[0]," ",index)
			await create_timer(.25).timeout
		physics_frame.disconnect(trace)
		var marker=folder+"/"+fields[0]
		FileAccess.open(marker+str(int(observer)),FileAccess.WRITE).close()
		for i in 600:
			if FileAccess.file_exists(marker+str(int(not observer))): break
			await physics_frame
		if not FileAccess.file_exists(marker+str(int(not observer))): return fail("Pair barrier")
	print("PASS ",city)
	await create_timer(.5).timeout
	first.socket.close()
	unload_current_scene()
	await create_timer(.3).timeout
	quit()
