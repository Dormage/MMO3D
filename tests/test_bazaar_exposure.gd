extends SceneTree
## Graphical regression. Compare the same camera with cutaway disabled/enabled.
## --script tests/test_bazaar_exposure.gd -- --region=desert --temporary-bag --nopop
func _initialize() -> void:
	run.call_deferred()

func capture() -> Image:
	for i in 6:
		await RenderingServer.frame_post_draw
	return root.get_texture().get_image()

func run() -> void:
	root.mode = Window.MODE_WINDOWED
	root.size = Vector2i(1280,720)
	root.content_scale_size = root.size
	var game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	for i in 80:
		await physics_frame
	var cut = game.get_node("ViewCutaway")
	game.set_process(false)
	var ok := true
	var triggered := false
	for pos in [Vector2(-3.75,26.25),Vector2(-5.75,28.25),Vector2(-8,26.5),Vector2(-3.75,26.25)]:
		var y: float = game.map.region._ground_height(pos.x,pos.y)
		game.debug_teleport(Vector3(pos.x,y+.01,pos.y))
		game.debug_camera_to(game.player.global_position,24.)
		game.free_cam = true
		var before := await capture()
		game.free_cam = false
		var after := await capture()
		var diffs := PackedFloat32Array()
		# Sample the plaza above the player, away from the southern roof and HUD.
		for x in range(before.get_width()/3,before.get_width()*2/3,4):
			for row in range(before.get_height()/6,before.get_height()/3,4):
				var pixel := before.get_pixel(x,row)
				if pixel.get_luminance()>.12:
					diffs.append(absf(pixel.get_luminance()-after.get_pixel(x,row).get_luminance()))
		diffs.sort()
		var median := diffs[diffs.size()/2]
		var center := before.get_size()/2
		var change := 0.
		for dx in range(-10,11):
			for dy in range(-10,11):
				var point := center+Vector2i(dx,dy)
				change += absf(before.get_pixelv(point).get_luminance()-after.get_pixelv(point).get_luminance())
		change /= 441.
		print("PROBE ",pos," centre change=",change," plaza median=",median)
		triggered = triggered or change>.06
		ok = ok and median<.02 and cut.patch.visible
	unload_current_scene()
	await create_timer(.4).timeout
	quit(0 if ok and triggered else 1)
