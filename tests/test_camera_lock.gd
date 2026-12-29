extends SceneTree
## Run with --headless --fixed-fps 60 --script tests/test_camera_lock.gd -- --offline --gm

func _initialize() -> void:
	run.call_deferred()

func fail(reason: String) -> void:
	push_error(reason)
	quit(1)

func run() -> void:
	var game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	await create_timer(.6).timeout
	if game.find_child("ViewModeLabel",true,false) or game.find_child("HudLayer",true,false):
		return fail("Unexpected camera instructions")
	var camera: Camera3D = game.camera
	var basis := camera.global_basis
	var mouse := InputEventMouseButton.new()
	mouse.pressed = true
	mouse.button_index = MOUSE_BUTTON_MIDDLE
	game._unhandled_input(mouse)
	var drag := InputEventMouseMotion.new()
	drag.relative = Vector2(400,-200)
	drag.position = Vector2(1,1)
	game._unhandled_input(drag)
	for button in [MOUSE_BUTTON_WHEEL_UP,MOUSE_BUTTON_WHEEL_DOWN]:
		mouse.button_index = button
		for i in 20:
			game._unhandled_input(mouse)
		var limit: float = game.CAM_MIN_DIST if button==MOUSE_BUTTON_WHEEL_UP else game.CAM_MAX_DIST
		if game.cam_dist != limit:
			return fail("Zoom limit")
		for i in 20:
			game.player.global_position += Vector3(.04,.01,.03)
			await create_timer(0.0).timeout
			# Framing follows the spring while the player moves, then recenters.
			if game.focus.distance_to(game.player.global_position) > .35:
				return fail("Excessive follow lag")
			var center: Vector3 = game.focus + Vector3.UP*game.player.model_height*.5
			if camera.unproject_position(center).distance_to(root.get_visible_rect().get_center())>.1 or not camera.global_basis.is_equal_approx(basis):
				return fail("Camera drift")
		await create_timer(.5).timeout
		if game.focus.distance_to(game.player.global_position) > .001:
			return fail("Camera did not recenter")
	game.impact_tremor(game.player.global_position + Vector3.RIGHT * 30, 1.0)
	if game._impact_strength != 0:
		return fail("Distant tremor")
	game.impact_tremor(game.player.global_position, 1.0)
	if game._impact_strength <= 0:
		return fail("Missing local tremor")
	await create_timer(.08).timeout
	var aim: Vector3 = game.player.global_position + Vector3.UP * game.player.model_height * .5
	if camera.unproject_position(aim).distance_to(root.get_visible_rect().get_center()) > .1:
		return fail("Tremor moved player off center")
	await create_timer(.55).timeout
	if not camera.global_basis.is_equal_approx(basis):
		return fail("Tremor did not settle")
	var key := InputEventKey.new()
	key.pressed = true
	key.keycode = KEY_F
	game._input(key)
	if not game.free_cam:
		return fail("Free camera unavailable")
	game._input(key)
	await create_timer(.5).timeout
	if game.free_cam or game.player.inspection_freeze:
		return fail("Camera return")
	print("CAMERA LOCK PASS")
	root.get_node("GameAudio").music.stop()
	unload_current_scene()
	await create_timer(0.0).timeout
	quit()
