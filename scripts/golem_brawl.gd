extends "res://scripts/brawler_fx.gd"
## The golems' two attacks. Normal: a right punch, then a left. Skill: both fists
## come down together. The first golem splits the ground; the other two throw up
## stones and crystals (see golem_impact.gd, which outlives the swing).
const SMASH := 1.85 # From his feet to the fists on the ground.
const DUST := {"golem1":Color("b98f6c"),"golem2":Color("cbbfd6"),"golem3":Color("8ba0c6")}
var crash := preload("res://scripts/golem_impact.gd").new()

func _ready() -> void:
	reach = 2.25
	dust_tone = DUST[strike_species()]
	arm_up(8,26)
	# Beside the strike, not in it: the crack stays when the swing is over.
	crash.setup(strike.actor)
	strike.actor.add_child(crash)

func strike_species() -> String:
	return get_parent().actor.species

func impact(_nova: bool) -> void:
	if strike.role == "smash":
		crash.go(strike.to_global(Vector3(0,strike.height,_landing())),strike.rotation.y)

## The fists land just in front of the victim, as far as he can lean.
func _landing() -> float:
	return SMASH+_lunge()

func _lunge() -> float:
	return clampf(strike.length_m-.3-SMASH,-.7,.65)

func sample(p: float, r: float, _nova: bool, ground: Vector3) -> void:
	clear()
	mix_colours()
	var s := since(r)
	if strike.role == "smash":
		_smash(p,s,ground)
	else:
		_punch(p,s,ground)
	show_batches()

func _smash(p: float, s: float, ground: Vector3) -> void:
	_place(_lunge()*smoothstep(.45,1.,p)*(1.-smoothstep(.42,.98,s)))
	var clock: float = p*strike.impact_seconds()+s
	var charge := smoothstep(.1,.5,p)*(1.-smoothstep(0.,.25,s))
	var hands: Array[Vector3] = []
	for i in 2:
		var at := _point(fists[i],KNUCKLES)
		hands.append(at)
		if p > .52 and s < .05:
			trails[i].follow(_point(fists[i],Vector3(0,.2,0)),_point(fists[i],Vector3(0,-.55,0)),clock,.85)
		else:
			trails[i].cut()
		_glow(at,.8+.5*charge,strike.primary,.5*charge)
	if settings.options.particles and not strike.landed:
		# Grit drawn up from the ground into the raised fists.
		var middle := (hands[0]+hands[1])*.5
		for i in 22:
			var seed := fposmod(sin(i*12.9898)*4375.85,1.)
			var f := fposmod(p*2.2+seed,1.)
			var from: Vector3 = strike._rad(i*2.39996)*(.6+.6*seed)
			var at: Vector3 = from.lerp(middle,f*f)
			strike._line(at,at+(middle-from).normalized()*.14,.045*charge*sin(PI*f),_hot if i%3 == 0 else _red)
	if strike.landed:
		_quake(s,Vector3(0,ground.y,_landing()))
	light.light_color = strike.primary
	light.position = Vector3(0,ground.y+.6,_landing()) if strike.landed else (hands[0]+hands[1])*.5
	light.light_energy = 3.2*pow(maxf(0.,1.-s/.4),2.) if strike.landed else .9*charge

func _quake(s: float, at: Vector3) -> void:
	var t := minf(1.,s/.75)
	var left := 1.-t
	var out := 1.-pow(left,3.)
	_glow(at+Vector3.UP*.25,2.4+1.8*t,strike.accent,.95*pow(left,5.))
	_glow(at+Vector3.UP*.2,3.4+1.4*t,strike.primary,.6*pow(left,3.))
	for i in 26:
		var seed := fposmod(sin(i*12.9898)*4375.85,1.)
		var way: Vector3 = strike._rad(i*2.39996)*(.5+.6*seed)+Vector3.UP*(.35+.9*seed)
		var here: Vector3 = at+way*(.3+1.9*out)-Vector3.UP*1.5*t*t
		if here.y > at.y:
			strike._line(here-way*.3*left,here,.045*left,_hot if i%3 == 0 else _red)
	# Low shock front racing over the ground.
	for i in 22:
		var a := i*TAU/22.
		var wide := .4+2.*out
		strike._line(at+strike._rad(a)*wide,at+strike._rad(a+TAU/27.)*wide,.05*left*left,_hot)
	if settings.options.particles:
		for i in 20:
			var seed := fposmod(sin(i*78.233)*4375.85,1.)
			var way: Vector3 = strike._rad(i*2.39996)
			_puff(at+way*(.35+(1.1+.8*seed)*out)+Vector3.UP*(.15+(.25+.5*seed)*out),.26+.55*out,.6*left*left,dust_tone.lightened(.1*(i%3)))
