extends SceneTree
## --headless --script tests/test_meadow_motion.gd -- --offline --temporary-bag
## Exercise the same movement, turn and combat paths as a streamed animal.
const Meadow := preload("res://scripts/meadow_motion.gd")
var failures := 0

func _initialize() -> void:
	run.call_deferred()

func check(ok: bool, message: String) -> void:
	if not ok:
		failures += 1
		push_error(message)

func run() -> void:
	var rows = JSON.parse_string(FileAccess.get_file_as_string("res://data/town_monsters.json"))
	for entry in rows.actors:
		var actor := PopulationActor.new()
		actor.configure(entry)
		actor.set_meta("server_id",42)
		actor.add_to_group("server_monsters")
		root.add_child(actor)
		actor.set_physics_process(false)
		var rig: Skeleton3D = actor._model.find_children("*","Skeleton3D",true,false)[0]
		var motion: Meadow
		for child in rig.get_children():
			if child is Meadow:
				motion = child
		check(motion != null,entry.key+" missing meadow motion")
		if not motion:
			actor.free()
			continue
		for role in ["idle","walk","run","attack","hit","die"]:
			check(actor._player.has_animation(actor._clips[role]),entry.key+" missing "+role)
		# Compare the modifier at fixed points on the same underlying stride.
		actor.display_motion(Vector3.BACK*.04,0,.03)
		actor._player.advance(.25)
		var head := rig.find_bone("Head")
		var base := rig.get_bone_pose_rotation(head)
		for f in [.15,.69]:
			motion.phase = f
			motion.attention = 1.
			motion._process_modification_with_delta(.016)
			var angle := (base.inverse()*rig.get_bone_pose_rotation(head)).get_euler()
			check(angle.y*(1 if f<.5 else -1) > .06,entry.key+" missing head turn")
			check(absf(angle.z) > .025,entry.key+" missing tilt")
			# Restore the animated pose as the engine would after skinning.
			actor._player.seek(.25,true)
		actor.display_motion(actor.position+Vector3.RIGHT*.04,5,.03)
		motion._process_modification_with_delta(.03)
		check(motion.turn > 0.,entry.key+" head did not lead the turn")
		for i in 30:
			actor._player.advance(.03)
			motion._process_modification_with_delta(.03)
		check(motion.attention < .01,entry.key+" still looking away in pursuit")
		for role in ["attack","hit","die"]:
			actor.combat_pose(role,1.)
			actor._player.advance(.25)
			var authored := rig.get_bone_pose_rotation(head)
			motion._process_modification_with_delta(.03)
			check(rig.get_bone_pose_rotation(head).is_equal_approx(authored),entry.key+" changed "+role)
		actor.free()
	print("MEADOW_MOTION species=",rows.actors.size()," failures=",failures)
	quit(int(failures>0))
