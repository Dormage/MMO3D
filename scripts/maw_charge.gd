extends "res://scripts/strike_fx.gd"
## Maw of Dust's charge. He drags himself back, then hurls himself at the victim
## with exponential acceleration behind a vortex in his open mouth.
## Presentation only: the actor keeps its server position, only the model moves,
## and everything is a function of the sampled strike clock.
const BACK := 1.7      # Run-up in metres.
const RUSH := .5       # Windup fraction at which he takes off.
const GROWTH := 4.5    # Same exponent as rush() in tools/build_desert_fauna.py.
const MOUTH := 1.75    # From his base to the jaws at full stretch.
const SAND := Color("d79a4e")
var head: int
var funnel := MeshInstance3D.new()
var vortex := ShaderMaterial.new()
var sun := MeshInstance3D.new()
var burst := ShaderMaterial.new()
var cast := -1.
var room := BACK
var slope := 0.
# The shared shard material brightens its colours, so start below full gold.
var _gold: Color
var _amber: Color

func _ready() -> void:
	prepare(3,40)
	head = rig.find_bone("Head")
	vortex.shader = preload("res://shaders/maw_vortex.gdshader")
	funnel.mesh = _cone()
	funnel.material_override = vortex
	funnel.custom_aabb = AABB(Vector3(-1.5,-1.5,-.5),Vector3(3,3,4))
	burst.shader = preload("res://shaders/maw_burst.gdshader")
	sun.mesh = PlaneMesh.new()
	sun.material_override = burst
	for node in [funnel,sun]:
		node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(node)

func _cone() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for j in 11:
		for i in 33:
			st.set_uv(Vector2(i/32.,j/10.))
			st.add_vertex(Vector3(cos(i*TAU/32.),sin(i*TAU/32.),j*.15))
	for j in 10:
		for i in 32:
			var a := j*33+i
			for k in [a,a+1,a+33,a+1,a+34,a+33]:
				st.add_index(k)
	return st.commit()

## Look behind him once per cast so he never backs into a wall or off a dune.
func _survey() -> void:
	cast = strike.start
	room = BACK
	slope = 0.
	var world := get_world_3d()
	if not world:
		return
	var here: Vector3 = strike.global_position
	var away: Vector3 = -strike.global_basis.z
	var body: float = strike.actor.body_radius
	var ray := PhysicsRayQueryParameters3D.create(here+Vector3.UP*1.1,here+Vector3.UP*1.1+away*(BACK+body),strike.actor.ground_mask)
	ray.exclude = [strike.actor.get_rid()]
	var wall := world.direct_space_state.intersect_ray(ray)
	if not wall.is_empty():
		room = clampf(here.distance_to(wall.position-Vector3.UP*1.1)-body,0.,BACK)
	var behind := here+away*room
	ray.from = behind+Vector3.UP*1.1
	ray.to = behind+Vector3.DOWN*1.5
	var floor_hit := world.direct_space_state.intersect_ray(ray)
	if not floor_hit.is_empty():
		slope = floor_hit.position.y-here.y

static func rush(x: float) -> float:
	return (exp(GROWTH*clampf(x,0.,1.))-1.)/(exp(GROWTH)-1.)

func sample(p: float, r: float, _nova: bool, ground: Vector3) -> void:
	if cast != strike.start:
		_survey()
	clear()
	_gold = Color(strike.accent*.62,1.)
	_amber = Color(strike.primary*.62,1.)
	var reach: float = clampf(strike.length_m-MOUTH,-.75,1.1)
	var start := minf(0.,reach)-room
	var pull := smoothstep(0.,.46,p)
	var dash := rush((p-RUSH)/(1.-RUSH))
	var home := smoothstep(.1,.92,r)
	var along := lerpf(lerpf(start*pull,reach,dash),0.,home)
	var lift: float = slope*pull*(1.-dash)+strike.height*maxf(0.,reach)/strike.length_m*dash*(1.-home)
	strike.actor._model.position = Basis(Vector3.UP,-strike.actor.yaw_offset)*Vector3(0,0,along)+Vector3.UP*(strike.actor.foot_offset+lift)
	# Seconds since the cast began, for dust that outlives the pose.
	var clock: float = p*strike.impact_seconds()+(1.-pow(1.-r,1./1.55))*strike.recovery
	_vortex(p,r,dash)
	sun.visible = strike.landed
	sun.position = ground+Vector3.UP*.03
	sun.scale = Vector3.ONE*2.
	burst.set_shader_parameter("age",r)
	for mat in [vortex,burst]:
		mat.set_shader_parameter("tone",strike.primary)
		mat.set_shader_parameter("edge",strike.accent)
	if settings.options.particles:
		_wake(p,r,clock,start,reach,dash)
	if strike.landed:
		_crash(r,ground)
	else:
		_fangs(p,ground)
	show_batches()
	light.light_color = strike.primary
	light.position = strike.dest if strike.landed else funnel.position
	light.light_energy = 3.*pow(1.-r,2.) if strike.landed else 1.3*smoothstep(.1,.6,p)

func _vortex(p: float, r: float, dash: float) -> void:
	var pose := global_transform.affine_inverse()*rig.global_transform*rig.get_bone_global_pose(head)
	var mouth: Vector3 = pose*Vector3(0,.2,.82)
	funnel.transform = Transform3D(pose.basis,mouth)
	var power := smoothstep(.06,.4,p)*(1.-smoothstep(0.,.16,r))
	funnel.visible = power > .01
	var spin := p*3.5+4.5*p*p*p
	vortex.set_shader_parameter("power",power)
	vortex.set_shader_parameter("spin",spin)
	vortex.set_shader_parameter("reach",(.75+.35*smoothstep(.2,.55,p)+.35*dash)*(1.-.6*smoothstep(.93,1.,p)))
	_glow(mouth-pose.basis.z*.25,1.5+1.2*dash,strike.primary,power*(.35+.4*dash))
	if not settings.options.particles or power < .01:
		return
	# Grit dragged in along the funnel.
	for i in 30:
		var seed := fposmod(sin(i*12.9898)*4375.85,1.)
		var y := 1.-fposmod(p*(2.2+seed)+seed,1.)
		var a := i*2.39996-spin*TAU/3.-1.8*sqrt(y)
		var wide := lerpf(.3,1.7,pow(y,1.25))
		var at := pose*Vector3(cos(a)*wide,.2+sin(a)*wide,.82+y*2.1)
		var b := a+.38
		var tail := pose*Vector3(cos(b)*wide*1.12,.2+sin(b)*wide*1.12,.9+y*2.2)
		strike._line(at,tail,.045*power*sin(PI*minf(1.,y+.15))*(.6+.7*seed),_gold if i%3 == 0 else _amber)

## Sand pushed up as he drags back, then a plume thrown out along the run.
func _wake(p: float, r: float, clock: float, start: float, reach: float, dash: float) -> void:
	var windup: float = strike.impact_seconds()
	for i in 12:
		var f := i/11.
		var age := clock-(.06+.3*f)*windup
		if age <= 0. or age > .5:
			continue
		var t := age/.5
		var side := -1. if i%2 else 1.
		_puff(Vector3(side*(.5+.35*t),.12+.22*t+slope*f,start*smoothstep(0.,.46,.06+.3*f)-.5),.2+.4*t,.5*(1.-t),SAND)
	for i in 20:
		var f := (i+.5)/20.
		# Moment at which the run passes this point.
		var born := RUSH+(1.-RUSH)*log(1.+f*(exp(GROWTH)-1.))/GROWTH
		var age := clock-born*windup
		if age <= 0. or age > .62:
			continue
		var t := age/.62
		var side := -1. if i%2 else 1.
		var out := 1.-pow(1.-t,2.)
		_puff(Vector3(side*(.3+.85*out),.15+.6*out-.35*t*t+slope*(1.-f),lerpf(start,reach,f)-.25),.24+.52*out,.72*(1.-t),SAND.lightened(.12*(i%3)))
	# Streaks of light torn off by the speed.
	var speed := dash*(1.-smoothstep(0.,.3,r))
	if speed < .03:
		return
	var body: Vector3 = strike.actor._model.position
	for i in 12:
		var a := i*TAU/12.+.3
		var at := body+Vector3(cos(a)*.85,1.05+sin(a)*.8,.7-.5*(i%3))
		strike._line(at,at-Vector3.BACK*(.5+1.5*speed)*(.6+.4*(i%2)),.030*speed,_gold if i%2 else _amber)

## Teeth of golden sand rise round the victim and shut on the contact tick.
func _fangs(p: float, ground: Vector3) -> void:
	var rise := smoothstep(.5,.92,p)
	var shut := smoothstep(.86,1.,p)
	for i in 10:
		var spoke: Vector3 = strike._rad(i*TAU/10.)
		var base := ground+spoke*(1.-.25*shut)
		strike._line(base,base+Vector3.UP*(.15+.75*rise)-spoke*(.05+.55*shut),.1*rise,_gold if i%2 else _amber)

func _crash(r: float, ground: Vector3) -> void:
	var left := 1.-r
	var out := 1.-pow(left,3.)
	_glow(strike.dest,3.2+1.4*r,strike.primary,.8*pow(left,2.4))
	# The teeth shatter outwards.
	for i in 10:
		var spoke: Vector3 = strike._rad(i*TAU/10.)
		var base := ground+spoke*(.75+1.1*out)+Vector3.UP*(1.5*out*left+.05)
		var tilt := (Vector3.UP*(1.-1.6*r)+spoke*(1.8*r-.6)).normalized()
		strike._line(base,base+tilt*.6*left,.09*left,_gold if i%2 else _amber)
	if not settings.options.particles:
		return
	for i in 26:
		var seed := fposmod(sin(i*78.233)*4375.85,1.)
		var v: Vector3 = strike._rad(i*2.39996)*(.7+1.3*seed)+Vector3.UP*(1.5+1.9*fposmod(seed*7.3,1.))
		var at: Vector3 = strike.dest+v*out*.8-Vector3.UP*2.6*r*r
		if at.y > ground.y:
			strike._line(at,at-(v*left-Vector3.UP*3.*r)*.13,.042*left,_gold if i%3 else _amber)
	for i in 8:
		var spoke: Vector3 = strike._rad(i*TAU/8.+.2)
		_puff(ground+spoke*(.4+1.2*out)+Vector3.UP*(.15+.3*out),.3+.45*out,.6*left*left,SAND)
