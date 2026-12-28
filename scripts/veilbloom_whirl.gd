extends Node3D
## Veilbloom's spin attack. Presentation only: everything is a function of the
## sampled strike clock and of where the animated tentacle tips really are.
const TIPS := 8
## Windup fraction at which the comets leave the tentacles.
const RELEASE := .74
var strike
@onready var settings := get_node("/root/Controls")
var rig: Skeleton3D
var tips: Array[int] = []
var eye: int
var trails: Array[ShaderMaterial] = []
var discs: Array[MeshInstance3D] = []
var sigil := ShaderMaterial.new()
var blossom := ShaderMaterial.new()
var sigil_disc: MeshInstance3D
var blossom_disc: MeshInstance3D
var comet := ShaderMaterial.new()
var comets := MultiMesh.new()
var flares := MultiMesh.new()
var flare_count := 0
var light := OmniLight3D.new()
var points := PackedVector3Array()
var starts := PackedVector3Array()
var pulls := PackedVector3Array()
var thrown := false

func _ready() -> void:
	strike = get_parent()
	rig = strike.actor._model.find_children("*","Skeleton3D",true,false)[0]
	eye = rig.find_bone("Eye")
	for i in TIPS:
		tips.append(rig.find_bone("Tip%d" % i))
	points.resize(TIPS)
	starts.resize(TIPS)
	pulls.resize(TIPS)
	var tone := Color(strike.move[1])
	var edge := Color(strike.move[2])
	strike.ink.shader = preload("res://shaders/lantern_strike.gdshader")
	strike.ink.set_shader_parameter("style",2)
	strike.ink.set_shader_parameter("edge",edge)
	strike.ink.set_shader_parameter("lobes",float(strike.move[5]))
	for i in 2:
		var mat := ShaderMaterial.new()
		mat.shader = preload("res://shaders/veil_whirl.gdshader")
		trails.append(mat)
		discs.append(_disc(mat,1.2,12))
	for mat in [sigil,blossom]:
		mat.shader = preload("res://shaders/veil_bloom.gdshader")
	sigil_disc = _disc(sigil,1.,0)
	blossom_disc = _disc(blossom,1.,0)
	comet.shader = preload("res://shaders/veil_comet.gdshader")
	var ribbon := PlaneMesh.new()
	ribbon.size = Vector2(1,1)
	ribbon.subdivide_width = 22
	ribbon.material = comet
	_batch(comets,ribbon,TIPS)
	for i in TIPS:
		comets.set_instance_transform(i,Transform3D.IDENTITY)
	var glow := QuadMesh.new()
	var star := ShaderMaterial.new()
	star.shader = preload("res://shaders/prismarch_glare.gdshader")
	glow.material = star
	_batch(flares,glow,TIPS+3)
	for mat: ShaderMaterial in trails+[sigil,blossom,comet]:
		mat.set_shader_parameter("tone",tone)
		mat.set_shader_parameter("edge",edge)
	light.light_energy = 0.
	light.omni_range = 5.5
	add_child(light)

func _disc(mat: ShaderMaterial, half: float, cuts: int) -> MeshInstance3D:
	var node := MeshInstance3D.new()
	var plane := PlaneMesh.new()
	plane.size = Vector2.ONE*half*2.
	plane.subdivide_width = cuts
	plane.subdivide_depth = cuts
	node.mesh = plane
	node.material_override = mat
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(node)
	return node

func _batch(batch: MultiMesh, mesh: Mesh, count: int) -> void:
	batch.transform_format = MultiMesh.TRANSFORM_3D
	batch.use_colors = true
	batch.mesh = mesh
	batch.instance_count = count
	batch.visible_instance_count = 0
	batch.custom_aabb = AABB(Vector3(-5,-4,-5),Vector3(10,10,20))
	var node := MultiMeshInstance3D.new()
	node.multimesh = batch
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(node)

func _joint(bone: int, offset := Vector3.ZERO) -> Vector3:
	return to_local(rig.to_global(rig.get_bone_global_pose(bone)*offset))

func _glow(point: Vector3, size: float, hue: Color, power: float) -> void:
	if power < .01 or flare_count >= flares.instance_count:
		return
	flares.set_instance_transform(flare_count,Transform3D(Basis.IDENTITY.scaled(Vector3.ONE*size),point))
	flares.set_instance_color(flare_count,Color(hue,power))
	flare_count += 1

func impact(_nova: bool) -> void:
	pass

## The same curve as shaders/veil_comet.gdshader, for the glow on each head.
func _arc(i: int, f: float, goal: Vector3) -> Vector3:
	var bend := pulls[i]*.35+goal*.65+Vector3.UP*.55
	var a := starts[i].lerp(pulls[i],f)
	var b := pulls[i].lerp(bend,f)
	return a.lerp(b,f).lerp(b.lerp(bend.lerp(goal,f),f),f)

func sample(p: float, r: float, _nova: bool, ground: Vector3) -> void:
	flare_count = 0
	var fade := 1.-smoothstep(.0,.8,r)
	for i in TIPS:
		points[i] = _joint(tips[i],Vector3.DOWN*.3)
	_trails(r)
	var gather := smoothstep(.02,.36,p)*(1.-smoothstep(.40,.52,p))
	var charge := smoothstep(.05,RELEASE,p)
	var flight := clampf((p-RELEASE)/(1.-RELEASE),0.,1.)
	# The caster's flower turns with the tentacles and bursts on release.
	var turn := atan2(points[0].x,points[0].z)
	var burst := clampf(((p-RELEASE)*strike.impact_seconds()+r*strike.recovery)/.62,0.,1.)
	sigil_disc.position = Vector3.UP*.07
	sigil_disc.scale = Vector3.ONE*2.7
	sigil_disc.visible = burst < 1.
	sigil.set_shader_parameter("open",charge)
	sigil.set_shader_parameter("turn",turn)
	sigil.set_shader_parameter("burst",burst)
	sigil.set_shader_parameter("power",.75*smoothstep(0.,.2,p))
	# A second flower opens under the victim when the comets land.
	blossom_disc.visible = strike.landed
	blossom_disc.position = ground+Vector3.UP*.03
	blossom_disc.scale = Vector3.ONE*1.9
	blossom.set_shader_parameter("open",1.)
	blossom.set_shader_parameter("turn",r*1.4)
	blossom.set_shader_parameter("burst",maxf(.002,r))
	blossom.set_shader_parameter("power",0.)
	blossom.set_shader_parameter("shock",.4)
	_comets(p,r,flight)
	var pupil := _joint(eye,Vector3(0,0,.36))
	_glow(pupil,.7+1.5*gather,strike.primary,(.25+.6*gather)*smoothstep(0.,.2,p)*fade)
	if strike.landed:
		_glow(strike.dest,2.6+1.4*r,strike.primary,.6*pow(1.-r,2.6))
		_petals(r)
	if settings.options.particles:
		_pollen(p,r,gather)
	flares.visible_instance_count = flare_count
	var core := Vector3.UP*1.6
	light.light_color = strike.primary
	light.position = strike.dest+Vector3.UP*.6 if strike.landed else core.lerp(strike.dest+Vector3.UP*.6,flight*flight)
	light.light_energy = 2.2*pow(1.-r,2.) if strike.landed else 1.7*charge

## Even and odd tentacles differ in length, so each set has its own disc.
func _trails(r: float) -> void:
	for band in 2:
		var center := Vector3.ZERO
		for i in range(band,TIPS,2):
			center += points[i]*.25
		var radius := 0.
		for i in range(band,TIPS,2):
			radius += Vector2(points[i].x-center.x,points[i].z-center.z).length()*.25
		var tip := points[band]-center
		var heat := smoothstep(.72,1.05,radius)*(1.-smoothstep(.05,.42,r))
		discs[band].visible = heat > .01
		discs[band].position = center
		discs[band].scale = Vector3(radius,1.,radius)
		trails[band].set_shader_parameter("lead",atan2(tip.x,tip.z))
		trails[band].set_shader_parameter("heat",heat)

func _comets(p: float, r: float, flight: float) -> void:
	if p < RELEASE:
		thrown = false
	elif not thrown:
		# Leave along the turn, swing wide, then close in on the victim.
		thrown = true
		for i in TIPS:
			starts[i] = points[i]
			var out := Vector3(points[i].x,0,points[i].z).normalized()
			pulls[i] = points[i]+out*.75+Vector3.UP.cross(out)*1.5+Vector3.UP*(.25+.3*(i%3))
	var charge := smoothstep(.45,RELEASE,p)
	var cool := smoothstep(0.,.3,r)
	comets.visible_instance_count = TIPS if thrown and cool < 1. else 0
	if thrown:
		comet.set_shader_parameter("starts",starts)
		comet.set_shader_parameter("pulls",pulls)
		comet.set_shader_parameter("goal",strike.dest)
		comet.set_shader_parameter("flight",flight)
		comet.set_shader_parameter("cool",cool)
	for i in TIPS:
		var hue: Color = strike.accent if i%2 else strike.primary
		if not thrown:
			_glow(points[i],.25+.75*charge,hue,charge*.9)
		elif not strike.landed:
			var late := .028*i
			var f := clampf((flight-late)/(1.-late),0.,1.)
			_glow(_arc(i,f*f*(1.6-.6*f),strike.dest),.95,hue,.9)

## Petals of light open around the victim and fold back as they fade.
func _petals(r: float) -> void:
	var grow := 1.-pow(1.-r,3.)
	var fade := pow(1.-r,1.3)
	for i in 12:
		var a := i*TAU/12.+.5*r
		var inner := i%2 == 0
		var out: Vector3 = strike._rad(a)*(.35+(.8 if inner else .5)*grow)
		var root: Vector3 = strike.dest+Vector3.DOWN*.25+out*.3
		var tip: Vector3 = strike.dest+out+Vector3.UP*((.15 if inner else .75)*grow-.7*r*r)
		strike._line(root,tip,.10*fade,strike.primary if inner else strike.accent)

## Pollen is drawn in while he coils, climbs with the spin and is thrown clear.
func _pollen(p: float, r: float, gather: float) -> void:
	var spin := smoothstep(.40,.62,p)
	var fling := smoothstep(RELEASE-.06,1.,p)
	for i in 44:
		var seed := fposmod(sin(i*12.9898)*4375.85,1.)
		var a := i*2.39996+p*(3.+2.*seed)+spin*7.
		var draw := fposmod(p*2.6+seed,1.)
		var radius := lerpf(2.3-1.6*draw,.62+.55*seed,spin)+(1.3+1.1*seed)*fling+.7*r
		var height := lerpf(.3+1.3*draw*seed,.25+2.5*fposmod(seed+p*1.8,1.),spin)
		var power := maxf(gather*sin(draw*PI),spin)*(1.-smoothstep(.1,.75,fling+r))
		if power < .02:
			continue
		var mote: Vector3 = strike._rad(-a)*radius+Vector3.UP*height
		var along: Vector3 = strike._rad(-a-PI*.5)*(.07+.17*spin)+Vector3.UP*.05
		strike._line(mote,mote+along,.052*power*(.7+.6*seed),strike.accent if i%3 == 0 else strike.primary)
