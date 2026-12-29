extends SceneTree
## The update screens over the splash. Needs a signed update list for a newer version:
## --updates=http://127.0.0.1:PORT/ and --as=VERSION. Set OUT to save pictures.
## Stops before an update finishes, because the game would restart.
func _initialize() -> void:
	run.call_deferred()

func shot(name: String) -> void:
	var out := OS.get_environment("OUT")
	if out:
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png(out+"/update_"+name+".png")

func run() -> void:
	var updater = root.get_node("Updater")
	updater.enabled = true
	DirAccess.make_dir_recursive_absolute(updater.FOLDER)
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--as="): updater.build = arg.trim_prefix("--as=").to_int()
	var splash := preload("res://scripts/splash.gd").new()
	root.add_child(splash)
	var check := preload("res://scripts/update_check.gd").new()
	root.add_child(check)
	var result := []
	(func() -> void: result.append(await check.run(splash))).call()
	var end := Time.get_ticks_msec()+15000
	while Time.get_ticks_msec() < end:
		await process_frame
		if check.row.get_child_count() > 0 and (splash.progress > 30 or not "Downloading" in splash.caption.text): break
	print("SCREEN ",splash.caption.text)
	await shot(OS.get_environment("NAME"))
	var buttons = check.row.get_children()
	if buttons.is_empty():
		push_error("No buttons")
		return quit(1)
	var choice: Button = buttons.back()
	print("CHOICE ",choice.text)
	if choice.text == "Quit": return quit()
	choice.pressed.emit()
	for i in 60: await process_frame
	var left := DirAccess.get_files_at("user://updates/") if DirAccess.dir_exists_absolute("user://updates/") else PackedStringArray()
	if result != [true] or left.size() > 0:
		push_error("Did not go on: %s %s" % [result,left])
		return quit(1)
	print("UPDATE SCREEN PASS")
	quit()
