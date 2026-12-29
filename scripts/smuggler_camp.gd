extends Node3D
## Decorative posts use the same IDs and transforms as the world editor.
## They have no collision shapes, service labels or interaction targets.
const Cast = preload("res://scripts/townsfolk.gd")
const TOWN_POSTS := "res://data/greenmarch_posts.json"
const BAZAAR_POSTS := "res://data/bazaar_posts.json"
const POSTS := "res://data/black_market_posts.json"
# Deformed player Idle measures 2.316 m from sole to crown. These rigs use
# a 1.76 m nominal height and a 1.771 m bare head. Ignore weapons and hats.
const BODY_HEIGHT := 2.316
const RIG_HEIGHT := BODY_HEIGHT * 1.76 / 1.771
static var roster := {}
var crew := {}
var turn := 0
var next := 1.0

static func model(key: String) -> Node3D:
	if roster.is_empty():
		roster = JSON.parse_string(FileAccess.get_file_as_string(Cast.ROSTER))
	var actor := Cast.create(key)
	actor.scale = Vector3.ONE * (RIG_HEIGHT / float(roster[key].height))
	return actor

# Market_Platform_GT has three chamfered steps over the navigation floor.
# Move the artwork alone so interaction range still uses the server point.
static func floor_offset(point: Vector3) -> float:
	var p := Vector2(point.x-4.,point.z+27.1).abs()
	for step in [Vector3(5.35,3.90,3.05),Vector3(5.68,4.23,2.85),Vector3(6.,4.55,2.65)]:
		if p.x <= step.x and p.y <= step.y and p.x+p.y <= step.x+step.y-.53:
			return maxf(0.,step.z-point.y) if point.y >= 2.4 else 0.
	return 0.

func populate(source: String = POSTS) -> void:
	var posts: Array = JSON.parse_string(FileAccess.get_file_as_string(source))
	for row in posts:
		place(int(row.id),row.key,Vector3(row.x,row.height,row.z),row.yaw)

func place(id: int, key: String, point: Vector3, yaw: float) -> void:
	var actor: Node3D = crew.get(id)
	if actor and actor.get_meta("person") != key:
		actor.queue_free()
		actor = null
	if not actor:
		actor = model(key)
		actor.name = "%s_%d" % [key,id]
		actor.set_meta("person",key)
		add_child(actor)
		if roster[key].has("greenmarch"):
			actor.add_to_group("greenmarch_crowd")
		elif roster[key].has("ashkari"):
			actor.add_to_group("bazaar_crowd")
		else:
			actor.add_to_group("smugglers")
		var anim := actor.find_child("AnimationPlayer",true,false) as AnimationPlayer
		if not roster[key].has("activity"):
			anim.seek(fmod(id*1.618,anim.current_animation_length),true)
		for part in actor.find_children("*","MeshInstance3D",true,false):
			part.visibility_range_end = 48
		crew[id] = actor
	actor.global_position = point
	if get_node("/root/RegionState").current_id() == "ruins2":
		actor.position.y += floor_offset(point)
	actor.rotation_degrees = Vector3(0,yaw,0)

func retain(keep: Dictionary) -> void:
	for id in crew.keys():
		if not keep.has(id):
			crew[id].queue_free()
			crew.erase(id)
	set_process(not crew.is_empty())

func _process(delta: float) -> void:
	next -= delta
	if next > 0 or crew.is_empty(): return
	next = 2.3
	turn = (turn+1)%crew.size()
	var actor: Node3D = crew.values()[turn]
	var key: String = actor.get_meta("person")
	var camera := get_viewport().get_camera_3d()
	if roster[key].has("activity") or key == "ninekeys_guard": return
	if camera and camera.global_position.distance_to(actor.global_position)<42:
		Cast.gesture(actor,"Wave" if key in ["kest","roan"] else "Talk")
