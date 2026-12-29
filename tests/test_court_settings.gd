extends SceneTree
## The arena's three settings: fair choice, untouched model, jars off the walkable floor, town light restored.
## --headless --script tests/test_court_settings.gd -- --temporary-bag
const Setting := preload("res://scripts/court_setting.gd")
## This offline game has no combat replay to clear on entry
class Court extends "res://scripts/arena.gd":
	func _reset_views() -> void: pass
var failures := 0
func _initialize() -> void: run.call_deferred()
func check(ok: bool, label: String) -> void:
	if not ok:
		push_error(label)
		failures += 1

func open_floor() -> Dictionary:
	var file := FileAccess.open("res://backend_v2/maps/arena.nav",FileAccess.READ)
	file.big_endian = true
	file.seek(4)
	file.seek(8+file.get_32()+20)
	var count := file.get_32()
	var tiles := {}
	for i in count:
		var x := file.get_32()
		var z := file.get_32()
		tiles[Vector2i(x-(1<<32) if x>=1<<31 else x,z-(1<<32) if z>=1<<31 else z)] = true
		file.seek(file.get_position()+20)
	return tiles

func run() -> void:
	var counts := [0,0,0]
	for i in 3000:
		var data := {"start":10000+i*37,"end":0,"a":5+i%7,"b":12,"watch":false}
		var picked := Setting.choose(data)
		data.watch = true
		check(Setting.choose(data)==picked,"Spectators see another setting")
		counts[picked] += 1
	check(counts.min()>850,"Uneven settings "+str(counts))
	# The same two players must not keep landing in one setting, whatever their numbers are
	for pair in [[1,2],[3,6],[41,42],[900,17]]:
		for pace in [1,3,300,3000]:
			var turns := [0,0,0]
			for i in 300:
				turns[Setting.choose({"start":7000+i*pace,"a":pair[0],"b":pair[1]})] += 1
			check(turns.min()>65,"Pair %s every %d ticks %s" % [pair,pace,turns])
	var tiles := open_floor()
	check(tiles.size()>5000 and tiles.has(Vector2i(0,0)) and not tiles.has(Vector2i(49,49)),"Floor map %d" % tiles.size())
	for place in Setting.new().jar_places():
		var pos: Vector3 = place[0]
		for i in 16:
			var rim: Vector2 = Vector2(pos.x,pos.z)+Vector2.from_angle(i*TAU/16)*place[1]
			check(not tiles.has(Vector2i(floori(rim.x*2),floori(rim.y*2))),"Jar on walkable floor "+str(pos))
	var game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	for i in 60: await physics_frame
	var net = load("res://scripts/movement_client.gd").new()
	net.process_mode = Node.PROCESS_MODE_DISABLED
	game.add_child(net)
	var arena := Court.new()
	arena.net = net
	game.add_child(arena)
	arena.set_process(false)
	var sun = root.find_child("SkySun",true,false)
	var air = game.get_world_3d().environment
	var light := func(): return [sun.light_energy,sun.light_color,air.ambient_light_color,air.ambient_light_energy]
	var before = light.call()
	var plain = arena.COURT.instantiate()
	var shapes = plain.find_children("*","MeshInstance3D",true,false).map(func(n): return n.mesh)
	var seen := {}
	for start in 40:
		var data := {"title":"","start":start,"end":0,"watch":false,"a":1,"b":2}
		if seen.has(Setting.choose(data)): continue
		arena._enter(data)
		seen[arena.setting] = true
		check(light.call()!=before,"Setting does not light the court")
		var now = arena.court.find_children("*","MeshInstance3D",true,false).map(func(n): return n.mesh)
		check(shapes.all(func(m): return m in now),"Setting changed the model")
		check(arena.court.find_children("*","CollisionObject3D",true,false).is_empty(),"Setting blocks movement")
		arena._return()
		check(light.call()==before,"Town light not restored after setting %d" % arena.setting)
		await process_frame
	check(seen.size()==3,"Settings seen "+str(seen))
	plain.free()
	print("COURT SETTINGS ","PASS" if failures==0 else "FAIL %d" % failures," ",counts)
	quit(failures)
