extends Node3D
## The wrists, coins and ground warning are sampled from one server cast.
const Chain := preload("res://scripts/veyl_chain.gd")
const GOLD := Color("ec9520")
const SOUL := Color("0bc48b")
const DEBT := Color("ff2f47")
const COUNT := 8
const RING := .726
var strike: Node3D
var rig: Skeleton3D
var pans: Array[int]
var ports: Array[int]
var field := ShaderMaterial.new()
var mint := ShaderMaterial.new()
var light := OmniLight3D.new()
var coins := MultiMesh.new()
var links := Chain.links(COUNT*8)
var circle := preload("res://scripts/ground_sigil.gd").new()
var mark := PlaneMesh.new()
var points := PackedVector3Array()

func _ready() -> void:
	strike = get_parent()
	rig = strike.actor._model.find_children("*","Skeleton3D",true,false)[0]
	pans = [rig.find_bone("Wisp-1"),rig.find_bone("Wisp1")]
	ports = [rig.find_bone("Port-1"),rig.find_bone("Port1")]
	field.shader = preload("res://shaders/veyl_tithe.gdshader")
	strike.seal.material_override = field
	light.light_color = SOUL
	add_child(light)
	var coin := CylinderMesh.new()
	coin.top_radius = 1.
	coin.bottom_radius = 1.
	coin.height = .22
	coin.radial_segments = 24
	coin.rings = 0
	mint.shader = preload("res://shaders/veyl_coin.gdshader")
	coin.material = mint
	coins.mesh = coin
	coins.transform_format = MultiMesh.TRANSFORM_3D
	coins.instance_count = COUNT
	points.resize(COUNT)
	for mesh in [coins,links]:
		var batch := MultiMeshInstance3D.new()
		batch.multimesh = mesh
		batch.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(batch)

func joint(index:int) -> Vector3:
	return to_local(rig.to_global(rig.get_bone_global_pose(index).origin))

func impact(big:bool) -> void:
	var game := get_tree().current_scene
	if game and game.has_method("impact_tremor"):
		game.impact_tremor(strike.global_position if big else strike.to_global(strike.dest),.94 if big else .38)

func sample(p:float,r:float,big:bool,ground:Vector3) -> void:
	var radius:float = strike.nova_range if big else 1.24
	if big:
		circle.fit(strike,radius,COUNT,RING)
	strike.seal.mesh = circle if big else mark
	strike.seal.global_basis = Basis().scaled(Vector3(radius,1.,radius))
	var age:float = r*strike.recovery if strike.landed else -1.
	field.set_shader_parameter("tithe",big)
	field.set_shader_parameter("charge",p)
	field.set_shader_parameter("age",age)
	mint.set_shader_parameter("charge",p)
	mint.set_shader_parameter("age",age)
	var fade := 1.-smoothstep(.38,.96,r)
	var power := smoothstep(.015,.39,p)*fade
	light.visible = p>.61 and r<.52
	if light.visible:
		light.position = (Vector3.ZERO if big else ground)+Vector3.UP*1.41
		light.omni_range = 6. if big else 3.2
		light.light_energy = (4.*exp(-5.*r)*(1.-smoothstep(.36,.52,r))) if strike.landed else smoothstep(.61,.97,p)*1.6
	if big:
		_tithe(p,r,power)
	else:
		_collect(p,r,power)
	_burst(p,r,power,big)

func _tithe(p:float,r:float,power:float) -> void:
	# Two scales toss four coins apiece. They flip face-up and stamp their
	# own marks, regardless of which way Veyl turned during the windup.
	var unturn := global_basis.inverse()
	var drop := smoothstep(.728,1.,p)
	var left := joint(pans[0])
	var right := joint(pans[1])
	coins.visible_instance_count = COUNT
	for i in COUNT:
		var foot := unturn*circle.bases[i]
		var pan := left if i in [2,3,4,5] else right
		var lift := smoothstep(.016,.551,p-.03*(i%4))
		var hover := lift*(1.-drop*drop)
		var flip := (1.-lift)*TAU+.978*(1.-drop)
		var aim := unturn*Basis(Vector3.UP,PI*.5-i*TAU/COUNT)
		var face := aim*Basis(Vector3.RIGHT,flip)
		var point := pan.lerp(foot+Vector3.UP*.15,lift)
		point.y += hover*(2.45+.53*sin(i*2.7+p*8.))+2.28*sin(lift*PI)
		point += aim.x*1.46*sin(lift*PI)
		var size := power*(.31+.616*lift+.196*sin(PI*smoothstep(0.,.39,r)))
		coins.set_instance_transform(i,Transform3D(face.scaled(Vector3.ONE*maxf(.001,size)),point))
		points[i] = point
		if not strike.landed:
			for k in 6:
				var u := fposmod(k/6.+p*1.3,1.)
				var end := pan.lerp(point,u)+Vector3.UP*sin(u*PI)*1.58
				strike._line(end,end.lerp(point,.099),.047*power,SOUL if k%3 else GOLD)
		else:
			for k in 3:
				var ember := point+aim.x*(k-1)*.52
				var tip := ember+Vector3.UP*(.83+2.89*sin(r*PI))*(1. if k==1 else .59)
				strike._line(ember,tip,.123*power,SOUL if k==1 else GOLD)
	var bind := smoothstep(.31,.67,p)*(1.-smoothstep(.036,.29,r))
	links.visible_instance_count = COUNT*8 if bind>.01 else 0
	if bind>.01:
		for i in COUNT:
			Chain.strand(links,i*8,8,points[i],points[(i+1)%COUNT],Vector3.DOWN*.56*(1.-drop),
				.155*bind,p*2.+r*3.,GOLD,SOUL)

func _collect(p:float,r:float,power:float) -> void:
	# Hook the victim from opposite sides, pull taut and reel the stolen
	# light back into the scales during recovery.
	var flight := smoothstep(.535,1.,p)
	var pull := smoothstep(.095,.921,r)
	var travel := flight*flight*(1.-pull)
	var count := 0
	coins.visible_instance_count = 2
	for side in 2:
		var s := side*2.-1.
		var port := joint(ports[side])
		var pan := joint(pans[side])
		var tip:Vector3 = port.lerp(strike.dest,travel)
		var bow := Vector3(s*.43,-.29,0.)*sin(travel*PI)
		tip += Vector3.RIGHT*s*sin(travel*PI)*.74
		var spin := Basis(Vector3.FORWARD,s*(p*9.+r*13.))*Basis(Vector3.RIGHT,PI*.5)
		coins.set_instance_transform(side,Transform3D(spin.scaled(Vector3.ONE*maxf(.001,power*.372)),tip))
		var length := port.distance_to(tip)
		if length>.08:
			var n := clampi(ceili(length*3.),1,32)
			Chain.strand(links,count,n,port,tip,bow,.158*power,p*2.-r*2.,GOLD,DEBT)
			count += n
		for i in 18:
			var u := fposmod(i/18.+p*1.65+r,1.)
			var offset:Vector3 = strike._rad(s*(u*TAU+p*6.+r*8.))*sin(u*PI)*.554
			var soul := tip.lerp(pan,u)+offset if strike.landed else pan.lerp(port,u)+offset
			strike._line(soul,soul.lerp(pan if strike.landed else port,.129),.059*power,SOUL if i%3 else GOLD)
		for j in 3:
			var a := j*TAU/3.+s*(p*7.+r*11.)
			var prev := tip
			for i in 6:
				var u := (i+1)/6.
				var hook := tip+Vector3(cos(a+u),sin(a+u),0.)*sin(u*2.61)*.736*power
				hook.z += u*.49
				strike._line(prev,hook,.114*(1.1-u)*power,SOUL if i<4 else DEBT)
				prev = hook
	links.visible_instance_count = count

func _burst(p:float,r:float,power:float,big:bool) -> void:
	for i in 32:
		var u := fposmod(i*.618+p,1.)
		var axis:Vector3 = strike._rad(i*2.4+p*3.+r)
		var reach:float = strike.nova_range if big else 1.24
		var center:Vector3 = Vector3.UP*.13 if big else strike.dest
		var pos := center+axis*reach*(.54+.381*u)
		var drift := axis.cross(Vector3.UP)*.24+Vector3.UP*(.108+.23*u)
		if strike.landed:
			pos = center+axis*reach*(.33+.63*u)*sqrt(r)
			pos.y += r*(1.-r)*(4.+9.*u)
			drift = axis*.23+Vector3.UP*(.4-r)
		else:
			pos.y += u*u*p*1.39
		strike._line(pos,pos+drift,.067*power,GOLD if i%3 else SOUL)
