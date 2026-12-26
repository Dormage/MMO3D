extends Node3D
## Six wrist bells become a peal. Their landings are fixed to the ground
## while the conductor can still swivel to follow the target.
const COUNT := 6
const SHARDS := 15
const RING := .79
const GOLD := Color(.95,.56,.14)
var swords := preload("res://scripts/vesperion_blades.gd").new()
var wake := preload("res://scripts/vesperion_crystals.gd").new()
var sweep := AudioStreamPlayer3D.new()
var last_cut := -1
var strike: Node3D
var rig: Skeleton3D
var sockets := PackedInt32Array()
var bells := MultiMesh.new()
var centres := PackedVector3Array()
var splinters := PackedVector3Array()
var field := ShaderMaterial.new()
var circle := preload("res://scripts/ground_sigil.gd").new()

func _ready() -> void:
	strike = get_parent()
	rig = strike.actor._model.find_children("*","Skeleton3D",true,false)[0]
	rig.add_child(swords)
	swords.setup(self)
	strike.actor.add_child(wake)
	sweep.stream = preload("res://assets/audio/skill_cut.wav")
	sweep.bus = &"Effects"
	sweep.unit_size = 12.
	sweep.max_distance = 39.
	sweep.volume_db = -12.
	sweep.max_polyphony = 3
	sweep.position.y = 3.5
	add_child(sweep)
	for tag:String in ["-1_1","-1_2","1_2","1_1","1_0","-1_0"]:
		sockets.append(rig.find_bone("Chime"+tag))
	for i in COUNT:
		for j in SHARDS:
			var v:Vector3 = strike._rad(i+j*2.4)
			v.y = 2.26+1.12*sin(j*7.9+i)
			splinters.append(v)
	field.shader = preload("res://shaders/vesperion_rose.gdshader")
	field.set_shader_parameter("ring",RING)
	strike.seal.material_override = field
	strike.seal.mesh = circle
	bells.mesh = _bell()
	bells.transform_format = MultiMesh.TRANSFORM_3D
	centres.resize(COUNT)
	bells.instance_count = COUNT
	bells.visible_instance_count = COUNT
	var batch := MultiMeshInstance3D.new()
	batch.multimesh = bells
	batch.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(batch)

func _bell() -> ArrayMesh:
	# A flared gilt skirt, enamel inlays and a long crystal clapper.
	var art := preload("res://scripts/island_sanctums.gd").new()
	art.st = SurfaceTool.new()
	art.st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var up := Vector3.UP
	var gold := Color("fbad37")
	var blue := Color("115488")
	var white := Color("ffeb99")
	art.shaft(Vector3.ZERO,up*.215,.006,.123,white,1.3,6)
	art.shaft(up*.215,up*.45,.123,.031,gold,1.,6)
	art.shaft(up*.3,up*.37,.59,.56,white,.84,12)
	art.shaft(up*.37,up*.49,.56,.437,gold,.52,12)
	art.shaft(up*.49,up*1.04,.437,.342,blue,.58,12)
	art.shaft(up*1.04,up*1.1,.36,.33,gold,.57,12)
	art.shaft(up*1.1,up*1.26,.33,.13,gold,.3,12)
	art.shaft(up*1.26,up*1.42,.132,.002,white,1.,6)
	for i in 6:
		var v := art.ray(TAU*i/6.)
		var p := up*.77+v*.407
		art.shaft(up*.49+v*.445,p,.018,.089,gold,1.,4)
		art.shaft(p,up*1.041+v*.35,.089,.009,white,.64,4)
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/sanctum.gdshader")
	art.st.set_material(mat)
	art.st.index()
	return art.st.commit()

func impact(_big:bool) -> void:
	# A late observer can enter directly on the downbeat.
	circle.fit(strike,strike.nova_range,COUNT,RING)
	wake.erupt(strike,circle)
	var game := get_tree().current_scene
	if game and game.has_method("landing_tremor"):
		game.landing_tremor(strike.global_position,1.15)
	elif game and game.has_method("impact_tremor"):
		game.impact_tremor(strike.global_position,.81)

func cancel() -> void:
	swords.cancel()
	last_cut = -1
	sweep.stop()

func sample(p:float,r:float,_big:bool,_ground:Vector3) -> void:
	swords.conduct(p,r)
	if strike.landed:
		wake.sample(r*strike.recovery)
	else:
		var cut := floori((p-.68)/.113)
		if cut>last_cut:
			last_cut = cut
			var audio := get_node("/root/GameAudio")
			if not audio.closing and audio.focused and p<.97:
				sweep.pitch_scale = 1.32-.19*cut
				sweep.play()
	var radius:float = strike.nova_range
	circle.fit(strike,radius,COUNT,RING)
	strike.seal.position = Vector3.UP*.13
	strike.seal.global_basis = Basis.from_scale(Vector3(radius,1.,radius))
	field.set_shader_parameter("charge",p)
	field.set_shader_parameter("age",r*strike.recovery if strike.landed else -1.)
	field.set_shader_parameter("tone",strike.primary)
	var axes := global_basis.inverse()
	var drop := pow(smoothstep(.78,1.,p),2.)
	var dissolve := 1.-smoothstep(.08,.58,r)
	for i in COUNT:
		var base := axes*circle.bases[i]
		var wrist := to_local(rig.to_global(rig.get_bone_global_pose(sockets[i]).origin)) if not strike.landed else base
		var start := (.232 if i%3==0 else (.464 if i<3 else 0.))
		var lift := smoothstep(start,start+.245,p)
		var height := 3.78+.52*cos(PI*i)+.25*sin(p*TAU*1.5+i)
		var end := base+Vector3.UP*(height*(1.-drop)+r*2.)
		centres[i] = wrist.lerp(end,lift)
		var pos := centres[i]
		var size := maxf(.001,lift*dissolve)
		var axis := Basis(Vector3.UP,i+p*.97)*Basis(Vector3.RIGHT,.29*sin(i+p*9.)*(1.-drop))
		bells.set_instance_transform(i,Transform3D(axis.scaled(Vector3.ONE*size),pos))
		# Strings retract before the strike, leaving the player visible.
		if not strike.landed:
			var width := .026*lift*(1.-smoothstep(.71,.91,p))
			var prev := wrist
			for j in range(1,6):
				var t := j*.2
				var q := wrist.lerp(pos+Vector3.UP*size*1.42,t)+Vector3.UP*sin(PI*t)*.81
				strike._line(prev,q,width,GOLD)
				prev = q
			var glow := .028*lift
			strike._line(base,pos,glow,strike.primary)
		else:
			_shatter(i,base,axes,r)

func _shatter(i:int,base:Vector3,axes:Basis,r:float) -> void:
	# Ballistic splinters in world space, repeatable on a late sample.
	for j in SHARDS:
		var v := axes*splinters[i*SHARDS+j]
		var speed := v.y
		v.y = 0.
		var tip := base+v*(.17+r*(1.+.38*cos(j)))+Vector3.UP*(.33+(4.*speed*r-13.6*r*r))
		var tail := tip-(v*.34+Vector3.UP*(.22+speed*.16-r*1.27))*(1.-r)
		strike._line(tail,tip,.073*(1.-r),GOLD if j%3==0 else strike.primary)
