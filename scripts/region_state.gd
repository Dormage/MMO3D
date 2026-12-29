extends Node
## Region registry and current selection, shared across scene reloads.
##
## Lives in autoload so a region switch can be expressed as "set the index,
## reload the game scene".  Everything else -- collision, navmesh, player,
## camera -- then rebuilds from scratch, which is why switching cannot leave
## a stale navigation map behind.
##
## The registry is data: add a region to data/regions.json and this, the HUD
## and the switch key all pick it up with no code change. Review-only regions
## opt out of the cycle through their `review` flag.

const REGISTRY := "res://data/regions.json"

signal changed(index: int, id: String)
signal transition_started()
signal transition_finished()
signal transition_failed(error: int)

var inventory := preload("res://scripts/inventory_client.gd").new()
var fitting_room := false
var regions: Array = []
var current := 0
var transition_in_progress := false
var pending_online: Dictionary = {}
var session_server := ""
var splash: CanvasLayer
var portal_position := Vector3.INF
var portal_approach := Vector3.INF
var pending_arrival := Vector3.INF


func _ready() -> void:
	fitting_room = OS.get_cmdline_user_args().has("--fitting-room")
	var temporary := fitting_room or OS.get_cmdline_user_args().has("--temporary-bag") or OS.get_cmdline_args().has("--script") or DisplayServer.get_name() == "headless"
	add_child(inventory)
	if not server_address().is_empty():
		inventory.reset_online()
		inventory.start("",preload("res://scripts/server_port.gd").new())
	else:
		inventory.start("" if temporary else inventory.SAVE)
	_load_registry()
	# Allow launching straight into a region: godot -- --region=island
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--region="):
			var requested := arg.substr("--region=".length())
			if requested != current_id() and not select_by_id(requested):
				push_warning("RegionState: no region id '%s'" % arg.substr(9))
	print("REGION_STATE regions=%d current=%d(%s)" % [
		regions.size(), current, current_id()])


func _load_registry() -> void:
	if not FileAccess.file_exists(REGISTRY):
		push_error("RegionState: %s missing" % REGISTRY)
		return
	var parsed = JSON.parse_string(FileAccess.get_file_as_string(REGISTRY))
	if not (parsed is Dictionary) or not parsed.has("regions"):
		push_error("RegionState: %s is not a valid registry" % REGISTRY)
		return
	regions = parsed["regions"]
	if regions.is_empty():
		push_error("RegionState: registry lists no regions")


func count() -> int:
	return regions.size()


func current_id() -> String:
	if current < 0 or current >= regions.size():
		return ""
	return String(regions[current].get("id", ""))


func current_name() -> String:
	if current < 0 or current >= regions.size():
		return "Unknown Region"
	var r: Dictionary = regions[current]
	return String(r.get("name", r.get("id", "Region")))


func current_scene() -> String:
	if current < 0 or current >= regions.size():
		push_error("RegionState: current index %d out of range" % current)
		return ""
	return String(regions[current].get("scene", ""))


func index_of(id: String) -> int:
	for i in regions.size():
		if String(regions[i].get("id", "")) == id:
			return i
	return -1


func select(index: int) -> bool:
	if transition_in_progress or index < 0 or index >= regions.size() or index == current:
		return false
	current = index
	changed.emit(current, current_id())
	return true


func select_by_id(id: String) -> bool:
	var i := index_of(id)
	return select(i) if i >= 0 else false


## Advance through the registry, wrapping at both ends. Review-only regions
## are launch-targeted from the command line and are not part of the cycle.
func cycle(step: int = 1) -> bool:
	if regions.size() < 2:
		return false
	var n := regions.size()
	var candidate := current
	for _i in range(n - 1):
		candidate = ((candidate + step) % n + n) % n
		if not bool(regions[candidate].get("review", false)):
			return select(candidate)
	return false


## Own the transition here: this autoload survives removal of the Game scene.
## The optional path also lets lightweight fixtures exercise the real lifecycle.
func reload_game_scene(scene_path: String = "res://game.tscn") -> bool:
	if transition_in_progress:
		return false
	# Reject an invalid target before removing the currently playable scene.
	if not ResourceLoader.exists(scene_path, "PackedScene"):
		push_warning("RegionState: transition scene is missing: %s" % scene_path)
		transition_failed.emit(ERR_FILE_NOT_FOUND)
		return false
	var next_scene := ResourceLoader.load(scene_path, "PackedScene") as PackedScene
	if next_scene == null:
		push_warning("RegionState: cannot load transition scene: %s" % scene_path)
		transition_failed.emit(ERR_CANT_OPEN)
		return false
	# Set the guard before deferring, so repeated input cannot change the selected
	# region or queue a second teardown during the remainder of this frame.
	transition_in_progress = true
	if scene_path == "res://game.tscn" and DisplayServer.get_name() != "headless":
		if splash == null:
			splash = preload("res://scripts/splash.gd").new()
			add_child(splash)
		splash.layer = 120
		splash.tray.show()
		loading_stage("Travelling to", 2)
	transition_started.emit()
	_reload_two_step.call_deferred(next_scene)
	return true


func loading_stage(action: String, percent: float) -> void:
	if splash and DisplayServer.get_name() != "headless":
		splash.update_stage(action + " " + current_name() + "…", percent)


func close_splash() -> void:
	if splash:
		splash.queue_free()
		splash = null


func _warm_destination() -> Array[Resource]:
	var scene := load(current_scene()) as PackedScene
	if scene == null:
		return []
	var region := scene.instantiate()
	var path: String = region.travel_asset()
	var start := 10.0
	# Cold conditioning edits live meshes and cannot safely run on a Thread.
	# In a desktop checkout, isolate it in its own scene tree and renderer.
	if path == region.glb_path and current_id() != "island" and OS.has_feature("editor") and not OS.get_cmdline_user_args().has("--rebake"):
		var args := PackedStringArray(["--headless", "--path", ProjectSettings.globalize_path("res://"),
			"--log-file", ProjectSettings.globalize_path("user://scenery-bake.log"),
			"--script", "res://scripts/warm_region.gd", "--", "--temporary-bag",
			"--region=" + current_id(), "--cache-scenery-only"])
		if OS.get_cmdline_user_args().has("--no-render-lods"):
			args.append("--no-render-lods")
		var pid := OS.create_process(OS.get_executable_path(), args)
		if pid > 0:
			loading_stage("Preparing scenery for", 15)
			while OS.is_process_running(pid):
				await get_tree().create_timer(.08).timeout
			# Validate the worker output. If unavailable, keep the GLB fallback.
			path = region.travel_asset()
			start = 40.0
	region.free()
	var paths: Array[String] = [path]
	if current_id() == "town":
		const Square = preload("res://scripts/town_square.gd")
		paths.append_array([Square.PATHS,Square.BLOCKS,Square.DETAIL])
	elif current_id() == "island":
		paths.append(preload("res://scripts/sky_gardens.gd").DETAIL_PATH)
	elif current_id() == "graveyard":
		paths.append(preload("res://scripts/ossuary.gd").DETAIL_PATH)
	elif current_id() == "ruins2":
		const City = preload("res://scripts/city_air.gd")
		paths.append_array([City.DETAIL_PATH,City.STONE_PATH,City.SHADE_PATH])
	elif current_id() == "desert":
		const Ashkari = preload("res://scripts/bazaar_air.gd")
		paths.append_array([Ashkari.DETAIL_PATH,Ashkari.TILES_PATH,Ashkari.SHADE_PATH,Ashkari.SAND_PATH])
	elif current_id() == "wetlands":
		const Reedwater = preload("res://scripts/wetland_air.gd")
		paths.append_array([Reedwater.DETAIL_PATH, Reedwater.BANKS_PATH, Reedwater.GRAIN_PATH])
	elif current_id() == "sobioor":
		const Sunfall = preload("res://scripts/sobioor_air.gd")
		paths.append_array([Sunfall.DETAIL_PATH, Sunfall.FIELD_PATH, Sunfall.GRAIN_PATH])
	var warmed: Array[Resource] = []
	for i in paths.size():
		var asset := paths[i]
		if not ResourceLoader.exists(asset) or ResourceLoader.load_threaded_request(asset) != OK:
			continue # The map loader also supports raw GLBs and cache recovery.
		var progress := []
		while ResourceLoader.load_threaded_get_status(asset, progress) == ResourceLoader.THREAD_LOAD_IN_PROGRESS:
			var fraction := (i + float(progress[0])) / paths.size()
			loading_stage("Loading", lerpf(start, 60.0, fraction))
			await get_tree().process_frame
		warmed.append(ResourceLoader.load_threaded_get(asset))
	return warmed


func _reload_two_step(next_scene: PackedScene) -> void:
	var tree := get_tree()
	if splash and DisplayServer.get_name() != "headless":
		# Present before teardown, even when travel starts during physics.
		await RenderingServer.frame_post_draw
		await tree.process_frame
		loading_stage("Loading", 10)
	if tree.current_scene != null:
		tree.unload_current_scene()
	# Keep the existing separation between outgoing renderer cleanup and
	# incoming scene creation. The waiting coroutine must outlive the old scene.
	await tree.process_frame
	await tree.process_frame
	# Keep all destination meshes cached until RegionHost has instantiated them.
	var warmed: Array[Resource] = []
	if splash and DisplayServer.get_name() != "headless":
		warmed = await _warm_destination()
		loading_stage("Building", 62)
		await RenderingServer.frame_post_draw
		await tree.process_frame
	var error := tree.change_scene_to_packed(next_scene)
	if error != OK:
		transition_in_progress = false
		close_splash()
		transition_failed.emit(error)
		push_error("RegionState: scene transition failed (%d)" % error)
		return
	await tree.scene_changed
	warmed.clear()
	transition_in_progress = false
	transition_finished.emit()
	# Game._ready() continues asynchronously after scene_changed; its own
	# readiness guard blocks further switches until its camera and nav are ready.

func server_address() -> String:
	if session_server:
		return session_server
	var args := OS.get_cmdline_user_args() + OS.get_cmdline_args()
	if "--offline" in args:
		return ""
	# Keep scripted multiplayer fixtures on their isolated servers. A normal
	# client must never silently use the address from a previous playtest.
	var scripted := OS.has_feature("editor") and "--script" in OS.get_cmdline_args()
	if developer_mode() or scripted:
		for arg in args:
			if arg.begins_with("--server="):
				return arg.trim_prefix("--server=")
	if developer_mode():
		return load("res://scripts/movement_client.gd").last_server()
	if OS.has_feature("template_release") or "--online" in args:
		return load("res://scripts/movement_client.gd").DEFAULT_SERVER
	return ""


func developer_mode() -> bool:
	return "--dev" in OS.get_cmdline_user_args() or "--dev" in OS.get_cmdline_args()
