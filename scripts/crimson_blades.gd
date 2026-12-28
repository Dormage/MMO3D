extends "res://scripts/strike_fx.gd"
## The Vampire Countess's two attacks. Normal: a crystal sword grows in her right
## hand and cuts from right to left. Skill: a greatsword grows above her head and
## comes down in both hands, throwing red crystals out of the ground.
## The blades ride the empty `Blade` joint, so the hands and the sword agree.
## Presentation only: the damage lands once, on the damage tick.
const Sword := preload("res://scripts/crystal_sword.gd")
const SWING := .64 # Shared with tools/build_vampire_countess.py.
const FALL := .66
const GREAT := 2.4
const LAND := 3.05 # From her feet to the greatsword's point on the ground.
var joint: int
var sword := Sword.new()
var great := Sword.new()
var crash := preload("res://scripts/golem_impact.gd").new()

func _ready() -> void:
	prepare(14,22)
	joint = rig.find_bone("Blade")
	var tone := Color(strike.move[1])
	var edge := Color(strike.move[2])
	add_child(sword)
	sword.setup(1.95,.19,.07,tone,edge)
	add_child(great)
	great.setup(GREAT,.25,.10,tone,edge)
	# Beside the strike, not in it: the crystals outlive the swing.
	crash.setup(strike.actor)
	strike.actor.add_child(crash)

func impact(_nova: bool) -> void:
	if strike.role == "smash":
		crash.go(strike.to_global(Vector3(0,strike.height,LAND+_shift())),strike.rotation.y)

## Called when the attack ends or is interrupted.
func rest() -> void:
	for blade in [sword,great]:
		blade.stop()
		blade.hide()
	_place(0.)

func _place(along: float) -> void:
	var lift: float = strike.height*along/strike.length_m
	strike.actor._model.position = Basis(Vector3.UP,-strike.actor.yaw_offset)*Vector3(0,0,along)+Vector3.UP*(strike.actor.foot_offset+lift)

## How far she drifts so that the blow reaches the victim. Only the model moves.
func _shift() -> float:
	if strike.role == "smash":
		return clampf(strike.length_m+.25-LAND,-1.7,.5)
	return clampf(strike.length_m-1.85,-.9,.6)

func _grip() -> Transform3D:
	var at := _joint(joint)
	var y := (_point(joint,Vector3.UP)-at).normalized()
	var x := _point(joint,Vector3.RIGHT)-at
	var z := x.cross(y).normalized()
	return Transform3D(Basis(y.cross(z),y,z),at)

func sample(p: float, r: float, _nova: bool, ground: Vector3) -> void:
	clear()
	var s: float = (1.-pow(1.-r,1./1.55))*strike.recovery if strike.landed else 0.
	var clock: float = p*strike.impact_seconds()+s
	var smash: bool = strike.role == "smash"
	_place(_shift()*(smoothstep(.1,.9,p) if smash else smoothstep(.4,1.,p))*(1.-smoothstep(.34,.68,s)))
	var hold := _grip()
	var form := smoothstep(.10,.50,p)
	var melt := smoothstep(.30,.56,s) if smash else smoothstep(.22,.48,s)
	var blade := great if smash else sword
	(sword if smash else great).pose(hold,0.,0.,clock,-1.)
	var cut := -1.
	if p >= 1.:
		cut = .62+s/(.16 if smash else .22)*.38
	elif p > (FALL if smash else SWING):
		cut = .62*(p-(FALL if smash else SWING))/(1.-(FALL if smash else SWING))
	blade.pose(hold,form,melt,clock,cut)
	_summon(p,hold,blade.length,form)
	if strike.landed:
		_crumble(s,hold,blade.length,melt)
		if smash:
			_crash(s,ground)
		else:
			_wound(s)
	light.light_color = strike.primary
	if not strike.landed:
		light.position = hold*Vector3(0,blade.length*.5,0)
		light.light_energy = 1.1*form
	show_batches()

func _red(i: int) -> Color:
	return Color(Color(["d0102c","ff2b3f","8e0820","ff8a7c"][i%4])*.62,1.)

static func _chance(i: int, salt: float) -> float:
	return fposmod(sin(i*12.9898+salt*78.233)*4375.85,1.)

## Slivers of crystal fly in and lock together, from the grip to the tip.
func _summon(p: float, hold: Transform3D, long: float, form: float) -> void:
	if strike.landed:
		return
	var tip := hold*Vector3(0,long*form,0)
	var growing := smoothstep(.06,.16,p)*(1.-smoothstep(.5,.6,p))
	_glow(tip,1.1+.5*growing,strike.primary,.75*growing)
	_glow(hold.origin,.9,strike.primary,.5*growing)
	# A gleam runs up the finished blade just before the blow.
	var run := (p-.48)/.16
	if run > 0. and run < 1.:
		_glow(hold*Vector3(0,long*run,0),1.5,strike.accent,.9*sin(PI*run))
	for i in 26:
		var f := fposmod(p*2.4+_chance(i,1.),1.)
		var home := hold*Vector3(0,long*(.1+.9*_chance(i,5.))*maxf(form,.15),0)
		var out := Vector3(_chance(i,2.)-.5,_chance(i,3.)-.5,_chance(i,4.)-.5).normalized()
		var at := home+out*(.08+1.*pow(1.-f,1.7))
		var power := growing*sin(PI*f) if settings.options.particles else 0.
		strike._line(at,at+out*.16,.045*power,_red(i))
	# A few chips always glitter along the edge.
	for i in 6:
		var at := hold*Vector3(.12,long*(.25+.13*i),0)
		strike._line(at,at+Vector3.UP*.09,.022*form*(.5+.5*sin(p*40.+i*2.)),_red(3))

## The blade falls apart into chips once the blow is over.
func _crumble(s: float, hold: Transform3D, long: float, melt: float) -> void:
	if melt <= 0. or melt >= 1. or not settings.options.particles:
		return
	for i in 28:
		var birth := _chance(i,6.)*.6
		var age := clampf((melt-birth)/.4,0.,1.)
		if age <= 0. or age >= 1.:
			continue
		var at := hold*Vector3((_chance(i,7.)-.5)*.3,long*_chance(i,8.),0)
		at += Vector3(_chance(i,9.)-.5,.25-1.*age,_chance(i,10.)-.5)*age*.8
		strike._line(at,at+Vector3(.03,.13,.02),.05*(1.-age),_red(i))

## Sparks and splinters thrown along the cut, from her right to her left.
func _wound(s: float) -> void:
	var hit: Vector3 = strike.dest+Vector3(0,.1,-.12)
	var t := s/.42
	if t >= 1.:
		return
	var left := 1.-t
	_glow(hit,1.7+1.2*t,strike.accent,.95*pow(left,5.))
	_glow(hit,2.4+t,strike.primary,.6*pow(left,3.))
	# One clean line across the victim.
	var span := 1.1*smoothstep(0.,.12,t)
	strike._line(hit+Vector3(-span,.16,0),hit+Vector3(span,-.16,0),.085*pow(left,3.),Color(strike.accent*.62,1.))
	for i in 34:
		var out := Vector3(.3+1.1*_chance(i,1.),_chance(i,2.)-.35,_chance(i,3.)-.35).normalized()
		if i%4 == 0:
			out.x = -out.x*.6
		var at := hit+out*(.15+(1.+1.1*_chance(i,4.))*(1.-pow(left,2.5)))-Vector3.UP*1.1*t*t
		strike._line(at-out*.26*left,at,.055*left,_red(i))
	light.position = hit
	light.light_energy = 2.4*pow(left,3.)

## Flash, shock ring and red dust where the point bites the ground.
func _crash(s: float, ground: Vector3) -> void:
	var at := Vector3(0,ground.y,LAND+_shift())
	var t := s/.5
	if t >= 1.:
		return
	var left := 1.-t
	var out := 1.-pow(left,3.)
	for i in 3:
		var along := at-Vector3(0,-.15,.55*i)
		_glow(along,2.2-.4*i+t,strike.accent if i == 0 else strike.primary,pow(left,4.))
	for i in 24:
		var a: Vector3 = strike._rad(i*TAU/24.)
		var b: Vector3 = strike._rad((i+.8)*TAU/24.)
		var wide := .3+1.5*out
		strike._line(at+a*wide,at+b*wide,.06*left*left,_red(1+i%2*2))
	for i in 30:
		var way: Vector3 = strike._rad(i*2.39996)*(.4+.6*_chance(i,1.))+Vector3.UP*(.5+1.2*_chance(i,2.))
		var spot := at+way*(.1+1.3*out)-Vector3.UP*1.3*t*t
		strike._line(spot-way*.24*left,spot,.05*left,_red(i))
	if settings.options.particles:
		for i in 16:
			var way: Vector3 = strike._rad(i*2.39996)
			_puff(at+way*(.25+1.2*out)+Vector3.UP*.18,.25+.45*out,.45*left*left,Color("b06a70"))
	light.position = at+Vector3.UP*.5
	light.light_energy = 3.2*pow(left,3.)
