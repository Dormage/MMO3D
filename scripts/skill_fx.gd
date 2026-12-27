extends Node3D
## Presentation only. GearSkills owns all timing, hit tests and buff lifetimes.
const Stealth := preload("res://scripts/stealth_view.gd")
const Armor := preload("res://scripts/armor_effect.gd")
const Shield := preload("res://scripts/shield_motion.gd")
const Arrow := preload("res://scripts/bow_arrow.gd")
var arrow: Arrow
const Melee := preload("res://scripts/melee_impact.gd")
const Impact := preload("res://scripts/element_impact.gd")
const FLIGHT := preload("res://scripts/cast_motion.gd").FLIGHT
const Aura := preload("res://scripts/weapon_aura.gd")
const Tuning := preload("res://scripts/combat_tuning.gd")
## Where the blow a shield just took came from.
var threat := Vector3.INF
var focus: Node3D
const WARD := Color("29cbff")
const FURY := Color("ff4219")
const LIFE := Color("32ff99")
const ARCANE := Color("ac60ff")
const WIND := Color("68fff1")
const GOLD := Color("ffb735")
const BLOOD := Color("ff1655")
const COLORS := {
	"round_bash":WARD, "tower_wall":Color("458fff"), "kite_guarded_advance":WIND, "aspis_shield_slam":GOLD,
	"phelmet_iron_will":GOLD, "pleggings_brace":WARD, "plate_chestplate_guardian":WARD,
	"chood_focus":FURY, "mail_hauberk_revenge":FURY, "life_charge":BLOOD,
	"leggings_kick":LIFE, "pants_haste":LIFE, "coif_cleanse":WIND,
	"robe_time_skip":ARCANE, "tunic_vanish":ARCANE, "lhelmet_hunters_speed":GOLD,
	"shoes_blink":ARCANE, "lboots_dash":WIND, "mboots_run_away":WIND, "pboots_charge":GOLD,
	"rend":BLOOD, "gouge":BLOOD, "flurry":WIND, "execute":FURY, "shatter":GOLD,
	"bonk":GOLD, "waraxe_blood_rush":FURY, "lunge":WIND, "harvest":BLOOD, "impale":WARD,
	"life_fracture":ARCANE, "firebolt":FURY, "dstaff_entangling_roots":LIFE,
	"gbow_confident_shot":GOLD, "rbow_silencing_arrow":ARCANE,
}
const POWER := ["chood_focus","mail_hauberk_revenge","life_charge","waraxe_blood_rush",
	"gbow_confident_shot","flurry","lhelmet_hunters_speed"]
const BOLTS := ["life_fracture","firebolt","dstaff_entangling_roots"]
# Keep one sustained layer per family even when different slots stack.
const STATUS := {
	"ward":{"tower_wall":"tower_wall",
		"iron_will":"phelmet_iron_will","guardian_shield":"plate_chestplate_guardian",
		"patch_up_shield":"leggings_kick","bulwark_shield":"pleggings_brace"},
	"guard":{"timed_block":"round_bash","kite_guard":"kite_guarded_advance"},
	"power":{"focus_attack_power":"chood_focus","revenge_stack":"mail_hauberk_revenge",
		"lifesteal":"life_charge","blood_rush":"waraxe_blood_rush","confident_shot":"gbow_confident_shot",
		"flow":"flurry","hunters_speed":"lhelmet_hunters_speed","counter_strike":"round_bash"},
	"regen":{"touch_of_nature":"pants_haste","druid_regen":"dstaff_entangling_roots"},
	"speed":{"run_away":"mboots_run_away","ramp_run":"pboots_charge","blink_focus":"shoes_blink"},
	"veil":{"stealth":"tunic_vanish"}
}
var player: CharacterBody3D
var layers := {}
var charge: Node3D
var bolt: Node3D
var launch: Vector3
var enchant: Node3D
var weapon: Node3D
var enchant_id := ""

func _mesh(parent: Node3D, geometry: Mesh) -> MeshInstance3D:
	var node := MeshInstance3D.new()
	node.mesh = geometry
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(node)
	return node

func _surface(parent: Node3D, color: Color, tier: int, kind: String) -> MeshInstance3D:
	var mat := ShaderMaterial.new()
	var shape: PrimitiveMesh
	if kind == "ward":
		mat.shader = preload("res://shaders/skill_ward.gdshader")
		shape = SphereMesh.new()
		shape.radius = 1.0
		shape.height = 2.0
	elif kind == "rune":
		mat.shader = preload("res://shaders/cast_rune.gdshader")
		shape = PlaneMesh.new()
	elif kind in ["runes","guard"]:
		mat.shader = preload("res://shaders/ward_runes.gdshader")
		mat.set_shader_parameter("front",kind == "guard")
		shape = CylinderMesh.new()
		shape.cap_top = false
		shape.cap_bottom = false
		shape.top_radius = 1.0
		shape.bottom_radius = 1.0
		shape.height = 1.0
		shape.rings = 1
	else:
		mat.shader = preload("res://shaders/skill_seal.gdshader")
		mat.set_shader_parameter("slash",kind == "slash")
		mat.set_shader_parameter("aggressive",kind == "power")
		shape = PlaneMesh.new()
	mat.set_shader_parameter("tint",color)
	mat.set_shader_parameter("rank",float(tier))
	mat.set_shader_parameter("gain",1.0)
	shape.material = mat
	return _mesh(parent,shape)

func _sparks(parent: Node3D, color: Color, tier: int, burst: bool, radius: float) -> CPUParticles3D:
	var p := CPUParticles3D.new()
	p.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	p.mesh = Aura._mote(color,true,0.28 + tier * 0.045,1.0)
	p.amount = (10 + tier * 6) if burst else (5 + tier * 3)
	p.one_shot = burst
	p.explosiveness = 0.94 if burst else 0.0
	p.lifetime = 0.55 if burst else 0.95
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE_SURFACE
	p.emission_sphere_radius = radius
	p.direction = Vector3.UP
	p.spread = 78.0 if burst else 14.0
	p.initial_velocity_min = 1.3
	p.initial_velocity_max = 2.7 + tier * 0.36 if burst else 2.1
	p.gravity = Vector3.DOWN * 5 if burst else Vector3.ZERO
	var fade := Gradient.new()
	fade.colors = PackedColorArray([Color.WHITE, Color.WHITE, Color.TRANSPARENT])
	fade.offsets = PackedFloat32Array([0.0,0.28,1.0])
	p.color_ramp = fade
	parent.add_child(p)
	p.emitting = true
	if burst:
		p.finished.connect(p.queue_free)
	return p

## Motes drawn inwards along the ground while a cast builds up.
func _gather(parent: Node3D, color: Color, tier: int) -> void:
	var p := _sparks(parent,color,tier,false,1.0)
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_RING
	p.emission_ring_axis = Vector3.UP
	p.emission_ring_radius = 1.25
	p.emission_ring_inner_radius = 1.0
	p.emission_ring_height = 0.1
	p.amount = 12 + tier * 4
	p.lifetime = 0.5
	p.direction = Vector3.UP
	p.spread = 12.0
	p.initial_velocity_min = 0.9
	p.initial_velocity_max = 1.9
	p.radial_accel_min = -6.5
	p.radial_accel_max = -4.5

func _flash(parent: Node3D, point: Vector3, color: Color, tier: int, kind: String, tilt := 0.0) -> void:
	var ring := _surface(parent,color,tier,kind)
	ring.position = point
	ring.rotation = Vector3(tilt,randf_range(-PI,PI),0.0)
	var radius := 1.18 + tier * 0.155
	var slash := kind == "slash"
	var life := 0.36 if slash else 0.72
	ring.scale = Vector3.ONE * (radius * 0.65 if slash else 0.32)
	var t := ring.create_tween().set_parallel()
	t.tween_property(ring,"scale",Vector3.ONE * radius,life).set_trans(Tween.TRANS_QUART).set_ease(Tween.EASE_OUT)
	t.tween_property(ring,"rotation:y",ring.rotation.y + (2.9 if slash else 0.45),life)
	t.tween_property(ring.mesh.material,"shader_parameter/gain",0.0,life * 0.68).set_delay(life * 0.32)
	t.chain().tween_callback(ring.queue_free)

func _flare(parent: Node3D, color: Color, size: float) -> Node3D:
	var glow := _mesh(parent,Aura._mote(color,false,size,2.4))
	_mesh(glow,Aura._mote(color,true,size * 0.85,1.0))
	return glow

func _tip() -> Vector3:
	if is_instance_valid(player._weapon) and player._weapon.is_visible_in_tree():
		return player._weapon.to_global(Vector3.UP * player._weapon_tip)
	return player.global_position + Vector3.UP

func windup(id: String, tier: int, progress: float, remaining: float, enemy: Node3D) -> void:
	if not charge:
		charge = _surface(self,COLORS[id],tier,"rune")
		_gather(charge,COLORS[id],tier)
		# The bolt already glows at the staff. Give every other weapon a light.
		if id not in BOLTS and is_instance_valid(player._weapon):
			focus = _flare(self,COLORS[id],1.1 + tier * 0.16)
	# The outer ring marks the full charge. The inner disc grows out to meet it.
	charge.global_position = player.global_position + Vector3.UP * 0.09
	charge.scale = Vector3.ONE * Tuning.rune_radius * (0.86 + 0.14 * smoothstep(0.0,0.2,progress))
	charge.mesh.material.set_shader_parameter("progress",progress)
	if focus:
		focus.global_position = _tip()
		focus.scale = Vector3.ONE * (0.25 + 1.05 * progress * progress)
	if id in Arrow.SKILLS and enemy:
		var launch_at := Arrow.release_phase(id)
		shoot(id,tier,enemy,(progress-launch_at)/(1.0-launch_at))
		return
	if id not in BOLTS or not enemy:
		return
	if not bolt:
		launch = _tip()
		bolt = _flare(self,COLORS[id],1.3 + tier * 0.22)
		_sparks(bolt,COLORS[id],tier,false,0.1)
	if remaining > FLIGHT:
		launch = _tip()
		bolt.global_position = launch
		bolt.scale = Vector3.ONE * (0.25 + progress)
	else:
		var end: Vector3 = enemy.global_position + Vector3.UP * enemy.model_height * 0.5
		bolt.global_position = launch.lerp(end,1.0 - remaining / FLIGHT)

func shoot(id: String, tier: int, enemy: Node3D, progress: float) -> void:
	if not arrow:
		arrow = Arrow.new()
		add_child(arrow)
		arrow.setup(id,tier)
		if id in Arrow.SKILLS:
			_flare(arrow,arrow.tint,0.48+tier*0.095)
			if tier >= 3:
				_sparks(arrow,arrow.tint,tier,false,0.055).lifetime = 0.2
	arrow.advance(player,enemy,progress)

func clear_arrow() -> void:
	if arrow:
		arrow.hide()
		arrow.queue_free()
		arrow = null

func interrupt() -> void:
	clear_arrow()
	for node in [charge,bolt,focus]:
		if is_instance_valid(node):
			node.queue_free()
	charge = null
	bolt = null
	focus = null


func _streak(a: Vector3, b: Vector3, color: Color, tier: int) -> void:
	if a.distance_to(b) < 0.1:
		return
	var rod := CylinderMesh.new()
	rod.height = a.distance_to(b)
	rod.top_radius = 0.035 + tier * 0.012
	rod.bottom_radius = 0.005
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	mat.albedo_color = color
	rod.material = mat
	var line := _mesh(self,rod)
	line.global_position = a.lerp(b,0.5)
	line.quaternion = Quaternion(Vector3.UP,a.direction_to(b))
	var t := line.create_tween()
	t.tween_property(mat,"albedo_color:a",0.0,0.31)
	t.tween_callback(line.queue_free)

func elemental(element: String, tier: int, enemy: Node3D, basic: bool) -> void:
	var color: Color = {"fire":Color("ff5512"),"frost":Color("58ceff"),"nature":LIFE}[element]
	var hit: Vector3 = enemy.global_position + Vector3.UP * enemy.model_height * 0.5
	var impact := Impact.new()
	add_child(impact)
	impact.play(element,tier,enemy,basic)
	if basic:
		_streak(_tip(),hit,color,tier)
	else:
		var light := _flare(self,color,1.55 + tier * 0.25)
		light.global_position = hit
		var tween := light.create_tween()
		tween.tween_property(light,"scale",Vector3.ONE * 0.01,0.28)
		tween.tween_callback(light.queue_free)
	var sparks := _sparks(impact,color,tier,true,impact.radius * 0.72)
	sparks.position.y = 0.28
	match element:
		"fire":
			sparks.spread = 32
			sparks.gravity = Vector3.UP * 0.4
		"frost":
			sparks.spread = 94
			sparks.gravity = Vector3.DOWN * 8.0
		"nature":
			sparks.initial_velocity_max = 2.4
			sparks.gravity = Vector3.UP * 0.6
			_streak(hit,player.global_position + Vector3.UP,LIFE,tier)

func resolve(id: String, tier: int, start: Vector3, enemy: Node3D) -> void:
	if id == "tunic_vanish":
		# Detached from the actor so smoke stays at the cast location.
		Stealth.puff(get_parent(),player.global_position)
		return
	var color: Color = COLORS[id]
	var here := player.global_position
	if start.distance_to(here) > 0.2:
		_flash(self,start + Vector3.UP * 0.08,color,tier,"seal")
		for i in 2 + tier:
			var offset := Vector3.UP * (0.25 + 1.3 * i / (2 + tier))
			_streak(start + offset,here + offset,color,tier)
	if id in player.armor_motion.POSES:
		var effect := Armor.new()
		add_child(effect)
		effect.play(id,tier,color,self,start)
		_sparks(effect,color,tier,true,0.44).position.y = 1.65 if id in ["chood_focus","lhelmet_hunters_speed","coif_cleanse","phelmet_iron_will"] else 0.4
		return
	if id == Shield.SLAM:
		var face: Vector3 = player._shield_holder.global_position
		var point := Arrow.contact(enemy,player)
		var frame: Basis = player._pivot.global_basis.orthonormalized()
		for i in 2+tier:
			var spoke := frame * Vector3.RIGHT.rotated(Vector3.BACK,TAU*i/(2+tier))
			_streak(face+spoke*0.2,point+spoke*0.48,GOLD,tier)
		_shield_rings(self,point,frame,GOLD,tier,1.4)
		_burst(point,GOLD,tier)
		return
	if id in Shield.GUARDS:
		_guard_fx(id,tier,color)
		return
	if enemy:
		var hit: Vector3 = enemy.global_position + Vector3.UP * enemy.model_height * 0.5
		if id in Arrow.SKILLS:
			hit = Arrow.contact(enemy,player)
			_bow_impact(id,tier,hit,color,enemy.body_radius)
		elif id in player.melee_motion.ACTIONS:
			var impact := Melee.new()
			add_child(impact)
			impact.play(id,tier,color,start,enemy)
		else:
			if id in BOLTS:
				_streak(_tip(),hit,color,tier)
			_flash(self,enemy.global_position + Vector3.UP * 0.09,color,tier,"power")
		_burst(hit,color,tier)
		if id not in POWER:
			return
	var kind := "power" if id in POWER else "seal"
	_flash(self,here + Vector3.UP * 0.085,color,tier,kind)
	_burst(here + Vector3.UP * 0.45,color,tier)
	if id in POWER:
		for i in (2 if tier >= 4 else 1):
			_flash(self,here + Vector3.UP * (0.65 + i * 0.52),color,tier,"slash",0.52 - i * 1.04)

func _healing(here: Vector3, tier: int) -> void:
	# Upright emerald crosses rise through the recovery pulse.
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.albedo_color = LIFE
	mat.emission_enabled = true
	mat.emission = LIFE
	mat.emission_energy_multiplier = 1.3
	var cloud := Node3D.new()
	add_child(cloud)
	cloud.global_position = here
	for i in 3 + tier:
		var offset := Vector3.RIGHT.rotated(Vector3.UP,i * 2.4) * 0.84
		offset.y = 0.15 + fmod(i * 0.38,0.94)
		for size in [Vector3(0.32,0.09,0.09),Vector3(0.09,0.32,0.09)]:
			var bar := BoxMesh.new()
			bar.size = size
			bar.material = mat
			var part := _mesh(cloud,bar)
			part.position = offset
			part.rotation.x = -0.75
	var tween := cloud.create_tween().set_parallel()
	tween.tween_property(cloud,"position:y",cloud.position.y + 1.25,0.85)
	tween.tween_property(mat,"albedo_color:a",0.0,0.52).set_delay(0.33)
	tween.chain().tween_callback(cloud.queue_free)

func _burst(point: Vector3, color: Color, tier: int) -> void:
	_sparks(self,color,tier,true,0.32).global_position = point
	var flash := _flare(self,color,2.1 + tier * 0.32)
	flash.global_position = point
	var t := flash.create_tween()
	t.tween_property(flash,"scale",Vector3.ONE * 0.01,0.32)
	t.tween_callback(flash.queue_free)

## A barrier absorbed a blow. Ripple the live shell from the point of contact.
func blocked(tier: int, broken := false) -> void:
	var layer: Dictionary = layers.get("ward",{})
	var color: Color = COLORS[layer.id] if layer else WARD
	if layer and not broken:
		_ripple(layer.bubble,color)
	else:
		_shell(color,tier,1.42 if broken else 1.12)
	if broken:
		_sparks(self,color,tier,true,0.95).global_position = player.global_position + Vector3.UP
		_flash(self,player.global_position + Vector3.UP * 0.09,color,tier,"seal")

func _incoming() -> Vector3:
	if not threat.is_finite():
		return player._pivot.global_basis.z.normalized()
	var side := (threat-player.global_position).slide(Vector3.UP).normalized()
	return side if not side.is_zero_approx() else player._pivot.global_basis.z.normalized()

func _ripple(bubble: MeshInstance3D, _color: Color) -> void:
	var mat: ShaderMaterial = bubble.mesh.material
	mat.set_shader_parameter("struck",_incoming())
	if bubble.has_meta("ripple") and is_instance_valid(bubble.get_meta("ripple")):
		bubble.get_meta("ripple").kill()
	var tween := bubble.create_tween().set_parallel()
	bubble.set_meta("ripple",tween)
	tween.tween_method(func(t: float): mat.set_shader_parameter("shock",t),0.0,1.0,Tuning.barrier_ripple)
	var extent: Vector3 = bubble.get_meta("extent")
	tween.tween_property(bubble,"scale",extent,0.24).from(extent*1.1).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)

## A free-standing shell for a barrier that has just gone: parry or shatter.
func _shell(color: Color, tier: int, growth: float) -> void:
	var bubble := _surface(self,color,tier,"ward")
	bubble.global_position = player.global_position + Vector3.UP
	bubble.scale = Vector3(1.0,1.18,1.0)
	var mat: ShaderMaterial = bubble.mesh.material
	mat.set_shader_parameter("gain",0.6)
	mat.set_shader_parameter("struck",_incoming())
	var life := Tuning.parry_time
	var tween := bubble.create_tween().set_parallel()
	tween.tween_method(func(t: float): mat.set_shader_parameter("shock",t),0.0,1.0,life)
	tween.tween_property(bubble,"scale",Vector3(1.0,1.18,1.0)*growth,life).set_trans(Tween.TRANS_QUART).set_ease(Tween.EASE_OUT)
	tween.tween_property(mat,"shader_parameter/gain",0.0,life*0.75).set_delay(life*0.25)
	tween.chain().tween_callback(bubble.queue_free)

func sync(buffs: Dictionary) -> void:
	for kind in STATUS:
		var tier := 0
		var id := ""
		for key in STATUS[kind]:
			if buffs.has(key) and buffs[key].count > 0 and buffs[key].tier > tier:
				tier = buffs[key].tier
				id = STATUS[kind][key]
		if kind == "veil" and player.defeated:
			tier = 0
		if layers.has(kind):
			var old: Dictionary = layers[kind]
			if old.id == id and old.tier == tier:
				old.node.global_position = player.global_position
				if kind == "guard":
					old.node.global_rotation.y = player._pivot.global_rotation.y
				continue
			if kind == "veil":
				remove_child(old.node)
				player.remove_meta("veiled")
			old.node.queue_free()
			layers.erase(kind)
		if tier == 0:
			continue
		var node := Stealth.new() if kind == "veil" else Node3D.new()
		add_child(node)
		layers[kind] = {"node":node,"id":id,"tier":tier}
		node.global_position = player.global_position
		var color: Color = COLORS[id]
		match kind:
			"veil":
				# The veil saves every material. Take the hit flash off first.
				player.set_meta("veiled",true)
				var feel = get_parent().get("feel")
				if feel:
					feel.settle(player)
				node.apply(player._pivot)
			"ward":
				var bubble := _surface(node,color,tier,"ward")
				bubble.position.y = 1.0
				var extent := Vector3(0.94,1.14,0.94) * (1.0 + tier * 0.035)
				bubble.set_meta("extent",extent)
				layers[kind].bubble = bubble
				bubble.scale = extent * 0.35
				bubble.create_tween().tween_property(bubble,"scale",extent,0.28).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
				var band := _surface(node,color,tier,"runes")
				band.position.y = 1.02
				band.scale = Vector3(1.17,0.42,1.17)
				var aura := _surface(node,color,tier,"seal")
				aura.position.y = 0.1
				aura.mesh.material.set_shader_parameter("gain",0.55)
				aura.scale = Vector3.ONE * 0.4
				aura.create_tween().tween_property(aura,"scale",Vector3.ONE*1.42,0.34).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
				if tier >= 3:
					_sparks(node,color,tier,false,0.86).position.y = 0.4
			"guard":
				# A raised stance: a curved wall of light in front of the shield.
				var wall := _surface(node,color,tier,"guard")
				wall.position.y = 0.95
				wall.scale = Vector3(1.05,0.2,1.05)
				wall.create_tween().tween_property(wall,"scale",Vector3(1.05,1.55,1.05),0.16).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
				node.global_rotation.y = player._pivot.global_rotation.y
			"power":
				var seal := _surface(node,color,tier,"power")
				seal.position.y = 0.08
				seal.mesh.material.set_shader_parameter("gain",0.48)
				seal.scale = Vector3.ONE * (0.92 + tier * 0.07)
				_sparks(node,color,tier,false,0.6).position.y = 0.35
			_:
				var motes := _sparks(node,color,tier,false,0.49)
				motes.position.y = 0.28
				if kind == "speed":
					motes.direction = Vector3.BACK
					motes.initial_velocity_max = 0.45
					motes.lifetime = 0.48
					motes.position.y = 0.14
				var ring := _surface(node,color,tier,"seal")
				ring.position.y = 0.12
				ring.scale = Vector3.ONE * 0.78
	_sync_weapon()

func _sync_weapon() -> void:
	var power: Dictionary = {} if layers.has("veil") else layers.get("power",{})
	var key := "" if power.is_empty() else str(power.id,power.tier)
	if key == enchant_id and (key.is_empty() or weapon == player._weapon):
		return
	if is_instance_valid(enchant):
		enchant.free()
	weapon = player._weapon
	enchant_id = key
	if key.is_empty() or not is_instance_valid(weapon):
		return
	# Reuse the static model geometry. Preserve each original tier material and overlay.
	var edge := ShaderMaterial.new()
	edge.shader = preload("res://shaders/skill_edge.gdshader")
	edge.set_shader_parameter("tint",COLORS[power.id])
	edge.set_shader_parameter("rank",float(power.tier))
	enchant = Node3D.new()
	weapon.add_child(enchant)
	for source: MeshInstance3D in weapon.find_children("*","MeshInstance3D",true,false):
		if source.mesh is PrimitiveMesh or enchant.is_ancestor_of(source) or not source.is_visible_in_tree():
			continue
		var copy := _mesh(enchant,source.mesh)
		copy.global_transform = source.global_transform
		copy.material_override = edge
	var color: Color = COLORS[power.id]
	var tip: float = player._weapon_tip
	for i in 1 + int(power.tier / 2.0):
		Aura._spiral(enchant,color,0.04,tip,i * 2.4)
	for i in 6:
		_mesh(enchant,Aura._mote(color,false,0.42 + power.tier * 0.08,0.8)).position.y = tip * (i + 1) / 6.0
	_sparks(enchant,color,power.tier,false,0.09).position.y = tip

func _bow_impact(id: String, tier: int, hit: Vector3, color: Color, body_radius: float) -> void:
	var camera := get_viewport().get_camera_3d()
	var frame := camera.global_basis if camera else Basis.IDENTITY
	# Keep the seal just outside the target silhouette without disabling depth tests.
	hit += frame.z * (body_radius + 0.14)
	var radius := 0.56 + tier * 0.12
	var great := id == Arrow.GREAT
	var count := 5 + tier if great else 4 + tier
	for i in count:
		var ray := frame * Vector3.RIGHT.rotated(Vector3.BACK,TAU*i/count)
		if great:
			_streak(hit+ray*radius*(1.55 if i%2 else 1.05),hit,color,tier)
		else:
			_streak(hit+ray*radius,hit+ray.rotated(frame.z,0.48)*radius*0.66,color,tier)
	if not great:
		for sign_x in [-1,1]:
			var diagonal: Vector3 = (frame.x*sign_x + frame.y)*radius*0.58
			_streak(hit-diagonal,hit+diagonal,color,tier)
	for i in 1+int(tier/3.0):
		var torus := TorusMesh.new()
		torus.inner_radius = 0.94
		torus.outer_radius = 1.0
		var mat := StandardMaterial3D.new()
		mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		mat.albedo_color = color
		torus.material = mat
		var ring := _mesh(self,torus)
		ring.global_position = hit
		ring.basis = frame * Basis(Vector3.RIGHT,PI*0.5)
		var size := radius*(1.0-i*0.19)
		ring.scale = Vector3.ONE*(0.01 if great else size*1.65)
		var tween := ring.create_tween().set_parallel()
		tween.tween_property(ring,"scale",Vector3.ONE*size,0.32+i*0.08).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
		tween.tween_property(mat,"albedo_color:a",0.0,0.28).set_delay(0.19+i*0.08)
		tween.chain().tween_callback(ring.queue_free)


func arrow_hit(enemy: Node3D) -> void:
	var sparks := _sparks(self,Color("ffe5a0"),1,true,0.06)
	sparks.global_position = Arrow.contact(enemy,player)

func _shield_rings(parent: Node3D, at: Vector3, facing: Basis, color: Color, tier: int, reach: float) -> void:
	for i in 1+int(tier/3.0):
		var ring := _surface(parent,color,tier,"seal")
		ring.global_transform = Transform3D(facing * Basis(Vector3.RIGHT,PI*0.5),at)
		ring.scale = Vector3.ONE*0.04
		var size := reach*(0.66+tier*0.07-i*0.13)
		var tween := ring.create_tween().set_parallel()
		tween.tween_property(ring,"scale",Vector3.ONE*size,0.31).set_delay(i*0.085).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
		tween.tween_property(ring.mesh.material,"shader_parameter/gain",0.0,0.26).set_delay(0.17+i*0.085)
		tween.chain().tween_callback(ring.queue_free)

func _guard_fx(id: String, tier: int, color: Color) -> void:
	var holder: Node3D = player._shield_holder
	var front := holder.global_position - holder.global_basis.z*0.15
	var frame: Basis = player._pivot.global_basis.orthonormalized()
	var here := player.global_position
	if id == "round_bash":
		_shield_rings(holder,front,holder.global_basis,color,tier,0.82)
	elif id == "tower_wall":
		_flash(self,here+Vector3.UP*0.08,color,tier,"seal")
		for i in 3+tier:
			var offset := frame.x*(i/float(2+tier)-0.5)*1.75
			var foot := here + frame.z*0.74 + offset
			_streak(foot,foot+Vector3.UP*(1.25+tier*0.15),color,tier)
	else:
		for i in 1+ceili(tier/2.0):
			var peak := here + frame.z*(0.95-i*0.38) + Vector3.UP*0.11
			for side in [-1,1]:
				_streak(peak-frame.z*0.47+frame.x*side*0.73,peak,color,tier)

func shield_block(id: String,tier: int) -> void:
	if id == "round_bash":
		# CombatFeel supplies the gold crest and the incoming weapon sparks.
		# Leave room for those by keeping only the shell and physical recoil.
		_shell(GOLD,tier,1.3)
		if player.shield_motion.action == id:
			player.shield_motion.recoil = 1.0
		return
	if player.shield_motion.action != id:
		blocked(tier)
		return
	player.shield_motion.recoil = 1.0
	var holder: Node3D = player._shield_holder
	var point := holder.global_position - holder.global_basis.z*0.18
	var color: Color = COLORS[id]
	_shield_rings(self,point,holder.global_basis,color,tier,1.0)
	_burst(point,color,tier)
