extends SceneTree
## Offline dashboard viewport. Only the editor supplies populations and camera poses.
const Camp = preload("res://scripts/smuggler_camp.gd")
var folder := OS.get_environment("MMO_PREVIEW_DIR")
var game
var stream
var gathering
var cast
var villagers: Dictionary
var props := {}
var last := ""
var focus := Vector3.ZERO
var angle := 0.0
var pitch := 45.0
var distance := 14.0
var revision := 0
var dirty := 0
var activity_points: Array[Vector3] = []
var activity_refresh := 0.
var previous := Vector2.ZERO
var orbiting := false
var poll := 0.0

func _initialize() -> void:
	_start.call_deferred()

func _start() -> void:
	if folder.is_empty():
		quit(1)
		return
	Engine.max_fps = 30
	root.title = "World draft   ·   Drag to orbit   /   Wheel to zoom   /   WASD to move"
	game = load("res://game.tscn").instantiate()
	game.set_meta("world_preview",true)
	game.get_node("Player").process_mode = Node.PROCESS_MODE_DISABLED
	game.get_node("Player").hide()
	root.add_child(game)
	current_scene = game
	while not game.links_ready:
		await physics_frame
	cast = load("res://scripts/townsfolk.gd")
	villagers = JSON.parse_string(FileAccess.get_file_as_string(cast.ROSTER))
	gathering = load("res://scripts/gathering.gd").new()
	gathering.set_meta("world_preview",true)
	game.add_child(gathering)
	gathering.set_physics_process(false)
	stream = load("res://scripts/monster_stream.gd").new()
	stream.hidden = false
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	root.window_input.connect(_input_event)
	root.size_changed.connect(_pose)

func _point(p: Dictionary) -> Vector3:
	return Vector3(p.x,p.height,p.z)

func _apply(draft: Dictionary) -> void:
	revision = int(draft.get("revision",0))
	activity_points.clear()
	var entries := {}
	var keep := {}
	var region = root.get_node("RegionState").current_id()
	for site in draft.sites:
		var key: String = site.key
		var point := _point(site.point)
		var id := int(site.index)+1
		if site.layer=="layout":
			if stream.actors.has(id) and stream.frames[0].entries[id].species!=key:
				stream.actors[id].queue_free()
				stream.actors.erase(id)
			entries[id] = {"species":key,"target":0,"point":point}
			continue
		var tag := "%s/%s/%d" % [site.layer,key,id]
		keep[tag] = true
		if site.layer=="resources" and key in ["ore","wood"]:
			if not props.has(tag):
				gathering._spawn(id,key,id-1,10,[point.x*1000,point.y*1000,point.z*1000])
				props[tag] = gathering.active[id]
			props[tag].model.position = point
			props[tag].ring.position = point+Vector3.UP*.105
		elif site.layer=="npcs":
			var service := int(key.trim_prefix("service_")) if key.begins_with("service_") else 0
			var dealer: bool = region=="ruins2" and service==101
			if dealer:
				key = "marra"
			var person: Dictionary = villagers.get(key,{})
			var crew: bool = dealer or person.get("ambient",false) or person.get("ambient_region","")==region
			if person.has("activity"):
				activity_points.append(point + Vector3.UP)
			if crew and region=="ruins2":
				point.y += Camp.floor_offset(point)
			if not props.has(tag):
				if villagers.has(key):
					props[tag] = Camp.model(key) if crew else cast.create(key)
					game.map.add_child(props[tag])
				elif service>=101 and service<=118 and service!=108:
					props[tag] = load("res://scripts/town_furniture.gd").new().build(game.map,service)
				else:
					continue
			props[tag].global_position = point
			props[tag].rotation_degrees = Vector3(0,site.yaw,0)
	for tag in props.keys():
		if not keep.has(tag):
			var item = props[tag]
			if item is Dictionary:
				item.model.queue_free()
				item.ring.queue_free()
				if is_same(gathering.active.get(item.id),item):
					gathering.active.erase(item.id)
			else:
				item.queue_free()
			props.erase(tag)
	stream.frames.clear()
	stream.frames.append({"tick":0,"entries":entries})
	focus = _point(draft.focus)+Vector3.UP
	angle = draft.angle
	pitch = draft.pitch
	distance = draft.distance
	_pose()

func _pose() -> void:
	var arm := Vector3.BACK.rotated(Vector3.RIGHT,-deg_to_rad(pitch)).rotated(Vector3.UP,deg_to_rad(angle))
	game.player.global_position = focus-Vector3.UP
	game.camera.global_position = focus+arm*distance
	game.camera.look_at(focus)
	dirty = 5

func _input_event(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.pressed and event.button_index in [MOUSE_BUTTON_WHEEL_UP,MOUSE_BUTTON_WHEEL_DOWN]:
		distance = clampf(distance*(.88 if event.button_index==MOUSE_BUTTON_WHEEL_UP else 1.14),3,90)
		_pose()

func _process(delta: float) -> bool:
	if not stream:
		return false
	poll -= delta
	if poll<=0:
		poll = .3
		if not FileAccess.file_exists(folder+"/draft.json"):
			return true
		var raw := FileAccess.get_file_as_string(folder+"/draft.json")
		if raw!=last:
			last = raw
			_apply(JSON.parse_string(raw))
	if not stream.frames.is_empty():
		stream.render(game,5.,delta)
	var mouse := root.get_mouse_position()
	if root.has_focus():
		if orbiting and Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT) and previous!=mouse:
			angle -= (mouse.x-previous.x)*.35
			pitch = clampf(pitch+(mouse.y-previous.y)*.3,10,89)
			_pose()
		var move := Vector3(int(Input.is_key_pressed(KEY_D))-int(Input.is_key_pressed(KEY_A)),0,int(Input.is_key_pressed(KEY_S))-int(Input.is_key_pressed(KEY_W)))
		if move.length_squared()>0:
			focus += move.normalized().rotated(Vector3.UP,deg_to_rad(angle))*distance*delta*.65
			_pose()
	orbiting = root.has_focus() and Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT)
	previous = mouse
	# The dashboard polls for changed JPEGs. Only refresh idle views when
	# inspecting a nearby activity, leaving other camera views static.
	activity_refresh -= delta
	if dirty == 0 and activity_refresh <= 0 and DisplayServer.get_name()!="headless":
		activity_refresh = .55
		for point in activity_points:
			if focus.distance_squared_to(point) < 36. and game.camera.is_position_in_frustum(point):
				dirty = 1
				break
	if dirty>0:
		dirty -= 1
		if dirty==0 and DisplayServer.get_name()=="headless":
			print("PREVIEW_READY monsters=",stream.actors.size()," props=",props.size()," visible=",get_nodes_in_group("population").filter(func(n): return n.visible).size())
		if dirty==0 and DisplayServer.get_name()!="headless":
			activity_refresh = .55
			var image := root.get_texture().get_image()
			if image.get_width()>1200:
				image.resize(1200,roundi(1200.*image.get_height()/image.get_width()))
			if image.save_jpg(folder+"/temp.jpg",.91)==OK:
				DirAccess.rename_absolute(folder+"/temp.jpg",folder+"/frame%d.jpg" % revision)
	return false
