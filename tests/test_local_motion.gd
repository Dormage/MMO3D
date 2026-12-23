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

func _initialize() -> void:
	for fps in [30,60,120]:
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
