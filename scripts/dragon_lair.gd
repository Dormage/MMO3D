extends Node3D
## The Black Dragon Lair's living set dressing.
##
## The region GLB is a closed cave with a 40 m chamber, a portal, rune circle,
## crystals and hoard.  This script adds the boss dragon, its collision, the
## crystal/portal lights and the actual outlet for the portal shader, then
## temporarily darkens the shared Atmosphere environment.  Every shared value
## is captured and restored in _exit_tree so other regions keep their daylight.

const GLB_UTIL := preload("res://scripts/glb_util.gd")
const DRAGON_PATH := "res://assets/models/monsters/black_dragon.glb"
const PORTAL_SHADER := preload("res://shaders/dragon_lair_portal.gdshader")

## Studio's anchor positions in Godot space (x, y, z).  The anchors are read
## from the GLB when present; these constants are only a fallback for a map
## whose empties have been renamed.
const OMNIS := {
	"FX_Light_Portal": {"pos": Vector3(0, 4.4, 17.35), "color": Color(0.55, 0.38, 1.0), "energy": 8.0, "range": 20.0},
	"FX_Light_Blue_01": {"pos": Vector3(17.2, 4.62, 0), "color": Color(0.28, 0.52, 1.0), "energy": 5.0, "range": 18.0},
	"FX_Light_Blue_04": {"pos": Vector3(-17.2, 4.62, 0), "color": Color(0.28, 0.52, 1.0), "energy": 5.0, "range": 18.0},
	"FX_Light_Blue_05": {"pos": Vector3(-12.16, 4.62, 12.16), "color": Color(0.28, 0.52, 1.0), "energy": 5.0, "range": 18.0},
	"FX_Light_Violet_02": {"pos": Vector3(12.16, 4.81, -12.16), "color": Color(0.62, 0.32, 1.0), "energy": 5.0, "range": 18.0},
	"FX_Light_Violet_03": {"pos": Vector3(-12.16, 4.81, -12.16), "color": Color(0.62, 0.32, 1.0), "energy": 5.0, "range": 18.0},
	"FX_Light_Violet_06": {"pos": Vector3(12.16, 4.62, 12.16), "color": Color(0.62, 0.32, 1.0), "energy": 5.0, "range": 18.0},
	"FX_Light_CaveFill": {"pos": Vector3(0, 15, 3), "color": Color(0.45, 0.40, 0.85), "energy": 2.5, "range": 26.0},
}
const SPOTS := {
	"FX_Spot_Key": {"pos": Vector3(0, 25, 10), "color": Color(0.78, 0.70, 1.0), "energy": 120.0, "range": 60.0, "angle": 32.0, "shadow": true},
	"FX_Spot_Rim": {"pos": Vector3(0, 22, -12), "color": Color(0.32, 0.50, 1.0), "energy": 60.0, "range": 60.0, "angle": 30.0, "shadow": false},
	"FX_Spot_Front": {"pos": Vector3(0, 8.5, 16.5), "color": Color(0.42, 0.38, 0.85), "energy": 60.0, "range": 40.0, "angle": 30.0, "shadow": false},
}
const TARGET_FALLBACK := Vector3(0, 6, 0)
## The dragon sits a little north of the arena centre so the arrival camera has
## room to show its head past the portal arch, and so the player has space to
## circle it on the southern half of the rune floor.
const DRAGON_Z_OFFSET := -3.0

const ENV_KEYS := [
	"background_mode", "background_color", "background_energy_multiplier",
	"ambient_light_source", "ambient_light_color", "ambient_light_energy",
	"ambient_light_sky_contribution", "reflected_light_source",
	"fog_enabled", "fog_mode", "fog_light_color", "fog_light_energy",
	"fog_density", "fog_depth_begin", "fog_depth_end", "fog_depth_curve",
	"fog_sky_affect", "fog_aerial_perspective", "fog_sun_scatter",
	"glow_enabled", "glow_intensity", "glow_strength", "glow_bloom",
	"glow_hdr_threshold",
]

## Kept public for the future boss AI / arena trigger.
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
var _time := 0.0


func _ready() -> void:
	name = "DragonLair"
	_capture_environment()
	_apply_cave_environment()
	_quiet_scenery_shadows()
	_build_dragon()
	_build_collision()
	_build_lights()
	_setup_portal()


func _exit_tree() -> void:
	_restore_environment()


func _process(delta: float) -> void:
	if _lights.is_empty():
		return
	_time += delta
	for i in _lights.size():
		_lights[i].light_energy = _light_base[i] * (1.0 + 0.07 * sin(_time * _light_speed[i] + _light_phase[i]))


## The 34 ceiling stalactites, crystals and gold would comb the key spot's
## shadow map into a sunburst across the whole floor. Only the dragon (and the
## player) need to cast shadows here; the cave is lit by shadowless local lights.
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


func _apply_cave_environment() -> void:
	if _env != null:
		_env.background_mode = Environment.BG_COLOR
		_env.background_color = Color(0.006, 0.005, 0.014)
		_env.background_energy_multiplier = 1.0
		_env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
		_env.ambient_light_color = Color(0.20, 0.17, 0.38)
		_env.ambient_light_energy = 0.60
		_env.ambient_light_sky_contribution = 0.0
		_env.reflected_light_source = Environment.REFLECTION_SOURCE_DISABLED
		_env.fog_enabled = true
		# Godot resets fog density when fog_mode is assigned; set it afterwards.
		_env.fog_mode = Environment.FOG_MODE_DEPTH
		_env.fog_light_color = Color(0.055, 0.045, 0.13)
		_env.fog_light_energy = 1.0
		_env.fog_density = 0.9
		_env.fog_depth_begin = 8.0
		_env.fog_depth_end = 72.0
		_env.fog_depth_curve = 1.2
		_env.fog_sky_affect = 0.0
		_env.fog_aerial_perspective = 0.0
		_env.fog_sun_scatter = 0.0
		_env.glow_enabled = true
		_env.glow_intensity = 0.22
		_env.glow_strength = 1.0
		_env.glow_bloom = 0.012
		_env.glow_hdr_threshold = 0.9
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
	dragon_node = GLB_UTIL.instantiate_raw(DRAGON_PATH) as Node3D
	if dragon_node == null:
		push_error("dragon_lair: could not load %s" % DRAGON_PATH)
		return
	dragon_node.name = "BlackDragon"
	# The mesh's rest pose has its lowest claw 0.1 m above the origin.
	dragon_node.position = Vector3(0.0, -0.10, DRAGON_Z_OFFSET)
	add_child(dragon_node)
	dragon_node.add_to_group("dragon_lair_boss")
	var players := dragon_node.find_children("*", "AnimationPlayer", true, false)
	if players.is_empty():
		push_warning("dragon_lair: black dragon has no AnimationPlayer")
		return
	anim = players[0] as AnimationPlayer
	var idle := anim.get_animation("Idle")
	if idle != null:
		idle.loop_mode = Animation.LOOP_LINEAR
		anim.play("Idle")
	else:
		push_warning("dragon_lair: black dragon has no Idle clip")
		anim.play()
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--dragon-clip="):
			var clip := arg.trim_prefix("--dragon-clip=")
			if anim.has_animation(clip):
				anim.play(clip)
				print("DRAGON_LAIR_CLIP %s" % clip)
	print("DRAGON_LAIR_DRAGON clips=%s" % str(anim.get_animation_list()))


func _build_collision() -> void:
	# Name starts with Solid_ so NavWorld carves the body out of the bake.  The
	# shapes are concave boxes; the nav baker only rasterises their steep faces.
	var body := StaticBody3D.new()
	body.name = "Solid_DragonBody"
	body.collision_layer = 2
	body.collision_mask = 0
	add_child(body)
	_add_box_collider(body, "Torso", Vector3(0.0, 4.2, DRAGON_Z_OFFSET), Vector3(5.6, 8.4, 9.2))
	# The head hangs forward of the torso; without this the player (and the
	# pulling camera) can walk straight through the open jaws.
	_add_box_collider(body, "Head", Vector3(0.0, 7.0, 7.3 + DRAGON_Z_OFFSET), Vector3(3.8, 4.2, 5.4))
	_add_box_collider(body, "TailBase", Vector3(0.0, 1.4, -7.4 + DRAGON_Z_OFFSET), Vector3(2.6, 2.8, 5.0))
	_add_box_collider(body, "TailTip", Vector3(0.0, 0.8, -12.8 + DRAGON_Z_OFFSET), Vector3(1.8, 1.6, 6.0))


func _add_box_collider(body: StaticBody3D, label: String, center: Vector3, size: Vector3) -> void:
	var hit := CollisionShape3D.new()
	hit.name = label
	var mesh := BoxMesh.new()
	mesh.size = size
	hit.shape = mesh.create_trimesh_shape()
	hit.position = center
	body.add_child(hit)


func _build_lights() -> void:
	for nm in OMNIS:
		var spec: Dictionary = OMNIS[nm]
		var light := OmniLight3D.new()
		light.name = String(nm).trim_prefix("FX_Light_")
		var color: Color = spec["color"]
		var energy: float = spec["energy"]
		var reach: float = spec["range"]
		light.light_color = color
		light.light_energy = energy
		light.omni_range = reach
		light.omni_attenuation = 1.0
		light.shadow_enabled = false
		add_child(light)
		var anchor := _find_anchor(nm)
		light.global_position = anchor.global_position if anchor != null else (spec["pos"] as Vector3)
		_lights.append(light)
		_light_base.append(energy)
		_light_phase.append(float(absi(hash(nm)) % 1000) / 1000.0 * TAU)
		_light_speed.append(0.65 + 0.35 * (float(absi(hash(nm + "speed")) % 1000) / 1000.0))
	# a wider, soft key and a cool rear rim articulate the 10 m dragon
	var target_anchor := _find_anchor("FX_Target_Dragon")
	var target := target_anchor.global_position if target_anchor != null else TARGET_FALLBACK
	target.z += DRAGON_Z_OFFSET
	for nm in SPOTS:
		var spec: Dictionary = SPOTS[nm]
		var spot := SpotLight3D.new()
		spot.name = String(nm).trim_prefix("FX_Spot_")
		var color: Color = spec["color"]
		spot.light_color = color
		spot.light_energy = float(spec["energy"])
		spot.spot_range = float(spec["range"])
		spot.spot_angle = float(spec["angle"])
		spot.spot_angle_attenuation = 1.25
		spot.spot_attenuation = 1.0
		spot.shadow_enabled = bool(spec["shadow"])
		add_child(spot)
		var anchor := _find_anchor(nm)
		spot.global_position = anchor.global_position if anchor != null else (spec["pos"] as Vector3)
		spot.look_at(target, Vector3.UP)
	print("DRAGON_LAIR_LIGHTS omni=%d spot=%d" % [_lights.size(), SPOTS.size()])


func _find_anchor(nm: String) -> Node3D:
	var map := get_parent()
	if map == null:
		return null
	var node := map.find_child(nm, true, false)
	return node as Node3D if node is Node3D else null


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
		mat.set_shader_parameter("tint", Color(0.72, 0.56, 1.0))
		mat.set_shader_parameter("energy", 1.55)
		mat.set_shader_parameter("spin_speed", 0.20)
		portal.set_surface_override_material(i, mat)
		print("DRAGON_LAIR_PORTAL shader=%d" % i)
