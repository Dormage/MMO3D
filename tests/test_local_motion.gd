extends SceneTree
## Run with godot --headless --script tests/test_local_motion.gd
const Motion := preload("res://scripts/local_motion.gd")
const STEP := 1.0 / 60.0

# The first sample with the new sequence can contain part of the old
# stride, even though the route has already been accepted.
func _check_handoff(fps: int, redirect: bool) -> void:
	var motion := Motion.new()
	var dt := 1.0 / fps
	var stride := Motion.SPEED * dt
	var sample := Vector3.ZERO
	var goal := Vector3.RIGHT * 5
	var pos := motion.render(sample,sample,1,redirect,false,dt,false)
	motion.confirmed = sample
	motion.begin(2,PackedVector3Array([pos,goal]))
	for i in roundi(.1 * fps):
		if redirect:
			sample.x -= stride
		pos = motion.render(pos,sample,1,redirect,false,dt,false)
	# Exercise a plan arriving in the same frame as the acknowledgement.
	motion.plan(2,PackedVector3Array([sample,goal]))
	for i in fps * 2:
		var before := pos
		sample.x = minf(goal.x, sample.x + (stride if i else (-.4 if redirect else .25) * stride))
		motion.confirmed = sample
		pos = motion.render(pos,sample,2,sample.x < goal.x,false,dt,false)
		if before.x < goal.x - stride:
			assert(pos.x - before.x >= .85 * stride)
		assert(pos.x >= before.x and pos.x <= goal.x)
	assert(pos == goal)

func _check_speed_change() -> void:
	var motion := Motion.new()
	var pos := Vector3.ZERO
	var sample := pos
	motion.render(pos, sample, 1, false, false, STEP, false)
	for speed in [2.0, 4.0, 8.0, 3.0]:
		for i in 45:
			sample.x += speed * STEP
			motion.confirmed = sample
			pos = motion.render(pos, sample, 1, true, false, STEP, false)
		motion.begin(2, PackedVector3Array([pos, pos + Vector3.BACK * 5]))
		var preview := motion.render(pos, sample, 1, false, false, STEP, false)
		assert(absf(preview.z - pos.z - speed * STEP) < .001)
		motion.cancel(2)


func _check_animation() -> void:
	var hero = load("res://player.tscn").instantiate()
	hero.preview_only = true
	root.add_child(hero)
	var turns := []
	for speed in [2.0, 4.0, 8.0]:
		hero._pivot.rotation.y = 0.0
		hero._turn_speed = 0.0
		hero.apply_server_position(hero.global_position + Vector3.RIGHT * speed * STEP, STEP, true)
		var clip: AnimationPlayer = hero._ap
		assert(clip.current_animation == "Walk")
		var travelled: float = clip.speed_scale * 2 * hero.WALK_STRIDE_M / clip.current_animation_length
		assert(absf(travelled - speed) < .001)
		turns.append(absf(hero._pivot.rotation.y))
	assert(turns[2] > turns[1] and turns[1] > turns[0])
	hero.apply_server_position(hero.global_position, STEP, true)
	assert(hero._ap.current_animation == "Walk" and hero._ap.speed_scale == 0)
	hero.free()


func _initialize() -> void:
	call_deferred("_run")


func _check_camera(fps: int) -> void:
	var follow := preload("res://scripts/camera_follow.gd").new()
	var point := Vector3.ZERO
	var eye := point
	follow.reset(point)
	var tick := 0
	var velocity := 0.0
	var heading := 1.0
	# A steady 60 Hz walk followed by five reversals per second. Sample the
	# actual physics phase, including monitors with a fractional frame ratio.
	for frame in range(1, fps * 3 + 1):
		var time := frame * 60
		while (tick + 1) * fps <= time:
			tick += 1
			if tick > 60 and (tick - 61) % 12 == 0:
				heading = -heading
			point.x += heading * 4.0 * STEP
			follow.step(point, STEP)
		var next := follow.sample(float(time % fps) / fps)
		var speed := (next.x - eye.x) * fps
		if frame > fps / 2 and frame <= fps:
			assert(absf(speed - 4.0) < .01, "Uneven stride at %d Hz" % fps)
		if tick > 60:
			assert(absf(speed - velocity) < (2.7 if fps == 30 else 1.5), "Camera snapped on reversal")
			var phase := (tick - 61) % 12
			if phase >= 6:
				assert(speed * heading > 0, "Slow reversal")
		assert(absf(next.x - point.x) < .35, "Camera lagged behind")
		velocity = speed
		eye = next
	# Stopping must converge without bouncing. Teleports discard both
	# velocity and interpolation history, even between render frames.
	for i in 60:
		follow.step(point, STEP)
		var next := follow.sample(1.0)
		assert(next.distance_to(point) <= eye.distance_to(point) + .00001)
		eye = next
	assert(eye.is_equal_approx(point))
	follow.step(point + Vector3.RIGHT * .1, STEP)
	follow.step(Vector3.BACK * 10, STEP)
	for fraction in [0.0, .5, 1.0]:
		assert(follow.sample(fraction) == Vector3.BACK * 10)
	follow.reset(point)
	assert(follow.sample(.5) == point)

# The last correction can point backwards when local playback is
# fractionally ahead. It must not turn a shield away from the destination.
func _check_stop() -> void:
	var hero = load("res://player.tscn").instantiate()
	hero.preview_only = true
	root.add_child(hero)
	for direction in [Vector3.LEFT, Vector3.RIGHT, Vector3(3,0,-4).normalized()]:
		var motion := Motion.new()
		var goal: Vector3 = direction * 4.25
		motion.playback = direction * 4.246
		hero.global_position = direction * 4.251
		hero.face_point(hero.global_position + direction)
		for frame in 30:
			var pos := motion.render(hero.global_position,goal,3,false,false,STEP,false)
			hero.apply_server_position(pos,STEP,false,motion.facing_step)
		assert(hero.global_position == goal)
		assert(hero._pivot.global_basis.z.normalized().dot(direction)>.999)
	hero.free()


func _run() -> void:
	_check_stop()
	_check_speed_change()
	_check_animation()
	for fps in [30,60,75,120,144,240]:
		_check_camera(fps)
		_check_handoff(fps,false)
		_check_handoff(fps,true)
	var motion := Motion.new()
	var origin := Vector3.ZERO
	motion.confirmed = origin
	var pos := motion.render(origin,origin,65534,false,false,STEP,false)
	motion.begin(65535,PackedVector3Array([origin,Vector3.RIGHT * 5]))
	pos = motion.render(pos,origin,65534,false,false,STEP,false)
	assert(pos.x > 0 and motion.playback == origin)
	# Repeated steering during an outage cannot extend the preview indefinitely.
	for i in 120:
		if i % 6 == 0:
			motion.begin(65535,PackedVector3Array([pos,Vector3.RIGHT * 5]))
		pos = motion.render(pos,origin,65534,false,true,STEP,false)
		assert(pos.x <= Motion.MAX_LEAD + .001)
	# A reply to a superseded request cannot undo a new direction across wrap.
	motion.begin(0,PackedVector3Array([pos,origin]))
	motion.plan(65535,PackedVector3Array([origin,Vector3.RIGHT * 10]))
	motion.cancel(65535)
	var before := pos
	pos = motion.render(pos,origin,65535,false,false,STEP,false)
	assert(pos.x < before.x and pos.x > 0)
	motion.plan(0,PackedVector3Array())
	for i in 30:
		pos = motion.render(pos,origin,0,false,false,STEP,false)
	assert(pos == origin)
	# A late gap must follow the current leg of the approved path. The first
	# waypoint now lies behind the player and to the right.
	var route := PackedVector3Array([origin,Vector3.RIGHT,Vector3(1,0,1),Vector3.BACK,Vector3(-4,0,1)])
	motion.begin(1,route)
	motion.plan(1,route)
	for i in range(1,4):
		for step in range(1,16):
			var sample := route[i-1].lerp(route[i],step / 15.0)
			pos = motion.render(pos,sample,1,true,false,STEP,false)
			assert(pos.is_equal_approx(sample))
	for i in 60:
		before = pos
		pos = motion.render(pos,Vector3.BACK,1,true,true,STEP,false)
		assert(pos.x <= before.x and pos.z == 1)
	assert(is_equal_approx(pos.x,-Motion.SPEED * Motion.MAX_GAP))
	for step in range(1,61):
		before = pos
		var sample := Vector3.BACK.lerp(route[-1],step / 60.0)
		pos = motion.render(pos,sample,1,true,false,STEP,false)
		assert(pos.x <= before.x and pos.x >= route[-1].x)
	assert(pos == route[-1])
	# Immobilization and large authoritative jumps discard unfinished motion.
	motion.begin(2,PackedVector3Array([pos,origin]))
	assert(motion.render(pos,pos,1,true,false,STEP,true) == pos)
	motion.begin(3,PackedVector3Array([pos,origin]))
	assert(motion.render(pos,origin,2,true,false,STEP,false) == origin)
	assert(motion.render(origin,origin,2,true,true,STEP,false) == origin)
	print("PASS local motion, bounded stalls, turns, rejection, sequence wrap and reset")
	quit()
