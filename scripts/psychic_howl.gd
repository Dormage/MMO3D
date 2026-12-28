extends "res://scripts/energy_fx.gd"
## Aetherling's two ranged attacks, both screamed out of his mouth. Normal: a writhing
## stream of purple energy that leaves an aura on whoever it hits. Skill: an aura
## builds around him, pours into the ball at his mouth and flies off; it wraps the
## victim, then drains into the ground as curling purple fractals.
## Presentation only: the damage lands once, on the damage tick.
const Aura := preload("res://scripts/psychic_aura.gd")
const SPIT := .70 # Windup fractions, shared with tools/build_aetherling.py.
const MOUTH := Vector3(0,-.075,.30) # From the Crown joint.
var crown: int
var claws: Array[int] = []
var own := Aura.new()
var curse := Aura.new()
var storm := preload("res://scripts/cobra_discharge.gd").new()

func _ready() -> void:
	prepare(18,14)
	shot = .78
	full = .36
	bolt = 1.6
	pale = Color("e9b8ff")
	hues = ["8a14ff","e02cff","5a10e0"]
	crown = rig.find_bone("Crown")
	for side in [".R",".L"]:
		# The importer may turn the dot into an underscore.
		claws.append(maxi(rig.find_bone("Claw"+side),rig.find_bone("Claw"+side.replace(".","_"))))
	prepare_energy(8,1)
	var tone := Color(strike.move[1])
	var edge := Color(strike.move[2])
	for aura in [own,curse]:
		aura.setup(tone,edge)
		strike.actor.add_child(aura)
	storm.setup(strike.actor)
	storm.paint(tone,edge)
	storm.span = 2.3
	storm.spread = .6
	storm.curl = 2.6
	strike.actor.add_child(storm)

func impact(_nova: bool) -> void:
	if not is_instance_valid(strike.aim):
		return
	if strike.role == "charge":
		curse.go(strike.aim,1.25,.4,1.12)
		storm.go(strike.to_global(Vector3(0,strike.height,strike.length_m)),strike.rotation.y)
	else:
		curse.go(strike.aim,1.3)

func rest() -> void:
	super()
	own.hide()

func _cradle() -> Vector3:
	return _point(crown,MOUTH+Vector3(0,0,.12+full*.8))

func _anchor(i: int) -> Vector3:
	return _joint(claws[i%2])

func _hue(i: int) -> Color:
	return Color(Color(hues[i%3])*.62,1.)

func sample(p: float, r: float, _nova: bool, ground: Vector3) -> void:
	clear()
	var s := _since(r)
	var charge: bool = strike.role == "charge"
	ball.visible = p > .1 and not strike.landed
	halo.visible = ball.visible
	if charge:
		_shroud(p)
		_charge(p,s,ground)
	else:
		own.hide()
		_scream(p,s,ground)
	show_energy()

## The aura he wears while he charges. It drains into the ball just before the shot.
func _shroud(p: float) -> void:
	var grow := smoothstep(.03,.5,p)
	var pour := smoothstep(shot-.12,shot+.02,p)
	var time: float = p*strike.impact_seconds()
	own.visible = grow*(1.-pour) > .01
	own.global_position = strike.actor.global_position
	own.draw(grow*(1.-pour),time*1.4,0.,lerpf(.55,.95+.05*sin(time*37.),grow)*(1.-.5*pour))
	if pour > 0. and pour < 1.:
		var mouth := _cradle()
		for i in 5:
			var from: Vector3 = strike._rad(i*TAU/5.+time*6.)*.55*(1.-pour)+Vector3.UP*(.3+.28*i)
			_tail(mouth,(from-mouth)*(1.-pour*.5),.16,Color(hues[i%3]),sin(PI*pour),1.)

## Three strands writhing around a small core, with warped rings trailing behind.
func _scream(p: float, s: float, ground: Vector3) -> void:
	var mouth := _point(crown,MOUTH)
	var time: float = p*strike.impact_seconds()+s
	var gather := smoothstep(.05,.5,p)
	var fly := clampf((p-SPIT)/(1.-SPIT),0.,1.)
	var start := _muzzle(0,mouth,fly > 0.)
	var goal: Vector3 = strike.dest
	var way := (goal-start).normalized()
	var side := way.cross(Vector3.UP).normalized()
	var over := side.cross(way)
	var spot := func(u: float, k: float, wide: float) -> Vector3:
		var a := k*TAU/3.+u*13.-time*9.
		var swing := wide*sin(PI*clampf(u,0.,1.))*(.7+.3*sin(u*29.+k*2.+time*17.))
		return start.lerp(goal,u)+(side*cos(a)+over*sin(a))*swing
	light.light_color = strike.accent
	if not strike.landed:
		var u := lerpf(fly,fly*fly,.4)
		var at := mouth.lerp(mouth+(mouth-_joint(crown)).normalized()*.12,gather) if fly <= 0. else start.lerp(goal,u)
		var size := (.05+.13*gather)*(1.+.12*sin(time*43.))
		var stretch := Vector3(1.,1.+.8*fly,1.)*size
		ball.transform = Transform3D(_along(way)*Basis.from_scale(stretch),at)
		halo.transform = Transform3D(_along(way)*Basis.from_scale(stretch*1.5),at)
		for mat in [core,shell]:
			mat.set_shader_parameter("clock",time*1.6)
			mat.set_shader_parameter("power",smoothstep(.1,.25,p))
		_glow(at,.7+.8*gather,strike.primary,.7*gather)
		light.position = at
		light.light_energy = 1.1*gather
		if fly <= 0.:
			# Breath drawn in: purple motes spiral into his mouth.
			for i in 30:
				var f := fposmod(p*2.8+_chance(i,1.),1.)
				var a := i*2.39996+f*5.
				var wide := .75*pow(1.-f,1.3)
				var mote := at+way*(1.1*(1.-f))+(side*cos(a)+over*sin(a))*wide
				strike._line(mote,mote+way*.10+(side*cos(a)+over*sin(a))*.05,.03*gather*sin(PI*f),_hue(i))
			return
		_glow(start,1.2+2.6*fly,strike.accent,.9*pow(1.-fly,2.))
		_tail(at+way*.12,start-at-way*.12,.30,strike.primary,1.,1.)
		_strands(spot,0.,u,1.)
		for j in 3:
			# Warped rings, like a scream made visible.
			var back := u-.10-.17*j
			if back <= 0.: continue
			var wide := .16+.30*(u-back)+.05*sin(time*31.+j)
			for i in 12:
				var bend := func(k: int) -> Vector3:
					var a := k*TAU/12.
					return start.lerp(goal,back)+(side*cos(a)+over*sin(a))*wide*(1.+.28*sin(a*3.+time*25.+j*2.))
				strike._line(bend.call(i),bend.call(i+1),.032*(1.-(u-back)*1.2),_hue(j))
		for i in 30:
			var born := u*_chance(i,1.)
			var mote: Vector3 = spot.call(born,float(i%3),.42)+Vector3.UP*.1*(u-born)
			strike._line(mote,mote-way*.12,.026*(1.-(u-born)),_hue(i))
		return
	# The stream drains into the victim while the aura takes hold.
	var left := maxf(0.,1.-s/.3)
	if left > 0. and muzzles[0] != Vector3.INF:
		_tail(goal,(start-goal)*left,.26*left,strike.primary,left,1.)
		_strands(spot,1.-left,1.,left)
	var flash := pow(maxf(0.,1.-s/.3),2.)
	_glow(goal,1.7+2.5*s,strike.accent,.8*flash)
	_glow(goal,2.8+2.*s,strike.primary,.7*flash)
	light.position = goal
	light.light_energy = 2.2*pow(maxf(0.,1.-s/.8),1.5)
	var out := 1.-pow(maxf(0.,1.-s/.5),2.)
	for i in 34:
		var spray := Vector3(_chance(i,1.)-.5,_chance(i,2.)-.35,_chance(i,3.)-.6).normalized()
		var turned := spray.rotated(way,out*2.2)
		var mote: Vector3 = goal+turned*(.15+.95*out)
		strike._line(mote-turned.rotated(way,-.5)*.18*(1.-out),mote,.036*maxf(0.,1.-s/.5),_hue(i))
	for i in 5:
		# Aftershocks jump around the victim as the aura burns.
		var beat := floorf(s*14.+i*.31)
		var a: Vector3 = strike._rad(i*2.39996+beat)*.5
		var b: Vector3 = strike._rad(i*2.39996+beat+1.1)*.55
		_arc(Vector3(0,ground.y+1.5*_chance(i,beat),goal.z)+a,Vector3(0,ground.y+1.6*_chance(i,beat+3.),goal.z)+b,(a+b)*.5,.032,Color(hues[(i+int(beat))%2]).lightened(.25),maxf(0.,1.-s/.8)*(.4+.6*_chance(i,beat+5.)),beat+i)

## Three jagged strands between two points of the flight.
func _strands(spot: Callable, from: float, to: float, power: float) -> void:
	for k in 3:
		for j in 4:
			var a := lerpf(from,to,j/4.)
			var b := lerpf(from,to,(j+1)/4.)
			_arc(spot.call(a,float(k),.24),spot.call(b,float(k),.24),Vector3.ZERO,.036,Color(hues[k]).lightened(.18),power,k*7.+j+floorf(strike.start*.1+power*9.))
