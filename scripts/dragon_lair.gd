extends Node3D
## The Black Dragon Lair's living set dressing.
##
## The region GLB is a closed, irregular ~70 x 69 m chamber with a 35 m vault,
## a 20 × 14 m entrance hall around the portal, rune circle, crystals and hoard.
## This script adds the offline dragon preview, the crystal/portal lights
## and the actual outlet for the portal shader, then temporarily darkens the
## shared Atmosphere environment.  Every shared value is captured and restored
## in _exit_tree so other regions keep their daylight.
##
## The review map also spawns all three half-scale brood whelps and walks them
## around independent loops. Online, MonsterStream owns all four actors.

const GLB_UTIL := preload("res://scripts/glb_util.gd")
const Hide := preload("res://scripts/lair_hide.gd")
const DRAGON_V2_PATH := "res://assets/models/monsters/black_dragon_v2.glb"
const REVIEW_REGION := "dragon_lair_review"
const PORTAL_SHADER := preload("res://shaders/dragon_lair_portal.gdshader")
const CRYSTAL_SHADER := preload("res://shaders/lair_crystal.gdshader")
const RUNE_SHADER := preload("res://shaders/lair_rune.gdshader")
const MIST_SHADER := preload("res://shaders/lair_mist.gdshader")
const MOTES_SHADER := preload("res://shaders/lair_motes.gdshader")
const FIREFLY_SHADER := preload("res://shaders/lair_fireflies.gdshader")
const SHAFT_SHADER := preload("res://shaders/lair_shaft.gdshader")
const CONTACT_SHADER := preload("res://shaders/lair_contact.gdshader")
const VAPOR := preload("res://assets/worlds/island/vapor.png")
const DRAGON_SKILL_FX := preload("res://scripts/dragon_skill_fx.gd")

## Crystal and rune colour overrides.  Colors are linear values because these
## shaders write EMISSION directly into the HDR buffer.
const CRYSTAL_DEFS := {
	"Lair_ShardViolet": {
		"body": Vector3(0.20, 0.072, 0.48), "deep": Vector3(0.020, 0.006, 0.060),
		"rim": Vector3(0.72, 0.50, 1.00), "glow": Vector3(0.36, 0.080, 1.00),
		"base": 0.32, "edge": 0.88,
	},
	"Lair_ShardBlue": {
		"body": Vector3(0.060, 0.16, 0.42), "deep": Vector3(0.006, 0.020, 0.075),
		"rim": Vector3(0.45, 0.80, 1.00), "glow": Vector3(0.07, 0.36, 1.00),
		"base": 0.30, "edge": 0.82,
	},
	"Lair_ShardPale": {
		"body": Vector3(0.38, 0.30, 0.58), "deep": Vector3(0.085, 0.060, 0.18),
		"rim": Vector3(0.88, 0.80, 1.00), "glow": Vector3(0.58, 0.44, 1.00),
		"base": 0.36, "edge": 0.94,
	},
}
const RUNE_DEFS := {
	"Lair_GlyphViolet": {"tint": Vector3(0.34, 0.08, 1.00), "energy": 0.64},
	"Lair_GlyphCyan": {"tint": Vector3(0.06, 0.38, 1.00), "energy": 0.58},
}

## Review-map inspection patrol. The 2.5x v2 is already boss-sized, so keep the
## loop inside the 70 m chamber but clear of the wall props and the vestibule
## doorway.
const PATROL_RADIUS := 9.0
const PATROL_SPEED := 0.9
const PATROL_START_ANGLE := PI

## Review-only brood.  Each whelp is its own game GLB (root armature at 0.5x),
## with its own AnimationPlayer and an independent slow inspection loop.
## Whelps live on their own visual layer so a dedicated fill can lift them
## without flooding the arena floor, walls or the adult.  The selected
## environment lights are linked to the same layer; the rest of the scene
## ignores it.  This keeps the brood at six light sources, below the
## Compatibility renderer's per-object budget.
const BROOD_LAYER := 2
const BROOD_LIGHT_NAMES := ["Key", "Rim", "Blue_01", "Blue_04", "WallHeart"]

const BROOD_SPAWNS := [
	{"element": "Frost", "path": "res://assets/models/monsters/black_dragon_brood_frost.glb",
		"center": Vector3(-18.5, 0.0, 5.0), "radius": 5.5, "speed": 0.95,
		"direction": 1.0, "angle": 0.0, "clip_offset": 0.0},
	{"element": "Fire", "path": "res://assets/models/monsters/black_dragon_brood_fire.glb",
		"center": Vector3(18.5, 0.0, 5.0), "radius": 5.5, "speed": 0.90,
		"direction": -1.0, "angle": PI, "clip_offset": 0.45},
	{"element": "Thunder", "path": "res://assets/models/monsters/black_dragon_brood_thunder.glb",
		"center": Vector3(0.0, 0.0, 10.0), "radius": 5.0, "speed": 1.05,
		"direction": 1.0, "angle": 0.0, "clip_offset": 0.90},
]

## Studio's anchor positions in Godot space (x, y, z).  The anchors are read
## from the GLB when present; these constants are only a fallback for a map
## whose empties have been renamed.  The larger chamber needs wider accent
## ranges than the original 40 m room.
const OMNIS := {
	"FX_Light_Portal": {"pos": Vector3(4.90, 4.76, 41.75), "color": Color(0.66, 0.46, 1.0), "energy": 9.0, "range": 27.0},
	"FX_Light_Blue_01": {"pos": Vector3(31.86, 5.53, 0.0), "color": Color(0.40, 0.62, 1.0), "energy": 24.0, "range": 32.0},
	"FX_Light_Blue_04": {"pos": Vector3(-27.10, 5.53, 0.0), "color": Color(0.40, 0.62, 1.0), "energy": 24.0, "range": 32.0},
	"FX_Light_Violet_02": {"pos": Vector3(22.90, 5.71, -22.90), "color": Color(0.72, 0.54, 1.0), "energy": 18.0, "range": 32.0},
	"FX_Light_Hoard_01": {"pos": Vector3(15.06, 2.35, -24.10), "color": Color(1.0, 0.50, 0.16), "energy": 4.0, "range": 18.0},
	"FX_Light_Hoard_02": {"pos": Vector3(-15.53, 2.35, -24.84), "color": Color(1.0, 0.50, 0.16), "energy": 4.0, "range": 18.0},
	"FX_Light_WallHeart": {"pos": Vector3(0, 17.2, -31.0), "color": Color(0.62, 0.68, 1.0), "energy": 18.0, "range": 42.0},
	"FX_Light_RoomFill": {"pos": Vector3(0, 7.8, 41.75), "color": Color(0.68, 0.70, 0.78), "energy": 11.0, "range": 22.0},
}
const SPOTS := {
	"FX_Spot_Key": {"pos": Vector3(0, 31, 0), "color": Color(0.86, 0.85, 1.0), "energy": 72.0, "range": 75.0, "angle": 42.0, "shadow": true},
	"FX_Spot_Rim": {"pos": Vector3(0, 24, -12), "color": Color(0.35, 0.50, 1.0), "energy": 60.0, "range": 75.0, "angle": 39.0, "shadow": false},
	"FX_Spot_Front": {"pos": Vector3(0, 12, 16), "color": Color(0.60, 0.58, 0.80), "energy": 56.0, "range": 65.0, "angle": 58.0, "shadow": false, "target": Vector3(0, 2, 4), "angle_attenuation": 0.8},
}
const TARGET_FALLBACK := Vector3(0, 6, 0)
## Slow pulse rates for the eight omnis.  The base flicker was a uniform 7%;
## crystals and the portal now breathe, the hoards shimmer like firelight and
## the room fill stays almost steady.  The second sine term breaks the visible
## mechanical rhythm without making any boss-reading light unstable.
const LIGHT_PULSE := {
	"FX_Light_Portal": {"amp": 0.12, "speed": 0.55, "amp2": 0.035, "speed2": 1.65},
	"FX_Light_Blue_01": {"amp": 0.10, "speed": 0.86, "amp2": 0.030, "speed2": 2.20},
	"FX_Light_Blue_04": {"amp": 0.10, "speed": 0.78, "amp2": 0.030, "speed2": 2.05},
	"FX_Light_Violet_02": {"amp": 0.11, "speed": 0.72, "amp2": 0.034, "speed2": 1.95},
	"FX_Light_Hoard_01": {"amp": 0.17, "speed": 2.30, "amp2": 0.050, "speed2": 4.60},
	"FX_Light_Hoard_02": {"amp": 0.16, "speed": 2.55, "amp2": 0.048, "speed2": 4.90},
	"FX_Light_WallHeart": {"amp": 0.12, "speed": 0.46, "amp2": 0.035, "speed2": 1.35},
	"FX_Light_RoomFill": {"amp": 0.025, "speed": 0.32, "amp2": 0.008, "speed2": 0.95},
}
## The dragon sits a little north of the arena centre so the arrival camera has
## room to show its head past the portal arch, and so the player has space to
## circle it on the southern half of the rune floor.
const DRAGON_Z_OFFSET := -3.0

const ENV_KEYS := [
	"tonemap_exposure",
	"background_mode", "background_color", "background_energy_multiplier",
	"ambient_light_source", "ambient_light_color", "ambient_light_energy",
	"ambient_light_sky_contribution", "reflected_light_source",
	"fog_enabled", "fog_mode", "fog_light_color", "fog_light_energy",
	"fog_density", "fog_depth_begin", "fog_depth_end", "fog_depth_curve",
	"fog_sky_affect", "fog_aerial_perspective", "fog_sun_scatter",
	"glow_enabled", "glow_intensity", "glow_strength", "glow_bloom",
	"glow_hdr_threshold",
	"adjustment_enabled", "adjustment_brightness", "adjustment_contrast",
	"adjustment_saturation",
]

## Offline and review models. Online models are managed by MonsterStream.
var dragon_node: Node3D
var anim: AnimationPlayer

var _env: Environment
var _env_state := {}
var _sun: DirectionalLight3D
var _bounce: DirectionalLight3D
var _sun_state := {}
var _bounce_state := {}
var _lights: Array[OmniLight3D] = []
var _light_base: Array[float] = []
var _light_phase: Array[float] = []
var _light_speed: Array[float] = []
var _light_amp: Array[float] = []
var _light_amp2: Array[float] = []
var _light_phase2: Array[float] = []
var _light_speed2: Array[float] = []
var _time := 0.0
var _review_mode := false
var _patrol_active := false
var _patrol_angle := 0.0
var _patrol_center := Vector3.ZERO
var _brood: Array[Dictionary] = []
var _brood_fill: SpotLight3D
var _brood_meshes := 0
var _skill_preview := false
var _skill_override_actor := ""
var _skill_override_skill := ""
var _skill_clock := 0.0
var _skill_freeze := false
var _skill_freeze_at := -1.0
var _skill_freeze_armed := false
var _skill_actors: Array[Dictionary] = []
var _skill_fx_all: Array[Node] = []
var _shader_materials := {}
var _mineral: Texture2D
var _vfx_root: Node3D
var _lens_rect: ColorRect
var _lens_state := {}
var _quality_mode := 0
var _quality_free_cam := false
var _light_ids: Array[String] = []
var _firefly_count := 0
var _spots: Array[SpotLight3D] = []
var _spot_shadows: Array[bool] = []


# Decode the four raw assets during the map transition, before combat.
# Instances share texture data and carry their own per-cast shader materials.
var _templates := {}
func model(path: String) -> Node3D:
	if not _templates.has(path):
		var source := GLB_UTIL.instantiate_raw(path) as Node3D
		if source == null:
			return null
		_templates[path] = source
	return _templates[path].duplicate() as Node3D

func _ready() -> void:
	name = "DragonLair"
	add_to_group(&"dragon_lair_scenery")
	_review_mode = _is_review_map()
	_parse_skill_args()
	_capture_environment()
	_apply_cave_environment()
	_capture_lens()
	_apply_cave_lens()
	_quiet_scenery_shadows()
	_setup_materials()
	_mount_relics()
	if _review_mode or (RegionState.inventory.remote == null and not OS.get_cmdline_user_args().has("--no-nav-cache")):
		_build_dragon()
	if _review_mode:
		_build_brood()
	if not _review_mode and RegionState.inventory.remote != null:
		for spec in BROOD_SPAWNS:
			var template := GLB_UTIL.instantiate_raw(spec.path) as Node3D
			if template:
				Hide.prepare(template)
				_templates[spec.path] = template
	_build_brood_fill()
	_build_lights()
	_link_brood_lights()
	_setup_portal()
	_build_atmosphere()
	if _skill_preview:
		_setup_skill_preview()
	_apply_quality()


func _parse_skill_args() -> void:
	if not _review_mode:
		return
	for arg in OS.get_cmdline_user_args():
		if arg == "--dragon-skills":
			_skill_preview = true
		elif arg == "--dragon-skill-freeze":
			_skill_freeze = true
		elif arg.begins_with("--dragon-skill-freeze-at="):
			_skill_preview = true
			_skill_freeze = true
			_skill_freeze_at = clampf(float(arg.trim_prefix("--dragon-skill-freeze-at=")), 0.0, 0.97)
		elif arg.begins_with("--dragon-skill="):
			_skill_preview = true
			var value := arg.trim_prefix("--dragon-skill=")
			if value.contains(":"):
				var parts := value.split(":", true, 1)
				_skill_override_actor = parts[0] if not parts[0].is_empty() else "adult"
				_skill_override_skill = parts[1]
			else:
				_skill_override_actor = "adult"
				_skill_override_skill = value
	if _skill_preview and not _skill_override_skill.is_empty():
		print("DRAGON_LAIR_SKILL_PREVIEW override=%s:%s" % [_skill_override_actor, _skill_override_skill])


func _setup_skill_preview() -> void:
	# The review map normally walks every dragon.  The skill preview stations the
	# actors, puts them on their own Idle, and gives each one a presentation FX
	# controller. Online casts follow authoritative windups instead.
	_skill_clock = 0.0
	_skill_freeze_armed = false
	_skill_actors.clear()
	_skill_fx_all.clear()
	var override_label := _skill_override_actor.to_lower()
	var matched := false
	if dragon_node != null and anim != null:
		dragon_node.position = Vector3.ZERO
		# A slight three-quarter turn keeps the adult's long Nullfire breath
		# clear of the Thunder whelp standing on the arena centre line.
		dragon_node.rotation.y = deg_to_rad(28.0)
		anim.play("BD2_Idle")
		anim.speed_scale = 1.0
		var adult_fx := DRAGON_SKILL_FX.new()
		add_child(adult_fx)
		adult_fx.setup(dragon_node, anim, "BD2_", "Void", true)
		_skill_fx_all.append(adult_fx)
		_skill_actors.append({
			"label": "adult", "fx": adult_fx,
			"skills": ["call_brood", "cataclysm", "breath", "wingstorm", "rend"],
			"index": 0, "next": 1.85, "enabled": true, "override": false,
		})
	for i in _brood.size():
		var state: Dictionary = _brood[i]
		var element := String(state["element"])
		var node := state["node"] as Node3D
		var player := state["player"] as AnimationPlayer
		if node == null or player == null:
			continue
		node.position = state["center"] as Vector3
		node.rotation.y = 0.0
		var idle := "Baby%s_Idle" % element
		if player.has_animation(idle):
			player.play(idle)
			player.speed_scale = 1.0
			var clip := player.get_animation(idle)
			if clip != null:
				clip.loop_mode = Animation.LOOP_LINEAR
		var fx := DRAGON_SKILL_FX.new()
		add_child(fx)
		fx.setup(node, player, "Baby%s_" % element, element, false)
		_skill_fx_all.append(fx)
		_skill_actors.append({
			"label": element, "fx": fx,
			"skills": ["nova", "breath", "rend"],
			"index": 0, "next": 2.7 + 0.38 * i, "enabled": true, "override": false,
		})

	if not _skill_override_skill.is_empty():
		for entry in _skill_actors:
			if String(entry["label"]).to_lower() == override_label:
				matched = true
				entry["enabled"] = true
				entry["skills"] = [_skill_override_skill]
				entry["index"] = 0
				var fx := entry["fx"] as Node
				var dur := 2.0
				var contact := 0.8
				if fx != null and fx.has_method("skill_duration"):
					dur = float(fx.call("skill_duration", _skill_override_skill))
					contact = float(fx.call("skill_contact", _skill_override_skill))
				if dur <= 0.0:
					dur = 2.0
				if _skill_freeze:
					# Hold a chosen phase instead of racing the software-render
					# screenshot harness; this only affects explicit QA launches.
					var freeze_p := minf(0.97, contact + 0.07)
					if _skill_freeze_at >= 0.0:
						freeze_p = clampf(_skill_freeze_at, 0.0, 0.97)
					if fx != null and fx.has_method("set_freeze_at"):
						fx.call("set_freeze_at", freeze_p)
						_skill_freeze_armed = true
					entry["next"] = 1.2
				else:
					# Centre the authored contact just after the screenshot harness
					# finishes its 3.5 s launch wait, so QA stills land on the hit.
					entry["next"] = clampf(3.85 - dur * contact, 0.25, 3.40)
				entry["override"] = true
			else:
				entry["enabled"] = false
		if not matched:
			push_warning("dragon_lair: unknown skill actor %s; showing the full demo" % _skill_override_actor)
			for entry in _skill_actors:
				entry["enabled"] = true

	var labels: Array[String] = []
	for entry in _skill_actors:
		if bool(entry["enabled"]):
			labels.append("%s:%s" % [String(entry["label"]), ",".join(entry["skills"])])
	print("DRAGON_LAIR_SKILLS actors=%d schedule=%s" % [_skill_actors.size(), " | ".join(labels)])


func skill_preview_ready() -> bool:
	if not _skill_preview or not _skill_freeze or not _skill_freeze_armed:
		return true
	for entry in _skill_actors:
		if not bool(entry["enabled"]):
			continue
		var fx := entry["fx"] as Node
		if fx != null and fx.has_method("is_frozen_for_shot") and bool(fx.call("is_frozen_for_shot")):
			return true
	return false


func _update_skill_preview(delta: float) -> void:
	_skill_clock += delta
	for i in _skill_actors.size():
		var entry: Dictionary = _skill_actors[i]
		if not bool(entry["enabled"]):
			continue
		var fx := entry["fx"] as Node
		if fx == null or not is_instance_valid(fx):
			continue
		if bool(fx.call("is_busy")):
			continue
		if _skill_clock < float(entry["next"]):
			continue
		var skills: Array = entry["skills"]
		if skills.is_empty():
			continue
		var index := int(entry["index"]) % skills.size()
		var skill := String(skills[index])
		entry["index"] = index + 1
		var ok := bool(fx.call("play", skill))
		var duration := 2.0
		if ok:
			duration = float(fx.call("skill_duration", skill))
			print("DRAGON_LAIR_SKILL actor=%s skill=%s t=%.2f" % [String(entry["label"]), skill, _skill_clock])
		else:
			push_warning("dragon_lair: %s failed to play %s" % [String(entry["label"]), skill])
		entry["next"] = _skill_clock + maxf(duration, 0.5) + (0.95 if bool(entry["override"]) else 0.85)
		_skill_actors[i] = entry


func _is_review_map() -> bool:
	var map := get_parent()
	return map != null and String(map.get("region_id")) == REVIEW_REGION


func _exit_tree() -> void:
	for template in _templates.values():
		if is_instance_valid(template):
			template.free()
	_templates.clear()
	_restore_environment()


func _process(delta: float) -> void:
	if _skill_preview:
		_update_skill_preview(delta)
	elif _review_mode:
		if _patrol_active:
			_update_patrol(delta)
		_update_brood(delta)
	if _lights.is_empty():
		return
	_time += delta
	for i in _lights.size():
		var anim := 1.0
		if i < _light_amp.size():
			anim += _light_amp[i] * sin(_time * _light_speed[i] + _light_phase[i])
			anim += _light_amp2[i] * sin(_time * _light_speed2[i] + _light_phase2[i])
		_lights[i].light_energy = maxf(_light_base[i] * anim, 0.0)


## The ceiling stalactites, crystals and gold would comb the key spot's shadow
## map into a sunburst across the whole floor. Only the dragon (and the player)
## need to cast shadows here; the cave is lit by shadowless local lights.
func _quiet_scenery_shadows() -> void:
	var map := get_parent()
	if map == null:
		return
	for n in map.find_children("*", "MeshInstance3D", true, false):
		(n as MeshInstance3D).cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


func _capture_environment() -> void:
	var w3 := get_viewport().world_3d
	if w3 != null:
		_env = w3.environment
	if _env != null:
		for key in ENV_KEYS:
			_env_state[key] = _env.get(key)
	_sun = get_node_or_null("/root/Atmosphere/SkySun") as DirectionalLight3D
	_bounce = get_node_or_null("/root/Atmosphere/SkyBounce") as DirectionalLight3D
	if _sun != null:
		_sun_state = {"visible": _sun.visible, "light_energy": _sun.light_energy}
	if _bounce != null:
		_bounce_state = {"visible": _bounce.visible, "light_energy": _bounce.light_energy}


## The global lens pass is tuned for the sunlit regions: its default shadow
## tint turns the lair's dark basalt blue-violet.  A cave is almost all
## "shadow", so that grade floods the room and hides the neutral rock.  Keep
## the lair's grade local: capture the shared lens material, lower the shadow
## tint while inside, and restore it on exit like the Environment.
func _capture_lens() -> void:
	_lens_rect = get_node_or_null("/root/Atmosphere/AtmospherePost/LensPost") as ColorRect
	if _lens_rect != null and _lens_rect.material is ShaderMaterial:
		var mat := _lens_rect.material as ShaderMaterial
		_lens_state["shadow_tint"] = mat.get_shader_parameter("shadow_tint")


func _apply_cave_lens() -> void:
	if _lens_rect != null and _lens_rect.material is ShaderMaterial:
		(_lens_rect.material as ShaderMaterial).set_shader_parameter("shadow_tint", 0.11)


func _restore_lens() -> void:
	if _lens_rect != null and is_instance_valid(_lens_rect) and _lens_rect.material is ShaderMaterial:
		var mat := _lens_rect.material as ShaderMaterial
		for key in _lens_state:
			mat.set_shader_parameter(key, _lens_state[key])


func _apply_cave_environment() -> void:
	if _env != null:
		_env.background_mode = Environment.BG_COLOR
		_env.background_color = Color(0.006, 0.005, 0.014)
		_env.background_energy_multiplier = 1.0
		_env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
		_env.ambient_light_color = Color(0.32, 0.32, 0.44)
		_env.ambient_light_energy = 0.66
		_env.ambient_light_sky_contribution = 0.0
		_env.reflected_light_source = Environment.REFLECTION_SOURCE_DISABLED
		_env.tonemap_exposure = 1.27
		_env.fog_enabled = true
		# Godot resets fog density when fog_mode is assigned; set it afterwards.
		_env.fog_mode = Environment.FOG_MODE_DEPTH
		_env.fog_light_color = Color(0.072, 0.063, 0.140)
		_env.fog_light_energy = 1.0
		_env.fog_density = 0.56
		_env.fog_depth_begin = 8.0
		_env.fog_depth_end = 90.0
		_env.fog_depth_curve = 1.20
		_env.fog_sky_affect = 0.0
		_env.fog_aerial_perspective = 0.0
		_env.fog_sun_scatter = 0.0
		_env.glow_enabled = true
		_env.glow_intensity = 0.38
		_env.glow_strength = 1.0
		_env.glow_bloom = 0.035
		_env.glow_hdr_threshold = 0.82
		_env.adjustment_enabled = true
		_env.adjustment_brightness = 1.0
		_env.adjustment_contrast = 1.02
		_env.adjustment_saturation = 0.95
	if _sun != null:
		_sun.visible = false
		_sun.light_energy = 0.0
	if _bounce != null:
		_bounce.visible = false
		_bounce.light_energy = 0.0
	print("DRAGON_LAIR_ENV exposure=%.2f ambient=%.2f fog=%s..%s sun=%s" % [
		_env.tonemap_exposure if _env != null else 0.0,
		_env.ambient_light_energy if _env != null else 0.0,
		str(_env.fog_depth_begin) if _env != null else "-",
		str(_env.fog_depth_end) if _env != null else "-",
		str(_sun != null)])


func _restore_environment() -> void:
	if _env != null:
		# Restore the mode first, then the density that the mode setter cleared.
		if _env_state.has("fog_mode"):
			_env.set("fog_mode", _env_state["fog_mode"])
		for key in _env_state:
			if key == "fog_mode":
				continue
			_env.set(key, _env_state[key])
		if _env_state.has("fog_density"):
			_env.fog_density = _env_state["fog_density"]
	if _sun != null and is_instance_valid(_sun):
		_sun.visible = bool(_sun_state.get("visible", true))
		_sun.light_energy = float(_sun_state.get("light_energy", 1.7))
	if _bounce != null and is_instance_valid(_bounce):
		_bounce.visible = bool(_bounce_state.get("visible", true))
		_bounce.light_energy = float(_bounce_state.get("light_energy", 0.0))
	print("DRAGON_LAIR_ENV restored")


func _build_dragon() -> void:
	var path := DRAGON_V2_PATH
	dragon_node = GLB_UTIL.instantiate_raw(path) as Node3D
	if dragon_node == null:
		push_error("dragon_lair: could not load %s" % path)
		return
	dragon_node.name = "BlackDragon"
	Hide.dress(dragon_node,"Void")
	dragon_node.position = Vector3.ZERO if _review_mode else Vector3(0,0,DRAGON_Z_OFFSET)
	add_child(dragon_node)
	dragon_node.add_to_group("dragon_lair_boss")
	var players := dragon_node.find_children("*", "AnimationPlayer", true, false)
	if players.is_empty():
		push_warning("dragon_lair: black dragon has no AnimationPlayer")
		return
	anim = players[0] as AnimationPlayer
	var idle_name := "BD2_Idle"
	var idle := anim.get_animation(idle_name)
	if idle != null:
		idle.loop_mode = Animation.LOOP_LINEAR
		anim.play(idle_name)
	else:
		push_warning("dragon_lair: black dragon has no %s clip" % idle_name)
		anim.play()
	var forced_clip := ""
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--dragon-clip="):
			forced_clip = arg.trim_prefix("--dragon-clip=")
	if not forced_clip.is_empty() and anim.has_animation(forced_clip):
		anim.play(forced_clip)
		print("DRAGON_LAIR_CLIP %s" % forced_clip)
	elif _review_mode and not _skill_preview:
		_start_patrol()
	print("DRAGON_LAIR_DRAGON mode=%s clips=%s" % [
		"review" if _review_mode else "boss", str(anim.get_animation_list())])


## Review-only: walk the v2 adult around the arena centre on its in-place
## BD2_Walk clip. There is no aggro, targeting, attack or hit logic in
## this map. The dragon is deliberately not collidable in review mode so the
## player can inspect the cave without a stale v1 collision box in the way.
func _start_patrol() -> void:
	var walk := anim.get_animation("BD2_Walk")
	if walk == null:
		push_warning("dragon_lair: review dragon has no BD2_Walk clip")
		return
	walk.loop_mode = Animation.LOOP_LINEAR
	_patrol_active = true
	_patrol_angle = PATROL_START_ANGLE
	_patrol_center = Vector3.ZERO
	anim.play("BD2_Walk")
	_place_patrol()
	print("DRAGON_LAIR_PATROL clip=BD2_Walk radius=%.1f speed=%.1f center=%s" % [
		PATROL_RADIUS, PATROL_SPEED, str(_patrol_center)])


func _update_patrol(delta: float) -> void:
	if anim != null and anim.current_animation != "BD2_Walk":
		anim.play("BD2_Walk")
	_patrol_angle = fmod(_patrol_angle + PATROL_SPEED / PATROL_RADIUS * delta, TAU)
	_place_patrol()


func _place_patrol() -> void:
	if dragon_node == null:
		return
	var offset := Vector3(cos(_patrol_angle) * PATROL_RADIUS, 0.0, sin(_patrol_angle) * PATROL_RADIUS)
	var tangent := Vector3(-sin(_patrol_angle), 0.0, cos(_patrol_angle))
	dragon_node.position = _patrol_center + offset
	# The source dragon faces -Y in Blender, which is +Z in the exported GLB.
	dragon_node.rotation.y = atan2(tangent.x, tangent.z)


## Review-only: spawn the three half-scale whelps.  Their GLBs are generated by
## tools/export_black_dragon_brood.py, with the 0.5x display scale already on
## the armature root.  Each whelp plays its own Baby<Element>_Walk in-place
## clip while this script moves the root around its own loop.  There is no
## collision or AI on these inspection loops.
func _build_brood() -> void:
	for spec in BROOD_SPAWNS:
		var element := String(spec["element"])
		var node := GLB_UTIL.instantiate_raw(String(spec["path"])) as Node3D
		if node == null:
			push_error("dragon_lair: could not load %s whelp (%s)" % [element, String(spec["path"])])
			continue
		node.name = "Brood%s" % element
		Hide.dress(node,element)
		add_child(node)
		node.add_to_group("dragon_lair_brood")
		for mesh_node in node.find_children("*", "MeshInstance3D", true, false):
			(mesh_node as MeshInstance3D).layers = BROOD_LAYER
			_brood_meshes += 1
		var player: AnimationPlayer = null
		var clip := "Baby%s_Walk" % element
		var players := node.find_children("*", "AnimationPlayer", true, false)
		if players.is_empty():
			push_warning("dragon_lair: %s whelp has no AnimationPlayer" % element)
		else:
			player = players[0] as AnimationPlayer
			var walk := player.get_animation(clip)
			if walk == null:
				push_warning("dragon_lair: %s whelp has no %s clip" % [element, clip])
			else:
				walk.loop_mode = Animation.LOOP_LINEAR
				player.play(clip)
				var offset := float(spec["clip_offset"])
				if offset > 0.0:
					player.seek(offset, true)
		var state := {
			"node": node, "player": player, "element": element, "clip": clip,
			"center": spec["center"], "radius": float(spec["radius"]),
			"speed": float(spec["speed"]), "direction": float(spec["direction"]),
			"angle": float(spec["angle"]),
		}
		_brood.append(state)
		_place_brood(state)
		print("DRAGON_LAIR_WHELP name=%s clip=%s center=%s radius=%.1f speed=%.2f dir=%.0f" % [
			element, clip, str(state["center"]), float(state["radius"]),
			float(state["speed"]), float(state["direction"])])
	print("DRAGON_LAIR_BROOD count=%d meshes_layer2=%d" % [_brood.size(), _brood_meshes])


## A wide, shadowless front fill that only reaches the whelps (visual layer 2).
## It sits where the arena's normal front spot is, so the brood is lit from the
## player's side while the floor and the adult keep their original exposure.
func _build_brood_fill() -> void:
	var fill := SpotLight3D.new()
	fill.name = "BroodFill"
	fill.light_color = Color(0.66, 0.68, 0.88)
	fill.light_energy = 90.0
	fill.spot_range = 55.0
	fill.spot_angle = 72.0
	fill.spot_angle_attenuation = 0.20
	fill.spot_attenuation = 1.0
	fill.shadow_enabled = false
	fill.light_cull_mask = BROOD_LAYER
	add_child(fill)
	fill.global_position = Vector3(0.0, 12.0, 16.0)
	fill.look_at(Vector3(0.0, 2.0, 5.0), Vector3.UP)
	_brood_fill = fill
	print("DRAGON_LAIR_BROOD_FILL energy=%.1f angle=%.1f" % [fill.light_energy, fill.spot_angle])


## Link the selected arena lights to the whelp layer.  The key still casts the
## whelps' floor shadows; the rest of the scene keeps its existing light set.
func _link_brood_lights() -> void:
	var linked := 0
	for light in _lights:
		if BROOD_LIGHT_NAMES.has(String(light.name)):
			light.light_cull_mask = light.light_cull_mask | BROOD_LAYER
			linked += 1
	for spot in _spots:
		if BROOD_LIGHT_NAMES.has(String(spot.name)):
			spot.light_cull_mask = spot.light_cull_mask | BROOD_LAYER
			linked += 1
	print("DRAGON_LAIR_BROOD_LINKS lights=%d" % linked)


func _update_brood(delta: float) -> void:
	for i in _brood.size():
		var state: Dictionary = _brood[i]
		var player := state["player"] as AnimationPlayer
		var clip := String(state["clip"])
		if player != null and player.get_animation(clip) != null and String(player.current_animation) != clip:
			player.play(clip)
		var angle := float(state["angle"])
		state["angle"] = fposmod(angle + float(state["direction"]) * float(state["speed"]) /
			float(state["radius"]) * delta, TAU)
		_brood[i] = state
		_place_brood(state)


func _place_brood(state: Dictionary) -> void:
	var node := state["node"] as Node3D
	if not is_instance_valid(node):
		return
	var angle := float(state["angle"])
	var offset := Vector3(cos(angle), 0.0, sin(angle)) * float(state["radius"])
	var tangent := Vector3(-sin(angle), 0.0, cos(angle)) * float(state["direction"])
	var center: Vector3 = state["center"]
	node.position = center + offset
	# The whelp GLB uses the same Blender -Y -> Godot +Z facing as the adult.
	node.rotation.y = atan2(tangent.x, tangent.z)


func _build_lights() -> void:
	for nm in OMNIS:
		var spec: Dictionary = OMNIS[nm]
		var light := OmniLight3D.new()
		light.name = String(nm).trim_prefix("FX_Light_")
		var color: Color = spec["color"]
		var energy: float = spec["energy"]
		var reach: float = spec["range"]
		light.light_cull_mask = 1
		light.light_color = color
		light.light_energy = energy
		light.omni_range = reach
		light.omni_attenuation = 1.0
		light.shadow_enabled = false
		add_child(light)
		_light_ids.append(String(nm))
		var anchor := _find_anchor(nm)
		var lpos: Vector3 = anchor.global_position if anchor != null else (spec["pos"] as Vector3)
		if String(nm).begins_with("FX_Light_Hoard"):
			# Put the warm practical just in front of the hoard instead of
			# inside the mound; this keeps the coins saturated instead of
			# clipping the visible faces to pale cream.
			lpos += Vector3(0.0, 0.85, 2.2)
		light.global_position = lpos
		_lights.append(light)
		_light_base.append(energy)
		var pulse: Dictionary = LIGHT_PULSE.get(String(nm), {})
		_light_phase.append(float(absi(hash(nm)) % 1000) / 1000.0 * TAU)
		_light_phase2.append(float(absi(hash(nm + "2")) % 1000) / 1000.0 * TAU)
		_light_speed.append(float(pulse.get("speed", 0.65 + 0.35 * (float(absi(hash(nm + "speed")) % 1000) / 1000.0))))
		_light_speed2.append(float(pulse.get("speed2", 2.10)))
		_light_amp.append(float(pulse.get("amp", 0.07)))
		_light_amp2.append(float(pulse.get("amp2", 0.020)))
	# a wider, soft key and a cool rear rim articulate the 10 m dragon
	var target_anchor := _find_anchor("FX_Target_Dragon")
	var target := target_anchor.global_position if target_anchor != null else TARGET_FALLBACK
	if not _review_mode:
		target.z += DRAGON_Z_OFFSET
	for nm in SPOTS:
		var spec: Dictionary = SPOTS[nm]
		var spot := SpotLight3D.new()
		spot.name = String(nm).trim_prefix("FX_Spot_")
		var color: Color = spec["color"]
		spot.light_cull_mask = 1
		spot.light_color = color
		spot.light_energy = float(spec["energy"])
		spot.spot_range = float(spec["range"])
		spot.spot_angle = float(spec["angle"])
		spot.spot_angle_attenuation = float(spec.get("angle_attenuation", 1.25))
		spot.spot_attenuation = 1.0
		spot.shadow_enabled = bool(spec["shadow"])
		add_child(spot)
		var anchor := _find_anchor(nm)
		spot.global_position = anchor.global_position if anchor != null else (spec["pos"] as Vector3)
		var aim: Vector3 = spec["target"] if spec.has("target") else target
		var vertical := absf(spot.global_position.direction_to(aim).y) > .9999
		spot.look_at(aim, Vector3.BACK if vertical else Vector3.UP)
		_spots.append(spot)
		_spot_shadows.append(spot.shadow_enabled)
	print("DRAGON_LAIR_LIGHTS omni=%d spot=%d" % [_lights.size(), SPOTS.size()])


func _find_anchor(nm: String) -> Node3D:
	var map := get_parent()
	if map == null:
		return null
	var node := map.find_child(nm, true, false)
	return node as Node3D if node is Node3D else null


## Called by game_controller when the graphics quality changes.  Balanced and
## Native keep every light, shadow and atmosphere strip.  Performance drops
## the two warm hoard practicals, removes the key spot's shadow map and hides
## the transparent VFX layer, which is the cheapest way to recover the frame
## budget on the laptop GPU.  The general rig ships eight omnis + three spots,
## within the Compatibility renderer's eight-light-per-object budget.  The
## review-only BroodFill is deliberately layer-culled to the three whelps (six
## lights each), so it never adds to the adult, cave, floor or room selection;
## an earlier twelve-light pass silently dropped room and accent lights on
## large meshes.
const PERF_OFF_LIGHTS := ["FX_Light_Hoard_01", "FX_Light_Hoard_02"]

func set_quality(mode: int, free_camera: bool = false) -> void:
	_quality_mode = clamp(mode, 0, 2)
	_quality_free_cam = free_camera
	_apply_quality()
	print("DRAGON_LAIR_QUALITY mode=%d free=%s" % [_quality_mode, str(_quality_free_cam)])


func _apply_quality() -> void:
	var tree := get_tree()
	if tree == null:
		return
	var performance := _quality_mode == 1
	if _vfx_root != null and is_instance_valid(_vfx_root):
		_vfx_root.visible = not performance
	for i in _spots.size():
		if is_instance_valid(_spots[i]):
			_spots[i].shadow_enabled = _spot_shadows[i] and not performance
	for i in _lights.size():
		if i < _light_ids.size() and _light_ids[i] in PERF_OFF_LIGHTS:
			_lights[i].visible = not performance
	tree.set_group(&"lair_extra", &"visible", not performance)
	for dragon_fx in tree.get_nodes_in_group("raid_dragon_fx"):
		dragon_fx.economy = performance
	for fx in _skill_fx_all:
		if is_instance_valid(fx):
			fx.economy = performance


# A decorative shell, independent of the region cache and the collision world.
func _mount_relics() -> void:
	var relics := GLB_UTIL.instantiate_raw("res://assets/worlds/dragon_lair/relics.glb")
	if not relics:
		return
	var finish := ShaderMaterial.new()
	finish.shader = preload("res://shaders/lair_relics.gdshader")
	finish.set_shader_parameter("mineral",_mineral)
	var vault := ShaderMaterial.new()
	vault.shader = CRYSTAL_SHADER
	vault.set_shader_parameter("vault", true)
	vault.set_shader_parameter("emission_base", 0.42)
	for piece: MeshInstance3D in relics.find_children("*","MeshInstance3D",true,false):
		piece.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		piece.material_override = vault if piece.name.begins_with("VaultCrystal_") else finish
		piece.extra_cull_margin = 1.8
	add_child(relics)


func _setup_portal() -> void:
	var map := get_parent()
	if map == null:
		return
	var portal := map.find_child("SM_PortalSurface", true, false) as MeshInstance3D
	if portal == null or portal.mesh == null:
		return
	portal.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	for i in portal.mesh.get_surface_count():
		var base := portal.get_active_material(i) as StandardMaterial3D
		if base == null or not String(base.resource_name).contains("PortalSurface"):
			continue
		var tex: Texture2D = base.emission_texture if base.emission_texture != null else base.albedo_texture
		if tex == null:
			continue
		var mat := ShaderMaterial.new()
		mat.shader = PORTAL_SHADER
		mat.set_shader_parameter("portal_texture", tex)
		mat.set_shader_parameter("tint", Color(0.70, 0.58, 1.0))
		mat.set_shader_parameter("energy", 1.80)
		mat.set_shader_parameter("spin_speed", 0.20)
		portal.set_surface_override_material(i, mat)
		print("DRAGON_LAIR_PORTAL shader=%d" % i)


## Replace the flat GLB shard and inlay materials with the authored crystalline
## and runic shaders.  The stone, floor and gold keep their exported PBR maps;
## the stone response is tuned for the dim cave below.
func _setup_materials() -> void:
	var map := get_parent()
	if map == null:
		return
	var seen := {}
	var crystal_surfaces := 0
	var rune_surfaces := 0
	for n in map.find_children("*", "MeshInstance3D", true, false):
		var mi := n as MeshInstance3D
		if mi == null or mi.mesh == null:
			continue
		for i in mi.mesh.get_surface_count():
			var base := mi.mesh.surface_get_material(i)
			if base == null:
				continue
			var nm := String(base.resource_name)
			seen[nm] = int(seen.get(nm, 0)) + 1
			if nm in ["Lair_Floor","Lair_FloorRoom","Lair_Rock","Lair_Obsidian"]:
				var stone := base.duplicate() as StandardMaterial3D
				if nm == "Lair_Floor":
					_mineral = stone.albedo_texture
					stone.albedo_color *= Color(.56,.59,.65)
					stone.metallic_specular = .19
					stone.roughness = 1.0
				else:
					stone.emission_enabled = true
					stone.emission_texture = stone.albedo_texture
					stone.emission = Color(.22,.23,.37)
					stone.emission_energy_multiplier = .36
				mi.set_surface_override_material(i,stone)
			elif CRYSTAL_DEFS.has(nm):
				if not _shader_materials.has(nm):
					var def: Dictionary = CRYSTAL_DEFS[nm]
					var mat := ShaderMaterial.new()
					mat.shader = CRYSTAL_SHADER
					mat.set_shader_parameter("body_color", def["body"])
					mat.set_shader_parameter("deep_color", def["deep"])
					mat.set_shader_parameter("rim_color", def["rim"])
					mat.set_shader_parameter("glow_color", def["glow"])
					mat.set_shader_parameter("emission_base", float(def["base"])*1.8)
					mat.set_shader_parameter("emission_edge", float(def["edge"]))
					_shader_materials[nm] = mat
				mi.set_surface_override_material(i, _shader_materials[nm])
				crystal_surfaces += 1
			elif RUNE_DEFS.has(nm):
				if not _shader_materials.has(nm):
					var rdef: Dictionary = RUNE_DEFS[nm]
					var rmat := ShaderMaterial.new()
					rmat.shader = RUNE_SHADER
					rmat.set_shader_parameter("tint", rdef["tint"])
					rmat.set_shader_parameter("energy", float(rdef["energy"])*1.85)
					_shader_materials[nm] = rmat
				mi.set_surface_override_material(i, _shader_materials[nm])
				rune_surfaces += 1
	print("DRAGON_LAIR_MATERIALS crystals=%d runes=%d seen=%s" % [
		crystal_surfaces, rune_surfaces, str(seen)])


## Atmosphere and VFX created entirely by the runtime.  Nothing here is in
## collision, navigation or the baked region scene.
func _build_atmosphere() -> void:
	_vfx_root = Node3D.new()
	_vfx_root.name = "LairAtmosphere"
	_vfx_root.add_to_group(&"lair_extra")
	add_child(_vfx_root)

	# Shallow mist surfaces.  The arena sheet is broad and very thin; the
	# north bank is denser so the far wall falls away into depth, and a small
	# low sheet sits across the safe room.
	_add_mist("MistArena", Vector3(0, 0.34, -2.0), Vector2(58, 52),
		Color("62648f"), 0.10, 0.012)
	_add_mist("MistNorth", Vector3(0, 0.56, -23.0), Vector2(42, 24),
		Color("515581"), 0.14, 0.009)
	_add_mist("MistRoom", Vector3(0, 0.40, 41.75), Vector2(20, 14),
		Color("5f4f87"), 0.10, 0.011)

	var inlay := MeshInstance3D.new()
	var disc := PlaneMesh.new()
	disc.size = Vector2(29,29)
	var material := ShaderMaterial.new()
	material.shader = preload("res://shaders/lair_astrolabe.gdshader")
	disc.material = material
	inlay.mesh = disc
	inlay.name = "Astrolabe"
	inlay.position.y = .041
	inlay.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_vfx_root.add_child(inlay)
	_build_contact_shadows()
	_build_shaft()
	_build_motes()
	_build_fireflies()
	print("DRAGON_LAIR_ATMOSPHERE mist=3 contact=%d fireflies=%d" % [10, _firefly_count])


func _add_mist(field_name: String, center: Vector3, size: Vector2, tint: Color,
		opacity: float, drift: float) -> void:
	var plane := PlaneMesh.new()
	plane.size = size
	plane.subdivide_width = 24
	plane.subdivide_depth = 18
	var mat := ShaderMaterial.new()
	mat.shader = MIST_SHADER
	mat.render_priority = 1
	mat.set_shader_parameter("vapor", VAPOR)
	mat.set_shader_parameter("tint", tint)
	mat.set_shader_parameter("opacity", opacity)
	mat.set_shader_parameter("drift", drift)
	plane.material = mat
	var node := MeshInstance3D.new()
	node.name = field_name
	node.mesh = plane
	node.position = center
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	node.extra_cull_margin = 0.5
	node.add_to_group(&"lair_extra")
	_vfx_root.add_child(node)


func _build_contact_shadows() -> void:
	var spots := []
	for nm in ["FX_Light_Blue_01", "FX_Light_Blue_04", "FX_Light_Violet_02"]:
		var a := _find_anchor(nm)
		if a != null:
			spots.append({"pos": Vector3(a.global_position.x, 0.045, a.global_position.z),
				"radius": 4.8})
	for nm in ["FX_Light_Hoard_01", "FX_Light_Hoard_02"]:
		var a := _find_anchor(nm)
		if a != null:
			spots.append({"pos": Vector3(a.global_position.x, 0.045, a.global_position.z),
				"radius": 5.4})
	spots.append({"pos": Vector3(-12.0, 0.045, 27.0), "radius": 4.4})
	spots.append({"pos": Vector3(12.0, 0.045, 27.0), "radius": 4.4})
	if spots.is_empty():
		return
	var plane := PlaneMesh.new()
	plane.size = Vector2.ONE
	var mat := ShaderMaterial.new()
	mat.shader = CONTACT_SHADER
	mat.render_priority = -2
	plane.material = mat
	var batch := MultiMesh.new()
	batch.transform_format = MultiMesh.TRANSFORM_3D
	batch.mesh = plane
	batch.instance_count = spots.size()
	for i in spots.size():
		var spec: Dictionary = spots[i]
		var pos: Vector3 = spec["pos"]
		var radius: float = spec["radius"]
		batch.set_instance_transform(i, Transform3D(
			Basis.from_scale(Vector3(radius * 2.0, 1.0, radius * 2.0)), pos))
	batch.custom_aabb = AABB(Vector3(-40, -1, -40), Vector3(80, 4, 90))
	var node := MultiMeshInstance3D.new()
	node.name = "ContactShadows"
	node.multimesh = batch
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	node.add_to_group(&"lair_extra")
	_vfx_root.add_child(node)
	print("DRAGON_LAIR_CONTACT spots=%d" % spots.size())


func _build_shaft() -> void:
	var target := TARGET_FALLBACK
	var target_anchor := _find_anchor("FX_Target_Dragon")
	if target_anchor != null:
		target = target_anchor.global_position
	if not _review_mode:
		target.z += DRAGON_Z_OFFSET
	var top := Vector3(0.0, 31.0, 0.0)
	var key_anchor := _find_anchor("FX_Spot_Key")
	if key_anchor != null:
		top = key_anchor.global_position
	var bottom_y := 0.35
	var s := (top.y - bottom_y) / maxf(top.y - target.y, 0.01)
	var bottom := Vector3(top.x + (target.x - top.x) * s, bottom_y,
		top.z + (target.z - top.z) * s)
	var top_w := 2.1
	var bottom_w := 8.8
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for a in [0.0, PI / 3.0, 2.0 * PI / 3.0]:
		var u := Vector3(cos(a), 0.0, sin(a))
		var n := Vector3(-sin(a), 0.0, cos(a))
		var tl := top - u * top_w * 0.5
		var tr := top + u * top_w * 0.5
		var bl := bottom - u * bottom_w * 0.5
		var br := bottom + u * bottom_w * 0.5
		for p in [tl, bl, br, tl, br, tr]:
			st.set_normal(n)
			st.set_uv(Vector2(0.0 if p == tl or p == bl else 1.0,
				0.0 if p == tl or p == tr else 1.0))
			st.add_vertex(p)
	var mesh := st.commit()
	var mat := ShaderMaterial.new()
	mat.shader = SHAFT_SHADER
	mat.render_priority = 0
	mat.set_shader_parameter("vapor", VAPOR)
	mat.set_shader_parameter("tint", Color("b5b1ff"))
	mat.set_shader_parameter("opacity", 0.052)
	mesh.surface_set_material(0, mat)
	var node := MeshInstance3D.new()
	node.name = "KeyLightShaft"
	node.mesh = mesh
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	node.add_to_group(&"lair_extra")
	_vfx_root.add_child(node)


func _build_motes() -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = 9182
	var dust: Array = []
	for i in 160:
		dust.append(Vector3(rng.randf_range(-31.0, 31.0), rng.randf_range(0.6, 16.0),
			rng.randf_range(-29.0, 31.0)))
	_add_mote_field("LairDust", dust, Color("9997d8"), 0.0, 0.040, 1.0, 5.0,
		0.055, 0.58, 1.30, 9183, 1.0, 4.0, 38.0, 68.0)

	var beam: Array = []
	for i in 64:
		var y := rng.randf_range(2.0, 26.5)
		var tt := (y - 2.0) / 24.5
		var rr := lerpf(3.8, 1.0, tt) * sqrt(rng.randf())
		var aa := rng.randf() * TAU
		beam.append(Vector3(cos(aa) * rr, y, -2.4 + sin(aa) * rr))
	_add_mote_field("LairBeamDust", beam, Color("d4ceff"), 0.0, 0.038, 0.65, 3.2,
		0.040, 0.72, 1.50, 9184, 1.0, 5.0, 40.0, 72.0)

	var blue: Array = []
	for nm in ["FX_Light_Blue_01", "FX_Light_Blue_04", "FX_Light_Blue_05"]:
		var a := _find_anchor(nm)
		if a == null:
			continue
		for i in 18:
			blue.append(a.global_position + Vector3(rng.randf_range(-2.2, 2.2),
				rng.randf_range(-2.4, 2.4), rng.randf_range(-2.2, 2.2)))
	_add_mote_field("LairCrystalGlintsBlue", blue, Color("9ed8ff"), 1.0, 0.060, 0.90,
		3.6, 0.075, 0.82, 1.55, 9185, 1.4, 4.5, 34.0, 60.0)

	var violet: Array = []
	for nm in ["FX_Light_Violet_02", "FX_Light_Violet_03", "FX_Light_Violet_06"]:
		var a := _find_anchor(nm)
		if a == null:
			continue
		for i in 18:
			violet.append(a.global_position + Vector3(rng.randf_range(-2.2, 2.2),
				rng.randf_range(-2.4, 2.4), rng.randf_range(-2.2, 2.2)))
	_add_mote_field("LairCrystalGlintsViolet", violet, Color("c6a2ff"), 1.0, 0.060,
		0.90, 3.6, 0.075, 0.82, 1.55, 9186, 1.4, 4.5, 34.0, 60.0)

	var glints: Array = []
	for nm in ["FX_Light_Hoard_01", "FX_Light_Hoard_02"]:
		var a := _find_anchor(nm)
		if a == null:
			continue
		for i in 22:
			glints.append(a.global_position + Vector3(rng.randf_range(-2.4, 2.4),
				rng.randf_range(-0.7, 1.0), rng.randf_range(-2.4, 2.4)))
	_add_mote_field("LairHoardGlints", glints, Color("ffc36a"), 1.0, 0.052, 0.50,
		2.2, 0.075, 0.88, 1.65, 9187, 1.4, 4.5, 32.0, 55.0)

	var portal: Array = []
	for i in 52:
		portal.append(Vector3(rng.randf_range(4.4, 7.2), rng.randf_range(1.0, 8.0),
			rng.randf_range(37.55, 45.95)))
	_add_mote_field("LairPortalMotes", portal, Color("b79aff"), 1.0, 0.050, 0.60,
		2.4, 0.16, 0.86, 1.55, 9188, 1.0, 3.5, 32.0, 58.0)

	var room: Array = []
	for i in 40:
		room.append(Vector3(rng.randf_range(-6.3, 6.3), rng.randf_range(1.0, 10.5),
			rng.randf_range(35.4, 48.4)))
	_add_mote_field("LairRoomDust", room, Color("aaa8e6"), 0.0, 0.032, 0.80, 4.0,
		0.060, 0.48, 1.22, 9189, 1.0, 4.0, 30.0, 55.0)


func _build_fireflies() -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = 4471
	var arena: Array = []
	for i in 56:
		var rr := lerpf(7.0, 31.0, sqrt(rng.randf()))
		var aa := rng.randf() * TAU
		arena.append(Vector3(cos(aa) * rr, rng.randf_range(1.1, 7.2),
			sin(aa) * rr - 2.0))
	var blue: Array = []
	for nm in ["FX_Light_Blue_01", "FX_Light_Blue_04", "FX_Light_Violet_02", "FX_Light_WallHeart"]:
		var a := _find_anchor(nm)
		if a == null:
			continue
		var p := a.global_position
		var inside := Vector3(-p.x, 0.0, -p.z)
		if inside.length() > 0.01:
			inside = inside.normalized()
		var sideways := Vector3(-inside.z, 0.0, inside.x)
		for i in 9:
			blue.append(p + inside * rng.randf_range(1.2, 4.2)
				+ sideways * rng.randf_range(-2.4, 2.4)
				+ Vector3(0.0, rng.randf_range(-1.1, 2.2), 0.0))
	var room: Array = []
	for i in 18:
		room.append(Vector3(rng.randf_range(-6.2, 6.2), rng.randf_range(1.2, 9.0),
			rng.randf_range(35.7, 48.2)))
	_add_firefly_field("LairFireflies", arena, Color("ffcc66"), 0.165, 0.95, 0.65,
		0.32, 0.95, 1.75, 4472, 1.2, 3.8, 30.0, 52.0)
	_add_firefly_field("LairCrystalFireflies", blue, Color("9fd0ff"), 0.115, 0.75, 0.48,
		0.28, 0.90, 1.65, 4473, 1.2, 3.8, 30.0, 52.0)
	_add_firefly_field("LairRoomFireflies", room, Color("ffd27a"), 0.145, 0.55, 0.35,
		0.26, 0.92, 1.75, 4474, 1.2, 3.8, 30.0, 52.0)
	_firefly_count = arena.size() + blue.size() + room.size()


func _add_firefly_field(field_name: String, bases: Array, tint: Color, size: float,
		swirl: float, bob: float, speed: float, alpha: float, brightness: float,
		seed_value: int, near_start: float, near_end: float,
		far_start: float, far_end: float) -> void:
	if bases.is_empty():
		return
	var mat := ShaderMaterial.new()
	mat.shader = FIREFLY_SHADER
	mat.render_priority = 3
	mat.set_shader_parameter("tint", tint)
	mat.set_shader_parameter("size", size)
	mat.set_shader_parameter("swirl", swirl)
	mat.set_shader_parameter("bob", bob)
	mat.set_shader_parameter("speed", speed)
	mat.set_shader_parameter("alpha", alpha)
	mat.set_shader_parameter("brightness", brightness)
	mat.set_shader_parameter("near_fade_start", near_start)
	mat.set_shader_parameter("near_fade_end", near_end)
	mat.set_shader_parameter("far_fade_start", far_start)
	mat.set_shader_parameter("far_fade_end", far_end)
	var quad := QuadMesh.new()
	quad.material = mat
	var batch := MultiMesh.new()
	batch.transform_format = MultiMesh.TRANSFORM_3D
	batch.use_custom_data = true
	batch.mesh = quad
	batch.instance_count = bases.size()
	var rng := RandomNumberGenerator.new()
	rng.seed = seed_value
	for i in bases.size():
		batch.set_instance_transform(i, Transform3D(Basis.IDENTITY, bases[i]))
		batch.set_instance_custom_data(i, Color(rng.randf(), rng.randf(), rng.randf(), 1.0))
	batch.custom_aabb = AABB(Vector3(-60.0, -8.0, -56.0), Vector3(120.0, 64.0, 112.0))
	var node := MultiMeshInstance3D.new()
	node.name = field_name
	node.multimesh = batch
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	node.add_to_group(&"lair_extra")
	_vfx_root.add_child(node)


func _add_mote_field(field_name: String, bases: Array, tint: Color, style: float,
		size: float, radius: float, rise: float, speed: float, alpha: float,
		brightness: float, seed_value: int, near_start: float, near_end: float,
		far_start: float, far_end: float) -> void:
	if bases.is_empty():
		return
	var mat := ShaderMaterial.new()
	mat.shader = MOTES_SHADER
	mat.render_priority = 2
	mat.set_shader_parameter("tint", tint)
	mat.set_shader_parameter("style", style)
	mat.set_shader_parameter("size", size)
	mat.set_shader_parameter("radius", radius)
	mat.set_shader_parameter("rise", rise)
	mat.set_shader_parameter("speed", speed)
	mat.set_shader_parameter("alpha", alpha)
	mat.set_shader_parameter("brightness", brightness)
	mat.set_shader_parameter("near_fade_start", near_start)
	mat.set_shader_parameter("near_fade_end", near_end)
	mat.set_shader_parameter("far_fade_start", far_start)
	mat.set_shader_parameter("far_fade_end", far_end)
	var quad := QuadMesh.new()
	quad.material = mat
	var batch := MultiMesh.new()
	batch.transform_format = MultiMesh.TRANSFORM_3D
	batch.use_custom_data = true
	batch.mesh = quad
	batch.instance_count = bases.size()
	var rng := RandomNumberGenerator.new()
	rng.seed = seed_value
	for i in bases.size():
		batch.set_instance_transform(i, Transform3D(Basis.IDENTITY, bases[i]))
		batch.set_instance_custom_data(i, Color(rng.randf(), rng.randf(), rng.randf(), 1.0))
	batch.custom_aabb = AABB(Vector3(-60.0, -8.0, -56.0), Vector3(120.0, 64.0, 112.0))
	var node := MultiMeshInstance3D.new()
	node.name = field_name
	node.multimesh = batch
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	node.add_to_group(&"lair_extra")
	_vfx_root.add_child(node)
