extends Node3D
## Online and review magic layer for the black dragon family.
##
## The skill director in dragon_lair.gd owns when a take is cast.  This node owns
## the authored clip seek, the wind-up/contact rhythm, and every visual layer:
## ground seals, shader breath sheets, spiral orbiters, elemental rings, curved
## wing crescents and CPU particle bursts.  There is no damage, aggro or hit
## test here. The authoritative raid clock drives the same effects as review.
##
## All world positions are derived from the animated skeleton, so FX remain
## attached to the real mouth, chest and wing tips rather than guessed offsets.
## No engine lights are created: the lair is already at its 8-omni/3-spot budget.

signal finished(skill: String)

const BREATH_SHADER := preload("res://shaders/dragon_skill_breath.gdshader")
const ORB_SHADER := preload("res://shaders/dragon_skill_orb.gdshader")
const MOTE_SHADER := preload("res://shaders/dragon_skill_mote.gdshader")
const SEAL_SHADER := preload("res://shaders/dragon_skill_seal.gdshader")
const SLASH_SHADER := preload("res://shaders/dragon_skill_slash.gdshader")
const FLAME_SHADER := preload("res://shaders/spell_flame.gdshader")
const DUST_SHADER := preload("res://shaders/dragon_skill_dust.gdshader")
const DUST_RING_SHADER := preload("res://shaders/dragon_skill_dust_ring.gdshader")

## Palette entries are source colours.  The shaders push them into HDR on their
## own; keeping the palette in one table makes the three whelps easy to tune.
const PALETTES := {
	"Void": {
		"primary": Color(0.56, 0.23, 1.0), "secondary": Color(0.055, 0.018, 0.16),
		"hot": Color(0.82, 0.56, 1.0), "tone": Color(0.30, 0.09, 0.82),
		"deep": Color(0.022, 0.006, 0.070), "breath": 0, "mote": 0, "orb": 0,
		"dust": Color(0.37, 0.33, 0.42),
	},
	"Frost": {
		"primary": Color(0.46, 0.86, 1.0), "secondary": Color(0.07, 0.32, 0.88),
		"hot": Color(0.68, 0.90, 1.0), "tone": Color(0.12, 0.48, 1.0),
		"deep": Color(0.025, 0.09, 0.25), "breath": 2, "mote": 1, "orb": 2,
		"dust": Color(0.45, 0.53, 0.61),
	},
	"Fire": {
		"primary": Color(1.0, 0.48, 0.10), "secondary": Color(0.66, 0.09, 0.01),
		"hot": Color(1.0, 0.94, 0.62), "tone": Color(1.0, 0.28, 0.06),
		"deep": Color(0.19, 0.018, 0.005), "breath": 1, "mote": 0, "orb": 1,
		"dust": Color(0.50, 0.40, 0.34),
	},
	"Thunder": {
		"primary": Color(1.0, 0.73, 0.15), "secondary": Color(0.62, 0.21, 0.04),
		"hot": Color(1.0, 1.0, 0.74), "tone": Color(1.0, 0.67, 0.07),
		"deep": Color(0.020, 0.025, 0.16), "breath": 3, "mote": 2, "orb": 3,
		"dust": Color(0.46, 0.46, 0.60),
	},
}

const SKILL_DEFS := {
	"rend": {"clip": "Attack", "duration": 1.35, "contact": 0.50, "kind": "rend", "impact": 0.58},
	"breath": {"clip": "Breath", "duration": 2.40, "contact": 0.53, "kind": "breath", "impact": 0.66},
	"nova": {"clip": "Roar", "duration": 2.85, "contact": 0.61, "kind": "nova", "impact": 0.98},
	"wingstorm": {
		"clip": "Fly", "duration": 5.2, "contact": 0.4738, "kind": "wingstorm", "impact": 0.42,
		"sequence": ["Takeoff", "Fly", "Land"],
		"air_start": 1.7916667, "air_end": 2.9583333,
		"landing_touchdown": 1.63, "landing_impact": 0.95,
	},
}

const BossAudio := preload("res://scripts/boss_skill_audio.gd")
const DragonMotion := preload("res://scripts/black_dragon_motion.gd")
const Rupture := preload("res://scripts/dragon_rupture.gd")
var motion: DragonMotion
var _wave: Rupture
var _reach := 0.
var _tail_done := false
var _death_phase := 0.
var _death_lift := 0.
var _death_bank := 0.
var skill_audio: BossAudio
var economy := false
var _raid_start := -1.0
var _raid_origin_yaw := 0.0
var _summoning := false
var _warning: MeshInstance3D
var _skin: Array = []
var _rest_y := 0.0
var _rest_roll := 0.0
var _ground_y := 0.0
var actor: Node3D
var player: AnimationPlayer
var skeleton: Skeleton3D
var clip_prefix := ""
var element := "Void"
var adult := true
var palette: Dictionary = PALETTES["Void"]
var height := 10.7
var head_idx := -1
var chest_idx := -1
var wing_l_idx := -1
var wing_r_idx := -1

var _fx_root: Node3D
var _dust_root: Node3D
var _foot_indices: Array[int] = []
var _landing_at := -1.0
var _landing_done := false
var _dust_rings: Array[Dictionary] = []
var _dust_puffs: Array[Dictionary] = []
var _dust_tail_active := false
var _dust_tail_base := 0.0
var _dust_tail_time := 0.0
var _dust_max_life := 0.0
var _active := false
var _skill := ""
var _def: Dictionary = {}
var _elapsed := 0.0
var _clip_len := 0.0
var _contact_done := false
var _contact_at := 0.0
var _fx_visible := true
var freeze_at := -1.0

var _motes: Array[CPUParticles3D] = []
var _breath_node: MeshInstance3D
var _breath_mat: ShaderMaterial
var _breath_motes: CPUParticles3D
var _breath_len := 0.0
var _breath_width := 0.0
var _breath_target := Vector3.ZERO
var _seal: MeshInstance3D
var _seal_mat: ShaderMaterial
var _seal_radius := 0.0
var _core: MeshInstance3D
var _core_mat: ShaderMaterial
var _core_radius := 0.0
var _core_force := 1.0
var _orbit_mat: ShaderMaterial
var _orbiters: Array[Dictionary] = []
var _spiral: CPUParticles3D
var _shards: Array[Dictionary] = []
var _plumes: Array[Dictionary] = []
var _bolt_node: MeshInstance3D
var _bolt_mesh: ImmediateMesh
var _bolt_mat: StandardMaterial3D
var _wisp_emitters: Array[CPUParticles3D] = []
var _blades: Array[Dictionary] = []
var _rend_arcs: Array[Dictionary] = []
var _shock_seals: Array[Dictionary] = []
var _impact_core: MeshInstance3D
var _impact_core_mat: ShaderMaterial
var _sequence_clips: Array[String] = []
var _sequence_durations: Array[float] = []
var _sequence_starts: Array[float] = []
var _sequence_index := -1


func setup(owner_actor: Node3D, owner_player: AnimationPlayer, prefix: String, element_name: String, is_adult: bool) -> void:
	actor = owner_actor
	_skin = actor.get_meta("lair_hide",[])
	_rest_y = actor.position.y
	_rest_roll = actor.rotation.z
	player = owner_player
	clip_prefix = prefix
	element = element_name if PALETTES.has(element_name) else "Void"
	adult = is_adult
	if adult:
		skill_audio = BossAudio.new()
		add_child(skill_audio)
		skill_audio.setup("black_dragon")
		skill_audio.charge.top_level = true
	palette = PALETTES[element]
	height = 10.7 if adult else 2.14
	skeleton = _first_of_type(actor, "Skeleton3D") as Skeleton3D
	if skeleton:
		motion = DragonMotion.new(skeleton,element)
		head_idx = skeleton.find_bone("Head")
		chest_idx = skeleton.find_bone("Chest")
		wing_l_idx = skeleton.find_bone("Wing_Hand_L")
		wing_r_idx = skeleton.find_bone("Wing_Hand_R")
		for foot in ["Fore_Foot_L", "Fore_Foot_R", "Hind_Foot_L", "Hind_Foot_R"]:
			_foot_indices.append(skeleton.find_bone(foot))
	var idle := player.get_animation(clip_prefix + "Idle") if player else null
	if idle:
		idle.loop_mode = Animation.LOOP_LINEAR
	_fx_root = Node3D.new()
	_fx_root.name = "SkillFX"
	add_child(_fx_root)
	_dust_root = Node3D.new()
	_dust_root.name = "LandingDust"
	add_child(_dust_root)
	set_process(true)


func set_fx_visible(value: bool) -> void:
	_fx_visible = value
	if is_instance_valid(_fx_root):
		_fx_root.visible = value
	if is_instance_valid(_dust_root):
		_dust_root.visible = value


func set_freeze_at(value: float) -> void:
	# QA stills use this to hold the authored wind-up/contact state.  Normal play
	# leaves it at -1 and always runs the full take.
	freeze_at = value


func is_frozen_for_shot() -> bool:
	# The screenshot harness no longer guesses a capture time: it polls until
	# the selected phase has actually been reached.
	if not _active or freeze_at < 0.0 or _def.is_empty():
		return false
	return _elapsed >= clampf(freeze_at, 0.0, 0.999) * float(_def["duration"]) - 0.001


func is_busy() -> bool:
	return _active


func skill_duration(skill: String) -> float:
	var key := _resolve(skill)
	return float(SKILL_DEFS[key]["duration"]) if SKILL_DEFS.has(key) else 0.0


func skill_contact(skill: String) -> float:
	var key := _resolve(skill)
	return float(SKILL_DEFS[key]["contact"]) if SKILL_DEFS.has(key) else 0.0


func play(skill: String) -> bool:
	var key := _resolve(skill)
	if key.is_empty() or not SKILL_DEFS.has(key):
		push_warning("dragon_skill_fx: unknown skill %s" % skill)
		return false
	if player == null or skeleton == null:
		push_warning("dragon_skill_fx: %s is missing its player/skeleton" % element)
		return false
	_clear_fx()
	_clear_dust()
	_summoning = skill.to_lower()=="call_brood"
	_ground_y = actor.global_position.y
	_skill = key
	_tail_done = false
	_reach = 0.
	_def = SKILL_DEFS[key]
	_elapsed = 0.0
	_contact_done = false
	_landing_at = -1.0
	_landing_done = false
	_contact_at = float(_def["contact"]) * float(_def["duration"])
	_active = false
	var sequence: Array = _def.get("sequence", [])
	var sequence_ok := not sequence.is_empty()
	if sequence_ok:
		for segment in sequence:
			if not player.has_animation(clip_prefix + String(segment)):
				sequence_ok = false
				push_warning("dragon_skill_fx: %s has no %s clip" % [element, clip_prefix + String(segment)])
				break
	if sequence_ok:
		for segment in sequence:
			var clip_name := clip_prefix + String(segment)
			_sequence_clips.append(clip_name)
			_sequence_durations.append(player.get_animation(clip_name).length)
			_sequence_starts.append(0.0)
		var at := 0.0
		for i in _sequence_starts.size():
			_sequence_starts[i] = at
			at += _sequence_durations[i]
		for i in _sequence_clips.size():
			if _sequence_clips[i].ends_with("Land"):
				_landing_at = float(_sequence_starts[i]) + float(_def.get("landing_touchdown", 1.63))
				break
		_sequence_index = -1
		_clip_len = 0.0
		_enter_sequence_segment(0, 0.0)
	else:
		var clip_name := clip_prefix + String(_def["clip"])
		if not player.has_animation(clip_name):
			push_warning("dragon_skill_fx: %s has no %s clip" % [element, clip_name])
			_clear_fx()
			return false
		_clip_len = player.get_animation(clip_name).length
		player.speed_scale = 1.0
		# Speed zero alone still re-applies the pose during idle processing.
		player.play(clip_name,0.0,0.0)
		player.pause()
		player.seek(0.0, true)
	_build_effect(key)
	_active = true
	return true


func _enter_sequence_segment(index: int, local_time: float = 0.0) -> void:
	if player == null or index < 0 or index >= _sequence_clips.size():
		return
	if index != _sequence_index:
		_sequence_index = index
		player.speed_scale = 1.0
		player.play(_sequence_clips[index],0.0,0.0)
		player.pause()
	player.seek(local_time, true)


func _update_sequence_animation(elapsed: float) -> void:
	if _sequence_clips.is_empty():
		return
	var target := 0
	while target < _sequence_clips.size() - 1:
		var segment_end := float(_sequence_starts[target]) + float(_sequence_durations[target])
		if elapsed < segment_end - 0.0001:
			break
		target += 1
	if target != _sequence_index:
		_enter_sequence_segment(target, 0.0)
	var local_time := clampf(elapsed - float(_sequence_starts[target]), 0.0,
		float(_sequence_durations[target]))
	player.seek(local_time, true)

# Online time is measured in 100 Hz server ticks, including recovery.
# A late observer samples the current pose without replaying the opening.
func sample_raid(clock: float, wind: Dictionary) -> void:
	if wind.is_empty():
		if _active:
			stop_raid()
		return
	if _raid_start != wind.start:
		_raid_start = wind.start
		_raid_origin_yaw = actor.get_parent().rotation.y
		if not play(wind.key):
			return
		if wind.reach > 0:
			_reach = wind.reach
			if _skill=="breath":
				_breath_len = _reach
			_build_warning(wind)
	if not _active:
		return
	var before := maxf(.01,(wind.end-wind.start)*.01)
	var age := maxf(0.0,(clock-wind.start)*.01)
	actor.get_parent().rotation.y = lerp_angle(_raid_origin_yaw,wind.yaw,smoothstep(0,.27,age))
	var hit := _landing_at if _landing_at>0 else _contact_at
	var time := age*hit/before if age<before else hit+age-before
	if _warning:
		_warning.visible = age<before
		_warning.global_rotation.y = wind.yaw
		_warning.material_override.set_shader_parameter("progress",minf(age/before,1.0))
	if skill_audio and age < before:
		skill_audio.charge.global_position = _mouth_pos()
		skill_audio.windup(age/before,before)
	_advance(maxf(0.0,time-_elapsed))

func stop_raid() -> void:
	_active = false
	_clear_fx()
	_clear_dust()
	_return_idle()

func _build_warning(wind: Dictionary) -> void:
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/lair_warning.gdshader")
	mat.set_shader_parameter("tint",palette.primary)
	var arc := -1.1
	if wind.key in ["nullfire","breath"]:
		arc = .86
	elif wind.key=="rend":
		arc = .15
	mat.set_shader_parameter("edge_cos",arc)
	var plane := PlaneMesh.new()
	plane.size = Vector2.ONE*wind.reach*2.0
	_warning = _new_mesh(plane,mat)
	_warning.top_level = true
	_warning.global_position = _floor_point(actor.global_position)+Vector3.UP*.055

func _process(delta: float) -> void:
	if _raid_start >= 0 and _active:
		return
	_advance(delta)

func _advance(delta: float) -> void:
	if not _active:
		if _dust_tail_active:
			_dust_tail_time += delta
			var tail_age := _dust_tail_base + _dust_tail_time
			_update_landing_dust(tail_age)
			if tail_age > _dust_max_life:
				_clear_dust()
		return
	_elapsed += delta
	var p := clampf(_elapsed / maxf(float(_def["duration"]), 0.01), 0.0, 1.0)
	if freeze_at >= 0.0:
		p = minf(p, clampf(freeze_at, 0.0, 0.999))
		_elapsed = p * float(_def["duration"])
	motion.restore()
	if not _sequence_clips.is_empty():
		if is_instance_valid(player):
			_update_sequence_animation(_elapsed)
	elif is_instance_valid(player) and _clip_len > 0.0:
		var contact_phase := float(_def.contact)
		var u := minf(1.,p/contact_phase)
		var pose := contact_phase*(.38*u+.62*pow(u,2.55)) if p<contact_phase else p
		player.seek(pose * _clip_len, true)
	# Ease into the upstroke, bank on the apex and straighten before contact.
	if _landing_at>0:
		var air := smoothstep(.8,2.1,_elapsed)*(1.0-smoothstep(3.0,_landing_at,_elapsed))
		actor.rotation.z = _rest_roll + air*.26*sin((_elapsed-1.6)*2.5)
		actor.position.y = _rest_y + air*height*(.18+.061*sin((_elapsed-1.5)*5.38))
	var contact := _landing_at if _landing_at>0 else _contact_at
	motion.cast(_skill,_elapsed,contact,_def.duration)
	if not _tail_done and _elapsed >= lerpf(contact,_def.duration,.2):
		_tail_done = true
		if not _summoning:
			_tail_strike()
	if skill_audio and _raid_start < 0 and _elapsed < contact:
		skill_audio.charge.global_position = _mouth_pos()
		skill_audio.windup(_elapsed/contact,contact)
	var bright := smoothstep(0.0,contact,_elapsed)*(1.0-smoothstep(contact,contact+.52,_elapsed))
	for mat in _skin:
		mat.set_shader_parameter("charge",bright)
	_update_effects(p)
	if not _contact_done and p >= float(_def["contact"]):
		_contact_done = true
		_on_contact(p)
	if _landing_at >= 0.0 and not _landing_done and _elapsed >= _landing_at:
		_landing_done = true
		_on_landing()
	if is_instance_valid(_wave):
		_wave.sample(_elapsed-contact)
	if _landing_done or _tail_done:
		_update_landing_dust(_elapsed - contact)
	_update_shocks()
	if p >= 1.0:
		_finish()


func _finish() -> void:
	var done := _skill
	if (_landing_done or _tail_done) and _dust_root != null:
		_dust_tail_active = true
		_dust_tail_base = _elapsed - (_landing_at if _landing_done else _contact_at)
		_dust_tail_time = 0.0
	else:
		_dust_tail_active = false
	_active = false
	_clear_fx()
	_return_idle()
	_skill = ""
	_def = {}
	finished.emit(done)


func _return_idle() -> void:
	if not is_instance_valid(player):
		return
	var idle := clip_prefix + "Idle"
	if player.has_animation(idle):
		player.play(idle,.16,1.0)
		player.speed_scale = 1.0
	else:
		player.play()


func _resolve(skill: String) -> String:
	var s := skill.to_lower()
	match s:
		"call_brood", "cataclysm", "abyssal", "abyssal_cataclysm", "nova", "glacial_nova", "frost_nova", "cinder_nova", "fire_nova", "thunder_nova":
			return "nova"
		"nullfire", "nullfire_breath", "flame_breath", "frost_breath", "thunder_breath", "breath":
			return "breath"
		"wingstorm", "tempest", "wing", "wing_storm":
			return "wingstorm"
		"rend", "claw", "bite", "attack":
			return "rend"
	return s


func _clear_fx() -> void:
	if is_instance_valid(_wave):
		# Let the last spires decay independently through recovery.
		_wave.set_process(true)
		_wave = null
	if motion and is_instance_valid(skeleton):
		motion.restore()
	if skill_audio:
		skill_audio.reset()
	_warning = null
	if is_instance_valid(actor):
		actor.position.y = _rest_y
		actor.rotation.z = _rest_roll
	for mat in _skin:
		mat.set_shader_parameter("charge",0.0)
	_breath_node = null
	_breath_mat = null
	_breath_motes = null
	_seal = null
	_seal_mat = null
	_core = null
	_core_mat = null
	_orbit_mat = null
	_spiral = null
	_bolt_node = null
	_bolt_mesh = null
	_bolt_mat = null
	_impact_core = null
	_impact_core_mat = null
	_motes.clear()
	_orbiters.clear()
	_shards.clear()
	_plumes.clear()
	_wisp_emitters.clear()
	_blades.clear()
	_rend_arcs.clear()
	_shock_seals.clear()
	_sequence_clips.clear()
	_sequence_durations.clear()
	_sequence_starts.clear()
	_sequence_index = -1
	if is_instance_valid(_fx_root):
		for child in _fx_root.get_children():
			_fx_root.remove_child(child)
			child.queue_free()


func _first_of_type(root: Node, type_name: String) -> Node:
	var nodes := root.find_children("*", type_name, true, false)
	return nodes[0] if not nodes.is_empty() else null


func _fwd() -> Vector3:
	if actor == null:
		return Vector3.FORWARD
	var f := actor.global_transform.basis.z
	f.y = 0.0
	return f.normalized() if f.length_squared() > 1e-6 else Vector3.FORWARD


func _side() -> Vector3:
	return _fwd().cross(Vector3.UP).normalized()


func _yaw() -> float:
	var f := _fwd()
	return atan2(f.x, f.z)


func _bone_world(index: int, fallback: Vector3) -> Vector3:
	if skeleton != null and index >= 0:
		return skeleton.to_global(skeleton.get_bone_global_pose(index).origin)
	return fallback


func _mouth_pos() -> Vector3:
	var fallback := actor.global_position + _fwd() * height * 0.12 + Vector3.UP * height * 0.64
	return _bone_world(head_idx, fallback) + _fwd() * height * 0.115 - Vector3.UP * height * 0.035


func _chest_pos() -> Vector3:
	var fallback := actor.global_position + Vector3.UP * height * 0.56
	return _bone_world(chest_idx, fallback) + _fwd() * height * 0.045


func _wing_pos(side_sign: float) -> Vector3:
	var index := wing_l_idx if side_sign > 0.0 else wing_r_idx
	var fallback := actor.global_position + _fwd() * height * 0.16 + Vector3.UP * height * 0.76 + _side() * side_sign * height * 0.42
	return _bone_world(index, fallback)


func _floor_point(p: Vector3) -> Vector3:
	return Vector3(p.x, _ground_y+0.055, p.z)


func _camera_basis() -> Basis:
	var camera := get_viewport().get_camera_3d() if is_inside_tree() else null
	if camera:
		return camera.global_transform.basis.orthonormalized()
	return actor.global_transform.basis.orthonormalized() if actor else Basis.IDENTITY


func _billboard(pos: Vector3, size: float, spin: float = 0.0) -> Transform3D:
	return Transform3D(_camera_basis() * Basis(Vector3.BACK, spin).scaled(Vector3.ONE * size), pos)


func _new_mesh(mesh: Mesh, material: Material) -> MeshInstance3D:
	var node := MeshInstance3D.new()
	node.mesh = mesh
	node.material_override = material
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	node.extra_cull_margin = 3.0
	_fx_root.add_child(node)
	return node


func _build_effect(key: String) -> void:
	match String(SKILL_DEFS[key]["kind"]):
		"rend":
			_build_rend()
		"breath":
			_build_breath()
		"nova":
			_build_nova()
		"wingstorm":
			_build_wingstorm()


func _update_effects(p: float) -> void:
	match String(_def["kind"]):
		"rend":
			_update_rend(p)
		"breath":
			_update_breath(p)
		"nova":
			_update_nova(p)
		"wingstorm":
			_update_wingstorm(p)


# ---------------------------------------------------------------------------
# Rend: three curved claw slashes that arc from shoulder to the bite line.
# ---------------------------------------------------------------------------
func _build_rend() -> void:
	for i in 3:
		var mat := ShaderMaterial.new()
		mat.shader = SLASH_SHADER
		mat.set_shader_parameter("tint", palette["primary"])
		mat.set_shader_parameter("hot", palette["hot"])
		mat.set_shader_parameter("style", 0.0)
		mat.set_shader_parameter("phase", float(i) * 1.7)
		mat.set_shader_parameter("gain", 0.0)
		var node := _new_mesh(QuadMesh.new(), mat)
		node.visible = false
		_rend_arcs.append({"node": node, "mat": mat, "index": i})


func _update_rend(p: float) -> void:
	for entry in _rend_arcs:
		var node := entry["node"] as MeshInstance3D
		var mat := entry["mat"] as ShaderMaterial
		var i := int(entry["index"])
		var t := (p - (0.32 + 0.024 * i)) / 0.36
		if t <= 0.0 or t >= 1.0:
			node.visible = false
			continue
		node.visible = true
		var te := smoothstep(0.0, 1.0, t)
		var side_sign := float(i - 1)
		var start := (actor.global_position + Vector3.UP * height * 0.42 + _fwd() * height * 0.12
			+ _side() * side_sign * height * 0.13)
		var end := (actor.global_position + Vector3.UP * height * (0.24 + 0.04 * i)
			+ _fwd() * height * (0.55 + 0.13 * i) + _side() * side_sign * height * 0.22)
		var mid := (start.lerp(end, 0.5) + Vector3.UP * height * (0.16 + 0.03 * i)
			+ _side() * side_sign * height * 0.13)
		var pos := start * (1.0 - te) * (1.0 - te) + mid * 2.0 * (1.0 - te) * te + end * te * te
		var size := height * 0.36 * (0.65 + 0.6 * te)
		node.global_transform = _billboard(pos, size, side_sign * 0.2 + te * 1.3)
		mat.set_shader_parameter("phase", _elapsed * 2.0 + side_sign * 1.2)
		mat.set_shader_parameter("gain", 0.90 * smoothstep(0.0, 0.12, t) * (1.0 - smoothstep(0.65, 1.0, t)))


# ---------------------------------------------------------------------------
# Breath: a mouth-anchored crossed shader jet plus spiral motes and an impact
# core/seal at the far end.  The jet is aimed at the floor rather than staying
# horizontal, so the contact point is readable from the arena camera.
# ---------------------------------------------------------------------------
func _build_breath() -> void:
	_breath_len = height * (1.12 if adult else 2.05)
	_breath_width = height * (0.22 if adult else 0.36)
	_breath_mat = ShaderMaterial.new()
	_breath_mat.shader = BREATH_SHADER
	_breath_mat.set_shader_parameter("primary", palette["primary"])
	_breath_mat.set_shader_parameter("secondary", palette["secondary"])
	_breath_mat.set_shader_parameter("hot", palette["hot"])
	_breath_mat.set_shader_parameter("style", int(palette["breath"]))
	_breath_mat.set_shader_parameter("seed", fposmod(actor.get_instance_id() * 0.013, 7.0))
	_breath_mat.set_shader_parameter("power", 0.0)
	var sheet := _crossed_breath_mesh(_breath_mat)
	_breath_node = _new_mesh(sheet, _breath_mat)
	_breath_node.visible = false
	_breath_motes = _new_mote_field(int(96 if adult else 42), int(palette["mote"]), 0.38 if adult else 0.20, 0.78)
	_breath_motes.visible = false

	var struct_mat := ShaderMaterial.new()
	struct_mat.shader = ORB_SHADER
	struct_mat.set_shader_parameter("deep", palette["deep"])
	struct_mat.set_shader_parameter("bright", palette["primary"])
	struct_mat.set_shader_parameter("hot", palette["hot"])
	struct_mat.set_shader_parameter("style", int(palette["orb"]))
	struct_mat.set_shader_parameter("force", 0.0)
	_impact_core_mat = struct_mat
	_impact_core = _new_mesh(QuadMesh.new(), struct_mat)
	_impact_core.scale = Vector3.ONE * (_breath_width * 1.25)
	_impact_core.visible = false
	if adult or element == "Thunder":
		_ensure_bolt_node()


func _update_breath(p: float) -> void:
	var mouth := _mouth_pos()
	var sweep := smoothstep(.53,.87,p)
	var axis := _fwd().rotated(Vector3.UP,sin(sweep*TAU)*.27)
	var target := _floor_point(actor.global_position + axis * (_breath_len * .88))
	_breath_target = target
	var dir := target - mouth
	var dist := dir.length()
	if dist > 0.001:
		dir /= dist
	else:
		dir = _fwd()
	var extension := maxf(.001,pow(smoothstep(.376,.53,p),1.6))
	var power := smoothstep(.375,.49,p) * (1.0 - smoothstep(0.79, 0.985, p))
	_breath_node.visible = power > 0.012
	_breath_node.global_transform = Transform3D(
		_basis_z(dir).scaled_local(Vector3(_breath_width, _breath_width, dist*extension)),
		mouth)
	_breath_mat.set_shader_parameter("power", power)
	_breath_mat.set_shader_parameter("phase", _elapsed * 2.8 + 0.35)

	_breath_motes.visible = power > 0.006
	if power > 0.006:
		_breath_motes.global_transform = Transform3D(_basis_z(dir), mouth)
		_breath_motes.direction = Vector3(0.0, 0.0, 1.0)
		_breath_motes.emitting = p > 0.22 and p < 0.80

	if _bolt_node != null:
		_refresh_breath_bolts(p, mouth, mouth.lerp(target,extension), power)
	if _contact_done:
		_impact_core.visible = p < 0.94
		_impact_core.global_position = target + Vector3.UP * _breath_width * 0.35
		var after := clampf((p - float(_def["contact"])) / (1.0 - float(_def["contact"])), 0.0, 1.0)
		var size := _breath_width * (0.55 + 1.35 * smoothstep(0.0, 0.65, after))
		_impact_core.scale = Vector3.ONE * size
		_impact_core_mat.set_shader_parameter("force", 1.0 - smoothstep(0.35, 1.0, after))
		_impact_core_mat.set_shader_parameter("phase", _elapsed * 3.0)
	else:
		var charge := smoothstep(.04,.36,p)*(1.-smoothstep(.38,.51,p))
		_impact_core.visible = charge>.001
		_impact_core.global_position = mouth
		_impact_core.scale = Vector3.ONE*_breath_width*(.33+.67*charge)
		_impact_core_mat.set_shader_parameter("force",charge)
		_impact_core_mat.set_shader_parameter("phase",_elapsed*2.7)


func _refresh_breath_bolts(p: float, mouth: Vector3, target: Vector3, power: float) -> void:
	_bolt_mesh.clear_surfaces()
	if power < 0.02:
		_bolt_node.visible = false
		return
	var sidevec := _side()
	for i in 3:
		var lateral := sidevec * (float(i) - 1.0) * _breath_width * 0.72
		var lift := Vector3.UP * _breath_width * (0.18 - 0.25 * float(i)) * sin(p * 9.0 + float(i))
		var a := mouth + lateral * 0.55 + lift * 0.5
		var b := target + lateral * 1.15 + lift
		var energy: float = power * (0.58 + 0.42 * abs(sin(float(i) * 3.7 + _elapsed * 12.0)))
		_draw_bolt(a, b, height * (0.013 if adult else 0.016), float(i) * 4.2 + _elapsed * 8.0, energy)
	_bolt_node.visible = true


func _crossed_breath_mesh(mat: ShaderMaterial) -> ImmediateMesh:
	var mesh := ImmediateMesh.new()
	mesh.surface_begin(Mesh.PRIMITIVE_TRIANGLES, mat)
	for layer in 3:
		var axis := Vector3.RIGHT.rotated(Vector3.BACK, layer * PI / 3.0)
		for j in 12:
			for corner in [0, 1, 2, 2, 1, 3]:
				var u := (j + floorf(corner * 0.5)) / 12.0
				var side: int = corner % 2
				mesh.surface_set_uv(Vector2(u, side))
				mesh.surface_add_vertex(axis * (side * 2.0 - 1.0) * 0.5 + Vector3.BACK * u)
	mesh.surface_end()
	return mesh


func _basis_z(dir: Vector3) -> Basis:
	var z := dir.normalized()
	var up := Vector3.UP
	if absf(z.dot(up)) > 0.985:
		up = Vector3.RIGHT
	var x := up.cross(z).normalized()
	var y := z.cross(x).normalized()
	return Basis(x, y, z)


# ---------------------------------------------------------------------------
# Nova / Cataclysm: rune seal, singularity core, orbiting bodies, a rising
# element ring, spiral particles, then a delayed shock pulse and debris burst.
# ---------------------------------------------------------------------------
func _build_nova() -> void:
	_seal_radius = 10.0 if adult else 4.0
	_seal_mat = ShaderMaterial.new()
	_seal_mat.shader = SEAL_SHADER
	_seal_mat.set_shader_parameter("tone", palette["tone"])
	_seal_mat.set_shader_parameter("hot", palette["hot"])
	_seal_mat.set_shader_parameter("phase", 0.0)
	_seal_mat.set_shader_parameter("lobes", 6.0 if adult else 5.0)
	_seal_mat.set_shader_parameter("intensity", 1.25 if adult else 1.30)
	var plane := PlaneMesh.new()
	plane.size = Vector2(2.0, 2.0)
	_seal = _new_mesh(plane, _seal_mat)
	_seal.global_position = _floor_point(actor.global_position)
	_seal.scale = Vector3.ONE * _seal_radius

	_core_radius = height * (0.29 if adult else 0.72)
	_core_mat = ShaderMaterial.new()
	_core_mat.shader = ORB_SHADER
	_core_mat.set_shader_parameter("deep", palette["deep"])
	_core_mat.set_shader_parameter("bright", palette["primary"])
	_core_mat.set_shader_parameter("hot", palette["hot"])
	_core_mat.set_shader_parameter("style", int(palette["orb"]))
	_core_mat.set_shader_parameter("force", 0.0)
	_core_mat.set_shader_parameter("phase", 0.0)
	_core = _new_mesh(QuadMesh.new(), _core_mat)
	_core.scale = Vector3.ONE * (_core_radius * 0.2)

	_orbit_mat = ShaderMaterial.new()
	_orbit_mat.shader = ORB_SHADER
	_orbit_mat.set_shader_parameter("deep", palette["deep"])
	_orbit_mat.set_shader_parameter("bright", palette["hot"])
	_orbit_mat.set_shader_parameter("hot", palette["primary"])
	_orbit_mat.set_shader_parameter("style", int(palette["orb"]))
	_orbit_mat.set_shader_parameter("force", 0.0)
	var count := 3 if _summoning else (6 if adult else 4)
	for i in count:
		var orb := _orbit_mat
		if _summoning:
			var attunement: Dictionary = PALETTES[["Fire","Thunder","Frost"][i]]
			orb = _orbit_mat.duplicate()
			orb.set_shader_parameter("bright",attunement.primary)
			orb.set_shader_parameter("deep",attunement.deep)
			orb.set_shader_parameter("hot",attunement.hot)
			orb.set_shader_parameter("style",attunement.orb)
		var node := _new_mesh(QuadMesh.new(),orb)
		node.visible = false
		_orbiters.append({
			"node": node,
			"angle": TAU * float(i) / float(count) + (0.35 if i % 2 == 0 else -0.2),
			"speed": (1.15 + 0.22 * (i % 3)) * (1.0 if adult else 1.35),
			"radius": _seal_radius * (0.58 + 0.12 * (i % 3)),
			"height": height * (-0.12 + 0.18 * ((i + 1) % 3)),
			"size": height * ((0.075 if adult else 0.13) * (0.72 + 0.16 * (i % 3))),
			"bob": 0.55 + 0.2 * i,
		})

	_spiral = _new_mote_field(int(120 if adult else 48), int(palette["mote"]), 0.25 if adult else 0.14, 1.45)
	_spiral.global_position = _floor_point(actor.global_position) + Vector3.UP * 0.15
	_spiral.emission_shape = CPUParticles3D.EMISSION_SHAPE_RING
	_spiral.emission_ring_axis = Vector3.UP
	_spiral.emission_ring_radius = _seal_radius * 0.74
	_spiral.emission_ring_height = 0.18
	_spiral.emission_ring_cone_angle = 8.0
	_spiral.direction = Vector3.UP
	_spiral.spread = 180.0
	_spiral.initial_velocity_min = 0.20
	_spiral.initial_velocity_max = 0.85
	_spiral.radial_accel_min = -2.8
	_spiral.radial_accel_max = -1.2
	_spiral.tangential_accel_min = 5.0
	_spiral.tangential_accel_max = 9.5
	_spiral.orbit_velocity_min = 0.65
	_spiral.orbit_velocity_max = 1.45
	_spiral.gravity = Vector3(0.0, 0.65, 0.0)
	_spiral.emitting = true

	if _summoning:
		_seal.visible = false
		return
	if element == "Fire":
		_build_fire_ring()
	elif element == "Thunder":
		_build_thunder_ring()
	elif element == "Frost" or element == "Void":
		_build_shard_ring()


func _update_nova(p: float) -> void:
	var contact := float(_def["contact"])
	var charge := smoothstep(0.0, contact, p)
	var release := smoothstep(contact, 1.0, p) if p > contact else 0.0
	if _seal and not _summoning:
		_seal.visible = p < 0.97
		_seal_mat.set_shader_parameter("phase", (0.18 + 0.82 * charge) if p <= contact else (1.0 + (p - contact) * 2.18))
		_seal.scale = Vector3.ONE * _seal_radius * (0.85 + 0.15 * charge)

	if _core:
		var core_force := charge if p <= contact else (1.0 - smoothstep(0.38, 0.96, release))
		_core_mat.set_shader_parameter("force", core_force)
		_core_mat.set_shader_parameter("phase", _elapsed * 2.2 + 0.18)
		_core.visible = core_force > 0.012
		_core.global_position = _chest_pos() + Vector3.UP * height * 0.05
		var core_scale := _core_radius * (0.22 + 0.78 * charge)
		if p > contact:
			core_scale = _core_radius * (1.0 + 0.35 * release)
		_core.scale = Vector3.ONE * core_scale

	if _orbit_mat:
		_orbit_mat.set_shader_parameter("force", (0.15 + 0.85 * charge) if p <= contact else (1.0 - smoothstep(0.28, 0.92, release)))
		_orbit_mat.set_shader_parameter("phase", _elapsed * 2.8 + 0.4)
	for entry in _orbiters:
		var node := entry["node"] as MeshInstance3D
		if _summoning:
			# Three elemental seeds spiral upwards and fan out at the roar.
			var theta := float(entry.angle)+charge*TAU*.68
			var axis := _side()*cos(theta)+_fwd()*sin(theta)
			var radius := height*(.28+.32*charge+.54*release)
			node.global_position = _chest_pos()+axis*radius+Vector3.UP*height*(charge*.48-.22-.37*release)
			node.scale = Vector3.ONE*height*(.18+.31*charge)
			node.material_override.set_shader_parameter("phase",_elapsed*1.35)
			node.material_override.set_shader_parameter("force",smoothstep(.0,.13,p)*(1.0-release)*1.6)
			node.visible = true
			continue
		var base_radius := float(entry["radius"])
		var angle := float(entry["angle"]) + float(entry["speed"]) * (p * 2.4 + p * p * 4.6)
		var radial := base_radius * (1.0 - 0.80 * charge) if p <= contact else base_radius * (0.20 + 1.12 * release)
		var chest := _chest_pos()
		var pos := chest + Vector3(cos(angle) * radial, float(entry["height"]) + sin(angle * 1.7 + float(entry["bob"])) * height * 0.045, sin(angle) * radial)
		if p > contact:
			pos += Vector3.UP * height * 0.28 * release
		node.visible = p < 0.95
		node.global_position = pos
		node.scale = Vector3.ONE * float(entry["size"]) * ((0.55 + 0.45 * charge) if p <= contact else (1.0 + 1.4 * release))

	if _spiral:
		_spiral.emitting = p < contact * 0.93

	_update_element_ring(p, charge, release)
	if _bolt_node:
		_refresh_thunder_bolts(p, charge, release)


# Unit-length oblique crystal. Each face has its own normals and local UVs.
# All spikes in a cast share the mesh and the material.
func _nova_crystal() -> ArrayMesh:
	var surface := SurfaceTool.new()
	surface.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in 6:
		var angle := TAU*i/6.0
		var a := Vector3(cos(angle),0,sin(angle))
		var b := a.rotated(Vector3.UP,-TAU/6.0)
		var lower := Vector3.DOWN*.53
		var upper := Vector3.UP*.13 + Vector3.RIGHT*.32
		var tip := Vector3.UP*.5 + Vector3.RIGHT*.88
		var points := [lower+a,lower+b,upper+a*.73,upper+b*.73,tip]
		var uvs := [Vector2.ZERO,Vector2.RIGHT,Vector2(0,.64),Vector2(1,.64),Vector2(.5,1)]
		for face in [[0,2,1],[1,2,3],[2,4,3]]:
			var normal: Vector3 = (points[face[1]]-points[face[0]]).cross(points[face[2]]-points[face[0]]).normalized()
			for j in face:
				surface.set_normal(normal)
				surface.set_uv(uvs[j])
				surface.add_vertex(points[j])
	return surface.commit()


func _build_shard_ring() -> void:
	var count := 12 if adult else 10
	var base_h := height * (0.34 if adult else 0.92)
	var thick := height * (0.055 if adult else 0.134)
	var crystal := _nova_crystal()
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/dragon_nova_crystal.gdshader")
	mat.set_shader_parameter("core",palette.primary)
	mat.set_shader_parameter("tip",palette.hot)
	mat.set_shader_parameter("dark",palette.deep)
	for i in count:
		var angle := TAU * float(i) / float(count) + (0.11 if i % 2 == 0 else -0.06)
		var radial := _seal_radius * (0.47 + 0.10 * ((i * 7) % 3) / 2.0)
		var base := _floor_point(actor.global_position) + Vector3(cos(angle), 0.0, sin(angle)) * radial
		var node := _new_mesh(crystal, mat)
		node.visible = false
		node.rotation.y = -angle
		node.rotation.z = -.13 + .08 * sin(float(i) * 2.1)
		_shards.append({
			"node": node, "base": base, "angle": angle, "height": base_h * (0.78 + 0.28 * ((i * 5) % 3) / 2.0),
			"width": thick * (0.82 + 0.30 * ((i * 4) % 3) / 2.0),
			"delay": 0.035 * float(i % 4),
		})


func _build_fire_ring() -> void:
	var count := 8
	var base_h := height * (0.78 if adult else 1.22)
	var base_w := height * (0.44 if adult else 0.62)
	for i in count:
		var angle := TAU * float(i) / float(count) + 0.18 * sin(float(i))
		var radial := _seal_radius * (0.50 + 0.08 * ((i * 5) % 3) / 2.0)
		var mat := ShaderMaterial.new()
		mat.shader = FLAME_SHADER
		mat.set_shader_parameter("phase", float(i) * 2.4)
		mat.set_shader_parameter("outward", Vector3(cos(angle), 0.0, sin(angle)))
		var quad := QuadMesh.new()
		quad.size = Vector2(1.0, 1.0)
		var node := _new_mesh(quad, mat)
		node.visible = false
		node.rotation.y = angle
		_plumes.append({
			"node": node, "mat": mat, "angle": angle,
			"base": _floor_point(actor.global_position) + Vector3(cos(angle), 0.0, sin(angle)) * radial,
			"height": base_h * (0.78 + 0.26 * ((i * 4) % 3) / 2.0),
			"width": base_w * (0.84 + 0.24 * ((i * 5) % 3) / 2.0),
			"delay": 0.028 * float(i % 3),
		})


func _build_thunder_ring() -> void:
	_ensure_bolt_node()


func _ensure_bolt_node() -> void:
	if _bolt_mesh != null:
		return
	_bolt_mesh = ImmediateMesh.new()
	_bolt_mat = StandardMaterial3D.new()
	_bolt_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_bolt_mat.vertex_color_use_as_albedo = true
	_bolt_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_bolt_mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	_bolt_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	_bolt_node = _new_mesh(_bolt_mesh, _bolt_mat)
	_bolt_node.extra_cull_margin = 6.0


func _update_element_ring(p: float, charge: float, release: float) -> void:
	if not _shards.is_empty():
		for entry in _shards:
			var node := entry["node"] as MeshInstance3D
			var rise := smoothstep(float(entry["delay"]), 0.22 + float(entry["delay"]), p / maxf(float(_def["contact"]), 0.01))
			var after := 1.0 - smoothstep(0.58, 1.0, release)
			var h := float(entry["height"]) * rise * after
			node.visible = h > 0.015
			if not node.visible:
				continue
			var w := float(entry["width"]) * (0.72 + 0.38 * rise)
			node.scale = Vector3(w, h, w)
			node.global_position = (entry["base"] as Vector3) + Vector3.UP * h * 0.5
	if not _plumes.is_empty():
		for entry in _plumes:
			var node := entry["node"] as MeshInstance3D
			var mat := entry["mat"] as ShaderMaterial
			var rise := smoothstep(float(entry["delay"]), 0.28 + float(entry["delay"]), p / maxf(float(_def["contact"]), 0.01))
			var after := 1.0 - smoothstep(0.62, 1.0, release)
			var h := float(entry["height"]) * rise * after
			node.visible = h > 0.02
			if not node.visible:
				continue
			node.scale = Vector3(float(entry["width"]), h, float(entry["width"]))
			node.global_position = (entry["base"] as Vector3) + Vector3.UP * h * 0.34
			mat.set_shader_parameter("phase", float(entry["angle"]) * 1.7 + _elapsed * 2.7)


func _refresh_thunder_bolts(p: float, charge: float, release: float) -> void:
	_bolt_mesh.clear_surfaces()
	if p > 0.96:
		return
	# Eight storm strikes land around the whelp, outside the blazing seal, so
	# the silhouette of the magic stays readable in a dark cavern.  Four short
	# inner arcs tie the rune circle back to the chest core.
	var chest := _chest_pos()
	var count := 8
	for i in count:
		var angle := TAU * float(i) / float(count) + p * 1.7 + 0.22 * sin(float(i) * 2.7)
		var radial := Vector3(cos(angle), 0.0, sin(angle))
		var foot_radius := _seal_radius * (1.06 + 0.16 * (float((i * 5) % 3) / 2.0))
		var foot := _floor_point(actor.global_position + radial * foot_radius)
		var sky_height := height * (2.55 + 0.42 * (float((i * 4) % 3) / 2.0) + 0.12 * sin(float(i) * 1.9))
		var top := actor.global_position + radial * foot_radius * 1.14 + Vector3.UP * sky_height
		var energy := smoothstep(0.06, 0.42, charge) * (1.0 - 0.72 * release)
		energy *= 0.62 + 0.38 * abs(sin(float(i) * 2.37 + p * 13.0))
		_draw_bolt(foot, top, height * 0.020, float(i) * 3.71 + p * 6.0, energy)
	for i in 4:
		var angle := TAU * float(i) / 4.0 + p * 2.1
		var radial := Vector3(cos(angle), 0.0, sin(angle))
		var foot := _floor_point(actor.global_position + radial * _seal_radius * 0.48)
		_draw_bolt(foot, chest, height * 0.012, float(i) * 5.3 + p * 8.0,
			0.55 * smoothstep(0.10, 0.50, charge) * (1.0 - 0.55 * release))
	_bolt_node.visible = true


func _draw_bolt(a: Vector3, b: Vector3, width: float, seed: float, energy: float) -> void:
	if energy <= 0.01:
		return
	var camera := get_viewport().get_camera_3d()
	if camera == null:
		return
	var length := a.distance_to(b)
	if length < 0.01:
		return
	var direction := (b - a) / length
	var cam_pos := camera.global_position
	for layer in 2:
		_bolt_mesh.surface_begin(Mesh.PRIMITIVE_TRIANGLE_STRIP, _bolt_mat)
		var layer_width := width * (1.0 if layer == 0 else 0.42)
		var layer_color := Color(palette["primary"], (0.28 if layer == 0 else 0.95) * energy)
		if layer == 1:
			layer_color = Color(palette["hot"], 0.92 * energy)
		for j in 15:
			var t := float(j) / 14.0
			var base := a.lerp(b, t)
			var to_cam := (cam_pos - base).normalized()
			var side := direction.cross(to_cam)
			if side.length_squared() < 1e-5:
				side = Vector3.RIGHT
			side = side.normalized()
			var jitter := side * (sin(seed + t * 23.0) * 0.13 + sin(seed * 2.3 + t * 47.0) * 0.055)
			jitter += Vector3.UP * sin(seed * 1.7 + t * 19.0) * 0.045
			var point := base + jitter * length * 0.22
			var taper := 0.22 + 0.78 * sin(PI * t)
			_bolt_mesh.surface_set_color(layer_color)
			_bolt_mesh.surface_add_vertex(point - side * layer_width * taper)
			_bolt_mesh.surface_set_color(layer_color)
			_bolt_mesh.surface_add_vertex(point + side * layer_width * taper)
		_bolt_mesh.surface_end()
	_bolt_node.visible = true


# ---------------------------------------------------------------------------
# Wingstorm: paired wing-tip crescent volleys that follow curved Bezier paths,
# plus wind wisps streaming from the moving wing bones.
# ---------------------------------------------------------------------------
func _build_wingstorm() -> void:
	_seal_radius = 13.0 if adult else 4.0
	for side_sign in [-1.0, 1.0]:
		for i in 2:
			var mat := ShaderMaterial.new()
			mat.shader = SLASH_SHADER
			mat.set_shader_parameter("tint", palette["primary"])
			mat.set_shader_parameter("hot", palette["hot"])
			mat.set_shader_parameter("style", 1.0)
			mat.set_shader_parameter("phase", float(i) * 2.3)
			mat.set_shader_parameter("gain", 0.0)
			var node := _new_mesh(QuadMesh.new(), mat)
			node.visible = false
			_blades.append({
				"node": node, "mat": mat, "side": side_sign, "index": i,
				"delay": 0.0 if side_sign > 0.0 else 0.04,
			})
	for side_sign in [-1.0, 1.0]:
		var wisps := _new_mote_field(int(72 if adult else 38), int(palette["mote"]), 0.26 if adult else 0.14, 0.82)
		wisps.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
		wisps.emission_sphere_radius = height * 0.055
		wisps.direction = Vector3(0.0, 0.0, 1.0)
		wisps.spread = 22.0
		wisps.initial_velocity_min = 1.8 if adult else 0.95
		wisps.initial_velocity_max = 4.6 if adult else 2.2
		wisps.tangential_accel_min = 0.8
		wisps.tangential_accel_max = 2.4
		wisps.gravity = Vector3(0.0, 0.26, 0.0)
		wisps.emitting = false
		_wisp_emitters.append(wisps)


func _update_wingstorm(p: float) -> void:
	if _def.has("air_start") and _def.has("air_end"):
		var total := maxf(float(_def["duration"]), 0.01)
		var air_a := float(_def["air_start"]) / total
		var air_b := float(_def["air_end"]) / total
		p = clampf((p - air_a) / maxf(air_b - air_a, 0.0001), 0.0, 1.0)
	var fwd := _fwd()
	var sidevec := _side()
	var left_wing := _wing_pos(1.0)
	var right_wing := _wing_pos(-1.0)
	for entry in _blades:
		var node := entry["node"] as MeshInstance3D
		var mat := entry["mat"] as ShaderMaterial
		var side_sign := float(entry["side"])
		var i := int(entry["index"])
		var t := (p - (0.26 + 0.06 * i + float(entry["delay"]))) / 0.56
		if t <= 0.0 or t >= 1.0:
			node.visible = false
			continue
		var te := smoothstep(0.0, 1.0, t)
		var wing := left_wing if side_sign > 0.0 else right_wing
		var end := (actor.global_position + fwd * height * (0.88 - 0.16 * i)
			+ Vector3.UP * height * (0.25 + 0.17 * i) + sidevec * side_sign * height * (0.18 + 0.12 * i))
		var control := (wing.lerp(end, 0.42) + Vector3.UP * height * (0.30 + 0.09 * i)
			+ sidevec * side_sign * height * (0.24 + 0.06 * i) + fwd * height * 0.12)
		var pos := wing * (1.0 - te) * (1.0 - te) + control * 2.0 * (1.0 - te) * te + end * te * te
		pos += Vector3.UP * height * 0.10 * sin(PI * te)
		var size := height * (0.31 + 0.07 * i) * (0.62 + 0.55 * te)
		node.visible = true
		node.global_transform = _billboard(pos, size, side_sign * (0.35 + te * 1.4) + i * 0.95)
		mat.set_shader_parameter("phase", _elapsed * 2.6 + i * 2.1)
		mat.set_shader_parameter("gain", 0.92 * smoothstep(0.0, 0.13, t) * (1.0 - smoothstep(0.58, 1.0, t)))

	for i in _wisp_emitters.size():
		var wisps := _wisp_emitters[i]
		var wing := left_wing if i == 0 else right_wing
		wisps.global_transform = Transform3D(_basis_z(fwd), wing)
		wisps.emitting = p > 0.16 and p < 0.86


# ---------------------------------------------------------------------------
# Contact pulse / particle helpers.
# ---------------------------------------------------------------------------
func _on_contact(p: float) -> void:
	if skill_audio:
		skill_audio.impact("call_brood" if _summoning else _skill,_mouth_pos())
	var kind := String(_def["kind"])
	if not adult and kind == "breath":
		preload("res://scripts/monster_attack_audio.gd").contact(actor,"black_dragon_brood_"+element.to_lower())
	if kind=="breath" or (kind=="nova" and not _summoning):
		_erupt(kind=="breath",_elapsed-_contact_at)
		if not adult and kind=="nova":
			_sound({"Fire":"kharoz_nova","Thunder":"azure_bolt","Frost":"skill_shatter"}[element],actor.global_position,1.32,-10.)
	if kind == "rend":
		var point := _mouth_pos()
		_spawn_burst(point, 34 if adult else 18, 5.0 if adult else 2.4, 1.0, height * 0.045)
		_tremor(point, float(_def["impact"]))
	elif kind == "breath":
		var point := _breath_target + Vector3.UP * 0.08
		_spawn_burst(point, 58 if adult else 26, 4.6 if adult else 2.2, 0.85, maxf(0.4, _breath_width * 0.55))
		_spawn_shock(_floor_point(point), maxf(0.85, _breath_width * 1.18), palette["tone"], 5.0, 0.0, 0.70)
		_tremor(point, float(_def["impact"]))
	elif _summoning:
		for entry in _orbiters:
			_spawn_burst(entry.node.global_position,24,4.0,.8,height*.05)
		_tremor(actor.global_position,.5)
	elif kind == "nova":
		var point := _floor_point(actor.global_position)
		_spawn_burst(point + Vector3.UP * height * 0.30, 112 if adult else 48, 8.0 if adult else 3.8, 1.0, height * 0.12)
		_spawn_burst(point + Vector3.UP * height * 0.55, 46 if adult else 24, 4.8 if adult else 2.4, 1.0, height * 0.10)
		_spawn_shock(point, _seal_radius * 1.05, palette["primary"], 6.0 if adult else 5.0, 0.0, 0.86)
		_spawn_shock(point, _seal_radius * 0.76, palette["tone"], 4.0, 0.12, 0.78)
		_tremor(point, float(_def["impact"]))
	elif kind == "wingstorm":
		var point := _floor_point(actor.global_position)
		_spawn_burst(actor.global_position + Vector3.UP * height * 0.55, 62 if adult else 32, 6.5 if adult else 3.0, 1.0, height * 0.18)
		_spawn_shock(point, _seal_radius * 0.92, palette["tone"], 4.0, 0.0, 0.64)
		_tremor(point, float(_def["impact"]))


func _tremor(point: Vector3, strength: float) -> void:
	var game := get_tree().current_scene
	if adult and strength>=.55 and game and game.has_method("landing_tremor"):
		game.landing_tremor(point,strength)
	elif game and game.has_method("impact_tremor"):
		game.impact_tremor(point, strength if adult else strength * 0.45)


func _on_landing() -> void:
	_erupt(false,_elapsed-_landing_at)
	var center := _landing_center()
	if skill_audio:
		skill_audio.impact("landing",center)
	_spawn_landing_dust(center)
	_spawn_shock(_floor_point(actor.global_position),_seal_radius,palette.primary,8.0,_landing_at-_contact_at,.68)
	var strength := float(_def.get("landing_impact", 0.95))
	if not adult:
		strength *= 0.45
	var game := get_tree().current_scene
	if game:
		if game.has_method("landing_tremor"):
			game.landing_tremor(center, strength)
		elif game.has_method("impact_tremor"):
			game.impact_tremor(center, strength)


func _landing_center() -> Vector3:
	var feet := _foot_ground_points()
	if feet.is_empty():
		return _floor_point(actor.global_position)
	var sum := Vector2.ZERO
	for foot in feet:
		sum += Vector2(foot.x, foot.z)
	var c := sum / float(feet.size())
	return _floor_point(Vector3(c.x,0,c.y))


func _foot_ground_points() -> Array[Vector3]:
	var points: Array[Vector3] = []
	for index in _foot_indices:
		if index >= 0:
			var p := _bone_world(index, actor.global_position)
			points.append(_floor_point(p))
	if points.is_empty():
		points.append(_floor_point(actor.global_position))
	return points


func _spawn_landing_dust(center: Vector3) -> void:
	if _dust_root == null:
		return
	var feet := _foot_ground_points()
	var spread := 0.0
	for foot in feet:
		spread = maxf(spread, Vector2(foot.x - center.x, foot.z - center.z).length())
	spread = maxf(spread, height * 0.16)
	var rng := RandomNumberGenerator.new()
	rng.seed = 0x57A1D
	var dust_color: Color = palette.get("dust", palette["tone"])
	_spawn_dust_ring(center, maxf(spread * 1.90, height * 0.48), dust_color,
		0.95 if adult else 0.70, 0.38, 0.0)
	_spawn_dust_ring(center, maxf(spread * 1.20, height * 0.30), dust_color.lightened(0.08),
		0.65 if adult else 0.50, 0.22, 0.08)
	var per_foot := 4 if economy else (10 if adult else 6)
	for foot in feet:
		var out2 := Vector2(foot.x - center.x, foot.z - center.z)
		if out2.length_squared() < 0.001:
			out2 = Vector2(rng.randf_range(-1.0, 1.0), rng.randf_range(-1.0, 1.0))
		var outward := Vector3(out2.x, 0.0, out2.y).normalized()
		for i in per_foot:
			var dir := outward.rotated(Vector3.UP, rng.randf_range(-0.62, 0.62))
			var origin := Vector3(foot.x, 0.04, foot.z)
			origin += Vector3(rng.randf_range(-0.38, 0.38), 0.0, rng.randf_range(-0.38, 0.38)) * (1.0 if adult else 0.6)
			_spawn_dust_puff(origin, dir,
				rng.randf_range(1.50, 4.10) if adult else rng.randf_range(0.70, 2.05),
				rng.randf_range(0.35, 1.85) if adult else rng.randf_range(0.15, 0.80),
				rng.randf_range(1.40, 1.95) if adult else rng.randf_range(0.98, 1.38),
				rng.randf_range(0.50, 0.95) if adult else rng.randf_range(0.24, 0.46),
				rng.randf_range(2.20, 3.60) if adult else rng.randf_range(0.95, 1.55),
				rng.randf_range(0.0, 0.10),
				dust_color.darkened(rng.randf_range(0.0, 0.12)),
				rng.randf_range(-0.5, 0.5))
	var central := 12 if adult else 7
	for i in central:
		var angle := rng.randf_range(0.0, TAU)
		var dir := Vector3(cos(angle), 0.0, sin(angle))
		var origin := center + dir * rng.randf_range(0.0, 0.7) * (1.0 if adult else 0.55)
		origin.y = 0.04
		_spawn_dust_puff(origin, dir,
			rng.randf_range(0.65, 2.00) if adult else rng.randf_range(0.30, 0.90),
			rng.randf_range(0.15, 1.05) if adult else rng.randf_range(0.07, 0.48),
			rng.randf_range(1.45, 2.00) if adult else rng.randf_range(1.05, 1.42),
			rng.randf_range(0.58, 1.05) if adult else rng.randf_range(0.27, 0.50),
			rng.randf_range(2.40, 3.80) if adult else rng.randf_range(1.05, 1.65),
			rng.randf_range(0.0, 0.08),
			dust_color.darkened(rng.randf_range(0.02, 0.16)),
			rng.randf_range(-0.5, 0.5))
	var perimeter := 16 if adult else 10
	for i in perimeter:
		var angle := TAU * float(i) / float(perimeter) + rng.randf_range(-0.12, 0.12)
		var dir := Vector3(cos(angle), 0.0, sin(angle))
		var origin := center + dir * rng.randf_range(0.55, 0.95) * spread
		origin.y = 0.04
		_spawn_dust_puff(origin, dir,
			rng.randf_range(1.85, 4.60) if adult else rng.randf_range(0.85, 2.25),
			rng.randf_range(0.30, 1.55) if adult else rng.randf_range(0.14, 0.72),
			rng.randf_range(1.40, 1.95) if adult else rng.randf_range(0.98, 1.38),
			rng.randf_range(0.50, 0.95) if adult else rng.randf_range(0.24, 0.46),
			rng.randf_range(2.20, 3.90) if adult else rng.randf_range(0.98, 1.60),
			rng.randf_range(0.0, 0.14),
			dust_color.darkened(rng.randf_range(0.02, 0.16)),
			rng.randf_range(-0.5, 0.5))
	_dust_max_life = maxf(_dust_max_life, 0.2)


func _spawn_dust_ring(center: Vector3, radius: float, color: Color, life: float, alpha: float, delay: float) -> void:
	var mat := ShaderMaterial.new()
	mat.shader = DUST_RING_SHADER
	mat.set_shader_parameter("tint", color)
	mat.set_shader_parameter("phase", 0.0)
	mat.set_shader_parameter("intensity", 0.0)
	var plane := PlaneMesh.new()
	plane.size = Vector2(2.0, 2.0)
	var node := _new_dust_mesh(plane, mat)
	node.global_position = center
	node.scale = Vector3.ONE * radius
	node.visible = false
	_dust_rings.append({
		"node": node, "mat": mat, "radius": radius, "life": life, "alpha": alpha, "delay": delay,
	})
	_dust_max_life = maxf(_dust_max_life, delay + life)


func _spawn_dust_puff(origin: Vector3, direction: Vector3, speed: float, rise: float,
		life: float, size0: float, size1: float, delay: float, color: Color, spin: float) -> void:
	var mat := ShaderMaterial.new()
	mat.shader = DUST_SHADER
	mat.set_shader_parameter("tint", color)
	mat.set_shader_parameter("core", color.lightened(0.14))
	var seed_value := float(_dust_puffs.size()) * 1.37 + speed * 0.11 + size0 * 3.1
	mat.set_shader_parameter("seed", seed_value)
	mat.set_shader_parameter("fade", 0.0)
	var quad := QuadMesh.new()
	quad.size = Vector2(1.0, 1.0)
	var node := _new_dust_mesh(quad, mat)
	node.visible = false
	_dust_puffs.append({
		"node": node, "mat": mat, "origin": origin, "direction": direction,
		"speed": speed, "rise": rise, "life": life, "size0": size0, "size1": size1,
		"delay": delay, "spin": spin, "opacity": 0.54 if adult else 0.64,
	})
	_dust_max_life = maxf(_dust_max_life, delay + life)


func _new_dust_mesh(mesh: Mesh, material: Material) -> MeshInstance3D:
	var node := MeshInstance3D.new()
	node.mesh = mesh
	node.material_override = material
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	node.extra_cull_margin = 10.0
	_dust_root.add_child(node)
	return node


func _update_landing_dust(age_all: float) -> void:
	if _dust_root == null:
		return
	for entry in _dust_rings:
		var node := entry["node"] as MeshInstance3D
		var mat := entry["mat"] as ShaderMaterial
		var age := age_all - float(entry["delay"])
		var life := float(entry["life"])
		if age < 0.0 or age > life:
			node.visible = false
			continue
		var k := clampf(age / life, 0.0, 1.0)
		var fade := smoothstep(0.0, 0.08, k) * (1.0 - smoothstep(0.58, 1.0, k))
		node.visible = true
		node.scale = Vector3.ONE * float(entry["radius"]) * (0.78 + 0.30 * k)
		mat.set_shader_parameter("phase", k)
		mat.set_shader_parameter("intensity", float(entry["alpha"]) * fade)
	for entry in _dust_puffs:
		var node := entry["node"] as MeshInstance3D
		var mat := entry["mat"] as ShaderMaterial
		var age := age_all - float(entry["delay"])
		var life := float(entry["life"])
		if age < 0.0 or age > life:
			node.visible = false
			continue
		var k := clampf(age / life, 0.0, 1.0)
		var move := 1.0 - exp(-age * 2.4)
		var rise_move := 1.0 - exp(-age * 1.65)
		var pos := (entry["origin"] as Vector3) + (entry["direction"] as Vector3) * float(entry["speed"]) * move
		pos += Vector3.UP * float(entry["rise"]) * rise_move
		var grow := 1.0 - exp(-age * 2.8)
		var size := lerpf(float(entry["size0"]), float(entry["size1"]), clampf(grow, 0.0, 1.0))
		var fade := smoothstep(0.0, 0.14, k) * (1.0 - smoothstep(0.58, 1.0, k))
		node.visible = true
		node.global_transform = _billboard(pos, size, float(entry["spin"]) + age * 0.45)
		mat.set_shader_parameter("fade", fade * float(entry["opacity"]))


func _clear_dust() -> void:
	_dust_tail_active = false
	_dust_tail_base = 0.0
	_dust_tail_time = 0.0
	_dust_max_life = 0.0
	_dust_rings.clear()
	_dust_puffs.clear()
	if _dust_root != null:
		for child in _dust_root.get_children():
			_dust_root.remove_child(child)
			child.queue_free()


func _spawn_shock(point: Vector3, radius: float, tone: Color, lobes: float, delay: float, life: float) -> void:
	var mat := ShaderMaterial.new()
	mat.shader = SEAL_SHADER
	mat.set_shader_parameter("tone", tone)
	mat.set_shader_parameter("hot", palette["hot"])
	mat.set_shader_parameter("phase", 1.0)
	mat.set_shader_parameter("lobes", lobes)
	mat.set_shader_parameter("intensity", 1.10 if adult else 1.25)
	var plane := PlaneMesh.new()
	plane.size = Vector2(2.0, 2.0)
	var node := _new_mesh(plane, mat)
	node.global_position = point
	node.scale = Vector3.ONE * radius
	node.visible = false
	_shock_seals.append({
		"node": node, "mat": mat, "radius": radius, "lobes": lobes,
		"birth": _contact_at + delay, "life": life,
	})


func _update_shocks() -> void:
	for entry in _shock_seals:
		var node := entry["node"] as MeshInstance3D
		var mat := entry["mat"] as ShaderMaterial
		var age := _elapsed - float(entry["birth"])
		var life := float(entry["life"])
		if age < 0.0 or age > life:
			node.visible = false
			continue
		var k := age / life
		node.visible = true
		mat.set_shader_parameter("phase", 1.0 + k * 2.2)
		node.scale = Vector3.ONE * float(entry["radius"]) * (0.72 + 0.38 * ease(k, 0.35))


func _new_mote_field(amount: int, shape: int, size: float, lifetime: float) -> CPUParticles3D:
	var particles := CPUParticles3D.new()
	particles.amount = maxi(4,amount/2) if economy else amount
	particles.lifetime = lifetime
	particles.one_shot = false
	particles.emitting = false
	particles.local_coords = false
	particles.spread = 12.0
	particles.direction = Vector3.UP
	particles.initial_velocity_min = 0.05
	particles.initial_velocity_max = 0.25
	particles.gravity = Vector3.ZERO
	particles.scale_amount_min = 0.55
	particles.scale_amount_max = 1.20
	particles.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	particles.emission_sphere_radius = 0.10
	particles.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var fade := Gradient.new()
	fade.colors = PackedColorArray([Color(1.0, 1.0, 1.0, 0.0), Color(1.0, 1.0, 1.0, 1.0), Color(1.0, 1.0, 1.0, 1.0), Color(1.0, 1.0, 1.0, 0.0)])
	fade.offsets = PackedFloat32Array([0.0, 0.10, 0.62, 1.0])
	particles.color_ramp = fade
	particles.mesh = _mote_quad(shape, size)
	_fx_root.add_child(particles)
	_motes.append(particles)
	return particles


func _mote_quad(shape: int, size: float) -> QuadMesh:
	var mat := ShaderMaterial.new()
	mat.shader = MOTE_SHADER
	mat.set_shader_parameter("tint", palette["primary"])
	mat.set_shader_parameter("hot", palette["hot"])
	mat.set_shader_parameter("shape", shape)
	mat.set_shader_parameter("intensity", 1.0)
	var quad := QuadMesh.new()
	quad.size = Vector2.ONE * size
	quad.material = mat
	return quad


func _spawn_burst(origin: Vector3, count: int, speed: float, randomness: float, radius: float) -> void:
	var particles := _new_mote_field(count, int(palette["mote"]), 0.28 if adult else 0.16, 0.95)
	particles.one_shot = true
	particles.emitting = false
	particles.explosiveness = 0.94
	particles.lifetime_randomness = 0.14 + 0.26 * randomness
	particles.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE_SURFACE
	particles.emission_sphere_radius = radius
	particles.direction = Vector3.UP
	particles.spread = 180.0
	particles.initial_velocity_min = speed * 0.32
	particles.initial_velocity_max = speed
	particles.gravity = Vector3(0.0, -1.6, 0.0)
	particles.global_position = origin
	particles.finished.connect(particles.queue_free)
	particles.emitting = true


func _erupt(cone: bool, late: float) -> void:
	if not _fx_visible or late > .85:
		return
	var radius := _reach if _reach>0. else (_breath_len if cone else _seal_radius)
	var wave := Rupture.new()
	add_child(wave)
	wave.top_level = true
	wave.global_position = _floor_point(actor.global_position)
	wave.global_rotation.y = _yaw()
	_wave = wave
	wave.set_process(false)
	wave.build(element,int(_raid_start) if _raid_start>=0. else randi(),radius,cone,economy)


func _sound(clip: String, point: Vector3, pitch: float, db: float) -> void:
	var audio := get_node("/root/GameAudio")
	if audio.closing or not audio.focused:
		return
	var cue := AudioStreamPlayer3D.new()
	cue.bus = &"Effects"
	cue.max_distance = 56.
	cue.unit_size = 16.
	cue.stream = load("res://assets/audio/"+clip+".wav")
	cue.volume_db = db
	cue.pitch_scale = pitch
	add_child(cue)
	cue.top_level = true
	cue.global_position = point
	cue.finished.connect(cue.queue_free)
	cue.play()


func _ground_hit(bone: String, birth: float, weight: float, heavy := false) -> void:
	var point := _floor_point(_bone_world(skeleton.find_bone(bone),actor.global_position))
	var scale_factor := weight*(1. if adult else .36)
	var game := get_tree().current_scene
	if heavy and adult and game and game.has_method("landing_tremor"):
		game.landing_tremor(point,weight)
	else:
		_tremor(point,weight*.68)
	_sound("skills/black_dragon_landing",point,(.91 if adult else 1.67)/sqrt(weight),-9. if heavy else -16.)
	var count := 6 if economy else (16 if adult else 8)
	_spawn_dust_ring(point,4.7*scale_factor,palette.dust,.89,.52,birth)
	for i in count:
		var dir := Vector3.BACK.rotated(Vector3.UP,i*TAU/count)
		_spawn_dust_puff(point,dir,(2.75+sin(i*4.))*scale_factor,(.85+.48*cos(i))*scale_factor,
			1.28+.17*sin(i),.52*scale_factor,2.52*scale_factor,birth,palette.dust,.68*cos(i))


func _tail_strike() -> void:
	var hit := _landing_at if _landing_at>0. else _contact_at
	var birth := lerpf(hit,_def.duration,.2)-hit
	_ground_hit("Tail7",birth,.84 if adult else .65)


func death_length() -> float:
	return 7.6 if adult else 3.2


func begin_death() -> void:
	motion.dying_from = motion.capture()
	_death_lift = actor.position.y-_rest_y
	_death_bank = actor.rotation.z-_rest_roll
	stop_raid()
	_ground_y = actor.global_position.y
	_death_phase = 0.
	# Discard the return-to-idle crossfade so the final body pose does
	# not depend on which clip was interrupted.
	player.stop(true)
	skeleton.reset_bone_poses()
	player.play(clip_prefix+"Idle",0.,0.)
	player.pause()
	player.seek(0.,true)
	sample_death(0.)


func sample_death(p: float) -> void:
	# Tween arguments are single precision. Snap to the cue boundaries
	# before testing crossings, even when the next snapshot arrives late.
	p = roundf(p*1000000.)/1000000.
	motion.restore()
	motion.collapse(p)
	var start := 1.-smoothstep(0.,.12,p)
	actor.position.y = _rest_y+_death_lift*start
	actor.rotation.z = _rest_roll+_death_bank*start
	var flare := smoothstep(0.,.15,p)*(1.-smoothstep(.17,.61,p))
	for mat in _skin:
		mat.set_shader_parameter("charge",flare*(.82+.18*sin(48.*p)))
		mat.set_shader_parameter("extinguish",smoothstep(.42,.79,p))
		mat.set_shader_parameter("ash",smoothstep(.82,1.,p))
	# Only play impacts that are still current when catching up after a stall.
	if _death_phase<.06 and p>=.06 and p<.17:
		_sound("rimefang_howl",_mouth_pos(),.61 if adult else 1.46,-5. if adult else -13.)
	if _death_phase<.84 and p>=.84 and p<.91:
		for bone in ["Wing_Hand_L","Wing_Hand_R","Chest","Head","Tail4"]:
			var point := _bone_world(skeleton.find_bone(bone),actor.global_position)
			var motes := _new_mote_field(22 if adult else 7,0,height*.022,death_length()*.14)
			motes.one_shot = true
			motes.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
			motes.emission_sphere_radius = height*.11
			motes.global_position = point
			motes.direction = Vector3.UP
			motes.gravity = Vector3.UP*1.6
			motes.emitting = true
	if _death_phase<.32 and p>=.32 and p<.43:
		_ground_hit("Fore_Foot_L",.32*death_length(),.72)
	if _death_phase<.53 and p>=.53 and p<.64:
		_ground_hit("Chest",.53*death_length(),1.42,true)
	if _death_phase<.61 and p>=.61 and p<.66:
		_ground_hit("Tail7",.61*death_length(),.76)
	if _death_phase<.66 and p>=.66 and p<.77:
		_ground_hit("Head",.66*death_length(),1.02,true)
	_update_landing_dust(p*death_length())
	_death_phase = p


func reset_death() -> void:
	motion.restore()
	motion.dying_from.clear()
	for mat in _skin:
		mat.set_shader_parameter("extinguish",0.)
		mat.set_shader_parameter("ash",0.)
	stop_raid()
