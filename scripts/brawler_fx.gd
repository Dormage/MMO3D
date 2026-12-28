extends "res://scripts/strike_fx.gd"
## Effects for a right punch on the damage tick followed by a left, used by
## Cindermaw and the golems. Presentation only: the attack deals its damage once,
## on the damage tick, and only the model moves.
const LEFT := .3 # Seconds from the right punch to the left, shared with tools/brawl_rig.py.
const KNUCKLES := Vector3(0,-.12,.05)
var reach := 3.  # From the base to the knuckles of a full punch.
var dust_tone := Color("a8806a")
var fists: Array[int] = []
var trails := []
var second := false
var _hot: Color
var _red: Color

func arm_up(max_flares: int, max_puffs: int) -> void:
	prepare(max_flares,max_puffs)
	for i in 2:
		fists.append(rig.find_bone("Fist.R" if i == 0 else "Fist.L"))
		var trail := preload("res://scripts/swing_trail.gd").new()
		add_child(trail)
		# The strike only picks its colours once the first cast begins.
		trail.setup(Color(strike.move[1]),Color(strike.move[2]))
		trails.append(trail)

## Called when the attack ends or is interrupted.
func rest() -> void:
	second = false
	for trail in trails:
		trail.cut()
	strike.actor._model.position = Vector3.UP*strike.actor.foot_offset

## The shared shard material brightens its colours, so start darker.
func mix_colours() -> void:
	_hot = Color(strike.accent*.62,1.)
	_red = Color(strike.primary*.62,1.)

## Seconds since the damage tick, undoing the eased recovery.
func since(r: float) -> float:
	return (1.-pow(1.-r,1./1.55))*strike.recovery if strike.landed else 0.

func _place(along: float) -> void:
	var lift: float = strike.height*along/strike.length_m
	strike.actor._model.position = Basis(Vector3.UP,-strike.actor.yaw_offset)*Vector3(0,0,along)+Vector3.UP*(strike.actor.foot_offset+lift)

func _punch(p: float, s: float, ground: Vector3) -> void:
	if not strike.landed:
		second = false
	var right := smoothstep(.5,1.,p)
	var home := smoothstep(LEFT+.12,.86,s)
	_place(clampf(strike.length_m-reach,-1.3,.35)*right*(1.-home))
	var clock: float = p*strike.impact_seconds()+s
	for i in 2:
		var swing := (p > .55 and s < .04) if i == 0 else (s > .12 and s < LEFT+.04)
		if swing:
			trails[i].follow(_point(fists[i],Vector3(0,.12,0)),_point(fists[i],Vector3(0,-.42,0)),clock,.8)
		else:
			trails[i].cut()
	# Heat gathers in the fist that is about to land.
	var left := smoothstep(.05,LEFT,s)*(1.-smoothstep(LEFT,LEFT+.12,s))
	var load_right := smoothstep(.1,.9,p)*(1.-smoothstep(0.,.12,s))
	_glow(_point(fists[0],KNUCKLES),.7+.4*load_right,strike.primary,.55*load_right)
	_glow(_point(fists[1],KNUCKLES),.7+.4*left,strike.primary,.55*left)
	if settings.options.particles and not strike.landed:
		var at := _point(fists[0],KNUCKLES)
		for i in 10:
			var f := fposmod(p*2.+i*.618,1.)
			var dir := Vector3(cos(i*2.4),sin(i*1.7),sin(i*2.4)).normalized()
			strike._line(at+dir*(.75-.5*f),at+dir*(.6-.5*f),.04*p*sin(PI*f),_hot if i%3 == 0 else _red)
	var flash := 0.
	if strike.landed:
		_blow(s/.5,-1.,ground)
		flash = pow(maxf(0.,1.-s/.25),2.)
	if strike.landed and s >= LEFT:
		if not second:
			second = true
			preload("res://scripts/monster_attack_audio.gd").contact(strike.actor,strike.actor.species)
		_blow((s-LEFT)/.5,1.,ground)
		flash = pow(maxf(0.,1.-(s-LEFT)/.25),2.)
	light.light_color = strike.primary
	light.position = strike.dest
	light.light_energy = 2.4*flash

## Sparks and chips driven through the victim, away from the fist that landed.
func _blow(t: float, side: float, ground: Vector3) -> void:
	if t >= 1.:
		return
	var left := 1.-t
	var out := 1.-pow(left,3.)
	var hit: Vector3 = strike.dest+Vector3(side*.12,.22,-.2)
	_glow(hit,1.5+1.1*t,strike.accent,.95*pow(left,4.))
	_glow(hit,2.3+.8*t,strike.primary,.6*pow(left,2.5))
	for i in 22:
		var seed := fposmod(sin(i*12.9898+side)*4375.85,1.)
		var a := i*2.39996
		var wide := .35+.75*seed
		var dir := Vector3(cos(a)*wide-side*.35,sin(a)*wide+.15,1.1-.7*seed).normalized()
		var at: Vector3 = hit+dir*(.2+(1.+.9*seed)*out)-Vector3.UP*.9*t*t
		if at.y > ground.y:
			strike._line(at-dir*.34*left,at,.05*left,_hot if i%3 == 0 else _red)
	# A flat shock ring, square to the punch.
	for i in 14:
		var a := i*TAU/14.
		var b := a+TAU/16.
		var wide := .25+.75*out
		strike._line(hit+Vector3(cos(a),sin(a),0)*wide,hit+Vector3(cos(b),sin(b),0)*wide,.035*left*left,_hot)
	if settings.options.particles:
		for i in 5:
			var a := i*TAU/5.+side
			_puff(hit+Vector3(cos(a)*.5,sin(a)*.35,.35)*out,.16+.3*out,.4*left*left,dust_tone)
