extends Node3D
## Direct-click road portal network.  Unlike the debug teleporters there is no
## destination menu: clicking a road portal travels along its single link.

const DATA_PATH := "res://data/road_portals.json"
const PORTAL_SCENE := preload("res://scenes/road_portal.tscn")
const Goods := preload("res://scripts/town_goods.gd")

var game: Node
var client: Node
var portals: Array = []
var pending: Node3D
var loaded := false


func setup(controller: Node, inventory_client: Node) -> void:
	game = controller
	client = inventory_client
	set_process(true)
	_load_portals()


func _load_portals() -> void:
	if loaded:
		return
	loaded = true
	if not FileAccess.file_exists(DATA_PATH):
		push_error("road_portals: missing %s" % DATA_PATH)
		return
	var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(DATA_PATH))
	if not (data is Dictionary) or not data.has("portals") or not data.has("links"):
		push_error("road_portals: invalid data")
		return
	var scale := float(data.get("scale", 0.4))
	var table: Dictionary = data["portals"]
	var region := RegionState.current_id()
	for link in data["links"]:
		if not (link is Dictionary):
			continue
		for key in ["a", "b"]:
			var id := String(link.get(key, ""))
			if id.is_empty() or not table.has(id):
				continue
			var portal_data: Dictionary = table[id]
			if String(portal_data.get("region", "")) != region:
				continue
			if bool(portal_data.get("future", false)):
				continue
			var other_key := "b" if key == "a" else "a"
			var other_id := String(link.get(other_key, ""))
			if other_id.is_empty() or not table.has(other_id):
				continue
			var other: Dictionary = table[other_id]
			_spawn(id, portal_data, other, String(link.get("id", "")), scale, region)


func _spawn(id: String, portal_data: Dictionary, other: Dictionary, link_id: String,
		scale: float, current_region: String) -> void:
	var p: Array = portal_data.get("position", [])
	var a: Array = portal_data.get("approach", [])
	if p.size() != 3 or a.size() != 3:
		push_warning("road_portals: %s has no usable position/approach" % id)
		return
	var site := Vector3(float(p[0]), float(p[1]), float(p[2]))
	var approach := Vector3(float(a[0]), float(a[1]), float(a[2]))
	var target_approach: Array = other.get("approach", [])
	var arrival := Vector3(float(target_approach[0]), float(target_approach[1]), float(target_approach[2])) if target_approach.size() == 3 else Vector3.INF
	var to_region := String(other.get("region", ""))
	var index := RegionState.index_of(to_region)
	var to_name := String(RegionState.regions[index].get("name", to_region)) if index >= 0 else to_region
	var portal := PORTAL_SCENE.instantiate()
	portal.portal_scale = scale
	portal.name = "RoadPortal_" + id
	add_child(portal)
	portal.global_position = site
	# Keep east and west gateways visible from the fixed southern camera.
	var facing := Vector3(approach.x - site.x, 0, approach.z - site.z).normalized()
	if absf(facing.x) > .95:
		facing.z = .58
	portal.look_at(site + facing, Vector3.UP)
	portal.configure(id, link_id, to_region, to_name, site, approach, arrival)
	portals.append(portal)
	print("ROAD_PORTAL id=%s region=%s target=%s site=(%.2f,%.2f,%.2f)" % [
		id, current_region, to_region, site.x, site.y, site.z])


func _pick(screen: Vector2) -> Node3D:
	if game == null or game.player == null or game.camera == null:
		return null
	var from: Vector3 = game.camera.project_ray_origin(screen)
	var to: Vector3 = from + game.camera.project_ray_normal(screen) * 160.0
	var ray := PhysicsRayQueryParameters3D.create(from, to, 16)
	ray.exclude = [game.player.get_rid()]
	var hit: Dictionary = game.pick_world(ray)
	if not hit.has("collider"):
		return null
	var body := hit["collider"] as StaticBody3D
	if body != null and body.has_meta("road_portal"):
		return body.get_meta("road_portal") as Node3D
	return null


func handle(event: InputEvent) -> bool:
	if not (event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_LEFT):
		return false
	if game == null or game.player == null or game.player.defeated:
		return false
	if not event is InputEventMouseButton:
		return false
	if game.equipment_panel != null and game.equipment_panel.covers(event.position):
		return false
	if get_tree().has_group("rpg_modal"):
		return false
	if game.player.network != null and game.player.network.get("chat") != null \
			and game.player.network.chat.covers(event.position):
		return false
	var portal := _pick(event.position)
	if portal == null:
		return false
	_activate(portal)
	return true


func _activate(portal: Node3D) -> void:
	if _near(portal):
		_go(portal)
		return
	# A click from range walks to the portal; once there the same click travels.
	pending = portal
	if game.player.move_to(portal.site):
		game.preview_interaction(portal.site, portal.body)


func _process(_delta: float) -> void:
	if pending == null:
		return
	if not is_instance_valid(pending):
		pending = null
		return
	if game == null or game.player == null or game.player.defeated:
		pending = null
		return
	if _near(pending):
		var portal := pending
		pending = null
		_go(portal)
	elif not game.player.is_path_active():
		pending = null


func _near(portal: Node3D) -> bool:
	return game.player.global_position.distance_to(portal.site) <= Goods.REACH


func _go(portal: Node3D) -> void:
	if game.town_services == null:
		return
	game.town_services.road_travel(portal.target, portal.arrival)
