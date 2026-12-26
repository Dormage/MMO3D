extends Node3D
## One combat clock drives the jackal's breath, dial, sundial and twelve falling
## obelisks. The nova stays aligned to the dunes when the king turns to aim.
const GOLD := Color(1.,.616,.124)
const FIRE := Color(1.,.156,.027)
const LAPIS := Color(.042,.76,.96)
const COUNT := 12
const RING := .823
var strike: Node3D
var rig: Skeleton3D
var muzzle: int
var dial: int
var pillars := MultiMesh.new()
var batch := MultiMeshInstance3D.new()
var light := OmniLight3D.new()
var field := ShaderMaterial.new()
var corona := ShaderMaterial.new()
var fire := ShaderMaterial.new()
var sun := MeshInstance3D.new()
var jet := MeshInstance3D.new()
var mark := PlaneMesh.new()
var sand := preload("res://scripts/ground_sigil.gd").new()
var bases := PackedVector3Array()
const Storm := preload("res://scripts/kharoz_storm.gd")
var wind := Storm.batch(26)
var charge := AudioStreamPlayer3D.new()
var blast := AudioStreamPlayer3D.new()
var charging := false
var palms: Array[int]

func _ready() -> void:
	strike = get_parent()
	rig = strike.actor._model.find_children("*","Skeleton3D",true,false)[0]
	muzzle = rig.find_bone("Muzzle")
	dial = rig.find_bone("Dial")
	palms = [rig.find_bone("Palm1"),rig.find_bone("Palm-1")]
	add_child(wind)
	add_child(charge)
	add_child(blast)
	for sound in [charge,blast]:
		sound.bus = &"Effects"
		sound.max_distance = 56.
		sound.unit_size = 18.
	charge.stream = preload("res://assets/audio/kharoz_eclipse.wav")
	charge.volume_db = -6.
	blast.top_level = true
	field.shader = preload("res://shaders/kharoz_sand.gdshader")
	strike.seal.material_override = field
	corona.shader = preload("res://shaders/kharoz_corona.gdshader")
	sun.mesh = QuadMesh.new()
	sun.material_override = corona
	sun.extra_cull_margin = 2.
	var cylinder := CylinderMesh.new()
	cylinder.height = 1.
	cylinder.top_radius = .65
	cylinder.bottom_radius = 1.
	cylinder.radial_segments = 14
	cylinder.rings = 0
	cylinder.cap_bottom = false
	cylinder.cap_top = false
	jet.mesh = cylinder
	fire.shader = preload("res://shaders/kharoz_fire.gdshader")
	jet.material_override = fire
	light.light_color = Color("ffac36")
	add_child(light)
	pillars.mesh = _obelisk()
	pillars.transform_format = MultiMesh.TRANSFORM_3D
	pillars.instance_count = COUNT
	batch.multimesh = pillars
	for node:GeometryInstance3D in [batch,jet,sun]:
		node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(node)

func _obelisk() -> ArrayMesh:
	var art := preload("res://scripts/island_sanctums.gd").new()
	art.st = SurfaceTool.new()
	art.st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var up := Vector3.UP
	var gold := Color("ea982d")
	var blue := Color("06bed1")
	art.shaft(Vector3.ZERO,up*.184,.001,.476,gold,.4,4)
	art.shaft(up*.18,up*.83,.488,.33,Color("22123a"),.09,4)
	for h:float in [.19,.26,.69,.79]:
		var radius := .556-.23*h
		art.shaft(up*h,up*(h+.034),radius,radius-.015,gold,.64,4)
	art.shaft(up*.81,up,.36,.001,Color("ffbb3c"),1.35,4)
	for j in 4:
		var side := art.ray(j*PI*.5)
		var right := up.cross(side)
		var p := side*.303+up*.48
		art.shaft(p-up*.16+side*.031,p,.007,.109,blue,1.8,4)
		art.shaft(p,p+up*.151-side*.022,.109,.002,blue,1.8,4)
		for s:float in [-1.,1.]:
			art.shaft(p+right*s*.211-up*.23+side*.043,p+right*s*.156+up*.22-side*.033,.022,.011,gold,1.,4)
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/sanctum.gdshader")
	art.st.set_material(mat)
	art.st.index()
	return art.st.commit()

func joint(index:int) -> Vector3:
	return to_local(rig.to_global(rig.get_bone_global_pose(index).origin))

func silence_charge() -> void:
	charging = false
	charge.stop()
	wind.multimesh.visible_instance_count = 0

func impact(big:bool) -> void:
	silence_charge()
	var point := strike.global_position if big else strike.to_global(strike.dest)-Vector3.UP*.87
	blast.global_position = point
	blast.stream = preload("res://assets/audio/kharoz_nova.wav") if big else preload("res://assets/audio/kharoz_verdict.wav")
	blast.volume_db = -1. if big else -4.
	blast.play()
	get_tree().call_group("kharoz_dunes","erupt",point,strike.nova_range*1.26 if big else 3.65,big)
	var game := get_tree().current_scene
	if big and game and game.has_method("landing_tremor"):
		game.landing_tremor(point,1.26)
	elif game and game.has_method("impact_tremor"):
		game.impact_tremor(point,1. if big else .4)

func _windup(p:float,big:bool) -> void:
	if not charging and p<.975:
		charging = true
		var length := 2. if big else 1.55
		charge.pitch_scale = clampf(length*100./maxf(1.,strike.impact-strike.start),.5,2.)
		charge.play(2.-length*(1.-p))
		var count := 26 if big else 16
		for i in count:
			Storm.place(wind,i,Vector3.ZERO,0,1.23 if big else .81)
		wind.multimesh.visible_instance_count = count
	wind.multimesh.mesh.material.set_shader_parameter("age",p)

func sample(p:float,r:float,big:bool,ground:Vector3) -> void:
	if not strike.landed:
		_windup(p,big)
	var center := Vector3.UP*.13 if big else ground
	var radius:float = strike.nova_range if big else 1.15
	if big:
		sand.fit(strike,radius,COUNT,RING)
		bases = sand.bases
	strike.seal.mesh = sand if big else mark
	strike.seal.global_basis = Basis().scaled(Vector3(radius,1.,radius))
	field.set_shader_parameter("charge",p)
	field.set_shader_parameter("age",r*strike.recovery if strike.landed else -1.)
	field.set_shader_parameter("nova",big)
	corona.set_shader_parameter("phase",p+r)
	corona.set_shader_parameter("nova",big)
	var fade := 1.-smoothstep(.42,.98,r)
	var power := smoothstep(.015,.55,p)
	var focus:Vector3
	pillars.visible_instance_count = COUNT if big else 0
	batch.visible = big and power>.001 and fade>.001
	jet.visible = false
	if big:
		var crown := joint(dial)
		var drop := smoothstep(.758,1.,p)
		focus = crown.lerp(center+Vector3.UP*.41,drop*drop)
		_obelisks(crown,p,r,fade)
		if not strike.landed:
			# Stream sparks from each palm into the eclipse as the arms rise.
			for palm in palms:
				var hand := joint(palm)
				for i in 12:
					var f := fposmod(i*.08333+p*2.7,1.)
					var pos := hand.lerp(crown,f)+Vector3.UP*1.47*sin(f*PI)
					strike._line(pos,pos.lerp(crown,.085),.075*p,GOLD if i%3 else FIRE)
	else:
		var mouth := joint(muzzle)
		var flight := smoothstep(.64,1.,p)
		focus = mouth.lerp(strike.dest,flight*flight)
		_breath(mouth,focus,p,r,power)
	sun.position = focus
	var weight := power*(1.-smoothstep(.075,.52,r))
	sun.visible = weight>.001
	sun.scale = Vector3.ONE*(7.9 if big else 3.5)*maxf(.001,weight)*(1.+r*2.)
	corona.set_shader_parameter("strength",weight)
	light.visible = p>.78 and r<.46
	if light.visible:
		light.position = center+Vector3.UP if strike.landed else focus
		light.omni_range = 9. if big else 4.
		light.light_energy = 7.*exp(-5.*r)*(1.-smoothstep(.31,.46,r)) if strike.landed else smoothstep(.78,.97,p)*2.
	for i in 48:
		var f := fposmod(i*.618+p,1.)
		var axis:Vector3 = strike._rad(i*2.4+p*p*4.+r)
		var pos := center+axis*radius*(.54+.4*f)
		pos.y += f*f*p*1.4
		if strike.landed:
			pos = center+axis*radius*(.53+f*.42)*sqrt(r)
			pos.y += r*(1.-r)*(4.+7.*f)
		var drift := axis.cross(Vector3.UP)*.24 if not strike.landed else axis*.21+Vector3.UP*(.33-r)
		strike._line(pos,pos+drift,.056*fade*p,GOLD if i%3 else FIRE)

func _breath(mouth:Vector3,tip:Vector3,p:float,r:float,power:float) -> void:
	var aim:Vector3 = strike.dest-mouth
	var side := aim.cross(Vector3.UP).normalized()
	if side.is_zero_approx():
		side = Vector3.RIGHT
	var normal := side.cross(aim).normalized()
	var fade := 1.-smoothstep(.08,.51,r)
	if mouth.distance_squared_to(tip)>.012 and fade>.001:
		jet.visible = true
		var size := .55*fade
		jet.transform = Transform3D(Basis(side*size,tip-mouth,normal*size),mouth.lerp(tip,.5))
		fire.set_shader_parameter("phase",p+r)
		strike._line(mouth,tip,.217*fade,Color("fff2b0"))
	for j in 3:
		var prev := mouth
		for i in 17:
			var u := (i+1)/17.
			var a := j*TAU/3+(p+r)*9.-u*6.
			var axis := side*cos(a)+normal*sin(a)
			var pos := mouth.lerp(tip,u)+axis*sin(u*PI)*(.484+.48*(1.-p))*power
			strike._line(prev,pos,.05*power*fade,LAPIS if j==0 else GOLD)
			prev = pos

func _obelisks(crown:Vector3,p:float,r:float,fade:float) -> void:
	var lift := smoothstep(.14,.66,p)
	var drop := smoothstep(.736,1.,p)
	var size := maxf(.001,smoothstep(.04,.44,p)*fade)
	var unturn := global_basis.inverse()
	for i in COUNT:
		var a := i*TAU/COUNT
		var h := 2.67+.78*(i%2)
		var hover := lift*(1.-drop*drop)*(1.55+.45*sin(a*3.+p*8.))
		var foot := unturn*bases[i]+Vector3.UP*hover
		var rise := 1.+.18*sin(PI*smoothstep(.0,.36,r))
		var basis := unturn*Basis(Vector3.UP,.785-a+lift*PI*.5)
		pillars.set_instance_transform(i,Transform3D(basis.scaled_local(Vector3(size,h*rise*size,size)),foot))
		var peak := foot+Vector3.UP*h*rise*size
		if not strike.landed:
			var start := crown+Vector3(cos(a+p*2.),sin(a+p*2.),0)*1.98
			for j in 5:
				var f := fposmod(j*.2+p*1.6,1.)
				var spark := start.lerp(peak,f)+Vector3.UP*sin(f*PI)*1.65
				strike._line(spark,spark.lerp(peak,.112),.059*p,GOLD if j else LAPIS)
		else:
			strike._line(peak,peak+Vector3.UP*fade*(1.72+3.*r),.184*fade,GOLD)
			var next := unturn*bases[(i+1)%COUNT]+Vector3.UP*(2.67+.78*((i+1)%2))*rise*size
			strike._line(peak,next,.066*fade,FIRE)
