extends "res://scripts/strike_fx.gd"
## Bilewraith's attack. He raises his arms, two venom swords grow into his claws,
## and he smashes them into an X. Where they cross, a beam leaves for the victim
## and arrives on the contact tick. Presentation only.
const Blade := preload("res://scripts/summoned_blade.gd")
const SWING := .6   # Windup fractions, shared with tools/build_bilewraith.py.
const CROSS := .8
const FUME := Color("4f9a16")
var grips: Array[int] = []
var blades: Array[Blade] = []
var beams: Array[MeshInstance3D] = []
var splash := MeshInstance3D.new()
var pool := ShaderMaterial.new()
var _bright: Color
var _deep: Color

func _ready() -> void:
	prepare(7,30)
	for side in [-1,1]:
		grips.append(rig.find_bone("Grip%d" % side))
		var blade := Blade.new()
		add_child(blade)
		blade.setup(Color(strike.move[1]),Color(strike.move[2]))
		blades.append(blade)
	for i in 2:
		var beam := MeshInstance3D.new()
		beam.mesh = _rod(.17 if i == 0 else .40)
		var mat := ShaderMaterial.new()
		mat.shader = preload("res://shaders/bile_beam.gdshader")
		mat.set_shader_parameter("core",1.-i)
		mat.render_priority = 1-i
		beam.material_override = mat
		beam.custom_aabb = AABB(Vector3(-1,-1,-1),Vector3(2,2,16))
		beams.append(beam)
	pool.shader = preload("res://shaders/bile_splash.gdshader")
	splash.mesh = PlaneMesh.new()
	splash.material_override = pool
	for node in beams+[splash]:
		node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(node)

func _rod(radius: float) -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for j in 25:
		for i in 13:
			var v := Vector3(cos(i*TAU/12.),sin(i*TAU/12.),0)
			st.set_uv(Vector2(i/12.,j/24.))
			st.set_normal(v)
			st.add_vertex(v*radius)
	for j in 24:
		for i in 12:
			var a := j*13+i
			for k in [a,a+13,a+1,a+1,a+13,a+14]:
				st.add_index(k)
	return st.commit()

static func swing(p: float) -> float:
	return (exp(3.*clampf((p-SWING)/(CROSS-SWING),0.,1.))-1.)/(exp(3.)-1.)

func sample(p: float, r: float, _nova: bool, ground: Vector3) -> void:
	clear()
	_bright = Color(strike.accent*.62,1.)
	_deep = Color(strike.primary*.62,1.)
	var clock: float = p*strike.impact_seconds()+(1.-pow(1.-r,1./1.55))*strike.recovery
	var hands: Array[Vector3] = [_joint(grips[0]),_joint(grips[1])]
	# Both blades pass through this point, whatever the arms are doing.
	var cross: Vector3 = (hands[0]+hands[1])*.5+(strike.dest-strike.origin).normalized()*.62
	# At point-blank range the blades still meet in front of the victim.
	cross.z = minf(cross.z,maxf(strike.length_m-.3,hands[0].z+.2))
	var form := smoothstep(.12,.44,p)
	var melt := smoothstep(.22,.75,r)
	var fall := swing(p)
	var draw := smoothstep(.36,.58,p)*(1.-fall)
	var shiver := .02*sin(clock*70.)*(1. if p > CROSS else draw)*(1.-r)
	for i in 2:
		var side := i*2.-1.
		var up := Vector3(side*lerpf(.42,.2,draw),1.,-.08-.5*draw).normalized()
		var locked: Vector3 = (cross+Vector3.UP*side*.045-hands[i]).normalized()
		# Swing through straight ahead rather than sideways over his head.
		var along := up.slerp(locked,fall)
		along = (along+Vector3(0,.0,.45)*sin(PI*fall)).normalized()
		along = (along+Vector3(shiver*side,shiver,0)).normalized()
		# Show the flat of the blade to the camera, then turn the edge into the blow.
		var cut := Vector3.RIGHT*side+Vector3.DOWN*.75*fall
		blades[i].pose(hands[i],along,cut,form,melt,clock,p > SWING and r < .1)
	var flight := clampf((p-CROSS)/(1.-CROSS),0.,1.)
	_beam(cross,flight,r,clock)
	splash.visible = strike.landed
	splash.position = ground+Vector3.UP*.03
	splash.scale = Vector3.ONE*1.35
	pool.set_shader_parameter("age",r)
	pool.set_shader_parameter("tone",strike.primary)
	pool.set_shader_parameter("edge",strike.accent)
	if settings.options.particles:
		_conjure(p,hands,form)
		if strike.landed:
			_dissolve(r,melt)
	_droplets(p,r,cross,flight,ground)
	var clash := smoothstep(CROSS-.02,CROSS,p)*exp(-9.*flight)
	_glow(cross,2.6,strike.accent,clash)
	show_batches()
	light.light_color = strike.primary
	light.position = strike.dest if strike.landed else cross.lerp(strike.dest,flight)
	light.light_energy = 2.6*pow(1.-r,2.) if strike.landed else .9*form+1.6*clash

func _beam(cross: Vector3, flight: float, r: float, clock: float) -> void:
	var power := smoothstep(0.,.12,flight)*(1.-smoothstep(.16,.52,r))
	var way: Vector3 = strike.dest-cross
	var span := way.length()*(1.-pow(1.-flight,1.6))
	for beam in beams:
		beam.visible = power > .01 and span > .05
		if not beam.visible:
			continue
		beam.transform = Transform3D(Basis.looking_at(-way.normalized(),Vector3.UP if absf(way.normalized().y) < .98 else Vector3.RIGHT),cross)
		var mat: ShaderMaterial = beam.material_override
		mat.set_shader_parameter("tone",strike.primary)
		mat.set_shader_parameter("edge",strike.accent)
		mat.set_shader_parameter("span",span)
		mat.set_shader_parameter("clock",clock)
		mat.set_shader_parameter("power",power)
	if power > .01:
		_glow(cross,1.5,strike.primary,power*.8)
		_glow(cross+way.normalized()*span,1.3+1.6*r,strike.accent if flight < 1. else strike.primary,power*.9)

## Drops of venom are drawn up out of the ground and into the growing swords.
func _conjure(p: float, hands: Array[Vector3], form: float) -> void:
	var gather := smoothstep(.02,.14,p)*(1.-smoothstep(.42,.56,p))
	for i in 2:
		if form < 1.:
			_glow(hands[i],.55+.5*gather,strike.primary,gather*.8)
			_glow(blades[i].body.transform*Vector3(0,form*2.4-.35,0),.7,strike.accent,gather*form)
		for j in 14:
			var seed := fposmod(sin((j+i*31)*12.9898)*4375.85,1.)
			var f := fposmod(p*3.1+seed,1.)
			var a := j*2.39996+f*4.
			var from: Vector3 = Vector3(hands[i].x*1.5,.05,hands[i].z)+strike._rad(a)*(.35+.6*seed)
			var at: Vector3 = from.lerp(hands[i],f*f)+strike._rad(a)*.25*sin(PI*f)
			strike._line(at,at+(hands[i]-from).normalized()*(.07+.16*f),.032*gather*sin(PI*f),_bright if j%3 == 0 else _deep)

## Poison dripping from the blades, falling out of the beam and splashing back.
func _droplets(p: float, r: float, cross: Vector3, flight: float, ground: Vector3) -> void:
	var hold := smoothstep(.4,.5,p)*(1.-smoothstep(.1,.5,r))
	for i in 8:
		var f := fposmod(p*4.+r*2.+i*.37,1.)
		var from: Vector3 = blades[i%2].body.transform*Vector3(.08,.45+.18*(i/2),0)
		var at: Vector3 = from+Vector3.DOWN*1.3*f*f
		strike._line(at,at+Vector3.UP*(.05+.12*f),.026*hold*(1.-f),_bright if i%3 == 0 else _deep)
	if flight <= 0.:
		return
	var way: Vector3 = strike.dest-cross
	var left := 1.-r
	for i in 12:
		var s := (i+.5)/12.
		var age := (flight-s)*.35+r*.9
		if age <= 0. or age > .7:
			continue
		var a := i*2.39996
		var at: Vector3 = cross+way*s+Vector3(cos(a),sin(a),0)*(.15+.5*age)+Vector3.DOWN*2.6*age*age
		strike._line(at,at+Vector3.UP*.12,.034*(1.-age/.7),_deep if i%3 else _bright)
	if not strike.landed:
		return
	var out := 1.-pow(left,3.)
	for i in 28:
		var seed := fposmod(sin(i*78.233)*4375.85,1.)
		var v: Vector3 = strike._rad(i*2.39996)*(.45+.95*seed)+Vector3.UP*(.8+1.5*fposmod(seed*7.3,1.))
		var at: Vector3 = strike.dest+v*out*.85-Vector3.UP*2.7*r*r
		if at.y > ground.y:
			strike._line(at,at-(v*left-Vector3.UP*3.*r)*.11,.05*left,_bright if i%3 == 0 else _deep)
	if settings.options.particles:
		for i in 9:
			var spoke: Vector3 = strike._rad(i*TAU/9.)
			_puff(ground+spoke*(.25+.75*out)+Vector3.UP*(.2+.7*r),.3+.42*out,.42*pow(left,1.5),FUME)

## The swords crumble into sparks and rising fumes.
func _dissolve(r: float, melt: float) -> void:
	var glow := sin(PI*melt)
	for i in 2:
		for j in 10:
			var from: Vector3 = blades[i].body.transform*Vector3(.03,.1+.19*j,0)
			var seed := fposmod(sin((j+i*17)*12.9898)*4375.85,1.)
			var at: Vector3 = from+Vector3(sin(j*4.)*.25*melt,.75*melt*(.4+seed),0)
			strike._line(at,at+Vector3.UP*.09,.03*glow,_bright if j%3 == 0 else _deep)
			if j%3 == 0:
				_puff(at,.16+.2*melt,.28*glow,FUME)
