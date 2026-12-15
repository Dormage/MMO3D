extends SceneTree
## Sample the final rendered skeleton while its modifier results are active.
## Run with godot --headless --path . --script tests/test_equipment_grip.gd

var player: CharacterBody3D
var samples := 0
var support_samples := 0
var grip_error := 0.0
var support_error := 0.0
var shield_error := 0.0


func _initialize() -> void:
	call_deferred("_run")


func _capture() -> void:
	var holder: Node3D = player._bow_holder if player._is_bow else player._holder
	var palm: Vector3 = holder.bone_world_transform() * holder.PALM
	grip_error = maxf(grip_error, palm.distance_to(holder.global_position))
	samples += 1
	if player.shield_motion.raised > 0.0:
		var shield = player._shield_holder
		var grip: Vector3 = shield.global_position + shield.global_basis.z * 0.065
		shield_error = maxf(shield_error,grip.distance_to(shield.bone_world_transform()*shield.PALM))
	var animator: AnimationPlayer = player._ap
	if animator.current_animation not in ["Thrust", "2H_Slash"]:
		return
	var t := animator.current_animation_position / animator.current_animation_length
	if t <= 0.18 or t >= 0.82:
		return
	var sk: Skeleton3D = player._sk
	var other: Vector3 = sk.global_transform * sk.get_bone_global_pose(sk.find_bone("LeftHand")) * holder.PALM
	var distance := (other - palm).cross(holder.global_basis.y).length()
	support_error = maxf(support_error, distance)
	support_samples += 1


func _run() -> void:
	player = load("res://player.tscn").instantiate()
	root.add_child(player)
	var camera := Camera3D.new()
	root.add_child(camera)
	camera.position = Vector3(0,12,10)
	camera.look_at(Vector3.ZERO)
	camera.current = true
	var trails := 0
	for i in 25:
		await physics_frame
	player.set_physics_process(false)
	player._sk.skeleton_updated.connect(_capture)
	player._ap.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	for i in player.LOADOUTS.size():
		player.debug_equip(i)
		for clip in ["Idle", "Walk", player._attack_clip]:
			player._ap.play(clip, 0.0)
			for k in 12:
				player._ap.seek(player._ap.get_animation(clip).length * k / 12.0, true)
				await process_frame
	var catalog: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/equipment.json"))
	for i in player.LOADOUTS.size():
		var key: String = player.LOADOUTS[i].weapon.trim_prefix("weapon_")
		var action: String = catalog[key].tiers["1"].get("skill","").trim_suffix("_t1")
		if action not in player.melee_motion.ACTIONS:
			continue
		player.debug_equip(i)
		player.play_attack(action)
		var traced := false
		for k in 30:
			player._ap.seek(player._ap.get_animation(player._attack_clip).length * k / 30.0, true)
			await process_frame
			if player._trail._mi.visible and player._trail._mesh.get_surface_count() == 1:
				traced = true
		player.stop_skill()
		if traced and not player._trail._mi.visible and player._trail._points.is_empty():
			trails += 1
		else:
			push_error("Missing or lingering trail for "+key)
	var shields := 0
	var dummy := PopulationActor.new()
	for key in ["round_shield","tower_shield","kite_shield","aspis"]:
		player.equip_item("main_hand","arming_sword",1)
		player.equip_item("off_hand",key,1)
		player._ap.play("Idle",0.0)
		player._ap.seek(0.1,true)
		await process_frame
		var shield = player._shield_holder
		var rest: Vector3 = shield.global_position
		var action: String = catalog[key].tiers["1"].skill.trim_suffix("_t1")
		var motion = player.shield_motion
		motion.begin(action,0.3,dummy)
		var statuses := {}
		if key != "aspis":
			statuses[motion.GUARDS[action]] = true
		for i in 10:
			motion.tick(0.03,statuses,action)
			await process_frame
		var advance: float = (shield.global_position-rest).dot(player._pivot.global_basis.z)
		if advance > 0.15 and shield.global_position.y > rest.y:
			shields += 1
		else:
			push_error("Shield failed to rise and advance "+key+" "+str(shield.global_position-rest))
		motion.tick(1.0,{},"")
		await process_frame
	dummy.free()
	print("Shield poses ",shields," grip error ",shield_error)
	print("Melee skill trails ",trails)
	print("Grip samples %d, support samples %d, maximum errors %.6f m and %.6f m" % [
		samples, support_samples, grip_error, support_error])
	var passed: bool = shields == 4 and shield_error < 0.001 and trails == 11 and samples >= player.LOADOUTS.size() * 36 and support_samples > 0
	quit(0 if passed and grip_error < 0.001 and support_error < 0.005 else 1)
