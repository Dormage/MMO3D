extends Node3D
## Turns one confirmed hit into every reaction it deserves, on the same frame:
## flash, flinch, sparks, number, hit-stop, camera and barrier. Offline and
## online combat both call landed(). Strengths live in combat_tuning.gd.
const Tuning := preload("res://scripts/combat_tuning.gd")
const HitFx := preload("res://scripts/hit_fx.gd")
const SkillFx := preload("res://scripts/skill_fx.gd")
const Strike := preload("res://scripts/monster_strike.gd")
const STONE := ["golem1","golem2","golem3","prismarch","crystal_crocodile","crystal_serpent","siltmaw","giltwatch","spire_drake"]
const ELEMENT := {"kindle":"ff7a2a","firebolt":"ff5512","auto_attack_s_staff":"6fd4ff","dstaff_entangling_roots":"58e07a","curse":"b46bff","life_fracture":"ac60ff"}
const BLUNT := ["mace","flail","tower_shield","round_shield","pickaxe"]
var combat: Node3D
var fx := HitFx.new()
var flashes := {}
var averages := {}
var weapon_tiers := {}
var weapon_names := {}
var _burst_tick := -1
var _contacts := {}
var clang := AudioStreamPlayer.new()
var last_clang := -1000

func _ready() -> void:
	# Use the resolved ability, not the equipment snapshot at render time.
	# This also works for a distant attacker or a swap during a delayed hit.
	for weapon in combat.catalog:
		var gear: Dictionary = combat.catalog[weapon]
		if gear.slot != "main_hand": continue
		for tier in gear.tiers:
			var row: Dictionary = gear.tiers[tier]
			for action in ["attack","skill"]:
				if row.has(action):
					weapon_tiers[row[action]] = int(tier)
					weapon_names[row[action]] = weapon
	add_child(fx)
	clang.stream = preload("res://assets/audio/shield_clang.wav")
	clang.volume_db = -9.
	add_child(clang)
	if DisplayServer.get_name() != "headless" and get_viewport().get_camera_3d():
		_prepare_impacts(get_viewport().get_camera_3d())

# Compatibility compiles on first draw, including separate instanced variants.
# Draw subpixel samples during scene setup rather than on the first contact.
func _prepare_impacts(camera: Camera3D) -> void:
	var samples := Node3D.new()
	camera.add_child(samples)
	samples.position = Vector3(0,0,-1)
	var quad := QuadMesh.new()
	quad.size = Vector2.ONE * .00001
	for shader in [preload("res://shaders/hit_flash.gdshader"),
			preload("res://shaders/skill_ward.gdshader"),
			preload("res://shaders/ward_runes.gdshader"),
			preload("res://shaders/skill_seal.gdshader"),
			preload("res://shaders/skill_edge.gdshader"),
			preload("res://shaders/aura_mote.gdshader"),
			preload("res://shaders/weapon_spiral.gdshader")]:
		var mat := ShaderMaterial.new()
		mat.shader = shader
		var sample := MeshInstance3D.new()
		sample.mesh = quad
		sample.material_override = mat
		sample.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		samples.add_child(sample)
	# Expired instances collapse to zero area in the actual spark shader.
	var sparks := MultiMeshInstance3D.new()
	sparks.multimesh = fx.multimesh
	sparks.material_override = fx.ink
	sparks.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	samples.add_child(sparks)
	var mote := CPUParticles3D.new()
	mote.amount = 1
	mote.mesh = SkillFx.Aura._mote(Color.WHITE,true,.00001,0.)
	mote.local_coords = true
	mote.gravity = Vector3.ZERO
	mote.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	samples.add_child(mote)
	RenderingServer.frame_post_draw.connect(samples.queue_free, CONNECT_ONE_SHOT)

func _exit_tree() -> void:
	for actor in flashes.keys():
		_restore(actor)

func _process(delta: float) -> void:
	for actor in flashes.keys():
		var state: Dictionary = flashes[actor]
		state.age += delta
		if not is_instance_valid(actor) or state.age >= Tuning.flash_time:
			_restore(actor)
		else:
			# Hold the peak for the first half so it survives a slow frame.
			state.ink.set_shader_parameter("power",state.power*(1.-smoothstep(.45,1.,state.age/Tuning.flash_time)))

# ---- entry points --------------------------------------------------------
## `source` may be gone. `key` is the ability with its tier, or empty for
## damage over time. `prefix` separates attackers in the running averages.
func healed(actor: Node3D, amount: int, mine: bool) -> void:
	if not actor.is_visible_in_tree() or actor.global_position.distance_to(combat.player.global_position) > Tuning.view_range:
		return
	var top: Vector3 = actor.global_position+Vector3.UP*(actor.model_height if actor is PopulationActor else 2.)
	combat.hud.number(top,amount,false,{"kind":"heal","mine":mine})

func landed(source: Node3D, victim: Node3D, amount: int, key: String, mine: bool, who := 0, blocked := false, tick := -1) -> void:
	if not is_instance_valid(victim) or (victim is PopulationActor and victim.chest):
		return
	var hero := victim is CharacterBody3D and not victim is PopulationActor
	var kind := classify(who,key,amount) if source is not PopulationActor else ("tick" if key.is_empty() else ("skill" if amount*6 >= _maximum(victim) else "basic"))
	var top: Vector3 = victim.global_position+Vector3.UP*(2. if hero else victim.model_height)
	var direction := away(source,victim)
	if amount <= 0:
		# guarded() has already labelled the hero's own block.
		if victim.is_visible_in_tree() and not (blocked and victim==combat.player):
			combat.hud.number(top,amount,hero and victim==combat.player,{"kind":"note","text":"Absorbed" if blocked else "No damage","mine":mine,"direction":direction})
		return
	combat.hud.number(top,amount,hero and victim==combat.player,{"kind":kind,"mine":mine,"direction":direction})
	if not is_inside_tree() or not victim.is_visible_in_tree():
		_flinch(victim,direction,kind,0.)
		return
	var far: float = victim.global_position.distance_to(combat.player.global_position)
	if far > Tuning.view_range:
		return
	var id := key.left(-3)
	if mine or Controls.quality != 1 or kind not in ["tick","basic"]:
		flash(victim,kind,hero)
	var stop := 0.
	if kind in ["skill","crit"]:
		stop = Tuning.stop_crit if kind=="crit" else Tuning.stop_skill
	_flinch(victim,direction,kind,stop)
	if stop > 0 and is_instance_valid(source):
		if source is PopulationActor:
			if source.flinch: source.flinch.freeze(stop)
		elif source.has_method("hold_pose"):
			source.hold_pose(stop)
	if far > Tuning.detail_range or (victim is PopulationActor and victim._model_sleeping):
		return
	if mine and stop > 0:
		_camera(direction,1. if kind=="crit" else .7)
	# A parry may still deal damage. Keep the numbers and flinch, but
	# don't put a second impact behind the shield.
	if hero and blocked:
		return
	var shape := shape_of(source,id)
	var color := color_of(source,id,kind,hero)
	var detail := 1. if mine else .45
	if Controls.quality == 1:
		detail *= .5
	var width: float = victim.body_radius
	var at: Vector3 = victim.global_position-direction*width*.8+Vector3.UP*minf(victim.model_height*.55,1.9)
	var tier: int = 0 if source is PopulationActor else weapon_tiers.get(key,0)
	if tier >= 2 or (hero and tier == 1):
		# Flurry and accessory procs can send several damage records for one
		# contact. Keep each number and reaction, but only one flash of sparks.
		if tick < 0: tick = Engine.get_physics_frames()
		if tick != _burst_tick:
			_contacts.clear()
			_burst_tick = tick
		var pair := [who,victim.get_instance_id()]
		if _contacts.has(pair): return
		_contacts[pair] = true
		color = HitFx.weapon_color(tier)
	var scale_up := 1.+clampf(width-.5,0.,1.5)*.35
	fx.burst(at,direction,shape,color,ichor(victim),kind,scale_up,detail,tier,hero and tier > 0)
	if kind != "tick" and (mine or kind != "basic"):
		_mark(victim,direction,shape,color,(.62 if kind=="basic" else .95)+width*.45)

## A shield took the blow. `parry` is a timed block caught just in time.
func guarded(victim: Node3D, source: Node3D, tier: int, parry: bool, broken := false, ability := "") -> void:
	if not is_instance_valid(victim) or not is_inside_tree() or not victim.is_visible_in_tree():
		return
	var direction := away(source,victim)
	var near: bool = victim.global_position.distance_to(combat.player.global_position) < Tuning.detail_range
	if near:
		var at: Vector3 = victim.global_position-direction*.72+Vector3.UP*1.15
		var color := SkillFx.GOLD if parry else SkillFx.WARD
		# Follow the raised shield. Magic barriers have no physical holder.
		if victim.shield_motion.raised > .1 and is_instance_valid(victim._shield_holder) and victim._shield_holder.is_visible_in_tree():
			var holder: Node3D = victim._shield_holder
			at = holder.global_position - holder.global_basis.z*.18
		var detail := 1. if victim == combat.player or source == combat.player else .45
		if Controls.quality == 1: detail *= .5
		fx.shield(at,direction,color,tier,parry,broken,weapon_tiers.get(ability,0),detail)
		if is_instance_valid(source) and parry:
			if source is PopulationActor and source.flinch and not source._dead:
				source.flinch.strike(-direction,Tuning.flinch.skill,Tuning.push.skill,Tuning.stop_crit)
			elif source.get("flinch"):
				source.flinch.strike(-direction,Tuning.flinch.basic,Tuning.push.basic)
	if victim == combat.player:
		combat.hud.number(victim.global_position+Vector3.UP*2.35,0,false,{"kind":"note","text":"PARRY" if parry else ("Shield broken" if broken else "Blocked"),"mine":true,"direction":Vector3.ZERO,"gold":parry})
		if parry: _camera(direction,.6)
	if victim == combat.player or (is_instance_valid(source) and source == combat.player):
		_clang(parry)
		if broken: GameAudio.cue("skill_shatter",-5.,true)
	elif near and is_instance_valid(source) and not source is PopulationActor and source.is_visible_in_tree():
		GameAudio.peer_contact(victim,"ShieldImpact","shield_clang",1.06 if parry else .76,-14. if parry else -19.)
		if broken: GameAudio.peer_contact(victim,"ShieldBreak","skill_shatter")

func _clang(parry: bool) -> void:
	var now := Time.get_ticks_msec()
	if GameAudio.closing or not GameAudio.focused or now-last_clang < 90:
		return
	last_clang = now
	clang.pitch_scale = randf_range(1.02,1.1) if parry else randf_range(.72,.8)
	clang.volume_db = -7. if parry else -13.
	clang.play()

# ---- what kind of hit is this --------------------------------------------
## tick, basic, skill or crit. The server sends neither an ability with its
## damage nor critical hits, so a crit is a blow far above the recent average.
func classify(who: int, key: String, amount: int) -> String:
	if key.is_empty():
		return "tick"
	var row: Dictionary = combat.skills.definitions.get(key,{}) if combat.skills else {}
	var slot := str(who,":",key)
	var usual: float = averages.get(slot,0.)
	var crushing := usual > 0. and amount >= usual*Tuning.crit_ratio and amount >= 12
	if averages.size() > 256: averages.clear()
	averages[slot] = float(amount) if usual <= 0. else lerpf(usual,minf(amount,usual*Tuning.crit_ratio),.3)
	if crushing:
		return "crit"
	return "skill" if row.has("cooldown_ms") else "basic"

static func away(source: Node3D, victim: Node3D) -> Vector3:
	var direction := Vector3.ZERO
	if is_instance_valid(source) and source.is_inside_tree() and victim.is_inside_tree():
		direction = (victim.global_position-source.global_position).slide(Vector3.UP)
	return direction.normalized() if direction.length_squared() > .0004 else Vector3.FORWARD

static func shape_of(source: Node3D, id: String) -> String:
	if ELEMENT.has(id):
		return "magic"
	if id in ["aspis_shield_slam","bonk","shatter"]:
		return "blunt"
	if not is_instance_valid(source) or source is PopulationActor:
		return "slash"
	match source.get("_attack_clip"):
		"Cast": return "magic"
		"Thrust","BowShot": return "thrust"
		"Punch": return "blunt"
	return "blunt" if source.weapon_key() in BLUNT else "slash"

static func color_of(source: Node3D, id: String, kind: String, hurt: bool) -> Color:
	if ELEMENT.has(id):
		return Color(ELEMENT[id])
	if SkillFx.COLORS.has(id):
		return SkillFx.COLORS[id].lerp(Color.WHITE,.15)
	if is_instance_valid(source) and source is PopulationActor and Strike.MOVES.has(source.species):
		return Color(Strike.MOVES[source.species][1])
	return Tuning.flash_hurt if hurt else (Color("ffb066") if kind=="tick" else Color("ffe2ad"))

static func ichor(victim: Node3D) -> Color:
	if victim is not PopulationActor:
		return Color("c4161c")
	if victim.species in STONE:
		return Color("a08a70")
	if victim.species in Strike.WILDLIFE:
		return Color("e9dcc0") # Fluff and dust. No gore on the starter animals.
	if Strike.MOVES.has(victim.species):
		return Color(Strike.MOVES[victim.species][1]).darkened(.25)
	return Color("a3181d")

static func _maximum(victim: Node3D) -> int:
	return maxi(1,victim.max_health if victim is PopulationActor else int(victim.get_meta("inspect_max",500)))

# ---- reactions -----------------------------------------------------------
func _flinch(victim: Node3D, direction: Vector3, kind: String, stop: float) -> void:
	if victim.get("_dead") or victim.get("defeated") or kind == "tick":
		return
	if victim is PopulationActor and victim.health <= 0:
		return
	var body = victim.get("flinch")
	if body:
		body.strike(direction,Tuning.flinch[kind],Tuning.push[kind],stop)
	if victim is PopulationActor and victim.species in Strike.WILDLIFE and victim._emote_time <= 0:
		victim.combat_pose("hit",.22)

func flash(actor: Node3D, kind: String, hurt := false) -> void:
	if not Controls.options.hit_flash:
		return
	var power: float = Tuning.flash_strength[kind]
	power *= lerpf(1.,Tuning.flash_giant[1],smoothstep(.6,Tuning.flash_giant[0],actor.body_radius))
	var state: Dictionary = flashes.get(actor,{})
	if not state.is_empty() and state.age < Tuning.flash_time*.45 and state.power >= power:
		return # A weaker tick never dims the blow it shares a frame with.
	if state.is_empty():
		var model: Node3D = actor.get("_model")
		if not model or actor.has_meta("veiled"):
			return
		state = {"ink":ShaderMaterial.new(),"saved":[]}
		state.ink.shader = preload("res://shaders/hit_flash.gdshader")
		for part: MeshInstance3D in model.find_children("*","MeshInstance3D",true,false):
			if not _solid(part):
				continue
			state.saved.append([part,part.material_overlay])
			part.material_overlay = state.ink
		flashes[actor] = state
	state.age = 0.
	state.power = power
	state.ink.set_shader_parameter("tint",Tuning.flash_hurt if hurt else Tuning.flash_color[kind])
	state.ink.set_shader_parameter("power",power)

## Glow cards, trails and see-through parts would flash as solid rectangles.
static func _solid(part: MeshInstance3D) -> bool:
	if part.name == "BossRelic" or not part.mesh or part.mesh is PrimitiveMesh or not part.is_visible_in_tree() or part.layers == 0:
		return false
	var mat := part.get_active_material(0) if part.mesh.get_surface_count() else null
	if mat is BaseMaterial3D:
		return mat.transparency == BaseMaterial3D.TRANSPARENCY_DISABLED and mat.cull_mode != BaseMaterial3D.CULL_FRONT
	return not mat is ShaderMaterial or not mat.shader or not (mat.shader.code.contains("blend_add") or mat.shader.code.contains("cull_front"))

func _restore(actor) -> void:
	var state: Dictionary = flashes[actor]
	for row: Array in state.saved:
		# Leave the overlay alone if a buff or a new weapon replaced it.
		if is_instance_valid(row[0]) and row[0].material_overlay == state.ink:
			row[0].material_overlay = row[1]
	flashes.erase(actor)

## Before something else takes over the actor's materials.
func settle(actor: Node3D) -> void:
	if flashes.has(actor):
		_restore(actor)

func _mark(victim: Node3D, direction: Vector3, shape: String, color: Color, size: float) -> void:
	var feet := victim.global_position
	var ray := PhysicsRayQueryParameters3D.create(feet+Vector3.UP*.8,feet+Vector3.DOWN*1.6,1)
	var ground := victim.get_world_3d().direct_space_state.intersect_ray(ray)
	if ground.is_empty() or ground.normal.y < .55:
		return # Flying or over a ledge: no surface to scar.
	fx.mark(ground.position,ground.normal,direction,shape,color,size)

func _camera(direction: Vector3, strength: float) -> void:
	var game := combat.get_parent()
	if game and game.has_method("impact_impulse"):
		game.impact_impulse(direction,strength)
