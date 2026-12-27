extends SceneTree
## godot --headless --path . --script tests/test_ambient_life.gd
const Life := preload("res://scripts/ambient_life.gd")
var failures := 0

func _initialize() -> void:
	_run.call_deferred()

func _check(condition: bool, message: String) -> void:
	if not condition:
		push_error(message)
		failures += 1

func _run() -> void:
	var controls := root.get_node("Controls")
	var player := Node3D.new()
	var peer := CharacterBody3D.new()
	root.add_child(player)
	root.add_child(peer)
	var visitors := {23:peer}
	var registry: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/regions.json"))
	var total := 0
	for entry in registry.regions:
		if entry.get("review",false):
			continue
		var life := Life.new()
		life.setup(entry.id,player,visitors)
		root.add_child(life)
		life.set_process(false)
		_check(not life.sites.is_empty(),entry.id+" empty map")
		_check(life.find_children("*","CollisionObject3D",true,false).is_empty(),"Unexpected collision")
		controls.quality = 2
		controls.options.particles = true
		var seen := {}
		for site in life.sites:
			total += 1
			_check(site.home.is_finite(),entry.id+" bad height")
			if seen.has(site.kind):
				continue
			seen[site.kind] = true
			var label := "%s %s" % [entry.id,site.kind]
			var batch: MultiMesh = life.batches[site.kind]
			peer.hide()
			peer.position = site.home + site.axis
			player.position = site.home + site.axis*9.
			life._process(.3)
			_check(site.alert == 0.,label+" hidden peer disturbed wildlife")
			_check(batch.visible_instance_count > 0 and life.air.visible_instance_count > 0,label+" missing visuals")
			peer.show()
			life._process(.15)
			_check(site.alert > 0. and site.away.dot(site.axis)<0.,label+" visible peer reaction")
			peer.hide()
			for i in 32:
				life._process(.25)
			_check(site.alert == 0.,label+" did not settle")
			player.position = site.home-site.axis
			for i in 15:
				life._process(.1)
			_check(site.alert == 1. and site.away.dot(site.axis)>0.,label+" local reaction")
			var pose := life._pose(site,0,batch,0)
			_check(pose.is_finite(),label+" invalid pose")
			if site.kind in Life.RUNNER:
				_check((pose.origin-site.home).dot(site.axis)>2.8,label+" did not flee")
			else:
				_check(pose.origin.y-site.home.y>1.6,label+" did not lift")
			player.position = Vector3(1000,0,1000)
			life._process(.3)
			_check(batch.visible_instance_count == 0 and life.air.visible_instance_count == 0,label+" distance culling")
		player.position = life.sites.front().home
		controls.quality = 1
		controls.options.particles = false
		life._process(.3)
		_check(life.air.visible_instance_count == 0 and not life.nearby.is_empty(),entry.id+" particles toggle")
		print("AMBIENT ",entry.id," sites=",life.sites.size()," species=",seen.keys())
		life.free()
	player.free()
	peer.free()
	print("AMBIENT sites=",total," failures=",failures)
	quit(1 if failures else 0)
