extends Node3D
## Direct-click road portal network.  Unlike the debug teleporters there is no
## destination menu: clicking a road portal travels along its single link.

const DATA_PATH := "res://data/road_portals.json"
const PORTAL_SCENE := preload("res://scenes/road_portal.tscn")
const SCALE := .4
const Goods := preload("res://scripts/town_goods.gd")

var game: Node
var client: Node
var portals: Array = []
var pending: Node3D
var shown: Dictionary = {}


func setup(controller: Node, inventory_client: Node) -> void:
	game = controller
	client = inventory_client
	set_process(true)
	_show(layout(game))


## The teleports by id: the server's when it sent them, else the packed ones.
static func layout(controller: Node) -> Dictionary:
	var net: Node = controller.player.network if controller and controller.player else null
	if net and not net.teleports.is_empty():
		return net.teleports
	return _packed()


static func _packed() -> Dictionary:
	if not FileAccess.file_exists(DATA_PATH):
		push_error("road_portals: missing %s" % DATA_PATH)
		return {}
	var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(DATA_PATH))
	if not (data is Dictionary) or not data.has("portals") or not data.has("links"):
		push_error("road_portals: invalid data")
		return {}
	var table := {}
	for link in data.links:
		for ends in [[link.a,link.b],[link.b,link.a]]:
			var gate: Dictionary = data.portals.get(ends[0],{})
			if not gate.is_empty() and not gate.get("future",false) and data.portals.has(ends[1]):
				table[ends[0]] = gate.merged({"partner":ends[1]})
	return table


func _show(table: Dictionary) -> void:
	if is_same(table,shown):
		return
	shown = table
	pending = null
	for portal in portals:
		portal.queue_free()
	portals.clear()
	var region := RegionState.current_id()
	for id in table:
		if table[id].region == region and table.has(table[id].partner):
			_spawn(id,table[id],table[table[id].partner],region)


func _spawn(id: String, gate: Dictionary, other: Dictionary, current_region: String) -> void:
	var site := _metres(gate.position)
	var approach := _metres(gate.approach)
	var to_region: String = other.region
	var index := RegionState.index_of(to_region)
	var to_name := String(RegionState.regions[index].get("name", to_region)) if index >= 0 else to_region
	var portal := PORTAL_SCENE.instantiate()
	portal.portal_scale = SCALE
	portal.name = "RoadPortal_" + id
	add_child(portal)
	portal.global_position = site
	# Keep east and west gateways visible from the fixed southern camera.
	var facing := Vector3(approach.x - site.x, 0, approach.z - site.z).normalized()
	if facing.is_zero_approx():
		facing = Vector3.BACK
	if absf(facing.x) > .95:
		facing.z = .58
	portal.look_at(site + facing, Vector3.UP)
	portal.configure(id, gate.link, to_region, to_name, site, approach, _metres(other.approach))
	portals.append(portal)
	print("ROAD_PORTAL id=%s region=%s target=%s site=(%.2f,%.2f,%.2f)" % [
		id, current_region, to_region, site.x, site.y, site.z])


static func _metres(at: Array) -> Vector3:
	return Vector3(at[0],at[1],at[2])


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
	if game and game.player and game.player.network and not game.player.network.teleports.is_empty():
		_show(game.player.network.teleports)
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
