extends Node3D
## The wrists, coins and ground warning are sampled from one server cast.
const Chain := preload("res://scripts/veyl_chain.gd")
const GOLD := Color("ec9520")
const SOUL := Color("0bc48b")
const COUNT := 8
const RING := .726
var locks: Array[int]
var charge := AudioStreamPlayer3D.new()
var blast := AudioStreamPlayer3D.new()
var charging := false
var aura := MultiMeshInstance3D.new()
var strike: Node3D
var rig: Skeleton3D
var pans: Array[int]
var ports: Array[int]
var field := ShaderMaterial.new()
var mint := ShaderMaterial.new()
var light := OmniLight3D.new()
var coins := MultiMesh.new()
var links := Chain.links(128)
var circle := preload("res://scripts/ground_sigil.gd").new()
var mark := PlaneMesh.new()
var points := PackedVector3Array()

func _ready() -> void:
	strike = get_parent()
	rig = strike.actor._model.find_children("*","Skeleton3D",true,false)[0]
	pans = [rig.find_bone("Wisp-1"),rig.find_bone("Wisp1")]
	ports = [rig.find_bone("Port-1"),rig.find_bone("Port1")]
	locks = [rig.find_bone("Lock-1"),rig.find_bone("Lock1")]
	for sound in [charge,blast]:
		sound.bus = &"Effects"
		sound.unit_size = 17.
		sound.max_distance = 55.
		add_child(sound)
	charge.stream = preload("res://assets/audio/veyl_rattle.wav")
	charge.volume_db = -6.
	blast.top_level = true
	var glow := ShaderMaterial.new()
	glow.shader = preload("res://shaders/veyl_aura.gdshader")
	aura.multimesh = links
	aura.material_override = glow
	aura.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(aura)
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

func cancel() -> void:
	charge.stop()
	charging = false
	links.visible_instance_count = 0
	coins.visible_instance_count = 0

func impact(big:bool) -> void:
	charge.stop()
	charging = false
	var point:Vector3 = strike.global_position if big else strike.to_global(strike.dest)-Vector3.UP*.87
	blast.global_position = point
	blast.volume_db = -1. if big else -3.
	blast.stream = preload("res://assets/audio/veyl_tithe.wav") if big else preload("res://assets/audio/veyl_lash.wav")
	blast.play()
	get_tree().call_group("veyl_reckoning","reap",point,strike.nova_range if big else 3.5,big)
	var game := get_tree().current_scene
	if big and game and game.has_method("landing_tremor"):
		game.landing_tremor(point,1.2)
	elif game and game.has_method("impact_tremor"):
		game.impact_tremor(point,.94 if big else .54)

func sample(p:float,r:float,big:bool,ground:Vector3) -> void:
	aura.visible = not big
	if not strike.landed and not charging and p<.975:
		charging = true
		var draw := 2. if big else 1.55
		charge.pitch_scale = clampf(draw*100./maxf(1.,strike.impact-strike.start),.5,2.)
		charge.play(2.-draw*(1.-p))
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
	# The hand leaves the drum first. The slack uncoils into a high bend
	# that stays on its own side as the weight flies across the target.
	var draw := smoothstep(.29,.41,p)*(1.-smoothstep(.22,.69,r))
	var count := 0
	coins.visible_instance_count = 2 if draw>.001 else 0
	if draw<=.001:
		links.visible_instance_count = 0
		return
	var wind := smoothstep(.43,.71,p)
	var cast := smoothstep(.66,.88,p)
	var cut := smoothstep(.86,1.,p)
	var follow := smoothstep(.0,.52,r)
	var width := .181*draw
	for side in 2:
		var s := side*2.-1.
		var port := joint(ports[side])
		var wide := Vector3(s*5.52,5.51,-.61)
		var high:Vector3 = strike.dest+Vector3(s*2.82,2.38,-1.7)
		var low:Vector3 = strike.dest+Vector3(-s*(2.82+follow),-.72+follow,1.7+.61*follow)
		var tip := joint(locks[side]).lerp(wide,wind).lerp(high,cast).lerp(low,cut)
		var bend := port.lerp(tip,.5).lerp(high,cast)
		var spin := Basis(Vector3.FORWARD,s*(p*9.+r*13.))*Basis(Vector3.RIGHT,PI*.5-.53*cut)
		coins.set_instance_transform(side,Transform3D(spin.scaled(Vector3.ONE*draw*.357),tip))
		points[side] = tip
		var bow := Vector3(s*.43,-.54,.12)*(1.-cast)+Vector3(s*.28,.48,.0)*cast
		count += _links(count,port,bend,bow,width,p*3.+r)
		count += _links(count,bend,tip,Vector3.UP*.13*cut,width,p*4.+r)
		for i in 28:
			var u := fposmod(i*.618+p*1.52,1.)
			var pos := bend.lerp(tip,u) if i%2 else port.lerp(bend,u)+bow*sin(u*PI)
			var drift := Vector3(s*cos(i*2.4),sin(i*1.7)+1.,cos(i*4.7))
			pos += drift*(.13+r*r*3.1)
			strike._line(pos,pos+drift*(.106+.21*r),.052*power,SOUL if i%3 else Color.WHITE)
	links.visible_instance_count = count

func _links(offset:int,a:Vector3,b:Vector3,bow:Vector3,width:float,phase:float) -> int:
	var length := a.distance_to(b)
	if length<.08:
		return 0
	var n := clampi(ceili((length+bow.length())*2.5),1,32)
	Chain.strand(links,offset,n,a,b,bow,width,phase,Color(.018,1.1,.21),Color(.62,1.8,.91))
	return n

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
