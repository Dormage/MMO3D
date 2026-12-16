extends Node

# Keep warmed resources alive through character selection.
var warmed: Array[Resource] = []

func _ready() -> void:
	if RegionState.inventory.remote != null:
		GameAudio.enter("lobby")
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	var splash := preload("res://scripts/splash.gd").new()
	RegionState.add_child(splash)
	RegionState.splash = splash
	var paths := ["res://assets/models/player/player_animated.glb", "res://game.tscn"]
	for i in paths.size():
		var path: String = paths[i]
		var title := "Preparing characters" if i == 0 else "Loading game"
		splash.update_stage(title, 50*i)
		await get_tree().process_frame
		var err := ResourceLoader.load_threaded_request(path)
		var progress := []
		while err == OK and ResourceLoader.load_threaded_get_status(path, progress) == ResourceLoader.THREAD_LOAD_IN_PROGRESS:
			splash.update_stage(title, 50*(i + progress[0]))
			await get_tree().process_frame
		if err != OK or ResourceLoader.load_threaded_get_status(path) != ResourceLoader.THREAD_LOAD_LOADED:
			splash.caption.text = "Load failed. Check the game assets and restart."
			push_error("Cannot load " + path)
			return
		warmed.append(ResourceLoader.load_threaded_get(path))
	splash.update_stage("Ready", 100)
	if RegionState.inventory.remote == null:
		RegionState.reload_game_scene()
		return
	splash.layer = 90
	splash.tray.hide()
	var client := preload("res://scripts/movement_client.gd").new()
	add_child(client)
	client.start(null, RegionState.server_address(), RegionState.current_id())
