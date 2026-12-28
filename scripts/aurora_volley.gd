extends "res://scripts/energy_fx.gd"
## Aurora Ray's two ranged attacks. Normal: he spits a volley of crystal arrows.
## Skill: he charges a crackling ball of energy between his horns and hurls it.
## Presentation only: the damage lands once, on the damage tick, which is when the
## first arrow or the ball arrives.
const SPIT := .68 # Windup fractions, shared with tools/build_sky_fauna.py.
const ARROWS := 5
const GAP := .05  # Between two arrows, as a fraction of the windup.
const MOUTH := Vector3(0,-.05,1.2)   # From the root joint.
const CRADLE := Vector3(0,.08,2.05)
var root_bone: int
var horns: Array[int] = []
var arrows := MultiMesh.new()

func _ready() -> void:
	prepare(16,22)
	root_bone = rig.find_bone("Root")
	for side in ["Horn-1","Horn1"]:
		horns.append(rig.find_bone(side))
	_group(arrows,_arrow_mesh(),_gem(Color("2f5cff"),.25),ARROWS*7)
	prepare_energy(ARROWS+2,ARROWS)

func _cradle() -> Vector3:
	return _point(root_bone,CRADLE)

func _anchor(i: int) -> Vector3:
	return _point(horns[i%2],Vector3((-.13 if i%2 == 0 else .13),.24,.95))

## A long six-sided shard with three swept barbs, pointing along +Y.
static func _arrow_mesh() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	_shard(st,Vector3(0,.62,0),Vector3(0,-.5,0),.095,.62)
	for i in 3:
		var out := Vector3(cos(i*TAU/3.),0,sin(i*TAU/3.))
		_shard(st,out*.05+Vector3.DOWN*.08,out*.22+Vector3.DOWN*.62,.05,.4)
	return st.commit()

func sample(p: float, r: float, _nova: bool, ground: Vector3) -> void:
	clear()
	arrows.visible_instance_count = 0
	var s := _since(r)
	var charge: bool = strike.role == "charge"
	ball.visible = charge and p > .1 and not strike.landed
	halo.visible = ball.visible
	# Drift back when the victim is too close for the lunge. Only the model moves.
	var room := clampf((2.75 if charge else 2.2)-strike.length_m,0.,1.7)
	_place(-room*smoothstep(0.,.4,p)*(1.-smoothstep(.35,.95,s)))
	if charge:
		_charge(p,s,ground)
	else:
		_volley(p,s,ground)
	show_energy()

func _volley(p: float, s: float, ground: Vector3) -> void:
	var mouth := _point(root_bone,MOUTH)
	var cast: float = strike.impact_seconds()
	var now := p+s/cast # The windup clock, running on past the damage tick.
	var gather := smoothstep(.06,.55,p)*(1.-smoothstep(SPIT,SPIT+.05,p))
	_glow(mouth,.5+1.1*gather,strike.accent,.85*gather)
	_glow(mouth,1.1+1.2*gather,strike.primary,.5*gather)
	if settings.options.particles and gather > 0.:
		# Slivers of crystal drawn into his mouth.
		for i in 26:
			var f := fposmod(p*2.6+_chance(i,1.),1.)
			var way := Vector3(_chance(i,2.)-.5,_chance(i,3.)-.4,_chance(i,4.)*.9).normalized()
			var at := mouth+way*(1.25*pow(1.-f,1.6)+.08)
			strike._line(at,at-way*.17,.03*gather*sin(PI*f),Color(Color(hues[i%3])*.62,1.))
	var count := 0
	for i in ARROWS:
		var leave := SPIT+i*GAP
		var f := (now-leave)/(1.-SPIT)
		var start := _muzzle(i,mouth,f > 0.)
		if f <= 0.:
			continue
		var side := (i-(ARROWS-1)*.5)
		var goal: Vector3 = strike.dest+Vector3(side*.13*(1. if i%2 else -1.),.12*sin(i*2.6),-.1)
		var hue := Color(hues[i%3])
		# Muzzle flash for each shot.
		var spent := (now-leave)*cast
		_glow(start,.9+3.*spent,hue,.9*pow(maxf(0.,1.-spent/.14),2.))
		var bow := Vector3(side*.34,.24+.1*(i%2),0)
		var spot := func(u: float) -> Vector3: return start.lerp(goal,u)+bow*sin(PI*u)*(1.-u*.4)
		if f < 1.:
			var u := lerpf(f,f*f,.35)
			var here: Vector3 = spot.call(u)
			var ahead: Vector3 = spot.call(u+.02)-here
			var grow := smoothstep(0.,.1,f)
			arrows.set_instance_transform(count,Transform3D(_along(ahead,now*30.+i).scaled(Vector3.ONE*.62*grow),here))
			arrows.set_instance_color(count,hue)
			count += 1
			_tail(here,spot.call(maxf(0.,u-.36))-here,.15,hue,grow)
			_glow(here+ahead.normalized()*.3,.55,hue,.55*grow)
			# Glitter shaken loose along the way.
			for j in 5:
				var back := maxf(0.,u-.05-.07*j)
				var k := i*5+j
				var mote: Vector3 = spot.call(back)+Vector3(_chance(k,1.)-.5,_chance(k,2.)-.6,0)*(.1+.09*j)
				strike._line(mote,mote-ahead.normalized()*.09,.024*(1.-j*.15)*grow,Color(hue*.62,1.))
		else:
			# Each arrow bursts into splinters where it struck.
			var t := (f-1.)*(1.-SPIT)*cast
			var left := 1.-smoothstep(.12,.55,t)
			_glow(goal,.9+3.*t,hue,.95*pow(maxf(0.,1.-t/.22),2.))
			for j in 9:
				var k := i*9+j
				var spray := Vector3(_chance(k,1.)-.5,_chance(k,2.)-.3,-_chance(k,3.)*.7+.1).normalized()
				var far := 1.-pow(maxf(0.,1.-t/.4),2.)
				var spark: Vector3 = goal+spray*(.1+.85*far)
				strike._line(spark-spray*.2*(1.-far),spark,.032*maxf(0.,1.-t/.4),Color(hue*.62,1.))
			if left > 0.:
				for j in 6:
					var k := i*6+j
					var way := Vector3(_chance(k,5.)-.5,_chance(k,6.)*.9-.15,-_chance(k,7.)*.8+.15).normalized()
					var at: Vector3 = goal+way*(.08+2.3*t*(.5+_chance(k,8.)))+Vector3.DOWN*4.4*t*t
					if at.y < ground.y:
						at.y = ground.y
					arrows.set_instance_transform(count,Transform3D(_along(way,k+t*17.).rotated(Vector3.RIGHT,t*(6.+5.*_chance(k,9.))).scaled(Vector3.ONE*(.12+.14*_chance(k,3.))*left),at))
					arrows.set_instance_color(count,Color(hues[(i+j)%3]))
					count += 1
	arrows.visible_instance_count = count
	light.light_color = strike.accent
	light.position = strike.dest if strike.landed else mouth
	light.light_energy = 2.6*pow(maxf(0.,1.-s/.45),2.) if strike.landed else 1.1*gather
