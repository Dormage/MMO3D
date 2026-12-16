extends SceneTree

var walks := 0

func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	var floor_body := StaticBody3D.new()
	var shape := CollisionShape3D.new()
	shape.shape = WorldBoundaryShape3D.new()
	floor_body.add_child(shape)
	root.add_child(floor_body)
	var player = load("res://player.tscn").instantiate()
	root.add_child(player)
	for i in 12:
		await physics_frame
	player._ap.animation_started.connect(func(clip):
		if clip == "Walk":
			walks += 1)
	var start: Vector3 = player.global_position
	player.move_along(PackedVector3Array([start, start + Vector3.RIGHT * 10]))
	for i in 20:
		await physics_frame
	for i in 36:
		var before: Vector3 = player.global_position
		var heading := Vector3.RIGHT if i % 2 else Vector3.FORWARD
		player.move_along(PackedVector3Array([before, before + heading * 8]))
		await physics_frame
		if (player.global_position - before).dot(heading) < 0.04 or player._ap.current_animation != "Walk":
			push_error("Paused on redirect %d" % i)
			quit(1)
			return
	player.cancel_path()
	player.set_physics_process(false)
	# Reversing must ease into the turn and settle without oscillating.
	for hz in [30, 60, 120]:
		player.face_point(player.global_position + Vector3.BACK)
		var previous := 0.0
		for frame in int(hz * 0.4):
			player.apply_server_position(player.global_position + Vector3.FORWARD * 3.8 / hz, 1.0 / hz, true)
			var angle := absf(angle_difference(0.0, player._pivot.rotation.y))
			if angle < previous - 0.001 or angle - previous > deg_to_rad(811.0) / hz:
				push_error("Reversal jumped or changed direction at %d Hz" % hz)
				quit(1)
				return
			previous = angle
		if absf(previous - PI) > 0.001:
			push_error("Incomplete reversal at %d Hz" % hz)
			quit(1)
			return
	for i in 14:
		player.apply_server_position(player.global_position, 1.0/60, true)
		await physics_frame
	if walks != 1 or player._ap.current_animation != "Walk":
		push_error("Walk restarted or switched to idle")
		quit(1)
		return
	for i in 15:
		player.apply_server_position(player.global_position, 1.0/60, false)
		await physics_frame
	if player._ap.current_animation != "Idle":
		push_error("Failed to idle on arrival")
		quit(1)
		return
	print("PASS 36 redirects, one walk cycle start, buffered motion and idle")
	quit()
