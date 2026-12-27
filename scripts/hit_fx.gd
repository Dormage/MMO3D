extends MultiMeshInstance3D
## Every spark, droplet, slash and ground mark of every fight in one draw call.
## A ring buffer of quads: the shader moves them, so a busy frame costs nothing
## here and the oldest pieces make room for new ones.
const Tuning := preload("res://scripts/combat_tuning.gd")
enum Kind { SPARK, DROP, STAR, SLASH, GOUGE, CRACK, SCORCH, COMET, WAVE, METAL, SHIELD }
const Aura := preload("res://scripts/weapon_aura.gd")
# Primordial blades carry violet and electric blue filaments over a red hilt.
const VIOLET := Color("943dff")
const BLUE := Color("167aff")
const CAPACITY := 768
var clock := 0.
var used := 0
var last_death := 0.
var ink := ShaderMaterial.new()

func _ready() -> void:
	top_level = true
	global_transform = Transform3D.IDENTITY
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	ink.shader = preload("res://shaders/hit_fx.gdshader")
	ink.render_priority = 3
	material_override = ink
	var quad := QuadMesh.new()
	quad.size = Vector2(2,2)
	multimesh = MultiMesh.new()
	multimesh.mesh = quad
	multimesh.transform_format = MultiMesh.TRANSFORM_3D
	multimesh.use_colors = true
	multimesh.instance_count = CAPACITY
	multimesh.custom_aabb = AABB(Vector3.ONE*-4000.,Vector3.ONE*8000.)
	for i in CAPACITY:
		multimesh.set_instance_transform(i,Transform3D(Basis(Vector3.RIGHT,Vector3(-99,.01,0),Vector3.ZERO),Vector3.ZERO))
	hide()

func _process(delta: float) -> void:
	if not visible:
		return
	clock += delta
	if clock >= last_death:
		hide()
		# Nothing is alive. Restart the clock so it never loses precision.
		clock = 0.
		ink.set_shader_parameter("clock",clock)
		last_death = 0.
		for i in mini(used,CAPACITY):
			multimesh.set_instance_transform(i,Transform3D(Basis(Vector3.RIGHT,Vector3(-99,.01,0),Vector3.ZERO),Vector3.ZERO))
		used = 0
		return
	ink.set_shader_parameter("clock",clock)

func piece(kind: Kind, at: Vector3, motion: Vector3, life: float, size: float, color: Color, spare := Vector2(.05,0)) -> void:
	var seed_color := Color(color,randf())
	var index := used%CAPACITY
	multimesh.set_instance_transform(index,Transform3D(Basis(motion,Vector3(clock,life,size),Vector3(kind,spare.x,spare.y)),at))
	multimesh.set_instance_color(index,seed_color)
	used += 1
	last_death = maxf(last_death,clock+life)
	show()

## `direction` points away from the attacker. `shape` is slash, thrust, blunt or magic.
func burst(at: Vector3, direction: Vector3, shape: String, color: Color, ichor: Color, kind: String, scale_up := 1., detail := 1., tier := 0, armor := false) -> void:
	var side := direction.cross(Vector3.UP).normalized()
	if side.is_zero_approx():
		side = Vector3.RIGHT
	var big: float = {"tick":.35,"basic":.8,"skill":1.15,"crit":1.5}[kind]*scale_up
	if kind != "tick":
		piece(Kind.STAR,at,direction,.13 if kind=="basic" else .19,.62*big*(1.35 if shape in ["blunt","magic"] else 1.),color,Vector2(.5,0))
		if shape == "slash":
			# The cut crosses the line of attack, tilted a little each time.
			var cut := side.rotated(Vector3.UP,randf_range(-.45,.45))*(1. if used%2 else -1.)
			piece(Kind.SLASH,at+direction*.12,cut,.17 if kind=="basic" else .24,1.02*big,color,Vector2(.55,0))
			if kind == "crit":
				piece(Kind.SLASH,at+direction*.12,cut.rotated(Vector3.UP,1.25),.27,1.02*big,color,Vector2(.6,0))
		elif shape == "thrust":
			piece(Kind.SLASH,at+direction*.35,direction,.17,.95*big,color,Vector2(.55,0))
	if Controls.options.particles:
		if armor:
			_ricochet(at,direction,color,tier,big,kind,detail)
			return # No droplets or flesh impact behind the armor.
		if tier >= 2:
			_weapon_burst(at,direction,side,tier,big,kind,detail,scale_up)
		else:
			var spread := {"slash":.62,"thrust":.28,"blunt":1.25,"magic":1.5}[shape] as float
			for i in ceili(Tuning.sparks[kind]*detail):
				var ray := direction.rotated(Vector3.UP,randfn(0.,spread*.6))
				ray = (ray+Vector3.UP*randf_range(.05,.75)).normalized()
				piece(Kind.SPARK,at,ray*randf_range(5.5,13.)*(.75+.25*big),randf_range(.16,.34),randf_range(.022,.042)*(.8+.3*big),color,Vector2(.034,0))
		for i in floori(Tuning.drops[kind]*detail):
			var ray := direction.rotated(Vector3.UP,randfn(0.,.38))
			ray = (ray+Vector3.UP*randf_range(.25,.95)).normalized()
			piece(Kind.DROP,at,ray*randf_range(2.6,6.4),randf_range(.34,.56),randf_range(.03,.075)*(.8+.25*big),ichor,Vector2(.012,0))

static func weapon_color(tier: int) -> Color:
	return VIOLET if tier == 6 else Aura.COLORS[tier-1]


# Hot filings glance off the plate in two fans, biased back at the attacker.
# The shorter white cores cool first, leaving the enchantment in the tails.
func _ricochet(at: Vector3, direction: Vector3, color: Color, tier: int, big: float, kind: String, detail: float) -> void:
	var side := direction.cross(Vector3.UP)
	var size := (.88+.07*tier)*sqrt(big)
	var count := maxi(4,ceili((Tuning.sparks[kind]+2*tier)*detail))
	if tier >= 4:
		piece(Kind.WAVE,at,direction,.23+.02*tier,size*1.14,color,Vector2(.6,tier))
	for i in count:
		var tangent := side if i%2 else -side
		var ray := tangent*randf_range(.35,1.)-direction*randf_range(-.24,1.1)+Vector3.UP*randf_range(-.42,.78)
		var hue := BLUE if tier==6 and i%4 in [1,2] else color
		var speed := randf_range(8.,16.)*size
		piece(Kind.METAL,at,ray.normalized()*speed,randf_range(.18,.31)+tier*.016,randf_range(.046,.085)*size,hue,Vector2(.58,tier))
		if tier >= 5 and i%4 == 0:
			piece(Kind.COMET,at,ray.normalized()*speed*.62,.44,.145*size,hue,Vector2(.58,tier))


func shield(at: Vector3, direction: Vector3, color: Color, tier: int, parry: bool, broken: bool, weapon_tier: int, detail: float) -> void:
	var size := .69+.035*tier
	# Keep a legible guard cue even when flying particles are turned off.
	piece(Kind.SHIELD,at,direction,.44 if broken else .34,size,color,Vector2(.85,-1 if broken else (1 if parry else 0)))
	if Controls.options.particles:
		var hue := weapon_color(weapon_tier) if weapon_tier else color
		_ricochet(at,direction,hue,weapon_tier,1.18 if parry or broken else .94,"skill",detail)


# Replace the default sparks within the same draw call. Fan out from the
# contact point, then let drag slow the fragments into lingering glints.
func _weapon_burst(at: Vector3, direction: Vector3, side: Vector3, tier: int, big: float, kind: String, detail: float, scale_up: float) -> void:
	var color := weapon_color(tier)
	var power := (tier-2)*.25
	var size := (.93+.37*power)*sqrt(big)
	var count := ceili((Tuning.sparks[kind]+(tier-2)*3)*detail)
	# Pull the screen-facing layer forward on large bosses without moving
	# the contact across the silhouette.
	var lift := .45+(scale_up-1.)*2.5
	if tier >= 4:
		piece(Kind.WAVE,at,direction,.26+.12*power,size*1.25,color,Vector2(lift,tier))
	var angle := randf()*TAU
	for i in count:
		var theta := angle+TAU*(i+randf_range(-.28,.28))/count
		var ray := side*cos(theta)+direction*(sin(theta)+.25)+Vector3.UP*randf_range(.04,.85)
		var speed := randf_range(7.,12.5)*size
		var hue := BLUE if tier==6 and i%2 else color
		var life := randf_range(.26,.41)+.18*power
		piece(Kind.COMET,at,ray.normalized()*speed,life,randf_range(.13,.18)*size,hue,Vector2(lift,tier))


func mark(feet: Vector3, normal: Vector3, direction: Vector3, shape: String, color: Color, size: float) -> void:
	var kind: Kind = {"slash":Kind.GOUGE,"thrust":Kind.GOUGE,"blunt":Kind.CRACK,"magic":Kind.SCORCH}[shape]
	var along := direction.rotated(Vector3.UP,PI*.5+randf_range(-.4,.4)) if shape=="slash" else direction
	piece(kind,feet,along,Tuning.ground_mark_time,size,color,Vector2(normal.x,normal.z))
