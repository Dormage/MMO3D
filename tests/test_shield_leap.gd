extends SceneTree
## --headless --fixed-fps 60 --script tests/test_shield_leap.gd
var failures := 0

func _initialize() -> void:
	run.call_deferred()

func check(ok: bool, message: String) -> void:
	if not ok:
		push_error(message)
		failures += 1

func check_advance(motion: SkeletonModifier3D) -> void:
	var guard := {"kite_guard":{"tier":5,"time":1.0}}
	motion.begin("kite_guarded_advance",.12,null)
	motion.tick(.08,{},"")
	check(motion.raised>.5,"Instant cast dropped the shield before arrival")
	motion.tick(.06,guard,"")
	check(motion.raised==1.0,"Guard did not hold after arrival")
	motion.tick(.3,{},"")
	check(motion.action.is_empty() and motion.raised==0.0,"Guard did not lower")
	# Entering view mid-guard must work without the original cast.
	motion.sync_guard({"kite_guard":{"tier":4,"time":1.0}})
	motion.sync_guard({"kite_guard":{"tier":5,"time":0.0}})
	motion.sync_guard({"tower_wall":{"tier":5,"time":1.0}})
	check(motion.action.is_empty(),"Restored a stale or unrelated guard")
	motion.sync_guard(guard)
	motion.tick(.1,guard,"")
	check(motion.action=="kite_guarded_advance" and motion.raised==1.0,"Missing late guard")
	motion.reset()

func run() -> void:
	var heights := []
	for i in 2:
		var actor = load("res://player.tscn").instantiate()
		actor.preview_only = true
		root.add_child(actor)
		actor.apply_inventory({"main_hand":["arming_sword",5],"off_hand":["kite_shield",5]})
		check_advance(actor.shield_motion)
		if i==0: actor._build_selection()
		actor.play_attack("",.6,true)
		if i==0:
			check(actor._marker._light.is_visible_in_tree(),"Swing turned off the player light")
			check(not actor._marker._ring.visible and not actor._marker._indicator.visible,"Swing left markers visible")
		var ap: AnimationPlayer = actor._ap
		ap.advance(.15)
		var rig: Skeleton3D = actor._sk
		var hips := rig.find_bone("Hips")
		var sample := []
		for phase in [.16,.24,.36,.48,.56,.68,.96]:
			ap.seek(ap.current_animation_length*phase,true)
			var pos := rig.to_global(rig.get_bone_global_pose(hips).origin)
			sample.append(pos.y)
			check(actor.position==Vector3.ZERO and pos.slide(Vector3.UP).length()<.001,"Attack translated player")
			if phase == .36:
				check(actor.get_sole_lowest()>.45,"Boots did not clear ground")
			elif phase < .24 or phase >= .56:
				check(absf(actor.get_sole_lowest()-actor.FEET_LIFT)<.14,"Boots ungrounded at "+str(phase))
		check(sample[2]>sample[0]+.45 and sample[2]>sample[3] and sample[5]<sample[6],"Missing ascent or landing crouch")
		print("SHIELD_LEAP hips=",sample)
		if heights:
			check(heights==sample,"Shared animation changed when second player joined")
		heights = sample
		ap.seek(ap.current_animation_length*.36,true)
		var before: float = actor._pivot.position.y
		actor.apply_server_position(Vector3(.04,0,0),.016,true)
		check(not actor._attacking and absf(actor._pivot.position.y-before)<.001,"Dodge displaced airborne model pivot")
		if i==0:
			check(actor._marker._ring.visible and actor._marker._indicator.visible,"Dodge did not restore markers")
			actor.set_selection_enabled(false)
			actor.play_attack("",.6,true)
			actor.stop_skill()
			check(not actor._marker.is_visible_in_tree(),"Swing enabled a disabled marker")
		actor.free()
	print("SHIELD_LEAP failures=",failures)
	quit(int(failures>0))
