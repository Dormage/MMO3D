extends SceneTree
## godot --headless --script tests/test_island_atmosphere.gd
const Weather := preload("res://scripts/island_atmosphere.gd")
var failures := 0

func _initialize() -> void:
	run.call_deferred()

func check(ok: bool) -> void:
	if not ok:
		failures += 1
		push_error("Unexpected atmosphere mix")

func run() -> void:
	var scene := Node3D.new()
	root.add_child(scene)
	current_scene = scene
	var player := Node3D.new()
	player.name = "Player"
	scene.add_child(player)
	var air := Weather.new()
	scene.add_child(air)
	air.set_process(false)
	for i in 180:
		air._process(1.0/60)
	check(air.wind.playing and air.wind.stream.loop and air.wind.volume_linear>0.18)
	for key in Weather.HOMES:
		var track: AudioStreamPlayer = air.tracks[key]
		var home: Vector3 = Weather.HOMES[key]
		player.position = home + Vector3.BACK*15
		for i in 180:
			air._process(1.0/60)
		check(track.playing and track.stream.loop and absf(track.volume_linear-0.135)<0.01)
		player.position = home
		for i in 180:
			air._process(1.0/60)
		check(track.volume_linear>0.26 and air.wind.volume_linear<0.09)
		player.position = Vector3.ZERO
		for i in 180:
			air._process(1.0/60)
		check(not track.playing)
	scene.queue_free()
	await create_timer(0.25).timeout
	check(not is_instance_valid(air))
	print("ISLAND_AUDIO failures=",failures)
	quit(1 if failures else 0)
