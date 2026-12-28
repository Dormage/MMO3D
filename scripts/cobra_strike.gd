extends "res://scripts/energy_fx.gd"
## Opal Cobra's two attacks. Normal: she leans back and springs forward to bite.
## Skill: light climbs from the tip of her tail to her head while her hood rattles,
## then she leaps, and the bite lets lightning loose over the ground.
## Presentation only: the damage lands once, on the damage tick.
const BITE := 2.2 # From her base to the fangs at full stretch.
const FANGS := Vector3(0,-.38,.93) # From the head joint.
const CLIMB := [.04,.70] # Windup fractions in which the light climbs.
const BODY := ["Coil3","Coil2","Coil1","Coil0","Neck","Neck1","Neck2","Head"]
const FLOW := [.07,.18,.32,.46,.57,.71,.84,.95] # Where those joints sit along the body.
var bones: Array[int] = []
var hoods: Array[int] = []
var glowing: MeshInstance3D
var charge_ink := ShaderMaterial.new()
var storm := preload("res://scripts/cobra_discharge.gd").new()
var rattled := -1.

func _ready() -> void:
	prepare(16,14)
	prepare_energy(4)
	ball.hide()
	halo.hide()
	hues = ["12e6c0","b06bff","5cf0ff"]
	for name in BODY:
		bones.append(rig.find_bone(name))
	for side in ["Hood-1","Hood1"]:
		hoods.append(rig.find_bone(side))
	# A second skin over her own, lit only while she charges.
	charge_ink.shader = preload("res://shaders/body_charge.gdshader")
	charge_ink.set_shader_parameter("tone",Color(strike.move[1]))
	charge_ink.set_shader_parameter("edge",Color(strike.move[2]))
	var skin: MeshInstance3D = rig.find_children("*","MeshInstance3D",true,false)[0]
	glowing = MeshInstance3D.new()
	glowing.mesh = skin.mesh
	glowing.skin = skin.skin
	glowing.material_override = charge_ink
	glowing.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	glowing.transform = skin.transform
	skin.get_parent().add_child(glowing)
	glowing.skeleton = glowing.get_path_to(rig)
	glowing.hide()
	# Beside the strike, not in it: the lightning outlives the bite.
	storm.setup(strike.actor)
	storm.paint(Color(strike.move[1]),Color(strike.move[2]))
	strike.actor.add_child(storm)

func impact(_nova: bool) -> void:
	if strike.role == "charge":
		storm.go(strike.to_global(Vector3(0,strike.height,strike.length_m)),strike.rotation.y)

func rest() -> void:
	super()
	glowing.hide()

func sample(p: float, r: float, _nova: bool, ground: Vector3) -> void:
	clear()
	ball.hide()
	halo.hide()
	var s := _since(r)
	var charge: bool = strike.role == "charge"
	var leap := smoothstep(.76 if charge else .62,1.,p)
	var back := -.45*smoothstep(0.,.5,p)
	var reach := clampf(strike.length_m-BITE,-1.1,.7)
	_place(lerpf(back+minf(reach,0.),reach,leap*leap)*(1.-smoothstep(.2,.8,s)))
	glowing.visible = charge and p > CLIMB[0] and s < .3
	if charge:
		_power_up(p,s)
	_fly(p,s,charge)
	if strike.landed:
		_bite(s,charge,ground)
	show_energy()

func _spot(along: float) -> Vector3:
	for i in range(1,FLOW.size()):
		if along <= FLOW[i]:
			return _joint(bones[i-1]).lerp(_joint(bones[i]),clampf((along-FLOW[i-1])/(FLOW[i]-FLOW[i-1]),0.,1.))
	return _joint(bones[-1])

func _power_up(p: float, s: float) -> void:
	var time: float = p*strike.impact_seconds()+s
	var climb := clampf((p-CLIMB[0])/(CLIMB[1]-CLIMB[0]),0.,1.)
	var held := 1.-smoothstep(0.,.28,s)
	charge_ink.set_shader_parameter("front",1.12*climb)
	charge_ink.set_shader_parameter("power",held*(.75+.5*smoothstep(.6,.75,p)))
	charge_ink.set_shader_parameter("clock",time)
	if rattled != strike.start and p > .05 and not strike.landed:
		rattled = strike.start
		preload("res://scripts/monster_attack_audio.gd").contact(strike.actor,"opal_cobra_rattle")
	if strike.landed:
		return
	var at := _spot(climb)
	_glow(at,1.3+.8*climb,strike.primary,.85*smoothstep(0.,.1,climb))
	_glow(at,.7,Color("d8fff4"),.6*smoothstep(0.,.1,climb))
	light.light_color = strike.primary
	light.position = at+Vector3.UP*.2
	light.light_energy = .3+.5*climb
	# Currents crawl over the part that is already lit.
	var beat := floorf(time*20.)
	for i in 9:
		var from := climb*_chance(i,beat*.37)
		var to := minf(climb,from+.12+.12*_chance(i,beat*.71))
		var side := Vector3(_chance(i,beat*.13)-.5,.35+.4*_chance(i,beat*.29),_chance(i,beat*.53)-.5).normalized()
		_arc(_spot(from)+side*.28,_spot(to)+side*.28,side*.22,.035,Color(hues[i%3]),.9*climb,i+beat)
	# Short strokes beside the hood make its rattle readable.
	var rattle := smoothstep(.05,.55,p)*(1.-smoothstep(.76,.85,p))
	for side in 2:
		var d := side*2.-1.
		for i in 4:
			var jump := .05*sin(time*TAU*20.+i)
			var edge := _point(hoods[side],Vector3(d*(.95+.10*(i%2)+jump),-.42+.28*i,-.05))
			strike._line(edge-Vector3.UP*.09,edge+Vector3.UP*.09,.03*rattle*(.6+.4*sin(time*TAU*20.+i*2.)),_mix(i%2))
	if settings.options.particles:
		for i in 18:
			var f := fposmod(p*3.+_chance(i,1.),1.)
			var out := Vector3(_chance(i,2.)-.5,_chance(i,3.)-.3,_chance(i,4.)-.5).normalized()
			var mote := at+out*(.15+.6*f)
			strike._line(mote,mote+out*.12,.032*climb*(1.-f),_mix(i%3))

func _mix(i: int) -> Color:
	return Color(Color(hues[i%3])*.62,1.)

## Light drawn out behind both fangs as she springs.
func _fly(p: float, s: float, charge: bool) -> void:
	var from := .76 if charge else .62
	var go := smoothstep(from,.97,p)*(1.-smoothstep(0.,.2,s))
	var mouth := _point(bones[-1],FANGS)
	var way: Vector3 = (strike.dest-_joint(bones[4])).normalized()
	for side in [-1.,1.]:
		var fang := _point(bones[-1],FANGS+Vector3(side*.21,0,0))
		_tail(fang+way*.1,-way*(.15+1.25*go)+Vector3.UP*.22*go,.24 if charge else .20,Color(hues[0 if side < 0. else 1]),go)
		# Venom beads on the fangs while she waits.
		var bead := smoothstep(.2,.5,p)*(1.-smoothstep(.0,.1,s))
		_glow(fang,.42+.1*sin(p*30.),strike.primary,.7*bead)
		strike._line(fang,fang+Vector3.DOWN*.10,.03*bead,_mix(0))
	if charge:
		_glow(mouth,1.3+.6*go,strike.primary,.6*go)

func _bite(s: float, charge: bool, ground: Vector3) -> void:
	var t := s/.45
	if t >= 1.:
		return
	var left := 1.-t
	var out := 1.-pow(left,3.)
	var hit: Vector3 = strike.dest+Vector3(0,.12,-.18)
	light.light_color = strike.primary
	light.position = hit if not charge else ground+Vector3.UP*.5
	light.light_energy = (1.8 if charge else .8)*pow(left,2.)
	for side in [-1.,1.]:
		var wound := hit+Vector3(side*.16,0,0)
		_glow(wound,1.+.5*t,strike.primary,.95*pow(left,3.))
		# Two punctures torn downwards.
		strike._line(wound+Vector3.UP*.22,wound-Vector3.UP*(.18+.3*out),.07*pow(left,2.),Color(Color("d8fff4")*.62,1.))
	for i in 26:
		var way := Vector3(_chance(i,1.)-.5,_chance(i,2.)*.8,_chance(i,3.)-.6).normalized()
		var drop := hit+way*(.12+(.6+.6*_chance(i,4.))*out)-Vector3.UP*1.3*t*t
		if drop.y > ground.y:
			strike._line(drop-way*.12*left,drop,.05*left,_mix(i%2))
	if not charge:
		return
	_glow(ground+Vector3.UP*.1,2.6+3.*t,strike.primary,pow(left,2.5))
	_glow(hit,2.4,Color("d8fff4"),pow(left,5.))
	# The charge runs down the victim into the ground.
	var beat := floorf(s*26.)
	for i in 14:
		var a: Vector3 = strike._rad(i*2.39996+beat)
		var high := 1.7*_chance(i,beat*.31)
		if i < 7:
			_arc(ground+a*.42+Vector3.UP*high,ground+a*(.6+.5*out),a*.35,.05,Color(hues[i%3]),left,i+beat)
		else:
			# Loops that leap from one fork of the lightning to another.
			var b: Vector3 = strike._rad(i*2.39996+beat+.7)
			_arc(ground+a*(.5+1.2*out),ground+b*(.8+1.4*out),Vector3.UP*(.25+.3*_chance(i,beat*.17)),.045,Color(hues[i%3]),left,i+beat*2.)
	if settings.options.particles:
		for i in 12:
			var way: Vector3 = strike._rad(i*2.39996)
			_puff(ground+way*(.3+1.1*out)+Vector3.UP*.12,.2+.35*out,.35*left*left,Color("cda06a"))
