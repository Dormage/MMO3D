extends "res://tests/test_online_boss.gd"
## Two clients per region, launched by server/test_cities.sh.
var initial := []
var cleared := false
var restored := false
var expected := 0

func monitor() -> void:
	if not first or not first.self_id or restored:
		return
	var mobs: Dictionary = first.monsters.actors
	if mobs.size()==expected and (initial.is_empty() or cleared):
		var roster := []
		for id in mobs:
			if id in initial:
				return fail("Reused monster ID")
			roster.append(str(id)+"="+mobs[id].species)
		roster.sort()
		print("ROSTER ",roster)
		initial = mobs.keys()
		restored = cleared
	elif mobs.is_empty() and not initial.is_empty():
		cleared = true

func walk(goal: Vector3) -> bool:
	print("GO ",goal)
	if not game.player.move_to(goal):
		return false
	var until := Time.get_ticks_msec()+90000
	while Time.get_ticks_msec()<until:
		await physics_frame
		if first.peers.size()!=1:
			return false
		var peer: Node3D = first.peers.values()[0]
		if flat(game.player.global_position,goal)<.45 and flat(peer.global_position,goal)<.45:
			print("BOTH ",game.player.global_position," ",peer.global_position)
			await create_timer(.5).timeout
			return true
	return false

func flat(a: Vector3,b: Vector3) -> float:
	return Vector2(a.x-b.x,a.z-b.z).length()

func run() -> void:
	var city := "ruins2" if "--second" in OS.get_cmdline_user_args() else "town"
	expected = 47 if city=="ruins2" else 13
	root.get_node("RegionState").select_by_id(city)
	game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	await create_timer(.8).timeout
	first = game.player.network
	physics_frame.connect(monitor)
	if not await login(first,city+str(int("--observer" in OS.get_cmdline_user_args()))):
		return fail("Login")
	var town = game.town_services
	for i in 2400:
		await physics_frame
		if first.peers.size()==1 and not initial.is_empty() and town.approaches.has(1000):
			break
	print("JOIN ",city," ",town.approaches.size()," NPCs")
	var stops := [1000,[-57.25,.25],[-46.25,-.25],[56.75,.25],[45.75,-.25],1002]
	if city=="ruins2":
		stops = [1100,101,[3.75,36.25],[3.75,15.75],[-75.75,-28.25],[-55.25,-26.75],
			[83.75,-19.75],[63.75,-19.75],[3.75,-87.75],[3.75,-67.25],[-61.25,-80.25]]
	for stop in stops:
		var goal: Vector3 = town.approaches[stop] if stop is int else Vector3(stop[0],0,stop[1])
		if not await walk(goal):
			return fail("Failed at "+str(goal)+" from "+str(game.player.global_position)+" "+first.status.text)
		if stop is int:
			if not town._near(stop):
				return fail("NPC out of range")
			town._open(stop)
			await process_frame
			if not town.menu.visible:
				return fail("No dialogue "+str(stop))
			print("TALK ",stop," ",town.menu.heading.text)
			town.menu.cancel()
	for i in 7200:
		if restored:
			break
		await physics_frame
	if not restored:
		return fail("Respawn missing")
	print("PASS ",city)
	first.socket.close()
	unload_current_scene()
	await create_timer(.4).timeout
	quit()
