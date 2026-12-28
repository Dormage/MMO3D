extends "res://scripts/energy_fx.gd"
## Glass Stinger's two attacks, both from the tip of his tail. Normal: he leaps,
## whips the stinger over and fires a purple crystal that shatters. Skill: he leans
## back while the stinger flashes purple and blue, then fires a bolt of energy.
const FIRE := .72 # Windup fraction, shared with tools/build_desert_fauna.py.
const TIP := Vector3(0,-.5,.31) # From the stinger joint.
const SPLINTERS := 46
const PURPLE := ["8f2cf0","b04dff","6a1fd0","cf8bff"]
var stinger: int
var segments: Array[int] = []
var claws: Array[int] = []
var gems := MultiMesh.new()

func _ready() -> void:
	prepare(16,22)
	shot = .78
	full = .34
	bolt = 2.
	hues = ["8f2cf0","2f7dff","b86bff"]
	stinger = rig.find_bone("Stinger")
	for i in 5:
		segments.append(rig.find_bone("Hook%d" % i))
	for side in ["Claw-1","Claw1"]:
		claws.append(rig.find_bone(side))
	_group(gems,_crystal(),_gem(Color("6a18e0"),.3),SPLINTERS+1)
	prepare_energy(5)

## A long point with smaller ones growing out of its base, pointing along +Y.
static func _crystal() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	_shard(st,Vector3(0,.72,0),Vector3(0,-.45,0),.15,.42)
	for i in 4:
		var out := Vector3(cos(i*TAU/4.+.4),0,sin(i*TAU/4.+.4))
		_shard(st,out*.22+Vector3.UP*(.12+.12*(i%2)),out*.04+Vector3.DOWN*.42,.075,.5)
	return st.commit()

func _cradle() -> Vector3:
	return _point(stinger,TIP*1.32)

func _anchor(i: int) -> Vector3:
	return _joint(segments[4-i%2]) if i < 2 else _point(claws[i%2],Vector3((-.35 if i%2 == 0 else .35),.14,1.84))

func sample(p: float, r: float, _nova: bool, ground: Vector3) -> void:
	clear()
	gems.visible_instance_count = 0
	var s := _since(r)
	var charge: bool = strike.role == "charge"
	ball.visible = charge and p > .1 and not strike.landed
	halo.visible = ball.visible
	if charge:
		var room := clampf(2.5-strike.length_m,0.,1.3)
		_place(-room*smoothstep(0.,.4,p)*(1.-smoothstep(.35,.95,s)))
		_flash(p,s)
		_charge(p,s,ground)
	else:
		# Scuttle back, then leap to where the stinger just reaches him.
		var leap := clampf(strike.length_m-2.6,-1.1,.9)
		var jump := smoothstep(.42,.76,p)
		_place(lerpf((minf(leap,0.)-.75)*smoothstep(0.,.36,p),leap,jump)*(1.-smoothstep(.4,.95,s)))
		_needle(p,s,ground)
	show_energy()

## Light runs up the tail and the stinger strobes purple and blue, faster and faster.
func _flash(p: float, s: float) -> void:
	var held := smoothstep(.02,.15,p)*(1.-smoothstep(shot,shot+.06,p))
	if held > 0.:
		var beat := 3.*p+9.*p*p
		var blue := smoothstep(-.25,.25,sin(beat*TAU))
		var hue := Color("8a12ff").lerp(Color("0a55ff"),blue)
		var pulse := .55+.45*absf(sin(beat*TAU))
		for i in 5:
			var wave := pow(maxf(0.,cos((beat*.5-i*.17)*TAU)),3.)
			_glow(_joint(segments[i]),.75+.35*wave,Color(hues[(i+int(beat))%2]),held*(.12+.6*wave))
		_glow(_point(stinger,TIP),1.9+1.7*pulse*p,hue,held*pulse)
	if strike.landed and s < .2:
		_glow(_point(stinger,TIP),1.1,strike.accent,.6*(1.-s/.2))

func _needle(p: float, s: float, ground: Vector3) -> void:
	var tip := _point(stinger,TIP)
	var cast: float = strike.impact_seconds()
	var way := (tip-_joint(stinger)).normalized()
	var fly := (p-FIRE)/(1.-FIRE)
	var grow := smoothstep(.08,.5,p)
	var start := _muzzle(0,tip,fly > 0.)
	var hit: Vector3 = strike.dest
	if not strike.landed:
		var at := tip+way*.26*grow
		var aim := way
		if fly > 0.:
			var u := lerpf(fly,fly*fly,.3)
			at = start.lerp(hit,u)
			aim = (hit-start).normalized()
			_tail(at+aim*.2,-aim*(start.distance_to(at)+.25),.24,Color(PURPLE[1]),1.)
			_tail(at+aim*.1,-aim*(start.distance_to(at)*.8+.15),.1,Color("ecd0ff"),.9)
			_glow(start,1.4+3.*fly,strike.primary,.9*pow(1.-minf(1.,fly),2.))
			for i in 14:
				var back := u*_chance(i,1.)
				var mote := start.lerp(hit,back)+Vector3(_chance(i,2.)-.5,_chance(i,3.)-.5,0)*.3
				strike._line(mote,mote-aim*.12,.026*minf(1.,fly*5.),Color(Color(PURPLE[i%4])*.62,1.))
		gems.visible_instance_count = 1
		gems.set_instance_transform(0,Transform3D(_along(aim,p*3.+maxf(0.,fly)*9.).scaled(Vector3.ONE*maxf(.001,.86*grow)),at))
		gems.set_instance_color(0,Color(PURPLE[1]))
		_glow(at-aim*.3,.7+.5*grow,strike.primary,.4*grow)
		if settings.options.particles and fly <= 0.:
			# Slivers gather into the crystal while it grows.
			for i in 22:
				var f := fposmod(p*3.+_chance(i,1.),1.)
				var out := Vector3(_chance(i,2.)-.5,_chance(i,3.)-.5,_chance(i,4.)-.5).normalized()
				var mote := at+out*(.12+.9*pow(1.-f,1.6))
				strike._line(mote,mote+out*.13,.03*grow*sin(PI*f),Color(Color(PURPLE[i%4])*.62,1.))
		light.position = at
		light.light_energy = 1.2*grow
	else:
		_shatter(s,hit,ground)
	light.light_color = strike.primary

## The crystal breaks into many little ones that fly, bounce once and fade.
func _shatter(s: float, hit: Vector3, ground: Vector3) -> void:
	var flash := pow(maxf(0.,1.-s/.24),2.)
	_glow(hit,1.6+3.*s,strike.primary,flash)
	_glow(hit,1.+2.*s,Color("e9ccff"),.8*flash)
	for i in 30:
		var out := Vector3(_chance(i,1.)-.5,_chance(i,2.)-.35,_chance(i,3.)-.62).normalized()
		var far := 1.-pow(maxf(0.,1.-s/.38),2.)
		var spark := hit+out*(.12+1.15*far)
		strike._line(spark-out*.28*(1.-far),spark,.036*maxf(0.,1.-s/.38),Color(Color(PURPLE[i%4])*.62,1.))
	for i in SPLINTERS:
		var a := i*2.39996
		var size := (.16+.24*pow(_chance(i,3.),2.))*smoothstep(0.,.04,s)*(1.-smoothstep(.62,.96,s+.12*_chance(i,9.)))
		var pace := .8+2.6*_chance(i,1.)
		var up := .5+3.*_chance(i,2.)
		var drop := hit.y-ground.y
		# One arc down to the ground, then a short hop.
		var fall := (up+sqrt(up*up+2.*9.8*drop))/9.8
		var hop := up*.22+.5
		var t := minf(s,fall+2.*hop/9.8)
		var far := pace*(minf(t,fall)+.4*maxf(0.,t-fall))
		var high := hit.y+up*t-4.9*t*t if t < fall else ground.y+hop*(t-fall)-4.9*(t-fall)*(t-fall)
		var at := Vector3(hit.x+cos(a)*far,maxf(high,ground.y+.02),hit.z+sin(a)*far)
		var axis := Vector3(sin(i*1.3),cos(i*2.1)*.6,sin(i*3.7+1.)).normalized()
		gems.set_instance_transform(i,Transform3D(Basis(axis,i+t*(7.+9.*_chance(i,4.))).scaled(Vector3.ONE*maxf(size,.0001)),at))
		gems.set_instance_color(i,Color(PURPLE[i%4]))
		if i < 9:
			# Facets catch the light as they tumble.
			_glow(at,.5,Color("d9a8ff"),.8*pow(maxf(0.,sin(s*21.+i*1.9)),5.)*(1.-smoothstep(.5,.85,s)))
	gems.visible_instance_count = SPLINTERS
	if settings.options.particles:
		for i in 12:
			var way: Vector3 = strike._rad(i*2.39996)
			var t := minf(1.,s/.6)
			_puff(hit+way*(.15+.8*t)+Vector3.UP*(.1*sin(i*2.)),.2+.4*t,.35*pow(1.-t,2.),Color("a884d8"))
	light.position = hit
	light.light_energy = 2.8*flash
