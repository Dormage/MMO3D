extends SceneTree
## Gathering strokes against the mock server in gather_stage.gd:
##   godot --headless --path . --fixed-fps 60 --script tests/test_gather_motion.gd
const Motion := preload("res://scripts/gather_motion.gd")
var stage: Node3D
var failures := 0

func _init() -> void:
	run.call_deferred()

func check(ok: bool, text: String) -> void:
	print("ok   " if ok else "FAIL ",text)
	failures += int(not ok)

var foot := Vector3.INF

## The grip, as drawn. Bones have to be read while the skeleton updates.
func hand(body: CharacterBody3D) -> Vector3:
	return body._holder.global_position

func watch(body: CharacterBody3D) -> void:
	body._sk.skeleton_updated.connect(func():
		foot = (body._sk.global_transform*body._sk.get_bone_global_pose(body._sk.find_bone("LeftFoot"))).origin)

func run() -> void:
	stage = load("res://tests/gather_stage.tscn").instantiate()
	root.add_child(stage)
	for i in 20: await process_frame
	watch(stage.player)
	stage.stop(1)
	stage.rows.clear()
	for i in 60: await process_frame
	for mining in [false,true]:
		var a := Motion.pose(0.,mining)
		var b := Motion.pose(1.,mining)
		var gap := 0.
		for i in a.size(): gap = maxf(gap,absf(a[i]-b[i]))
		check(gap < .001,"%s stroke ends where it starts"%("mine" if mining else "chop"))
	for kind: String in ["wood","ore"]:
		for tier in range(1,7):
			await loop(kind,tier)
		await interrupt(kind)
	await fell()
	await peer()
	print("GATHER_MOTION ","PASS" if failures == 0 else "FAIL %d"%failures)
	stage.queue_free()
	await process_frame
	root.get_node("GameAudio").shutdown(mini(failures,1))

## Three swings in a row: the blow meets the resource, joins are smooth, feet stay.
func loop(kind: String, tier: int) -> void:
	stage.tier = tier
	var id: int = stage.work(1,kind)
	var body: CharacterBody3D = stage.player
	var rig = body.gather_rig
	var node = {}
	var last := Vector3.INF
	var speed := Vector3.ZERO
	var jerk := 0.
	var sole := Vector3.INF
	var slip := 0.
	var hits := 0
	var worst := 0.
	var late := 0.
	var age := -1.
	var tops := []
	var top := 0.
	var limit := roundi((130-10*tier)*.6*3.35)+20
	for i in limit:
		await process_frame
		if not stage.field.active.has(id): continue
		node = stage.field.active[id]
		var t: float = body.attack_progress()
		if node.age >= 0. and (age < 0. or node.age < age):
			hits += 1
			var axis: Vector3 = node.point-node.home
			worst = maxf(worst,Vector2(axis.x,axis.z).length())
			late = maxf(late,absf(t-Motion.CONTACT)*rig.seconds)
			tops.append(top)
			top = 0.
		age = node.age
		if t < .4: top = maxf(top,rig.bite().distance_to(node.home))
		var at := hand(body)
		if last != Vector3.INF and rig.weight >= 1. and hits > 0:
			var now := at-last
			# Joins between swings, away from the blow itself.
			if t > .9 or t < .1 or not body._attacking: jerk = maxf(jerk,(now-speed).length())
			speed = now
			if sole != Vector3.INF: slip = maxf(slip,foot.distance_to(sole))
			sole = foot
		last = at
	check(hits >= 3,"%s T%d lands %d hits"%[kind,tier,hits])
	check(worst < (.45 if kind == "wood" else .85),"%s T%d blow lands on it (%.2f m from its axis)"%[kind,tier,worst])
	check(late < .03,"%s T%d effect on the contact tick (%.0f ms)"%[kind,tier,late*1000.])
	check(jerk < .03,"%s T%d swings join smoothly (%.1f cm)"%[kind,tier,jerk*100.])
	check(slip < .01,"%s T%d front foot stays planted (%.1f mm)"%[kind,tier,slip*1000.])
	if tier == 1:
		var least: float = tops.min()
		check(float(tops.max())-least > .002,"%s swings differ"%kind)
	stage.stop(1)
	for i in 45: await process_frame

## Stop at every stage of a swing: the hand travels back, it never jumps.
func interrupt(kind: String) -> void:
	stage.tier = 1
	var body: CharacterBody3D = stage.player
	for at: float in [.1,.35,.5,.58,.62,.8]:
		stage.work(1,kind)
		var guard := 0
		while (not body._attacking or body.attack_progress() < at) and guard < 200:
			await process_frame
			guard += 1
		stage.stop(1)
		var last := hand(body)
		var before := 0.
		var step := 0.
		for i in 45:
			await process_frame
			var now := hand(body)
			var moved := now.distance_to(last)
			if not body._attacking: step = maxf(step,moved)
			else: before = maxf(before,moved)
			last = now
		check(step < maxf(.09,before+.02),"%s stopped at %.2f settles (%.1f cm a frame)"%[kind,at,step*100.])
		check(body.gather_rig.weight == 0. and not body._attacking,"%s stopped at %.2f returns to idle"%[kind,at])
		stage.rows.clear()
		for i in 5: await process_frame

func fell() -> void:
	var audio = root.get_node("GameAudio")
	audio.hero = stage.player
	audio.focused = true
	stage.tier = 6
	var id: int = stage.work(1,"wood",1)
	var row: Dictionary = stage.rows[id].duplicate(true)
	for i in 70: await process_frame
	check(not stage.field.active.has(id) and stage.field.falling.size() == 1,"finished tree falls")
	check(stage.field.stumps.size() >= 1,"a stump stays")
	if stage.field.falling.size() == 1:
		var fall: Dictionary = stage.field.falling[0]
		var hinge: Node3D = fall.hinge
		var crack := hinge.get_node_or_null("TreeCrack") as AudioStreamPlayer3D
		check(crack and crack.stream.resource_path.contains("/tree_crack"),"wood splits at the stump")
		check(fall.landed < 0. and not hinge.has_node("CrownImpact"),"no crash while the tree is falling")
		for i in 100:
			if fall.landed >= 0.: break
			await process_frame
		var crash := hinge.get_node_or_null("CrownImpact/TreeCrash") as AudioStreamPlayer3D
		check(fall.landed == 0. and crash and crash.stream.resource_path.contains("/tree_crash"),
			"crash plays on the first frame of ground contact")
		if crash:
			var point := crash.global_position
			for i in 25: await process_frame
			check(point.distance_to(hinge.global_position) > 1. and point.is_equal_approx(crash.global_position),
				"crash stays at the crown through the bounce")
	for i in 150: await process_frame
	audio.hero = null
	check(stage.field.falling.is_empty(),"fallen tree goes away")
	var stumps: int = stage.field.stumps.size()
	# The same spot grows a new one.
	stage.serial += 1
	row.merge({"id":stage.serial,"hp":10,"worker":0,"start":0,"contact":0},true)
	stage.rows[stage.serial] = row
	for i in 60: await process_frame
	var fresh: Dictionary = stage.field.active.get(stage.serial,{})
	check(not fresh.is_empty() and stage.field.stumps.size() == stumps-1,"the new tree replaces its stump")
	check(not fresh.is_empty() and fresh.model.scale.is_equal_approx(Vector3.ONE) and float(fresh.model.material_override.get_shader_parameter("high") if fresh.model.material_override.get_shader_parameter("high") != null else 99.) > 9.,"the new tree is whole")
	stage.rows.clear()
	for i in 20: await process_frame

func peer() -> void:
	var other: CharacterBody3D = stage.hero(2,Vector3(6,0,0))
	for i in 5: await process_frame
	var id: int = stage.work(2,"ore")
	var hits := 0
	var was := -1.
	for i in 160:
		await process_frame
		var node: Dictionary = stage.field.active.get(id,{})
		if node.is_empty(): continue
		if node.age >= 0. and (was < 0. or node.age < was): hits += 1
		was = node.age
	check(hits >= 2 and other.gather_rig.weight == 1.,"another player's swings look the same (%d hits)"%hits)
