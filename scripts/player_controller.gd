extends CharacterBody3D
## Third-person controller rebuilt around three invariants:
##   1. gravity is integrated every physics frame, even while idle;
##   2. when not jumping, a downward ray from the capsule centre glues the
##      capsule bottom to the surface it hits (terrain, bridge, prop or building);
##   3. horizontal velocity is exactly zero when there is no input.
## All island-rim / land-mask / step-assist heuristics from the previous pass are
## deliberately gone: they were the source of the slow push and the odd climbing.

const WALK_STRIDE_M := 0.9552  # long-leg stride; right is the longer step
const WALK_CYCLE := 1.0       # authored Walk clip length
const WALK_BASE_SPEED := 2.0 * WALK_STRIDE_M / WALK_CYCLE  # 1.9104 m/s
const SPEED := WALK_BASE_SPEED * 2.0  # Offline default, also the calibrated turn rate.
const SPRINT := SPEED
const JUMP := 4.5
const GRAVITY := 20.0
const JUMP_BUFFER := 0.18
const MOUSE_SENS := 0.0032
const CAM_DIST := 4.4
const CAM_HEIGHT := 1.45
const ATTACK_CYCLE := 0.75
const CAPSULE_HALF := 0.85
const GLUE_EXTRA := 0.60
const FLOOR_SNAP := 0.55
## Keep the capsule origin a few millimetres above the sampled surface so the
## reported feet gap can never be microscopically negative on flat turf.
const FEET_CLEARANCE := 0.006
## Extra lift of the visible model above the capsule bottom.  The capsule stays
## glued to the terrain; this only raises the mesh so the boots read clear of
## the ground instead of intersecting it.
const FEET_LIFT := 0.10
const SelectionMarker := preload("res://scripts/selection_marker.gd")
const GatherMotion := preload("res://scripts/gather_motion.gd")
const WeaponHolder := preload("res://scripts/weapon_holder.gd")
const WeaponTrail := preload("res://scripts/weapon_trail.gd")
const Tuning := preload("res://scripts/combat_tuning.gd")
const SkillFx := preload("res://scripts/skill_fx.gd")
const HitFlinch := preload("res://scripts/boss_flinch.gd")
var flinch: HitFlinch
const SoleSampleCache := preload("res://scripts/sole_sample_cache.gd")
signal equipment_changed

const Gear := preload("res://scripts/equipment.gd")
var equipment := {"main_hand": ["arming_sword", 1]}
var look := 0
signal look_changed

func set_look(code: int) -> void:
	if not Gear.Style.valid(code) or look == code:
		return
	look = code
	if _sk:
		Gear.Style.apply(_sk.get_node("Body"),code)
		look_changed.emit()

## Preserve the original seven keyboard presets.
const LOADOUTS := [
	{"id": "sword", "label": "Arming sword", "weapon": "weapon_arming_sword",
		"clip": "1H_Slash", "duration": 0.95, "tip": 0.84, "grip": Vector3.ZERO,
		"offhand": "", "shield_grip": Vector3.ZERO},
	{"id": "longsword", "label": "Longsword", "weapon": "weapon_longsword",
		"clip": "2H_Slash", "duration": 1.15, "tip": 1.00, "grip": Vector3.ZERO,
		"idle_grip": Vector3(0, 0, 20), "offhand": "", "shield_grip": Vector3.ZERO},
	{"id": "spear", "label": "Long spear", "weapon": "weapon_long_spear",
		"clip": "Thrust", "duration": 1.05, "tip": 1.68, "grip": Vector3.ZERO,
		"offhand": "", "shield_grip": Vector3.ZERO},
	{"id": "staff", "label": "Curse staff", "weapon": "weapon_curse_staff",
		"clip": "Cast", "duration": 1.10, "tip": 1.33, "grip": Vector3.ZERO,
		"offhand": "", "shield_grip": Vector3.ZERO},
	{"id": "sword_shield", "label": "Sword & shield", "weapon": "weapon_arming_sword",
		"clip": "SwordShield", "duration": 1.10, "tip": 0.84, "grip": Vector3.ZERO,
		"offhand": "shield_round", "shield_grip": Vector3(0, 180, 0)},
	{"id": "bow_great", "label": "Great bow", "weapon": "weapon_great_bow",
		"clip": "BowShot", "duration": 1.00, "tip": 0.85, "grip": Vector3.ZERO,
		"idle_grip": Vector3(-35, 0, 55), "bow": true, "trail_style": "bow",
		"offhand": "", "shield_grip": Vector3.ZERO},
	{"id": "bow_recurve", "label": "Recurve bow", "weapon": "weapon_recurve_bow",
		"clip": "BowShot", "duration": 1.00, "tip": 0.725, "grip": Vector3.ZERO,
		"idle_grip": Vector3(0, 0, 0), "bow": true, "trail_style": "bow",
		"offhand": "", "shield_grip": Vector3.ZERO},
	{"id": "katana", "weapon": "weapon_katana", "clip": "1H_Slash", "duration": 0.83, "tip": 0.89},
	{"id": "scimitar", "weapon": "weapon_scimitar", "clip": "1H_Slash", "duration": 0.86, "tip": 0.83},
	{"id": "flail", "weapon": "weapon_flail", "clip": "1H_Slash", "duration": 1.14, "tip": 0.66},
	{"id": "mace", "weapon": "weapon_mace", "clip": "1H_Slash", "duration": 1.02, "tip": 0.6},
	{"id": "waraxe", "weapon": "weapon_waraxe", "clip": "1H_Slash", "duration": 1.09, "tip": 0.68},
	{"id": "trident", "weapon": "weapon_trident", "clip": "Thrust", "duration": 1.08, "tip": 1.5},
	{"id": "scythe", "weapon": "weapon_scythe", "clip": "2H_Slash", "duration": 1.24, "tip": 1.3},
	{"id": "loop_staff", "weapon": "weapon_loop_staff", "clip": "Cast", "duration": 1.1, "tip": 1.25},
	{"id": "s_staff", "weapon": "weapon_s_staff", "clip": "Cast", "duration": 1.1, "tip": 1.23},
	{"id": "pickaxe", "weapon": "weapon_pickaxe", "clip": "2H_Slash", "duration": 1.25, "tip": 0.90},
	{"id": "woodcutting_axe", "weapon": "weapon_woodcutting_axe", "clip": "2H_Slash", "duration": 1.2, "tip": 1.10},
	{"id": "unarmed", "weapon": "weapon_", "clip": "Punch", "duration": 0.8, "tip": 0.1},
]

var _pivot: Node3D
var _model: Node3D
var _holder: Node3D
var _shield_holder: Node3D
var _bow_holder: Node3D
var armor_motion := preload("res://scripts/armor_motion.gd").new()
var shield_motion := preload("res://scripts/shield_motion.gd").new()
var melee_motion := preload("res://scripts/melee_motion.gd").new()
var gather_rig := preload("res://scripts/gather_rig.gd").new()
var cast_motion := preload("res://scripts/cast_motion.gd").new()
var carry := preload("res://scripts/back_carry.gd").new()
var _grip_pose: SkeletonModifier3D
var _weapon: Node3D
var _weapon_rest := Vector3.ONE
var _swell := 0.0
var _held_speed := 0.0
var _hold := 0
var _follow := 0.0
var _buffered_rate := 0.0
var _shield: Node3D
var _is_bow := false
var _trail_style := "slash"
var _trail: Node3D
var inspection_freeze := false
var defeated := false
var gear_speed := 1.0
var _frozen_anim_speed := 1.0
var _loadout_index := 0
var _attack_clip := "1H_Slash"
var _attack_duration := 0.95
var _weapon_tip := 0.84
var _arc_base := PackedVector3Array()
var _arc_tip := PackedVector3Array()
var _arc_ready := false
var _arc_gen := 0
var _camera: Camera3D
var _ap: AnimationPlayer
var _sk: Skeleton3D
var _attacking := false
var _settle_timer := 0.0
const ATTACK_SETTLE := 0.16
var _cam_yaw := 0.0
var _cam_pitch := -0.18
var _scripted := Vector2.ZERO
var _jump_requested := false
var _jump_buffer := 0.0
var _spawn_y := 0.0
var _current_clip := ""
var _grounded := false
var _jump_glue_skip := 0.0
var _model_low := 0.0
var _foot_bones: Array[int] = []
var _sole_cache := SoleSampleCache.new()
var _marker: SelectionMarker
var _rim_meshes: Array[MeshInstance3D] = []
var _rim_material: ShaderMaterial
## Click-to-move.  The agent owns the path; the controller still performs the
## actual move_and_slide so terrain slope, bridges and building collision apply.
var _nav_agent: NavigationAgent3D
## Cached nav_world, found by group, used to veto steps into water.
var _water_nav: Node = null
var _prof_move_us := 0
var _prof_water_us := 0
var _perf_enabled := false
var _prof_ticks := 0
var _prof_player_us := 0
var _prof_glue_us := 0
var _prof_sole_us := 0
var _prof_sole_calls := 0
var _prof_distance_xz := 0.0
var _path_calls := 0
var _guard_tick := 0
var _nav_active := false
const TURN_SPEED := deg_to_rad(810.0)
const TURN_ACCEL := deg_to_rad(9000.0)
var _turn_speed := 0.0
var _turn_goal := NAN
var bone_bound := false
var _walk_latch := 0.0
var _nav_wait := 0.0
var _nav_target := Vector3.ZERO
var _nav_started_ms := 0
var _nav_path := PackedVector3Array()
var _nav_index := 0
var _nav_stuck := 0.0
var _blocked_time := 0.0
var _stuck_total := 0.0
var _repaths := 0
var _steps := 0
var _attacks := 0
var _step_cooldown := 0.0


var preview_only := false
# Shared dimensions for skill visuals targeting a consenting duel opponent.
var model_height := 1.8
var body_radius := .4
var network: Node

func apply_inventory(worn: Dictionary) -> void:
	if equipment == worn:
		return
	var before := equipment
	equipment = worn.duplicate(true)
	for slot in ["helmet","chest","legs","boots","back","neck","ring","ring2"]:
		if before.get(slot) != equipment.get(slot):
			var pair: Array = equipment.get(slot,["",1])
			Gear.wear(_sk,slot,pair[0],pair[1])
	if before.get("main_hand") != equipment.get("main_hand") or before.get("off_hand") != equipment.get("off_hand"):
		for i in LOADOUTS.size():
			if LOADOUTS[i].weapon == "weapon_" + weapon_key():
				_equip_loadout(i,true)
				return
	equipment_changed.emit()


func _ready() -> void:
	if preview_only:
		set_physics_process(false)
		set_process_unhandled_input(false)
		_build_visual()
		_play("Idle")
		_ap.advance(0)
		_fit_model_to_capsule()
		return
	_perf_enabled = OS.get_environment("PERF_LOG") == "1"
	collision_layer = 4
	collision_mask = 3
	up_direction = Vector3.UP
	floor_snap_length = 0.75
	floor_max_angle = deg_to_rad(60.0)
	floor_stop_on_slope = true
	floor_constant_speed = true
	_build_visual()
	_build_selection()
	_build_camera()
	_build_nav_agent()
	for i in 3:
		await get_tree().physics_frame
	_snap_to_ground()
	_fit_model_to_capsule()
	_play("Idle")
	if DisplayServer.get_name() != "headless":
		# Click-to-move RPG: cursor stays free for world clicks.
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	await get_tree().process_frame
	_fit_model_to_capsule()


func _snap_to_ground() -> void:
	# Ask the map where to stand.  The previous world hardcoded (-2, 26); an
	# authored world must supply its own spawn or the player drops into a roof.
	var sp := Vector3(-2.0, 0.0, 26.0)
	var mp := get_parent().get_node_or_null("Map")
	if mp != null and mp.has_method("spawn_point"):
		sp = mp.call("spawn_point")
	var q := PhysicsRayQueryParameters3D.create(
			Vector3(sp.x, sp.y + 50.0, sp.z), Vector3(sp.x, sp.y - 50.0, sp.z), 3)
	# The world's collision is created in Map._ready().  A single ray here can
	# land before those bodies reach the physics server, miss, and drop the
	# player at y=0 -- which buries his legs in an authored terrain that sits
	# metres higher.  Retry across physics frames until the ground answers.
	var gy := NAN
	for _attempt in 16:
		if mp != null and mp.has_method("spawn_point"):
			var fresh: Vector3 = mp.call("spawn_point")
			sp = fresh
			q = PhysicsRayQueryParameters3D.create(
					Vector3(sp.x, sp.y + 50.0, sp.z), Vector3(sp.x, sp.y - 50.0, sp.z), 3)
		var h := get_world_3d().direct_space_state.intersect_ray(q)
		if not h.is_empty():
			gy = float(h["position"].y)
			break
		await get_tree().physics_frame
	if is_nan(gy):
		push_warning("player: ground ray missed at %s; using spawn height" % str(sp))
		gy = sp.y
	global_position = Vector3(sp.x, gy + FEET_CLEARANCE, sp.z)
	velocity = Vector3.ZERO
	_spawn_y = global_position.y
	if _pivot != null:
		_pivot.rotation.y = PI
	print("PLAYER_SPAWN pos=%s ground=%.4f capsule_bottom=%.4f" % [
		global_position, gy, global_position.y])


func _build_visual() -> void:
	_pivot = Node3D.new()
	_pivot.name = "ModelPivot"
	add_child(_pivot)
	# GlbUtil falls back to a raw GLTF parse when there is no .import cache,
	# which is always the case in a freshly created project.
	_model = preload("res://scripts/glb_util.gd").instantiate("res://assets/models/player/player_animated.glb")
	if _model == null:
		push_error("player: model could not be loaded")
		return
	_pivot.add_child(_model)
	_sk = _model.find_child("Skeleton3D", true, false) as Skeleton3D
	if _sk != null:
		if look:
			Gear.Style.apply(_sk.get_node("Body"),look)
		for i in _sk.get_bone_count():
			var bn := String(_sk.get_bone_name(i)).to_lower()
			if bn.contains("foot") or bn.contains("toe"):
				_foot_bones.append(i)
	_ap = _model.find_child("AnimationPlayer", true, false) as AnimationPlayer
	if _ap != null:
		# Imported clips must not translate the visible model independently of
		# the capsule.  Root motion was a candidate for the slow drift.
		_ap.root_motion_track = NodePath()
	var fix: Node = load("res://scripts/idle_pose_fix.gd").new()
	fix.set("clips", PackedStringArray(["Idle", "Cast", "Punch"]))
	fix.set("enabled", true)
	fix.cast_motion = cast_motion
	_sk.add_child(fix)
	melee_motion.actor = self
	_sk.add_child(melee_motion)
	gather_rig.actor = self
	_sk.add_child(gather_rig)
	armor_motion.actor = self
	_sk.add_child(armor_motion)
	shield_motion.actor = self
	_sk.add_child(shield_motion)
	# Before the grips, so weapon and shield follow a staggered body.
	flinch = HitFlinch.new()
	_sk.add_child(flinch)
	flinch.setup("hero")
	flinch.tall = model_height
	flinch.fit_rig(_sk,model_height,_pivot.global_basis.orthonormalized())
	_grip_pose = preload("res://scripts/grip_pose.gd").new()
	_grip_pose.actor = self
	_sk.add_child(_grip_pose)
	# Right-hand weapon holder and left-hand shield holder.  Both are custom
	# pose followers, not BoneAttachment3D: the holder runs after the animation
	# and after the skeleton modifiers, so the grip is never one frame late.
	_holder = WeaponHolder.new()
	_holder.melee_motion = melee_motion
	_holder.gather_rig = gather_rig
	_holder.cast_motion = cast_motion
	_holder.name = "WeaponHolder"
	_holder.set("bone", "RightHand")
	_holder.actor = self
	_sk.add_child(_holder)
	_shield_holder = WeaponHolder.new()
	_shield_holder.shield_motion = shield_motion
	_shield_holder.name = "ShieldHolder"
	_shield_holder.set("bone", "LeftHand")
	_shield_holder.actor = self
	_sk.add_child(_shield_holder)
	_bow_holder = WeaponHolder.new()
	_bow_holder.melee_motion = melee_motion
	_bow_holder.name = "BowHolder"
	_bow_holder.set("bone", "RightHand")
	_bow_holder.actor = self
	_sk.add_child(_bow_holder)
	for gi in _model.find_children("*", "MeshInstance3D", true, false):
		(gi as MeshInstance3D).cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	_equip_loadout(0)
	_trail = WeaponTrail.new()
	_trail.name = "WeaponTrail"
	add_child(_trail)
	_trail.setup(_holder, _weapon_tip)
	_trail.measure_tip(_weapon)
	_sk.skeleton_updated.connect(_sample_swing)
	_trail.set_anchor(_pivot)
	if _ap != null:
		for nm: String in ["Idle", "Walk"]:
			var a := _ap.get_animation(nm)
			if a != null:
				a.loop_mode = Animation.LOOP_LINEAR
		_center_clips()
		var library := _ap.get_animation_library("")
		GatherMotion.install(library)
		melee_motion.install(library)
		if not library.has_animation("Cast"):
			var cast := _ap.get_animation("Idle").duplicate() as Animation
			cast.length = 1.1
			cast.loop_mode = Animation.LOOP_NONE
			library.add_animation("Cast", cast)
		_ap.animation_finished.connect(_on_anim_finished)
	_sole_cache.build(_model, _sk, _foot_bones, _is_weapon_part)


## The main hand's item, or "" for bare hands.
func weapon_key() -> String:
	return equipment.get("main_hand",["",1])[0]


func equip_item(slot: String, key: String, tier: int) -> void:
	if key.is_empty():
		equipment.erase(slot)
	else:
		equipment[slot] = [key, tier]
	if slot == "main_hand" or slot == "off_hand":
		var main := weapon_key()
		if not Gear.can_shield(main):
			equipment.erase("off_hand")
		for i in LOADOUTS.size():
			if LOADOUTS[i].weapon == "weapon_" + main:
				_equip_loadout(i, true)
				return
	else:
		Gear.wear(_sk, slot, key, tier)
	equipment_changed.emit()


func _equip_loadout(index: int, from_panel := false) -> void:
	if index < 0 or index >= LOADOUTS.size():
		return
	if _attacking or _settle_timer > 0.0:
		_settle_timer = 0.0
		_attacking = false
		if _marker:
			_marker.show_symbols(true)
		_show_weapon(false)
		_current_clip = ""
		if _ap != null:
			_ap.play("Idle", 0.10)
			_ap.speed_scale = 1.0
	_loadout_index = index
	var data: Dictionary = LOADOUTS[index]
	var key: String = data.weapon.trim_prefix("weapon_")
	if not from_panel:
		if key.is_empty():
			equipment.erase("main_hand")
		else:
			equipment.main_hand = [key, 1]
		equipment.erase("off_hand")
		if index == 4:
			equipment.off_hand = ["round_shield", 1]
	_attack_clip = "SwordShield" if equipment.has("off_hand") and data.clip not in ["Cast","Thrust","2H_Slash","Punch"] and not data.get("bow",false) else String(data["clip"])
	_attack_duration = float(data["duration"])
	_weapon_tip = float(data["tip"])
	if _holder == null:
		return
	for c in _holder.get_children():
		c.free()
	for c in _shield_holder.get_children():
		c.free()
	for c in _bow_holder.get_children():
		c.free()
	_is_bow = bool(data.get("bow", false))
	_trail_style = String(data.get("trail_style", "slash"))
	var target_holder := _bow_holder if _is_bow else _holder
	if _attack_clip == "Thrust":
		_trail_style = "thrust"
	elif _attack_clip == "Cast":
		_trail_style = "cast"
	elif _attack_clip == "2H_Slash":
		_trail_style = "heavy"
	target_holder.pivot = _pivot
	target_holder.motion = _attack_clip
	target_holder.design = key
	_weapon = null
	_swell = 0.0
	if key.is_empty():
		pass
	elif key in ["pickaxe", "woodcutting_axe"]:
		_weapon = Gear.tool(key)
	else:
		_weapon = preload("res://scripts/glb_util.gd").instantiate("res://assets/models/weapons/%s.glb" % String(data["weapon"]))
	if _weapon != null:
		_weapon_rest = _weapon.scale
		_weapon.name = "Weapon_" + String(data["id"])
		target_holder.add_child(_weapon)
		Gear.Aura.apply(_weapon, equipment.main_hand[1])
	var idle_grip: Vector3 = data.get("idle_grip", data.get("grip", Vector3.ZERO) if _is_bow else Vector3(0, 0, 90))
	target_holder.grip_rotation_by_clip = {
		"default": data.get("grip", Vector3.ZERO), "Idle": idle_grip, "Walk": idle_grip,
		"StartWalk": idle_grip,
	}
	if data.has("attack_grip"):
		target_holder.grip_rotation_by_clip[_attack_clip] = data["attack_grip"]
	if _is_bow:
		target_holder.grip_rotation_by_clip[_attack_clip] = data.get("grip", Vector3.ZERO)
	_holder.visible = _weapon != null and not _is_bow
	_bow_holder.visible = _is_bow
	shield_motion.reset()
	_shield = null
	if equipment.has("off_hand"):
		var shield_key: String = equipment.off_hand[0]
		var model := "shield_" + shield_key.trim_suffix("_shield")
		_shield = preload("res://scripts/shield_forge.gd").build(model, equipment.off_hand[1])
		_shield_holder.add_child(_shield)
		_shield_holder.pivot = _pivot
		_shield_holder.motion = "Shield"
		_shield_holder.design = shield_key
		Gear.Aura.apply(_shield, equipment.off_hand[1])
	_rest_hands()
	equipment_changed.emit()
	_shield_holder.visible = _shield != null
	if _weapon != null:
		for gi in _weapon.find_children("*", "MeshInstance3D", true, false):
			(gi as MeshInstance3D).cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	if _trail != null:
		var level: int = equipment.get("main_hand",["",1])[1]
		var tint: Color = Gear.Aura.COLORS[level - 1] if level > 1 else Color(1, 0.56, 0.1)
		_trail.setup(target_holder, _weapon_tip, tint, level)
		if _weapon != null and _trail_style not in ["cast","bow"]:
			_trail.measure_tip(_weapon)
		_trail.set_anchor(_pivot)
		_trail.set_active(false)
	print("WEAPON_EQUIPPED slot=%d id=%s weapon=%s clip=%s duration=%.2f tip=%.2f" % [
		index, String(data["id"]), String(data["weapon"]), _attack_clip,
		_attack_duration, _weapon_tip])


## Fingers close around what is held. An empty hand stays open.
func _rest_hands() -> void:
	_grip_pose.right = _weapon != null
	_grip_pose.left = equipment.has("off_hand")


func _show_weapon(on: bool, trail := false) -> void:
	if _holder != null:
		_holder.visible = on and _weapon != null and not _is_bow
	if _bow_holder != null:
		_bow_holder.visible = on and _is_bow
	if _shield_holder != null:
		_shield_holder.visible = on and _shield != null
	if _trail != null and _trail.has_method("set_active"):
		_trail.set_active(on and trail)


# The imported shot leads with the left arm. Reflect the full pose in the
# rig's sagittal plane, once per shared clip, so the left hand draws instead.
func _mirror_bow_shot(clip: Animation) -> void:
	if clip.has_meta("right_hand_bow"):
		return
	for track in clip.get_track_count():
		var path := str(clip.track_get_path(track))
		if ":Left" in path:
			clip.track_set_path(track, NodePath(path.replace(":Left", ":Right")))
		elif ":Right" in path:
			clip.track_set_path(track, NodePath(path.replace(":Right", ":Left")))
		for key in clip.track_get_key_count(track):
			match clip.track_get_type(track):
				Animation.TYPE_ROTATION_3D:
					var q: Quaternion = clip.track_get_key_value(track, key)
					clip.track_set_key_value(track, key, Quaternion(q.x, -q.y, -q.z, q.w))
				Animation.TYPE_POSITION_3D:
					var pos: Vector3 = clip.track_get_key_value(track, key)
					pos.x = -pos.x
					clip.track_set_key_value(track, key, pos)
	clip.set_meta("right_hand_bow", true)


# The imported rig maps local X/Y to the ground plane and Z to height.
# Keep horizontal root motion on the capsule, including during the shield leap.
func _center_clips() -> void:
	for clip in ["Idle", "Walk", "StartWalk", "1H_Slash", "2H_Slash", "SwordShield", "Thrust", "BowShot"]:
		if clip in ["Walk", "StartWalk"] and OS.get_environment("WALK_NO_FLAT") == "1":
			continue
		if not _ap.has_animation(clip):
			continue
		var animation := _ap.get_animation(clip)
		if clip == "BowShot":
			_mirror_bow_shot(animation)
		var track := animation.find_track(^"Armature/Skeleton3D:Hips", Animation.TYPE_POSITION_3D)
		if track < 0 or animation.track_get_key_count(track) == 0:
			continue
		var count := animation.track_get_key_count(track)
		var root: Vector3 = animation.track_get_key_value(track, 0)
		root.x = 0.0
		root.y = 0.0
		if clip == "SwordShield":
			# Shared clip. Keep the original anticipation, flight and landing
			# compression once, even when more players enter the scene.
			if not animation.has_meta("shield_leap"):
				for i in count:
					var z: float = animation.track_get_key_value(track,i).z
					# Local -Z is up. Lower the fighting stance to plant the
					# boots and shorten the airborne part of the running jump.
					var phase := animation.track_get_key_time(track,i)/animation.length
					var settle := .10*smoothstep(.67,.87,phase)
					root.z = z + .235 + settle + .58*maxf(0.,-z-1.30)
					animation.track_set_key_value(track,i,root)
				animation.set_meta("shield_leap",true)
			continue
		if clip == "Idle":
			for i in count:
				var pos: Vector3 = animation.track_get_key_value(track, i)
				root.z = maxf(root.z, pos.z)
		for i in count:
			animation.track_set_key_value(track, i, root)


## Sample the real weapon-tip path out of the current attack clip, in
## ModelPivot space.  The trail then draws a smooth arc regardless of frame rate.
## AnimationPlayer seek only refreshes bone poses on the next process frame, so
## this is an async deferred pass, never a synchronous loop inside _ready.
func _precompute_attack_arc() -> void:
	_arc_gen += 1
	_arc_ready = false
	_arc_base.clear()
	_arc_tip.clear()
	call_deferred("_precompute_attack_arc_async", _arc_gen)


func _precompute_attack_arc_async(gen: int) -> void:
	if gen != _arc_gen:
		return
	if _ap == null or _holder == null or _weapon == null or _attack_clip.is_empty():
		return
	var anim := _ap.get_animation(_attack_clip)
	if anim == null or anim.length <= 0.001:
		return
	var old := _ap.current_animation
	var old_speed := _ap.speed_scale
	_show_weapon(true)
	_ap.play(_attack_clip, 0.0)
	for i in 97:
		if gen != _arc_gen:
			return
		var t := anim.length * float(i) / 96.0
		_ap.seek(t, true)
		await get_tree().process_frame
		if gen != _arc_gen:
			return
		if _holder.has_method("_update"):
			_holder.call("_update")
		var b := _holder.global_transform * Vector3(0.0, _weapon_tip * 0.72, 0.0)
		var tip := _holder.global_transform * Vector3(0.0, _weapon_tip, 0.0)
		_arc_base.append(_pivot.global_transform.affine_inverse() * b)
		_arc_tip.append(_pivot.global_transform.affine_inverse() * tip)
	if gen != _arc_gen:
		return
	_ap.play(old if not old.is_empty() else "Idle", 0.0)
	_ap.speed_scale = old_speed
	_show_weapon(true, false)
	# The authored wrist flips produce a few 90-degree steps in the raw tip
	# samples.  Three light passes keep the real arc but remove the wire-loop
	# corners that read as a broken prop at 22 m.
	for _pass in range(3):
		var sb := _arc_base.duplicate()
		var st := _arc_tip.duplicate()
		for i in range(1, _arc_tip.size() - 1):
			sb[i] = (_arc_base[i - 1] + _arc_base[i] * 2.0 + _arc_base[i + 1]) * 0.25
			st[i] = (_arc_tip[i - 1] + _arc_tip[i] * 2.0 + _arc_tip[i + 1]) * 0.25
		_arc_base = sb
		_arc_tip = st
	if _trail != null:
		_trail.set_arc(_arc_base, _arc_tip, _pivot)
	_arc_ready = true
	var path_len := 0.0
	for i in range(1, _arc_tip.size()):
		path_len += _arc_tip[i].distance_to(_arc_tip[i - 1])
	print("ATTACK_ARC clip=%s samples=%d path=%.3f m" % [
		_attack_clip, _arc_tip.size(), path_len])


func _is_weapon_part(n: Node) -> bool:
	var p := n
	while p != null and p != _model:
		var pn := String(p.name)
		if pn == "WeaponHolder" or pn == "ShieldHolder":
			return true
		if pn.to_lower().contains("sword") or pn.to_lower().contains("weapon"):
			return true
		p = p.get_parent()
	return false


func _build_selection() -> void:
	_marker = SelectionMarker.new()
	_marker.name = "SelectionMarker"
	add_child(_marker)
	var rim := ShaderMaterial.new()
	rim.shader = load("res://shaders/player_rim.gdshader")
	_rim_material = rim
	for n in _model.find_children("*", "MeshInstance3D", true, false):
		var mi := n as MeshInstance3D
		if mi == null:
			continue
		mi.material_overlay = rim
		_rim_meshes.append(mi)


func set_selection_enabled(on: bool) -> void:
	if _marker != null:
		_marker.visible = on
	for mi in _rim_meshes:
		mi.material_overlay = _rim_material if on else null


func _build_camera() -> void:
	_camera = Camera3D.new()
	_camera.name = "PlayerCamera"
	_camera.near = 0.05
	_camera.far = 500.0
	_camera.fov = 65.0
	add_child(_camera)
	# Not current: the RPG camera in game_controller.gd is the game camera.
	_camera.current = false
	_camera.global_position = global_position + Vector3(0, CAM_HEIGHT + 1.0, CAM_DIST)


func _lowest_mesh_point() -> float:
	if _model == null:
		return 1.0e20
	var low := 1.0e20
	for n in _model.find_children("*", "MeshInstance3D", true, false):
		var mi := n as MeshInstance3D
		if mi.mesh == null or _is_weapon_part(mi):
			continue
		for s in mi.mesh.get_surface_count():
			var arr := mi.mesh.surface_get_arrays(s)
			if arr.is_empty():
				continue
			var vs: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]
			for v in vs:
				low = minf(low, (mi.global_transform * v).y)
	return low


func _fit_model_to_capsule() -> void:
	if _model == null or _pivot == null:
		return
	var low := _lowest_mesh_point()
	if low > 1.0e19:
		return
	# The capsule's bottom sits at the CharacterBody origin because its
	# CollisionShape3D is at local y=+0.85 for a 1.7 m capsule.  Therefore the
	# sole target is global_position.y, NOT global_position.y+half_height.
	# Measure the deformed sole vertices, not the long tunic hem: using the
	# absolute mesh minimum made the boots hang ~0.08 m above the ground.
	var sole := _sole_lowest_world()
	if sole > 1.0e19:
		sole = low
	_pivot.position.y += global_position.y - sole + FEET_LIFT
	_model_low = _lowest_mesh_point()
	print("PLAYER_MODEL_FIT sole=%.4f mesh_low=%.4f capsule_bottom=%.4f pivot_offset=%.4f" % [
		_sole_lowest_world(), _model_low, global_position.y, _pivot.position.y])


func _sole_lowest_world() -> float:
	var started := Time.get_ticks_usec() if _perf_enabled else 0
	var low := _sole_cache.lowest_world(_sk)
	if _perf_enabled:
		_prof_sole_us += Time.get_ticks_usec() - started
		_prof_sole_calls += 1
	return low


func _levitating() -> bool:
	return equipment.has("back") and equipment.back[0] == "relic_black_dragon"

func _fit_model_sole_only() -> void:
	if _levitating():
		return
	# A movement correction or a dodge can arrive while both feet are in
	# the air. Don't carry the leap into the walk as a negative pivot offset.
	if _ap and _ap.current_animation == "SwordShield":
		return
	if _pivot == null or _sk == null:
		return
	var sole := _sole_lowest_world()
	if sole > 1.0e19:
		return
	var correction := global_position.y - sole + FEET_LIFT
	if _attack_clip == "SwordShield" and absf(correction) > .25:
		return
	_pivot.position.y += correction


func _glue_to_surface() -> void:
	if _jump_glue_skip > 0.0:
		_jump_glue_skip -= get_physics_process_delta_time()
		return
	if velocity.y > 0.05:
		_grounded = false
		return
	# Ray from the capsule centre, length half-height + 0.6.  The bottom of the
	# capsule is at the CharacterBody origin, so setting global_position.y to the
	# hit point puts the capsule bottom exactly on the surface.
	var origin := global_position + Vector3(0.0, CAPSULE_HALF, 0.0)
	var q := PhysicsRayQueryParameters3D.create(
			origin, origin + Vector3(0.0, -(CAPSULE_HALF + GLUE_EXTRA), 0.0), 3)
	q.exclude = [get_rid()]
	var h := get_world_3d().direct_space_state.intersect_ray(q)
	if not h.is_empty():
		# On the city's long slopes the centre ray lies below the point
		# supporting the capsule. Snapping to it pushes us downhill each tick.
		var floor_y := float(h["position"].y) + FEET_CLEARANCE
		if _water_nav != null and _water_nav.get("cache_id")=="ruins2" and is_on_floor() and get_floor_normal().y<0.99:
			floor_y = maxf(floor_y,global_position.y)
		global_position.y = floor_y
		velocity.y = 0.0
		_grounded = true
	else:
		_grounded = false


func set_inspection_freeze(on: bool) -> void:
	if inspection_freeze == on:
		return
	inspection_freeze = on
	if _ap != null:
		if on:
			_frozen_anim_speed = _ap.speed_scale
			_ap.speed_scale = 0.0
		else:
			_ap.speed_scale = _frozen_anim_speed


func _unhandled_input(event: InputEvent) -> void:
	if inspection_freeze or defeated or get_tree().has_group("rpg_modal"):
		return
	# Camera-relative mouse look is disabled in the RPG camera mode.  WASD still
	# works and cancels any active click path.
	if event is InputEventKey and event.pressed and event.keycode == Controls.key(KEY_X):
		cancel_path()
	elif event is InputEventKey and event.pressed and not event.echo:
		var slot := Controls.slot(event.keycode)
		if slot >= 0 and slot < 7:
			if RegionState.fitting_room:
				_equip_loadout(slot)
			else:
				RegionState.inventory.shortcut(slot,LOADOUTS[slot].weapon.trim_prefix("weapon_"))
	elif event is InputEventMouseButton and event.pressed \
			and event.button_index == MOUSE_BUTTON_RIGHT:
		_attacks += 1
		play_attack()


# Turn only the visual pivot. Finish short turns even when the path ends
# or two consecutive network samples have the same position.
func _turn_walking(direction: Vector3, delta: float) -> void:
	if _attacking or defeated:
		_turn_goal = NAN
		_turn_speed = 0.0
		return
	if direction.x != 0.0 or direction.z != 0.0:
		_turn_goal = atan2(direction.x, direction.z)
	if is_nan(_turn_goal):
		return
	var yaw := _pivot.rotation.y
	var remaining := angle_difference(yaw, _turn_goal)
	# Keep turning the same way if a near-reversal straddles the +/-PI seam.
	if absf(remaining) > deg_to_rad(174.0) and remaining * _turn_speed < 0.0:
		remaining -= signf(remaining) * TAU
	var braking_speed := sqrt(2.0 * TURN_ACCEL * absf(remaining))
	var target_speed := signf(remaining) * minf(TURN_SPEED, braking_speed)
	var previous := _turn_speed
	_turn_speed = move_toward(previous, target_speed, TURN_ACCEL * delta)
	var step := (previous + _turn_speed) * 0.5 * delta
	if is_zero_approx(remaining) or (step * remaining > 0.0 and absf(step) >= absf(remaining)):
		_pivot.rotation.y = _turn_goal
		_turn_goal = NAN
		_turn_speed = 0.0
	else:
		_pivot.rotation.y = yaw + step


func apply_server_position(pos: Vector3, delta: float, route_active := false, facing_step := Vector3.INF) -> void:
	# Network replicas skip the local input/physics loop. Advance their visual
	# follow-through here so an attack cannot leave them frozen on its last pose.
	if preview_only:
		_advance_settle(delta)
		_update_attack_trail()
	if defeated:
		global_position = pos
		return
	var motion := pos - global_position
	global_position = pos
	velocity = motion / delta
	var distance := Vector2(motion.x, motion.z).length()
	var walking := distance > 0.0001 and distance < 1.5
	# Movement can now overlap the execution/follow-through of a committed
	# attack. Release the visual pose only. Combat still resolves on its clock.
	if walking and (route_active or (network != null and network.pending_move >= 0)):
		if _attacking or _settle_timer > 0.0:
			stop_skill()
	var pace := minf(distance / delta, SPEED * 4.0) if walking else 0.0
	var heading := facing_step if facing_step.is_finite() else motion
	_turn_walking(heading if walking else Vector3.ZERO, delta * pace / SPEED if walking else delta)
	if walking:
		_fit_model_sole_only()
	# Preserve stride through repeated samples without predicting position or facing.
	_update_animation(Vector2.UP if walking or (route_active and _current_clip == "Walk") else Vector2.ZERO, pace)


var _move_heading := Vector3.ZERO
var _consumed_keys := Vector3.ZERO

func keyboard_heading() -> Vector3:
	if get_tree().has_group("rpg_modal"):
		return Vector3.ZERO
	var axis := Vector3(float(Controls.held(KEY_D))-float(Controls.held(KEY_A)),0,
			float(Controls.held(KEY_S))-float(Controls.held(KEY_W)))
	return (Basis(Vector3.UP,_cam_yaw)*axis).normalized()

func movement_heading() -> Vector3:
	var keys := keyboard_heading()
	if not keys.is_zero_approx():
		return keys
	return _move_heading if not _move_heading.is_zero_approx() else _pivot.global_basis.z.normalized()

func consume_walk_input() -> void:
	# A held key is the old movement, not a new order every physics tick.
	_consumed_keys = keyboard_heading()
	if network:
		network.steering = false

func _physics_process(delta: float) -> void:
	# Portraits and remote replicas never integrate local movement or gravity.
	if preview_only:
		set_physics_process(false)
		return
	var _t_player := Time.get_ticks_usec() if _perf_enabled else 0
	if _perf_enabled:
		_prof_ticks += 1
	if inspection_freeze or defeated or bone_bound:
		if network != null and network.steering:
			network.stop()
		# Inspection camera holds the player at the exact transform, velocity
		# and animation state.  Do not gravity-step, cancel a path or re-ground.
		velocity = Vector3.ZERO
		if _perf_enabled:
			_prof_player_us += Time.get_ticks_usec() - _t_player
		return
	_advance_settle(delta)
	if _attacking or _settle_timer > 0.0:
		_scripted = Vector2.ZERO
	var input := _scripted
	var modal := get_tree().has_group("rpg_modal")
	var keys := keyboard_heading()
	if not keys.is_equal_approx(_consumed_keys):
		_consumed_keys = Vector3.ZERO
	if input == Vector2.ZERO and not modal and _consumed_keys.is_zero_approx():
		var local := Basis(Vector3.UP,-_cam_yaw)*keys
		input = Vector2(local.x,-local.z)
	# Any manual input immediately cancels a click path.
	if input.length() > 0.01 and _nav_active:
		cancel_path()
	# Online directional input must reach the server to break a cast.
	if network == null and (_attacking or _settle_timer > 0.0):
		input = Vector2.ZERO
		_nav_active = false
	var sprint := Controls.held(KEY_SHIFT) or Controls.held(KEY_CTRL)
	var speed := (SPRINT if sprint else SPEED) * gear_speed
	if OS.get_environment("WALK_SPEED_TEST") != "":
		speed = float(OS.get_environment("WALK_SPEED_TEST"))
	var basis := Basis(Vector3.UP, _cam_yaw)
	var dir := basis.x * input.x - basis.z * input.y
	if network != null:
		network.steer(dir)
		_update_attack_trail()
		return
	var has_input := dir.length() > 0.01
	var nav_dir := Vector3.ZERO
	if _nav_active:
		if _nav_wait > 0.0:
			_nav_wait -= delta
		elif _nav_path.size() > 1:
			# The game supplies the exact NavigationServer path so the agent's
			# internal query cannot disagree about the destination island.
			while _nav_index < _nav_path.size() - 1:
				var d := _nav_path[_nav_index] - global_position
				d.y = 0.0
				if d.length() > 0.45:
					break
				_nav_index += 1
			var next := _nav_path[_nav_index]
			nav_dir = next - global_position
			nav_dir.y = 0.0
			if _nav_index >= _nav_path.size() - 1 and nav_dir.length() < 0.26:
				_nav_active = false
				nav_dir = Vector3.ZERO
				if OS.get_environment("NAV_DEBUG") == "1":
					print("NAV_STOP final dist=%.2f idx=%d/%d pos=%s" % [nav_dir.length(), _nav_index, _nav_path.size(), global_position])
			elif nav_dir.length() < 0.05:
				_nav_active = false
				nav_dir = Vector3.ZERO
				if OS.get_environment("NAV_DEBUG") == "1":
					print("NAV_STOP zero idx=%d/%d pos=%s" % [_nav_index, _nav_path.size(), global_position])
			else:
				nav_dir = nav_dir.normalized()
				has_input = true
				dir = nav_dir
				input = Vector2(0.0, 1.0)
		elif _nav_agent != null:
			var next := _nav_agent.get_next_path_position()
			nav_dir = next - global_position
			nav_dir.y = 0.0
			if _nav_agent.is_navigation_finished() or nav_dir.length() < 0.22:
				_nav_active = false
				nav_dir = Vector3.ZERO
			else:
				nav_dir = nav_dir.normalized()
				has_input = true
				dir = nav_dir
				input = Vector2(0.0, 1.0)
	if has_input:
		velocity.x = dir.x * speed
		velocity.z = dir.z * speed
		var _t_w := Time.get_ticks_usec() if _perf_enabled else 0
		_water_guard(delta)
		if _perf_enabled:
			_prof_water_us += Time.get_ticks_usec() - _t_w
	else:
		# No residual horizontal velocity, ever.  Do not clear the jump
		# request here: it must be consumed before any no-input bookkeeping,
		# otherwise a jump from rest is silently dropped.
		velocity.x = 0.0
		velocity.z = 0.0

	# Consume the request before gravity/early-outs.  Keep it buffered briefly
	# so a press that arrives just before landing fires as the capsule lands.
	var jump_now := not modal and (_jump_requested or Controls.held(KEY_SPACE))
	_jump_requested = false
	if jump_now:
		_jump_buffer = JUMP_BUFFER

	# Gravity is integrated on every physics frame, grounded or not.
	velocity.y -= GRAVITY * delta
	if _jump_buffer > 0.0 and _grounded:
		velocity.y = JUMP
		_grounded = false
		_jump_glue_skip = 0.18
		_jump_buffer = 0.0
	else:
		_jump_buffer = maxf(0.0, _jump_buffer - delta)

	var was_navating := _nav_active
	var before := global_position
	var _t_move := Time.get_ticks_usec() if _perf_enabled else 0
	move_and_slide()
	if _perf_enabled:
		_prof_move_us += Time.get_ticks_usec() - _t_move
	if not has_input and not was_navating:
		# Collision resolution must not accumulate into visible drift when no
		# key is held.  This is the no-input proof at the end of the frame.
		# Never do it on a frame that began in path-following: consuming the
		# last segment makes has_input false in that same frame, and restoring
		# the pre-move position produced the visible backward snap.
		global_position.x = before.x
		global_position.z = before.z
		velocity.x = 0.0
		velocity.z = 0.0
	var _t_glue := Time.get_ticks_usec() if _perf_enabled else 0
	_glue_to_surface()
	if _perf_enabled:
		_prof_glue_us += Time.get_ticks_usec() - _t_glue
	_step_cooldown = maxf(0.0, _step_cooldown - delta)
	if _nav_active and has_input:
		# `velocity` is the desired velocity, not the achieved one.  A step lip
		# can stop the capsule while move_and_slide leaves velocity at full
		# walk speed, so the old test never fired a step-up at low speed.
		# Use actual horizontal displacement and scale the threshold by the
		# distance this frame could have covered; this is speed-independent.
		var moved_xz := Vector2(global_position.x - before.x, global_position.z - before.z).length()
		var intended_xz := speed * delta
		var blocked := moved_xz < maxf(0.0025, intended_xz * 0.20)
		if blocked and _step_cooldown <= 0.0 and _try_step_up(dir):
			blocked = false
			_blocked_time = 0.0
			_stuck_total = 0.0
		if blocked:
			_nav_stuck += delta
			_blocked_time += delta
			_stuck_total += delta
			if _blocked_time > 0.30:
				_repath()
				_blocked_time = 0.0
			if _stuck_total > 5.0:
				_nav_active = false
				_nav_stuck = 0.0
				_stuck_total = 0.0
		else:
			_nav_stuck = 0.0
			_blocked_time = 0.0
			_stuck_total = 0.0
	if has_input:
		_move_heading = dir.normalized()
	var pace := Vector2(global_position.x - before.x, global_position.z - before.z).length() / delta
	_turn_walking(dir if has_input else Vector3.ZERO, delta * speed / SPEED if has_input else delta)
	# The RPG camera in game_controller.gd follows the player; do not move the
	# old orbit camera every frame.
	if _camera != null and _camera.current:
		_update_camera()
	_update_animation(input, pace)
	_update_attack_trail()
	if has_input:
		# Keep the planted sole on the surface while walking.  Idle is frozen:
		# a per-frame Idle fit made the visible model bob 6 cm in place.
		_fit_model_sole_only()
	if _perf_enabled:
		_prof_distance_xz += Vector2(global_position.x - before.x,
				global_position.z - before.z).length()
		_prof_player_us += Time.get_ticks_usec() - _t_player


func _advance_settle(delta: float) -> void:
	if _settle_timer > 0.0:
		_settle_timer = maxf(0.0, _settle_timer - delta)
		if _settle_timer <= 0.0 and not _attacking:
			_play("Idle")


func _update_attack_trail() -> void:
	if _attacking and _trail != null and _ap != null and not _ap.current_animation in GatherMotion.CLIPS:
		var attack_anim := _ap.get_animation(_attack_clip)
		if attack_anim != null and attack_anim.length > 0.001:
			_trail.set_progress(_ap.current_animation_position / attack_anim.length)


func _try_step_up(dir: Vector3) -> bool:
	# A click-RPG must walk small ledges.  Probe ahead at two distances: a short
	# probe lands on the face of a bridge deck once the lip is taller than the
	# capsule can slide over, which reads as a wall, so a longer probe is needed
	# to find the deck top.
	var f := Vector3(dir.x, 0.0, dir.z)
	if f.length_squared() < 0.01:
		return false
	f = f.normalized()
	var space := get_world_3d().direct_space_state
	for reach in [0.32, 0.62]:
		var fwd := global_position + f * float(reach)
		var q := PhysicsRayQueryParameters3D.create(
			fwd + Vector3(0, 1.05, 0), fwd + Vector3(0, -1.4, 0), 3)
		q.exclude = [get_rid()]
		var h := space.intersect_ray(q)
		if h.is_empty():
			continue
		var n: Vector3 = h["normal"]
		if n.y < cos(deg_to_rad(60.0)):
			continue
		var hp: Vector3 = h["position"]
		var rise := hp.y + FEET_CLEARANCE - global_position.y
		# The map is built from chunky blocks whose risers run 0.5-0.6 m, taller
		# than the old 0.45 m limit, so every stone staircase was a wall: the player
		# could neither walk them nor path them.  Match the art instead of the art
		# matching the controller.
		# Bridge decks sit higher again (~0.9 m lip), and being unable to climb one
		# meant the ramp was unreachable from the bank even with WASD.
		if rise <= 0.04 or rise > 0.95:
			continue
		# Keep the step local: do not snap forward more than the probe distance.
		global_position = Vector3(hp.x, hp.y + FEET_CLEARANCE, hp.z)
		velocity.y = 0.0
		velocity.x = f.x * SPEED
		velocity.z = f.z * SPEED
		_grounded = true
		_steps += 1
		_step_cooldown = 0.12
		return true
	return false


func _repath() -> void:
	if not _nav_active:
		return
	_path_calls += 1
	var path: PackedVector3Array = NavigationServer3D.map_get_path(
		get_world_3d().navigation_map, global_position, _nav_target, true)
	if path.size() >= 2:
		_nav_path = path
		_nav_index = 0
		_nav_wait = 0.04
		_nav_stuck = 0.0
		_repaths += 1
	else:
		# No alternate component: hold still rather than grind forever.
		_nav_active = false


func movement_debug() -> Dictionary:
	return {"repaths": _repaths, "steps": _steps, "attacks": _attacks,
		"blocked": _blocked_time, "stuck_total": _stuck_total,
		"floor_max_angle": floor_max_angle, "floor_snap": floor_snap_length}


func _update_animation(input: Vector2, pace: float) -> void:
	if _ap == null or _attacking or _settle_timer > 0.0:
		return
	# Do not derive the locomotion state from instantaneous velocity.  State
	# comes from intent/path, with a short latch so a single frame where the
	# nav segment is consumed/reactivated cannot restart the Walk clip at t=0.
	var moving := _nav_active or input.length() > 0.10
	if moving:
		_walk_latch = 0.18
	else:
		_walk_latch = maxf(0.0, _walk_latch - get_physics_process_delta_time())
	if _walk_latch > 0.0 and not _levitating():
		_play("Walk")
		# Two planted steps per cycle. A repeated snapshot holds the current
		# pose; it must not advance feet on the spot or restart the clip.
		if _current_clip == "Walk" and not inspection_freeze:
			_ap.speed_scale = pace * _ap.current_animation_length / (2.0 * WALK_STRIDE_M)
	else:
		_play("Idle")


func _play(clip: String) -> void:
	if _ap == null or _current_clip == clip:
		return
	if not _ap.has_animation(clip):
		return
	_current_clip = clip
	var anim := _ap.get_animation(clip)
	var rate := 1.0
	if anim != null and anim.length > 0.001:
		if clip == _attack_clip:
			rate = anim.length / _attack_duration
	_ap.play(clip, 0.09 if clip == _attack_clip else 0.18)
	_ap.speed_scale = rate


func _on_anim_finished(name: StringName) -> void:
	if String(name) == _attack_clip or String(name) in GatherMotion.CLIPS:
		_attacking = false
		_rest_hands()
		# Hold the authored follow-through pose before blending back to Idle.
		# Without this the character snaps to Idle on the last attack frame.
		_settle_timer = ATTACK_SETTLE
		if _marker:
			_marker.show_symbols(true)
		_show_weapon(true, false)


func _update_camera() -> void:
	if _camera == null:
		return
	var target := global_position + Vector3(0, CAM_HEIGHT, 0)
	var rot := Basis(Vector3.UP, _cam_yaw) * Basis(Vector3.RIGHT, _cam_pitch)
	var offset := rot * Vector3(0, 0, CAM_DIST)
	var desired := target + offset
	var q := PhysicsRayQueryParameters3D.create(target, desired, 3)
	q.exclude = [get_rid()]
	var hit := get_world_3d().direct_space_state.intersect_ray(q)
	if not hit.is_empty():
		var hp: Vector3 = hit["position"]
		desired = hp + (target - hp).normalized() * 0.22
	_camera.global_position = desired
	_camera.look_at(target + Vector3(0, 0.15, 0), Vector3.UP)


func _build_nav_agent() -> void:
	_nav_agent = NavigationAgent3D.new()
	_nav_agent.name = "NavAgent"
	_nav_agent.path_desired_distance = 0.45
	_nav_agent.target_desired_distance = 0.40
	_nav_agent.radius = 0.32
	_nav_agent.height = 1.7
	_nav_agent.avoidance_enabled = false
	add_child(_nav_agent)

## Click-to-move entry point.  The NavigationAgent3D performs the path query on
## the game's NavigationRegion3D map; the controller walks the returned corner
## list with move_and_slide.
func move_to(target: Vector3, terrain_click := false) -> bool:
	if bone_bound:
		return false
	if network != null:
		_nav_target = target
		return network.move_to(target,terrain_click)
	if _nav_agent == null:
		_build_nav_agent()
	_nav_target = target
	_move_heading = (target-global_position).slide(Vector3.UP).normalized()
	_nav_path = PackedVector3Array()
	_nav_index = 0
	_nav_agent.target_position = target
	_begin_route(0.25)
	return true


## Follow an exact path produced by NavigationServer3D.map_get_path.  The
## NavigationAgent3D is still given the same final target (avoidance/debug),
## but movement uses the authoritative corner list.
func move_along(path: PackedVector3Array) -> bool:
	if bone_bound:
		return false
	if network != null:
		return path.size() >= 2 and move_to(path[path.size() - 1])
	if path.size() < 2:
		return false
	if _nav_agent == null:
		_build_nav_agent()
	_nav_path = path
	_move_heading = (path[1]-global_position).slide(Vector3.UP).normalized()
	_nav_index = 1
	_nav_target = path[path.size() - 1]
	if OS.get_environment("NAV_DEBUG") == "1":
		print("NAV_MOVE path=%d start=%s end=%s" % [path.size(), path[0], path[path.size()-1]])
	_nav_agent.target_position = _nav_target
	_begin_route(0.15)
	return true

func _begin_route(start_delay: float) -> void:
	# A replacement route can steer on the next physics tick, even if clicks
	# arrive more frequently than the initial navigation warmup.
	if _nav_active:
		_nav_wait = 0.0
	else:
		_nav_wait = start_delay
		velocity.x = 0.0
		velocity.z = 0.0
	_nav_active = true
	_nav_started_ms = Time.get_ticks_msec()
	_nav_stuck = 0.0
	_blocked_time = 0.0
	_stuck_total = 0.0


func cancel_path() -> void:
	if network != null:
		network.stop()
	_nav_active = false
	_nav_wait = 0.0
	_nav_path = PackedVector3Array()
	_nav_index = 0
	if _nav_agent != null:
		_nav_agent.target_position = global_position

# Only actual movement and pending walk requests count for click-to-interact.
# Other packets (e.g. inspection and chat) share the sequence counter.
func walking_route() -> bool:
	if network == null:
		return _nav_active
	return network.pending_move >= 0 or network.frames.any(func(frame): return frame.active)

func is_path_active() -> bool:
	return (network.moving or network.ack != network.sequence) if network != null else _nav_active

func nav_debug() -> Dictionary:
	return {"active": _nav_active, "index": _nav_index, "size": _nav_path.size(),
		"pos": global_position, "vel": velocity, "target": _nav_target,
		"next": _nav_path[_nav_index] if _nav_index < _nav_path.size() else Vector3.ZERO}

func get_nav_target() -> Vector3:
	return _nav_target

func get_nav_agent() -> NavigationAgent3D:
	if _nav_agent == null:
		_build_nav_agent()
	return _nav_agent


func set_scripted_input(v: Vector2) -> void:
	_scripted = v


func request_jump() -> void:
	_jump_requested = true


func debug_equip(index: int) -> void:
	_equip_loadout(index)


func debug_set_attack_grip(g: Vector3) -> void:
	if _holder == null:
		return
	_holder.grip_rotation_by_clip[_attack_clip] = g
	_holder.call("_update")


func debug_set_idle_grip(g: Vector3) -> void:
	if _holder == null:
		return
	_holder.grip_rotation_by_clip["Idle"] = g
	_holder.grip_rotation_by_clip["Walk"] = g
	_holder.grip_rotation_by_clip["StartWalk"] = g
	_holder.call("_update")


func get_arc_samples() -> int:
	return _arc_tip.size()


func get_arc_ready() -> bool:
	return _arc_ready


func set_attack_arc_progress(p: float) -> void:
	if _trail != null:
		_trail.set_progress(p)


func get_loadout_info() -> Dictionary:
	var data: Dictionary = LOADOUTS[_loadout_index]
	return {"slot": _loadout_index, "id": data["id"], "weapon": data["weapon"],
		"clip": _attack_clip, "duration": _attack_duration, "tip": _weapon_tip,
		"offhand": "shield_" + String(equipment.off_hand[0]).trim_suffix("_shield") if equipment.has("off_hand") else "", "bow": _is_bow,
		"visible": (_bow_holder.visible if _is_bow else _holder.visible) if _holder != null else false}


func face_point(point: Vector3) -> void:
	_turn_goal = NAN
	_turn_speed = 0.0
	var direction := point - global_position
	_pivot.rotation.y = atan2(direction.x, direction.z)


func stop_skill() -> void:
	_buffered_rate = 0.
	if _attacking or _settle_timer > 0.0:
		_attacking = false
		_settle_timer = 0.0
		_rest_hands()
		if _marker:
			_marker.show_symbols(true)
		_show_weapon(true, false)
		_play("Idle")


func scale_attack_to_impact(seconds: float, start_phase := 0.0) -> void:
	_buffered_rate = 0.
	_ap.speed_scale = _ap.get_animation(_attack_clip).length * (impact_phase() - start_phase) / seconds
	_follow = seconds * {"1H_Slash":0.54,"2H_Slash":1.08,"BowShot":0.79,"Cast":0.79,"Punch":0.4}.get(_attack_clip,1.0)

# Keep the last frames of PvP melee on the buffered combat clock. This
# preserves the normal clip blend during windup, even on a stalled link.
func buffer_contact(phase: float, left: float) -> void:
	if left <= .08 and _buffered_rate == 0. and _ap.speed_scale > 0.:
		_buffered_rate = _ap.speed_scale
		_ap.speed_scale = 0.
	if _buffered_rate > 0. or absf(attack_progress()-phase) > .02:
		_ap.seek(_ap.current_animation_length*phase,true)

func release_contact() -> void:
	if _buffered_rate > 0. and _attacking and _ap.current_animation == _attack_clip:
		_ap.speed_scale = _buffered_rate
	_buffered_rate = 0.

func confirm_contact() -> void:
	if not _attacking or _ap.current_animation != _attack_clip or _attack_clip in ["BowShot","Cast"]:
		return
	release_contact()
	_ap.seek(_ap.current_animation_length*impact_phase(),true)
	_finish_swing()

## The cut lands earlier in some clips than half way. Fit the rest of the swing
## into its usual time, so a hero is free again exactly when they used to be.
func _finish_swing() -> void:
	if _follow > 0.0 and _attacking and _ap.speed_scale > 0.0 and _ap.current_animation == _attack_clip and attack_progress() >= impact_phase():
		_ap.speed_scale = _ap.current_animation_length * (1.0 - impact_phase()) / _follow
		_follow = 0.0


## Hit-stop. Hold the swing on the contact frame, then make up the lost time in
## the follow-through, so the clip still ends when it would have.
func hold_pose(seconds: float) -> void:
	if not _attacking or defeated or _ap.speed_scale <= 0. or seconds <= 0. or not is_inside_tree():
		return
	_hold += 1
	_finish_swing()
	_held_speed = _ap.speed_scale
	_ap.speed_scale = 0.
	get_tree().create_timer(seconds).timeout.connect(_release_pose.bind(_hold,seconds))

func _release_pose(serial: int, seconds: float) -> void:
	# A new swing, a walk or a fall has already taken over the player's clip.
	if serial != _hold or _held_speed <= 0. or _ap.speed_scale != 0.:
		return
	var rest := (_ap.current_animation_length-_ap.current_animation_position) if _attacking else 0.
	var due := rest/_held_speed-seconds
	_ap.speed_scale = rest/due if due > .05 else _held_speed
	_held_speed = 0.

## Weapons grow through the active frames so a swing reads from far above.
func _grow_weapon() -> void:
	var amount := 0.
	if _attacking and not _ap.current_animation in GatherMotion.CLIPS:
		var p := attack_progress()
		var c := impact_phase()
		var release := 1.-smoothstep(c+.10,c+.32,p)
		if _attack_clip in ["Cast","BowShot"]:
			amount = Tuning.charge_swell*smoothstep(.05,c*.85,p)*release
		else:
			amount = Tuning.weapon_swell*smoothstep(c*.3,c*.72,p)*release
	if is_equal_approx(amount,_swell) or not is_instance_valid(_weapon):
		return
	_swell = amount
	_weapon.scale = _weapon_rest*(1.+amount)

func _sample_swing() -> void:
	_finish_swing()
	_grow_weapon()
	if melee_motion.action in ["mine","chop"]:
		return
	if _attacking and _trail_style not in ["cast","bow"]:
		_trail.sample_swing(attack_progress(),get_process_delta_time())


func attack_progress() -> float:
	if not _attacking or (_ap.current_animation != _attack_clip and not _ap.current_animation in GatherMotion.CLIPS):
		return 0.0
	return _ap.current_animation_position / maxf(_ap.current_animation_length, 0.001)


func impact_phase() -> float:
	if _ap and _ap.current_animation in GatherMotion.CLIPS:
		return GatherMotion.CONTACT
	match _attack_clip:
		# Measured: where the blade crosses the target at full speed.
		"2H_Slash": return 0.51
		"Thrust": return 0.39
		"BowShot", "Cast": return 0.56
		"1H_Slash": return 0.44
		_: return 0.5


func fall_in_battle() -> void:
	defeated = true
	flinch.reset()
	_held_speed = 0.0
	cancel_path()
	_attacking = false
	_settle_timer = 0.0
	velocity = Vector3.ZERO
	_show_weapon(false)
	_play("Death")


func revive_at(point: Vector3) -> void:
	global_position = point + Vector3.UP * 0.1
	defeated = false
	_show_weapon(true)
	_play("Idle")


## `seed` picks this swing's small variations. `offset` is how much farther and
## higher than usual the resource stands.
func play_gather(kind: String, seconds: float, elapsed: float, seed := 0, offset := Vector2.ZERO) -> void:
	if defeated or not _ap or seconds <= 0. or elapsed >= seconds:
		return
	_scripted = Vector2.ZERO
	velocity.x = 0.
	velocity.z = 0.
	_attacking = true
	_settle_timer = 0.
	_grip_pose.left = true
	melee_motion.action = "mine" if kind=="ore" else "chop"
	_show_weapon(true,false)
	_current_clip = "MineOre" if kind=="ore" else "ChopWood"
	_ap.play(_current_clip,0.)
	_ap.speed_scale = 1./seconds
	_ap.seek(elapsed/seconds,true)
	gather_rig.begin(kind=="ore",seed,offset,seconds)


func play_attack(spell := "", seconds := 0.0, mute_swing := false) -> void:
	if _ap == null or _attacking or defeated:
		return
	if not mute_swing:
		GameAudio.attack(self)
	# Replaying an older server cast must never send STOP over a newer move.
	if network == null:
		cancel_path()
	_scripted = Vector2.ZERO
	velocity.x = 0.0
	velocity.z = 0.0
	_attacking = true
	melee_motion.action = spell if spell in melee_motion.ACTIONS or spell in melee_motion.Arrow.SKILLS else ""
	if _attack_clip == "Cast":
		cast_motion.start(spell,seconds)
	if _attack_clip in ["Thrust", "2H_Slash"]:
		_grip_pose.left = true
	elif _attack_clip == "Punch":
		melee_motion.left = not melee_motion.left and _shield == null
		_grip_pose.right = true
		_grip_pose.left = true
	_settle_timer = 0.0
	if _marker:
		_marker.show_symbols(false)
	if _trail != null:
		_trail.set_style(_trail_style)
		_trail.halo = not has_meta("peer_id")
		_trail.set_paint(SkillFx.COLORS.get(spell,Color.TRANSPARENT))
	_held_speed = 0.0
	_follow = 0.0
	_show_weapon(true, true)
	_current_clip = ""
	_play(_attack_clip)


func get_camera() -> Camera3D:
	return _camera


func get_anim_name() -> String:
	if _ap == null:
		return ""
	return _ap.current_animation


func get_speed() -> float:
	return Vector2(velocity.x, velocity.z).length()


func get_model() -> Node3D:
	return _model


func get_spawn_y() -> float:
	return _spawn_y


func get_capsule_bottom() -> float:
	return global_position.y


func get_model_lowest() -> float:
	return _lowest_mesh_point()


func get_sole_lowest() -> float:
	return _sole_lowest_world()


func get_support_point() -> Variant:
	var origin := global_position + Vector3(0.0, CAPSULE_HALF, 0.0)
	var q := PhysicsRayQueryParameters3D.create(
			origin, origin + Vector3(0.0, -(CAPSULE_HALF + GLUE_EXTRA), 0.0), 3)
	q.exclude = [get_rid()]
	var h := get_world_3d().direct_space_state.intersect_ray(q)
	return null if h.is_empty() else h["position"]


func set_cam_yaw(yaw: float) -> void:
	_cam_yaw = yaw


func set_cam_pitch(pitch: float) -> void:
	_cam_pitch = clampf(pitch, -1.10, 0.40)


## Refuse to step off dry ground into water.
##
## The navmesh already avoids the river, but a click can target a point on the
## bank and the last few centimetres of steering were enough to slide the
## character under a bridge.  Being already wet is allowed, so the player can
## always climb back out.
func _water_guard(delta: float) -> void:
	if _water_nav == null:
		_water_nav = get_tree().get_first_node_in_group("nav_world")
	if _water_nav == null:
		return
	# Sample every other physics frame: the guard only needs to catch a step of
	# a few centimetres, and two mask lookups per frame is wasteful at 60 Hz.
	_guard_tick += 1
	if _guard_tick & 1:
		return
	var feet := global_position + Vector3(0.0, 0.1, 0.0)
	if bool(_water_nav.call("is_water", feet)):
		return
	var step := Vector3(velocity.x, 0.0, velocity.z) * maxf(delta, 0.016) * 2.0
	var ahead := feet + step
	if _water_nav.get("cache_id") in ["island","pines"]:
		# Island water uses surface height. Probe the next floor, not the
		# current foot height carried horizontally over the river.
		var probe := PhysicsRayQueryParameters3D.create(ahead+Vector3.UP*.45,ahead-Vector3.UP,1)
		var floor_hit := get_world_3d().direct_space_state.intersect_ray(probe)
		if not floor_hit:
			velocity.x = 0.0
			velocity.z = 0.0
			return
		ahead = floor_hit.position
	if bool(_water_nav.call("is_water", ahead)):
		velocity.x = 0.0
		velocity.z = 0.0


## Consume the movement counters for the perf log (call once per sample).
func perf_take() -> Dictionary:
	var r := {"ticks": _prof_ticks, "player_us": _prof_player_us,
		"move_us": _prof_move_us, "water_us": _prof_water_us,
		"glue_us": _prof_glue_us, "sole_us": _prof_sole_us,
		"sole_calls": _prof_sole_calls, "path_calls": _path_calls,
		"distance_xz": _prof_distance_xz, "sole_samples": _sole_cache.sample_count,
		"sole_bones": _sole_cache.bone_count()}
	_prof_ticks = 0
	_prof_player_us = 0
	_prof_move_us = 0
	_prof_water_us = 0
	_prof_glue_us = 0
	_prof_sole_us = 0
	_prof_sole_calls = 0
	_prof_distance_xz = 0.0
	_path_calls = 0
	return r
