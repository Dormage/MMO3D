extends "res://scripts/brawler_fx.gd"
## Cindermaw's two attacks. Normal: a right punch on the damage tick, then a left.
## Skill: two full turns with open hands inside a tornado of dust and embers.
## Presentation only: each attack still deals its damage once, on the damage tick.
const WHIRL := .68    # End of the spin in seconds, shared with tools/build_cindermaw.py.
const COIL := .36     # Windup fraction at which the spin lets go.
const SPAN := 2.7     # From his base to an open hand in the spin.
var funnels := []
var swirl := MeshInstance3D.new()
var ground_dust := ShaderMaterial.new()

func _ready() -> void:
	reach = 3.1
	dust_tone = Color("a8806a")
	arm_up(6,56)
	for i in 2:
		var funnel := MeshInstance3D.new()
		funnel.mesh = _tube()
		funnel.custom_aabb = AABB(Vector3(-3,-.5,-3),Vector3(6,5,6))
		var mat := ShaderMaterial.new()
		mat.shader = preload("res://shaders/cinder_tornado.gdshader")
		mat.set_shader_parameter("layer",float(i))
		mat.set_shader_parameter("dust",dust_tone)
		mat.set_shader_parameter("ember",Color(strike.move[1]))
		mat.set_shader_parameter("hot",Color(strike.move[2]))
		funnel.material_override = mat
		funnels.append(funnel)
	ground_dust.shader = preload("res://shaders/cinder_swirl.gdshader")
	ground_dust.set_shader_parameter("dust",dust_tone)
	swirl.mesh = PlaneMesh.new()
	swirl.material_override = ground_dust
	for node in funnels+[swirl]:
		node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		node.hide()
		add_child(node)

func _tube() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for j in 17:
		for i in 41:
			st.set_uv(Vector2(i/40.,j/16.))
			st.add_vertex(Vector3(cos(i*TAU/40.),j/16.,sin(i*TAU/40.)))
	for j in 16:
		for i in 40:
			var a := j*41+i
			for k in [a,a+1,a+41,a+1,a+42,a+41]:
				st.add_index(k)
	return st.commit()

## Called when the attack ends or is interrupted.
func rest() -> void:
	super()
	strike.actor._model.rotation.y = 0.

## Body turn in degrees. The right hand crosses the victim at 90, on the damage
## tick; the rest of the two turns keeps that speed, then brakes to a stop.
static func turn(p: float, s: float) -> float:
	if s <= 0.:
		var back := -40.*smoothstep(0.,COIL,p)
		return back+130.*pow(clampf((p-COIL)/(1.-COIL),0.,1.),2.4)
	var u := minf(1.,s/WHIRL)
	return 90.+630.*1.5*(u-u*u*u/3.)

func sample(p: float, r: float, _nova: bool, ground: Vector3) -> void:
	clear()
	mix_colours()
	var s := since(r)
	var spinning: bool = strike.role == "spin"
	for node in funnels+[swirl]:
		node.visible = spinning
	if spinning:
		_spin(p,s,ground)
	else:
		strike.actor._model.rotation.y = 0.
		_punch(p,s,ground)
	show_batches()

func _spin(p: float, s: float, ground: Vector3) -> void:
	var degrees := turn(p,s)
	strike.actor._model.rotation.y = deg_to_rad(degrees)
	var step := .02
	var speed := clampf((turn(p,s+step)-degrees)/step/1390.,0.,1.) if strike.landed else pow(clampf((p-COIL)/(1.-COIL),0.,1.),1.4)
	var along := clampf(strike.length_m-SPAN,-.4,.45)*smoothstep(COIL,1.,p)*(1.-smoothstep(WHIRL-.1,1.,s))
	_place(along)
	var clock: float = p*strike.impact_seconds()+s
	for i in 2:
		if speed > .2:
			trails[i].follow(_point(fists[i],Vector3(0,.35,0)),_point(fists[i],Vector3(0,-.65,0)),clock,smoothstep(.2,.6,speed))
		else:
			trails[i].cut()
	# The vortex climbs from his base, holds, then lets go of the ground.
	var rise := .55*smoothstep(COIL,1.,p)+.45*smoothstep(0.,.2,s)
	var leave := smoothstep(WHIRL-.14,1.02,s)
	var power := smoothstep(COIL,.8,p)*(1.-smoothstep(WHIRL,1.03,s))
	var base := Vector3(0,.04,along)
	var flow := degrees/360.*1.15+clock*.9
	for funnel in funnels:
		funnel.position = base
		var mat: ShaderMaterial = funnel.material_override
		mat.set_shader_parameter("rise",rise)
		mat.set_shader_parameter("leave",leave)
		mat.set_shader_parameter("power",power)
		mat.set_shader_parameter("flow",flow)
	swirl.position = base+Vector3.UP*.03
	swirl.scale = Vector3.ONE*(1.5+1.5*rise+.5*leave)
	ground_dust.set_shader_parameter("power",power)
	ground_dust.set_shader_parameter("flow",flow)
	if settings.options.particles:
		_debris(clock,rise,leave,power,base,flow)
	if strike.landed:
		_slap(s/.5,ground)
	light.light_color = strike.primary
	light.position = base+Vector3.UP*1.2
	light.light_energy = .7*power+1.4*pow(maxf(0.,1.-s/.3),2.)*float(strike.landed)

static func girth(y: float) -> float:
	return .6+1.75*pow(y,.6)

## Dust boils off the ground and is dragged up the funnel, with chips of slag.
func _debris(clock: float, rise: float, leave: float, power: float, base: Vector3, flow: float) -> void:
	for i in 22:
		var seed := fposmod(sin(i*78.233)*4375.85,1.)
		var a := i*2.39996-flow*TAU*(.55+.25*seed)
		var f := fposmod(clock*(.9+.5*seed)+seed,1.)
		var wide := 1.15+(1.+.7*seed)*f
		var at := base+Vector3(cos(a)*wide,.1+.45*f*f,sin(a)*wide)
		_puff(at,.26+.42*f,.5*power*sin(PI*minf(1.,f*1.1)),dust_tone.lightened(.1*(i%3)))
	for i in 20:
		var seed := fposmod(sin(i*12.9898)*4375.85,1.)
		var y := fposmod(clock*(.75+.4*seed)+seed,1.)
		if y > rise or y < leave*.8:
			continue
		var a := i*2.39996-flow*TAU*(1.-.3*y)
		var at := base+Vector3(cos(a)*girth(y),y*3.7,sin(a)*girth(y))
		_puff(at,.3+.4*y,.4*power*sin(PI*y),dust_tone)
	for i in 44:
		var seed := fposmod(sin(i*39.425)*4375.85,1.)
		var y := fposmod(clock*(.9+.6*seed)+seed*3.7,1.)
		if y > rise or y < leave*.8:
			continue
		var turned := i*2.39996-flow*TAU*(1.15-.35*y)
		var wide := girth(y)*(1.02+.16*seed)
		var at := base+Vector3(cos(turned)*wide,y*3.8,sin(turned)*wide)
		var b := turned+.2
		var tail := base+Vector3(cos(b)*wide,y*3.8-.06,sin(b)*wide)
		var chip := i%4 == 0
		strike._line(tail,at,(.075 if chip else .036)*power*sin(PI*minf(1.,y+.12)),Color(.16,.10,.13) if chip else (_hot if i%3 == 0 else _red))

## The open hand sweeps through from his right to his left.
func _slap(t: float, ground: Vector3) -> void:
	if t >= 1.:
		return
	var left := 1.-t
	var out := 1.-pow(left,3.)
	var hit: Vector3 = strike.dest+Vector3.UP*.2
	_glow(hit,2.6+1.2*t,strike.accent,.9*pow(left,3.5))
	for i in 26:
		var seed := fposmod(sin(i*12.9898)*4375.85,1.)
		var a := i*2.39996
		var dir := Vector3(1.2+.6*seed,sin(a)*.6+.3,cos(a)*.7+.25).normalized()
		var at: Vector3 = hit+dir*(.15+(1.3+1.4*seed)*out)-Vector3.UP*.9*t*t
		if at.y > ground.y:
			strike._line(at-dir*.5*left,at,.055*left,_hot if i%3 == 0 else _red)
