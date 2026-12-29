extends Node

# Keep warmed resources alive through character selection.
var warmed: Array[Resource] = []

## Closing the game while it loads does not mean that a new update is broken.
func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_CLOSE_REQUEST and Updater.enabled and int(Updater.state.tries) > 0:
		Updater.state.tries = int(Updater.state.tries)-1
		Updater.save()

func _ready() -> void:
	GameAudio.enter("lobby")
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	var splash := preload("res://scripts/splash.gd").new()
	RegionState.add_child(splash)
	RegionState.splash = splash
	if RegionState.pending_online.has("roster"):
		_open_lobby(splash)
		return
	var check := preload("res://scripts/update_check.gd").new()
	add_child(check)
	if not await check.run(splash):
		return
	check.queue_free()
	var paths := ["res://assets/models/player/player_animated.glb", preload("res://scripts/hero_style.gd").LIBRARY]
	for i in paths.size():
		var path: String = paths[i]
		var title := "Preparing characters" if i == 0 else "Preparing hairstyles and outfits"
		splash.update_stage(title, 20*i)
		await get_tree().process_frame
		var err := ResourceLoader.load_threaded_request(path)
		var progress := []
		while err == OK and ResourceLoader.load_threaded_get_status(path, progress) == ResourceLoader.THREAD_LOAD_IN_PROGRESS:
			splash.update_stage(title, 20*(i + progress[0]))
			await get_tree().process_frame
		if err != OK or ResourceLoader.load_threaded_get_status(path) != ResourceLoader.THREAD_LOAD_LOADED:
			splash.caption.text = "Load failed. Check the game assets and restart."
			push_error("Cannot load " + path)
			return
		warmed.append(ResourceLoader.load_threaded_get(path))
	# In Godot 4.7, compiling game.tscn's script dependencies on a worker
	# leaks RefCounteds at shutdown. Split the main-thread work across frames.
	var stages := ["res://player.tscn", "res://scripts/town_services.gd",
		"res://scripts/online_combat.gd", "res://scripts/inventory_panel.gd", "res://game.tscn"]
	for i in stages.size():
		splash.update_stage("Loading game", 40+60.0*i/stages.size())
		await get_tree().process_frame
		var resource := load(stages[i])
		if not resource:
			splash.caption.text = "Load failed. Check the game assets and restart."
			push_error("Cannot load " + stages[i])
			return
		warmed.append(resource)
	splash.update_stage("Ready", 100)
	Updater.proven()
	if RegionState.inventory.remote == null:
		RegionState.reload_game_scene()
		return
	_open_lobby(splash)

func _open_lobby(splash: CanvasLayer) -> void:
	splash.layer = 90
	splash.tray.hide()
	var client := preload("res://scripts/movement_client.gd").new()
	add_child(client)
	client.start(null, RegionState.server_address(), RegionState.current_id())
