extends SceneTree
## Clicks pass through walls, roofs and wall tops to the ground behind them.
## godot --headless --script tests/test_click_through.gd -- --region=ruins2 --temporary-bag
const SPOT := Vector3(-.25,2.4,12.25) # inside the south gate of Tollhaven

func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	root.size = Vector2i(1600,900)
	root.content_scale_size = root.size
	var game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	for i in 90:
		await physics_frame
	game.debug_teleport(SPOT)
	for i in 60:
		await physics_frame
	var walls := 0
	var through := 0
	var wrong := 0
	for sy in range(10,900,25):
		for sx in range(10,1600,25):
			var screen := Vector2(sx,sy)
			var from: Vector3 = game.camera.project_ray_origin(screen)
			var ray := PhysicsRayQueryParameters3D.create(from,from+game.camera.project_ray_normal(screen)*800.,3)
			ray.exclude = [game.player.get_rid()]
			var raw: Dictionary = game.pick_world(ray)
			var hit: Dictionary = game.pick_ground(screen)
			if raw.is_empty():
				continue
			var top: bool = raw.collider.collision_layer & 2 and raw.position.y > SPOT.y+8.
			walls += int(top)
			through += int(top and not hit.blocked)
			# Open ground answers as before, and nothing taken is out of reach.
			if String(raw.collider.name).begins_with("GroundCollision"):
				wrong += int(hit.position != raw.position or hit.blocked)
			elif not hit.blocked and hit.position != raw.position:
				wrong += int(hit.position.distance_to(game.nav.closest(hit.position)) > .9)
	# A click on the wall top walks to the street hidden below it.
	var target: Vector2 = game.camera.unproject_position(Vector3(-.25,2.1,19.4))
	var result: Dictionary = game.attempt_click(target)
	print("CLICK_THROUGH wall=%d through=%d wrong=%d click=%s %s" % [walls,through,wrong,result.reason,result.point])
	var ok: bool = walls > 100 and through > walls*.5 and wrong == 0 and result.found and result.point.y < SPOT.y+2.
	unload_current_scene()
	await create_timer(.4).timeout
	if not ok:
		push_error("Clicks are caught by the wall")
	quit(0 if ok else 1)
