extends SceneTree

func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	var splash := preload("res://scripts/splash.gd").new()
	root.add_child(splash)
	splash.update_stage("Building asset cache   ·   63%",63)
	var ok := true
	for size in [Vector2i(1280,720),Vector2i(1440,600),Vector2i(900,760),Vector2i(1450,560),Vector2i.ZERO]:
		if size == Vector2i.ZERO:
			root.mode = Window.MODE_FULLSCREEN
		else:
			root.mode = Window.MODE_WINDOWED
			root.size = size
		await create_timer(.35).timeout
		var viewport := root.get_visible_rect().size
		ok = ok and absf(viewport.aspect() - Vector2(root.size).aspect()) < .01
		var rect := splash.bar.get_global_rect()
		print("SPLASH ",size," viewport=",viewport," bar=",rect)
		ok = ok and absf(rect.get_center().x - viewport.x*.5)<2 and absf(rect.size.x - viewport.x*.9)<2
		ok = ok and absf(rect.end.y - viewport.y + 18)<2 and splash.magic.get_shader_parameter("bar_size")==rect.size
		if OS.get_cmdline_user_args().has("--capture"):
			await RenderingServer.frame_post_draw
			root.get_texture().get_image().save_png("/tmp/splash%d.png"%size.x)
	splash.free()
	# Login used to restore a 16:9 viewport when the splash closed.
	root.mode = Window.MODE_WINDOWED
	await process_frame
	var camera := Camera3D.new()
	root.add_child(camera)
	var height := 0.0
	for size in [Vector2i(1280,720), Vector2i(1440,600), Vector2i(1200,750)]:
		root.size = size
		await create_timer(.2).timeout
		var vp := root.get_visible_rect().size
		var frame := Rect2(Vector2.ZERO, vp)
		var rendered := root.get_screen_transform() * frame
		ok = ok and rendered.position.length() < 2 and rendered.size.distance_to(Vector2(root.size)) < 2
		var span := camera.project_position(vp, 10) - camera.project_position(Vector2.ZERO, 10)
		if height == 0.0:
			height = absf(span.y)
		print("AFTER SPLASH ",root.size," rendered=",rendered," camera span=",span)
		ok = ok and is_equal_approx(height, absf(span.y)) and absf(span.x / height - Vector2(root.size).aspect()) < .01
	quit(0 if ok else 1)
