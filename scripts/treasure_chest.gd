extends Node3D
## Looks and opening of one tiered treasure chest.
##
## A chest is an ordinary population actor. The server says when it opens (the
## `chest_open` state) and when it leaves (its death event); this node owns the tier dressing, the lid clip and the light.
## Everything after the click is a function of `age`, so a late snapshot joins
## the opening part way through and tests can sample any moment.

signal gone

const Aura := preload("res://scripts/weapon_aura.gd")
## Seconds from the click to the lid bursting open. tools/build_chests.py bakes
## the same marks into the Open clips.
const BURST := [.5,.6,.75,.9,1.05,1.35]
## Time an open chest stays on offline maps before it folds away. Online, the
## server decides.
const REST := 9.0
## Shortest view of an open chest, for loot taken faster than the lid opens.
const GLANCE := .9
const FOLD := .5
## Reach from the chest's edge, matching REACH in the chest handlers on the server.
const REACH := 1.4
const GROUP := "treasure_chests"
# Mouth of the open body: width, depth, height. Same table as the build script.
const SIZE := [Vector3(1.0,.44,.66),Vector3(1.06,.48,.7),Vector3(1.14,.52,.74),Vector3(1.22,.55,.78),Vector3(1.3,.58,.84),Vector3(1.44,.64,.94)]
const GOLD := Color("ffcf6a")

var tier := 1
var tint: Color
var opening := false
var age := 0.0
# Seconds after the burst when the chest folds away.
var leave_at := INF
var actor: Node3D
var model: Node3D
var clips: AnimationPlayer
var sheen: ShaderMaterial
var sigil: ShaderMaterial
var glows: Array[StandardMaterial3D] = []
var embers: Array[float] = []
var fx: Node3D
var well: ShaderMaterial
var shafts: Array[ShaderMaterial] = []
var rays: ShaderMaterial
var waves: Array[ShaderMaterial] = []
var strands: Array[MeshInstance3D] = []
var lamp: OmniLight3D
var sparks: Array[CPUParticles3D] = []
var burst_done := false


static func tier_of(species: String) -> int:
	return int(species.trim_prefix("chest_t")) if species.begins_with("chest_t") else 0


func setup(owner_actor: Node3D, visual: Node3D, animation: AnimationPlayer) -> void:
	actor = owner_actor
	model = visual
	clips = animation
	tier = clampi(tier_of(actor.species),1,6)
	tint = Aura.COLORS[tier-1]
	add_to_group(GROUP)
	for clip in ["Idle","Opened"]:
		clips.get_animation(clip).loop_mode = Animation.LOOP_LINEAR
	clips.get_animation("Open").loop_mode = Animation.LOOP_NONE
	_dress()


func _shader(path: String) -> ShaderMaterial:
	var material := ShaderMaterial.new()
	material.shader = load(path)
	material.set_shader_parameter("tint",tint)
	return material


func _layer(parent: Node3D, mesh: Mesh, material: Material) -> MeshInstance3D:
	var node := MeshInstance3D.new()
	node.mesh = mesh
	node.material_override = material
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(node)
	return node


# The weapon recipe, tier by tier: a sheen from 2, halo from 3, embers from 4,
# winding light from 5. Tier 1 is bare wood and iron.
func _dress() -> void:
	var body: MeshInstance3D = model.find_children("*","MeshInstance3D",true,false)[0]
	for i in body.mesh.get_surface_count():
		var material: StandardMaterial3D = body.mesh.surface_get_material(i).duplicate()
		# Runtime GLB loading drops this flag on the first surface.
		material.vertex_color_use_as_albedo = true
		body.set_surface_override_material(i,material)
		if material.emission_enabled:
			glows.append(material)
			embers.append(material.emission_energy_multiplier)
	if tier == 1:
		return
	sheen = _shader("res://shaders/chest_sheen.gdshader")
	sheen.set_shader_parameter("tier",float(tier))
	body.material_overlay = sheen
	if tier < 3:
		return
	sigil = _shader("res://shaders/chest_sigil.gdshader")
	sigil.set_shader_parameter("rank",float(tier))
	sigil.set_shader_parameter("strength",[.42,.5,.62,.8][tier-3])
	var pool := PlaneMesh.new()
	pool.size = Vector2.ONE*[2.4,2.9,3.5,4.2][tier-3]
	# High enough to clear paving stones and uneven ground.
	_layer(model,pool,sigil).position.y = .11
	var size: Vector3 = SIZE[tier-1]
	var points := PackedVector3Array()
	for x in [-.5,-.17,.17,.5]:
		for y in [.1,.6,1.15]:
			for z in [-.5,.5]:
				points.append(Vector3(size.x*x,size.y*y,size.z*z))
	var halo := MultiMeshInstance3D.new()
	halo.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var cloud := MultiMesh.new()
	cloud.transform_format = MultiMesh.TRANSFORM_3D
	cloud.mesh = Aura._mote(tint,false,.62+tier*.09,.03*(tier-1.5))
	cloud.instance_count = points.size()
	for i in points.size():
		cloud.set_instance_transform(i,Transform3D(Basis.IDENTITY,points[i]))
	halo.multimesh = cloud
	model.add_child(halo)
	if tier >= 4:
		Aura._embers(model,points,tint,tier)
	for i in tier-4:
		_strand(model,1.02+.04*tier,.02,size.y*2.,PI*i)


func _strand(parent: Node3D, radius: float, start: float, span: float, phase: float) -> MeshInstance3D:
	var strip := PlaneMesh.new()
	strip.subdivide_depth = 72
	var material := _shader("res://shaders/weapon_spiral.gdshader")
	for field in [["span",span],["start",start],["phase",phase],["radius",radius]]:
		material.set_shader_parameter(field[0],field[1])
	var node := _layer(parent,strip,material)
	node.custom_aabb = AABB(Vector3(-radius,start,-radius),Vector3(radius*2,span,radius*2))
	return node


## Begin at `from` seconds, so a delayed client does not replay the start.
func open(from := 0.0) -> void:
	if opening:
		return
	opening = true
	burst_done = false
	age = maxf(0.,from)
	leave_at = INF
	_build_burst()
	_cue("ui/menu_open",-4.)
	sample(age)


## Fold away `after` seconds past the burst, or now if that has passed.
func leave(after := GLANCE) -> void:
	leave_at = maxf(after,age-burst_at())


## Put the chest back together for the next spawn (offline maps reuse actors).
func reset() -> void:
	opening = false
	tossed = 0
	age = 0.
	if fx:
		fx.queue_free()
		fx = null
	shafts.clear()
	waves.clear()
	strands.clear()
	sparks.clear()
	model.scale = Vector3.ONE*actor.model_scale
	for i in glows.size():
		glows[i].emission_energy_multiplier = embers[i]
	if sheen:
		sheen.set_shader_parameter("charge",0.)
	clips.speed_scale = 1.
	clips.play("Idle")


func burst_at() -> float:
	return BURST[tier-1]


func _process(delta: float) -> void:
	if not opening:
		return
	age += delta
	sample(age)
	if age >= burst_at()+leave_at+FOLD:
		opening = false
		gone.emit()


func _build_burst() -> void:
	var size: Vector3 = SIZE[tier-1]
	var power := (tier-1)/5.
	fx = Node3D.new()
	fx.scale = Vector3.ONE*actor.model_scale
	add_child(fx)
	well = _shader("res://shaders/chest_well.gdshader")
	well.set_shader_parameter("rank",float(tier))
	if tier == 1:
		well.set_shader_parameter("tint",GOLD)
	var mouth := PlaneMesh.new()
	mouth.size = Vector2(size.x-.12,size.z-.12)
	_layer(fx,mouth,well).position.y = size.y*.86
	# Outer shaft, plus a tight bright core on the upper tiers.
	for i in (2 if tier >= 4 else 1):
		var cone := CylinderMesh.new()
		cone.cap_top = false
		cone.cap_bottom = false
		cone.radial_segments = 28
		cone.height = [.95,1.5,2.4,3.4,4.8,6.6][tier-1]*(1. if i == 0 else .8)
		cone.bottom_radius = size.z*(.44 if i == 0 else .2)
		cone.top_radius = cone.bottom_radius*(1.55+power*.5 if i == 0 else 1.1)
		var shaft := _shader("res://shaders/chest_light.gdshader")
		shaft.set_shader_parameter("twist",power*(1. if i == 0 else -2.))
		if tier == 1:
			shaft.set_shader_parameter("tint",GOLD)
		elif i == 1:
			shaft.set_shader_parameter("tint",tint.lerp(GOLD,.6))
		var node := _layer(fx,cone,shaft)
		node.position.y = size.y*.85+cone.height*.5
		node.scale = Vector3(1.25,1,1)
		shafts.append(shaft)
	rays = _shader("res://shaders/chest_rays.gdshader")
	rays.set_shader_parameter("tint",GOLD if tier == 1 else tint.lerp(GOLD,.25))
	rays.set_shader_parameter("count",5.+tier)
	var quad := QuadMesh.new()
	quad.size = Vector2.ONE*[1.3,2.2,3.,3.9,5.2,6.6][tier-1]
	var flare := _layer(fx,quad,rays)
	flare.position.y = size.y+.25
	flare.custom_aabb = AABB(Vector3.ONE*-3.4,Vector3.ONE*6.8)
	for i in ([0,1,1,2,2,3][tier-1]):
		var wave := _shader("res://shaders/chest_sigil.gdshader")
		wave.set_shader_parameter("strength",0.)
		wave.set_shader_parameter("rank",3.)
		var disc := PlaneMesh.new()
		disc.size = Vector2.ONE*(2.6+tier*.95)
		_layer(fx,disc,wave).position.y = .125+i*.006
		waves.append(wave)
	for i in maxi(0,tier-3):
		# Ribbons climb the shaft, continuing the coil that circles the chest.
		strands.append(_strand(fx,.42+.12*i,size.y*.8,[1.8,2.3,2.9][tier-4],TAU*i/(tier-3)))
	if tier > 1:
		lamp = OmniLight3D.new()
		lamp.light_color = tint.lerp(GOLD,.3)
		lamp.omni_range = 2.5+tier*.9
		lamp.light_energy = 0.
		lamp.position.y = size.y+.5
		fx.add_child(lamp)
	# Tier-coloured sparks, and coin-gold ones: every chest pays something.
	sparks.append(_fountain([6,14,24,36,50,72][tier-1],tint,1.9+tier*.42,.13+tier*.014))
	sparks.append(_fountain([8,10,14,20,28,40][tier-1],GOLD,2.2+tier*.3,.11+tier*.01))


func _fountain(amount: int, color: Color, speed: float, grain: float) -> CPUParticles3D:
	var size: Vector3 = SIZE[tier-1]
	var spray := CPUParticles3D.new()
	spray.emitting = false
	spray.one_shot = true
	spray.explosiveness = .86
	spray.amount = amount
	spray.lifetime = 1.1+tier*.13
	spray.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	spray.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	spray.emission_box_extents = Vector3(size.x*.36,.05,size.z*.3)
	spray.position.y = size.y*.95
	spray.direction = Vector3.UP
	spray.spread = 36.
	spray.gravity = Vector3.DOWN*3.6
	spray.initial_velocity_min = speed*.45
	spray.initial_velocity_max = speed
	spray.scale_amount_min = .5
	spray.scale_amount_max = 1.25
	var fade := Gradient.new()
	fade.colors = PackedColorArray([Color.WHITE,Color.WHITE,Color.TRANSPARENT])
	fade.offsets = PackedFloat32Array([0.,.55,1.])
	spray.color_ramp = fade
	spray.mesh = Aura._mote(color,true,grain,1.)
	spray.add_to_group("particle_emitters")
	fx.add_child(spray)
	return spray


## Pose the whole opening at `time` seconds after the click.
func sample(time: float) -> void:
	var clip := "Open"
	var at := time
	var length := clips.get_animation("Open").length
	if time >= length:
		clip = "Opened"
		at = fmod(time-length,clips.get_animation("Opened").length)
	if clips.current_animation != clip:
		clips.play(clip,0.)
		clips.speed_scale = 0.
	clips.seek(at,true)
	var after := time-burst_at()
	var power := (tier-1)/5.
	var charge := pow(clampf(time/burst_at(),0.,1.),2.2) if after < 0. else exp(-after*2.6)
	var leaving := smoothstep(leave_at,leave_at+FOLD,after) if leave_at < INF else 0.
	# Settle to a resting glow instead of cutting off, then fold with the chest.
	var flash := smoothstep(-.03,.07,after)*exp(-maxf(0.,after)*2.4)
	var steady := smoothstep(.0,.35,after)*lerpf(1.,.34,smoothstep(1.3,3.6,after))*(1.-leaving)
	for i in glows.size():
		glows[i].emission_energy_multiplier = embers[i]*(1.+charge*(1.+power*.6))
	if sheen:
		sheen.set_shader_parameter("charge",charge)
	if sigil:
		sigil.set_shader_parameter("fade",(1.+charge*.8)*(1.-leaving))
	if not fx:
		return
	# Light leaks through the gap while the lid still holds.
	well.set_shader_parameter("open",maxf(charge*.8 if after < 0. else 0.,smoothstep(-.05,.08,after))*(1.-leaving))
	for i in shafts.size():
		shafts[i].set_shader_parameter("rise",clampf(after/(.32+.16*power),0.,1.)*1.45)
		shafts[i].set_shader_parameter("power",(flash*(1.2-.35*power)+steady*(.75+.35*power))*(1. if i == 0 else 1.25))
	rays.set_shader_parameter("power",(flash*(.7+.15*power)+steady*.14*power) if after > -.03 else charge*.16)
	for i in waves.size():
		waves[i].set_shader_parameter("wave",clampf((after-i*.16)/(.75+.05*tier),0.,1.) if after > i*.16 else 0.)
	for strand in strands:
		strand.visible = after > 0. and steady > .02
		strand.scale = Vector3(1.,clampf(after/.5,.01,1.),1.)*Vector3(1.+.5*flash,1.,1.+.5*flash)
	if lamp:
		lamp.light_energy = (charge*.5 if after < 0. else flash*(1.1+1.1*power)+steady*(.5+.5*power))
	if after >= 0. and not burst_done:
		burst_done = true
		# Joining long after the burst must not fire it again.
		if after < .5:
			for spray in sparks:
				spray.restart()
			_cue("ui/bell00",-2.)
			if tier >= 4:
				_cue("combat/player_buff",-5.)
			var game := get_tree().current_scene
			if tier >= 5 and game and game.has_method("landing_tremor"):
				game.landing_tremor(global_position,.25+.3*(tier-5))
	var fold := 1.-pow(leaving,2.)
	model.scale = Vector3.ONE*actor.model_scale*maxf(.001,fold)


func _cue(key: String, trim: float) -> void:
	var audio := get_node_or_null("/root/GameAudio")
	var hero: Node3D = audio.hero if audio and is_instance_valid(audio.hero) else null
	if hero and hero.is_inside_tree() and hero.global_position.distance_to(global_position) < 18.:
		audio.cue(key,trim)


# ---- loot presentation

## Loot shares the chest's position. Keep a marker hidden until the lid is up,
## then toss it to a clear spot in front. Reach is still measured on the server
## from the chest itself, so the landing spots stay well inside that radius.
static func present(marker: Node3D) -> void:
	var chest: Node3D
	for other: Node3D in marker.get_tree().get_nodes_in_group(GROUP):
		if other.global_position.distance_to(marker.global_position) < .7 and other.age < other.burst_at()+1.5:
			chest = other
	if chest:
		chest._toss(marker)


var tossed := 0

func _toss(marker: Node3D) -> void:
	marker.hide()
	marker.collision_layer = 0
	var slot := tossed
	tossed += 1
	# The ground update can overtake the buffered death frame. Never hold loot
	# back for a chest that did not open after all.
	var waited := 0.
	while is_inside_tree() and is_instance_valid(marker) and (not opening or age < burst_at()+.12+slot*.09):
		waited += get_process_delta_time()
		if waited > 4. or (not opening and waited > 1.2):
			break
		await get_tree().process_frame
	if not is_instance_valid(marker) or not marker.is_inside_tree():
		return
	marker.show()
	marker.collision_layer = 1 << 19
	if not is_inside_tree() or not opening:
		return
	var from: Vector3 = global_position+Vector3.UP*SIZE[tier-1].y*actor.model_scale
	# Alternate left and right of the middle: 0, +1, -1, +2, -2...
	var side := ceili(slot*.5)*(1 if slot%2 else -1)
	var away := Vector3(sin(actor.rotation.y+side*.52),0,cos(actor.rotation.y+side*.52))*1.45
	var land := global_position+away
	var ray := PhysicsRayQueryParameters3D.create(land+Vector3.UP*1.2,land+Vector3.DOWN*1.2,3)
	var hit := get_world_3d().direct_space_state.intersect_ray(ray)
	if hit.is_empty() or hit.normal.y < .6 or absf(hit.position.y-global_position.y) > .6:
		land = global_position+away*.6
	else:
		land = hit.position
	var flight := marker.create_tween()
	flight.tween_method(func(p: float) -> void:
		marker.global_position = from.lerp(land,p)+Vector3.UP*sin(p*PI)*(.9+.12*tier)
		marker.scale = Vector3.ONE*lerpf(.25,1.,minf(1.,p*1.6)),0.,1.,.62).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_SINE)
