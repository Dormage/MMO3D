extends SceneTree
## Run once per city with -- --offline --temporary-bag --region=town or --region=desert.

func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	var game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	var region: String = root.get_node("RegionState").current_id()
	assert(region in ["town", "desert"])
	var id := 1500 if region == "town" else 1501
	var key := "tobin" if region == "town" else "qadir"
	for frame in 300:
		await physics_frame
		if game.links_ready and game.town_services and game.town_services.bodies.has(id):
			break
	var town = game.town_services
	assert(town.bodies.has(id) and town.labels.has(id))
	var post: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/city_contacts.json"))[region][0]
	var point := Vector3(post.x, post.height, post.z)
	var body: StaticBody3D = town.bodies[id]
	assert(body.global_position.is_equal_approx(point) and is_equal_approx(body.rotation_degrees.y, post.yaw))
	game.debug_teleport(point + Vector3(3, 0, 0))
	for frame in 12:
		await physics_frame
	assert(town.pick(game.camera.unproject_position(point + Vector3.UP)) == id)
	town._open(id)
	assert(town.menu.visible and town.menu.station == id)
	town.menu.cancel()

	# Replace offline defaults with a server layout, then move the same actor.
	town._apply_layout({"region": region, "actors": []})
	await physics_frame
	assert(not town.bodies.has(id))
	var row := {"id": id, "key": key, "pos": [post.x*1000, post.height*1000, post.z*1000],
		"yaw": post.yaw*1000, "approach": [post.x*1000, post.height*1000, post.z*1000+1000]}
	town._apply_layout({"region": region, "actors": [row]})
	body = town.bodies[id]
	var model := body.get_node(key)
	if key == "qadir":
		assert(model.find_child("BowlSmoke", true, false) != null)
	var anim := model.find_child("AnimationPlayer", true, false) as AnimationPlayer
	for frame in 8:
		await process_frame
	# Late joiners start at different local times. Synchronize to the shared
	# movement clock, but don't seek every frame for small clock differences.
	town._sync_city_loops(425.0)
	assert(is_equal_approx(anim.current_animation_position, 4.25))
	town._sync_city_loops(427.0)
	assert(is_equal_approx(anim.current_animation_position, 4.25))
	if key == "qadir":
		var plume = model.find_child("BowlSmoke", true, false).material_override
		assert(is_equal_approx(plume.get_shader_parameter("plume_time"), 4.27))
	var phase := anim.current_animation_position
	var edited := row.duplicate(true)
	edited.pos = row.approach
	edited.yaw = 67000
	town._apply_layout({"region": region, "actors": [edited]})
	assert(town.bodies[id] == body and body.get_node(key) == model)
	assert(body.global_position.is_equal_approx(point + Vector3.BACK) and is_equal_approx(body.rotation_degrees.y, 67.0))
	assert(phase > 0 and anim.is_playing() and anim.current_animation_position == phase)
	# An edit can land between a click and arrival, or during a greeting.
	game.debug_teleport(body.global_position + Vector3.RIGHT)
	await physics_frame
	town.interact(id)
	assert(town.menu.visible)
	var distant := edited.duplicate(true)
	distant.pos[0] -= 5000
	distant.approach[0] -= 5000
	town._apply_layout({"region": region, "actors": [distant]})
	assert(not town.menu.visible)
	town.interact(id)
	assert(town.target == id)
	town._apply_layout({"region": region, "actors": [edited]})
	assert(town.menu.visible and town.menu.station == id and town.target == 0)
	town.menu.cancel()
	print("CITY CONTACT OK ", key, " pick, dialogue, removal, recreation, move, rotation and idle continuity")
	for audio in root.find_children("*", "AudioStreamPlayer", true, false):
		audio.stop()
	unload_current_scene()
	for frame in 70:
		await process_frame
		OS.delay_msec(4)
	quit()
