extends "res://scripts/strike_fx.gd"
## Cloudhart's attack. He rears up while his antlers charge red from root to tip,
## then drops head first. The blow drives a wall of air out from where it lands.
## Presentation only: nobody is moved by it.
const SLAM := .64  # Windup fraction, shared with hart() in build_sky_fauna.py.
const REACH := 2.3 # From his feet to the middle of the lowered antlers.
const RED := Color("ff1a12")
const HOT := Color("ff3a26")
const AIR := Color("eefaff")
const LEAF := [Color("2f8f66"),Color("63b98a"),Color("c9b25a")]
# Antler points on the head bone: fork, middle and tip of the right beam.
const BEAM := [Vector3(.37,.58,.04),Vector3(.62,.82,-.09),Vector3(.61,1.42,-.50)]
var head: int
var horns: Array[Array] = [] # [material, base colour, level]
var trails := []
var dome := MeshInstance3D.new()
var air := ShaderMaterial.new()
var ring := MeshInstance3D.new()
var wind := ShaderMaterial.new()

func _ready() -> void:
	prepare(8,16)
	head = rig.find_bone("Head")
	for part: MeshInstance3D in strike.actor._model.find_children("*","MeshInstance3D",true,false):
		for i in part.mesh.get_surface_count():
			var base := part.get_active_material(i) as StandardMaterial3D
			if not base or not base.resource_name.begins_with("Antler"):
				continue
			# Own copy, so one charging stag does not light up the whole herd.
			var mat: StandardMaterial3D = base.duplicate()
			var glow := base.emission*base.emission_energy_multiplier if base.emission_enabled else Color.BLACK
			mat.emission_enabled = true
			mat.emission_energy_multiplier = 1.
			mat.emission = glow
			part.set_surface_override_material(i,mat)
			horns.append([mat,base.albedo_color,int(base.resource_name.substr(6,1)),glow])
	for i in 2:
		var trail := preload("res://scripts/swing_trail.gd").new()
		add_child(trail)
		trail.setup(RED,HOT)
		trails.append(trail)
	air.shader = preload("res://shaders/air_push.gdshader")
	var shell := SphereMesh.new()
	shell.radius = 1.
	shell.height = 1.
	shell.is_hemisphere = true
	shell.radial_segments = 40
	shell.rings = 10
	dome.mesh = shell
	dome.material_override = air
	wind.shader = preload("res://shaders/air_ring.gdshader")
	ring.mesh = PlaneMesh.new()
	ring.material_override = wind
	for node in [dome,ring]:
		node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		node.hide()
		add_child(node)
	for mat in [air,wind]:
		mat.set_shader_parameter("tone",AIR)
	wind.set_shader_parameter("hot",RED)

static func slam(p: float) -> float:
	return (exp(3.5*clampf((p-SLAM)/(1.-SLAM),0.,1.))-1.)/(exp(3.5)-1.)

## Called when the attack ends or is interrupted.
func rest() -> void:
	_charge(0.,0.)
	for trail in trails:
		trail.cut()
	strike.actor._model.position = Vector3.UP*strike.actor.foot_offset

func _charge(level: float, flicker: float) -> void:
	for row in horns:
		# The colour climbs: fork first, then the tines, then the tips.
		var power := smoothstep(row[2]*.24,row[2]*.24+.46,level)
		row[0].albedo_color = row[1].lerp(Color(.36,.0,.0),power)
		# Any brighter and the tone mapping turns the red orange.
		row[0].emission = row[3].lerp(Color(.5+.3*flicker,.0,.0),power)

func sample(p: float, r: float, _nova: bool, ground: Vector3) -> void:
	clear()
	var clock: float = p*strike.impact_seconds()+(1.-pow(1.-r,1./1.55))*strike.recovery
	var fall := slam(p)
	var level := smoothstep(.12,.60,p)*(1.-smoothstep(.05,.7,r))
	_charge(level,.35*sin(clock*46.)*level)
	# The clip carries him forward; this fits the last stretch to the victim.
	var along: float = clampf(strike.length_m-REACH,-.95,.45)*fall*(1.-smoothstep(.22,.95,r))
	var lift: float = strike.height*along/strike.length_m
	strike.actor._model.position = Basis(Vector3.UP,-strike.actor.yaw_offset)*Vector3(0,0,along)+Vector3.UP*(strike.actor.foot_offset+lift)
	var tips: Array[Vector3] = []
	for i in 2:
		var side := i*2.-1.
		var flip := Vector3(side,1,1)
		var tip := _point(head,BEAM[2]*flip)
		tips.append(tip)
		if p > SLAM and r < .15:
			trails[i].follow(_point(head,BEAM[0]*flip),tip,clock,1.-r/.15)
		else:
			trails[i].cut()
		_glow(tip,.45+.4*level,RED,level*.4)
		_glow(_point(head,BEAM[1]*flip),.5+.3*level,RED,level*.25)
	if settings.options.particles:
		_gather(p,level*(1.-fall),tips,clock)
	_blast(r,ground,tips)
	show_batches()
	light.light_color = RED
	light.position = (tips[0]+tips[1])*.5
	light.light_energy = 1.*level+1.3*fall*(1.-r)*(1.-r)

## Red sparks climb his body into the antlers and arc from beam to beam.
func _gather(p: float, power: float, tips: Array[Vector3], clock: float) -> void:
	if power < .02:
		return
	var red := Color(RED*.62,1.)
	var hot := Color(HOT*.62,1.)
	var crown := (tips[0]+tips[1])*.5
	for i in 26:
		var seed := fposmod(sin(i*12.9898)*4375.85,1.)
		var f := fposmod(p*2.4+seed,1.)
		var a := i*2.39996+f*5.
		var from: Vector3 = strike._rad(a)*(.7+.5*seed)+Vector3.UP*.15
		var at: Vector3 = from.lerp(crown+strike._rad(a)*.4,f*f)
		strike._line(at,at+(crown-from).normalized()*(.08+.14*f),.03*power*sin(PI*f),hot if i%3 == 0 else red)
	# A new jagged arc a dozen times a second.
	var beat := floorf(clock*14.)
	var last := tips[0]
	for i in range(1,6):
		var next: Vector3 = tips[0].lerp(tips[1],i/5.)
		if i < 5:
			next += Vector3(0,sin(beat*7.1+i*4.3),sin(beat*3.7+i*2.9))*.16
		strike._line(last,next,.022*power,hot)
		last = next

func _blast(r: float, ground: Vector3, tips: Array[Vector3]) -> void:
	dome.visible = strike.landed and r < .72
	ring.visible = strike.landed
	if not strike.landed:
		return
	var left := 1.-r
	var out := 1.-pow(left,3.)
	var age := clampf(r/.72,0.,1.)
	dome.position = ground
	var size := .35+2.1*(1.-pow(1.-age,2.6))
	dome.scale = Vector3(size,size*.72,size)
	air.set_shader_parameter("age",age)
	air.set_shader_parameter("bend",0. if settings.quality == 1 else 1.)
	ring.position = ground+Vector3.UP*.03
	ring.scale = Vector3.ONE*2.7
	wind.set_shader_parameter("age",r)
	_glow(strike.dest,2.3+1.2*r,RED,.8*pow(left,3.5))
	_glow(strike.dest,1.6,AIR,pow(left,6.))
	# Hard lines of air shooting outwards, low over the ground.
	for i in 20:
		var seed := fposmod(sin(i*78.233)*4375.85,1.)
		var spoke: Vector3 = strike._rad(i*TAU/20.+.2*seed)
		var at: Vector3 = ground+spoke*(.4+(1.5+.9*seed)*out)+Vector3.UP*(.18+.9*seed)
		strike._line(at-spoke*(.55*left),at,.022*left,Color(AIR*.6,1.))
	if not settings.options.particles:
		return
	# Torn grass and leaves tumble away with it.
	for i in 26:
		var seed := fposmod(sin(i*12.9898)*4375.85,1.)
		var spoke: Vector3 = strike._rad(i*2.39996)
		var at: Vector3 = ground+spoke*(.35+(1.3+1.4*seed)*out)+Vector3.UP*(.1+(1.1+1.4*seed)*sin(PI*minf(1.,r*1.05))*.55)
		var tumble := Vector3(sin(i+r*11.),cos(i*2.+r*13.),sin(i*3.+r*9.)).normalized()
		strike._line(at-tumble*.07,at+tumble*.07,.035*smoothstep(0.,.25,left),Color(LEAF[i%3]*.75,1.))
	for i in 12:
		var spoke: Vector3 = strike._rad(i*TAU/12.+.13)
		_puff(ground+spoke*(.4+1.7*out)+Vector3.UP*(.14+.25*out),.22+.42*out,.2*left*left,Color("d8e6dc"))
