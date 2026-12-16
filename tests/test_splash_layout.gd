extends SceneTree

func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	var splash := preload("res://scripts/splash.gd").new()
	root.add_child(splash)
	splash.update_stage("Building asset cache   ·   63%",63)
	var ok := true
	for size in [Vector2i(1280,720),Vector2i(900,760),Vector2i(1450,560),Vector2i.ZERO]:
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
	quit(0 if ok else 1)
