extends SceneTree
## --headless --fixed-fps 60 --script tests/test_lantern_deep.gd -- --region=cave2 --temporary-bag
const ROOMS := [Vector2(0,-115), Vector2(-115,0), Vector2(-98,-93), Vector2(-54,-88),
	Vector2(-5,-73), Vector2(48,-98), Vector2(99,-90), Vector2(-85,-47), Vector2(-38,-39),
	Vector2(37,-44), Vector2(87,-35), Vector2(-61,4), Vector2(0,0), Vector2(51,7),
	Vector2(103,9), Vector2(-99,49), Vector2(-43,53), Vector2(12,48), Vector2(76,52),
	Vector2(-87,96), Vector2(-16,98), Vector2(42,94), Vector2(99,103)]
var registry: Node

func _initialize() -> void:
	run.call_deferred()

func ready_in(region: String) -> bool:
	for i in 3600:
		await physics_frame
		if current_scene and current_scene._region_switch_ready() and registry.current_id() == region and current_scene.town_services and current_scene.town_services.road_portals:
			return true
	push_error("Not ready in " + region)
	return false

func travel(destination: String) -> bool:
	var roads = current_scene.town_services.road_portals
	for portal in roads.portals:
		if portal.target != destination: continue
		var surface := portal.get_node("Visual/surface") as MeshInstance3D
		var center := (surface.global_transform * surface.get_aabb()).get_center()
		if center.distance_to(portal.body.get_child(0).global_position) > .5:
			push_error("Misaligned portal to " + destination)
			return false
		var arrival: Vector3 = portal.arrival
		current_scene.debug_teleport(portal.approach + Vector3.UP*.1)
		for j in 8: await physics_frame
		roads._activate(portal)
		if not await ready_in(destination): return false
		var gap: float = current_scene.player.global_position.distance_to(arrival)
		print("DEEP arrival ",destination," gap ",gap)
		return gap < 1.
	return false

func run() -> void:
	registry = root.get_node("RegionState")
	if not OS.get_cmdline_user_args().has("--temporary-bag"):
		quit(1)
		return
	var game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	if not await ready_in("cave2"):
		quit(1)
		return
	var failed := 0
	for a in ROOMS:
		var start := Vector3(a.x,0,a.y)
		for b in ROOMS:
			if a == b: continue
			var goal := Vector3(b.x,0,b.y)
			var path: PackedVector3Array = game.nav.path(game.nav.closest(start),game.nav.closest(goal))
			if path.size()<2 or path[-1].distance_to(goal)>1. or path[0].distance_to(start)>1.:
				push_error("Missing path %s to %s" % [a,b])
				failed += 1
	print("DEEP paths ",ROOMS.size()*(ROOMS.size()-1)," failures ",failed)
	for dest in ["wetlands","cave2","graveyard","cave2"]:
		if not await travel(dest):
			push_error("Could not reach "+dest)
			failed += 1
			break
	print("DEEP failures ",failed)
	quit(int(failed>0))
