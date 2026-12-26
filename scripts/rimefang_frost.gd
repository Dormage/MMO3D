extends Node3D
## White ice eruption. All geometry is sampled from one timeline in server ticks.
var boss
var start := -1.0
var impact := -1.0
var maw := false
var next_maw := false
var light := OmniLight3D.new()
var released := false
var local_time := 0.0
var radius := 0.0
var blades := MultiMesh.new()
var splinters := MultiMesh.new()
var field := ShaderMaterial.new()
var rig: Skeleton3D
var muzzle: int
var mist := MultiMesh.new()
var gale := ShaderMaterial.new()
var currents := MultiMesh.new()
var stars := MultiMesh.new()
var howl := AudioStreamPlayer3D.new()
var crash := AudioStreamPlayer3D.new()
var howling := false

func _ready() -> void:
	boss = get_parent()
	top_level = true
	hide()
	set_physics_process(false)
	var disc := MeshInstance3D.new()
	disc.mesh = PlaneMesh.new()
	field.shader = preload("res://scripts/rimefang_frost.gdshader")
	disc.material_override = field
	disc.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(disc)
	_batch(blades,24,_fang_mesh())
	_batch(splinters,192,_flake_mesh(),true)
	var ribbon := PlaneMesh.new()
	ribbon.subdivide_depth = 32
	ribbon.subdivide_width = 2
	gale.shader = preload("res://shaders/rimefang_gale.gdshader")
	ribbon.material = gale
	_batch(currents,18,ribbon,true)
	for i in currents.instance_count:
		currents.set_instance_transform(i,Transform3D.IDENTITY)
	var star := QuadMesh.new()
	var shine := ShaderMaterial.new()
	shine.shader = preload("res://shaders/prismarch_glare.gdshader")
	star.material = shine
	stars.use_colors = true
	_batch(stars,25,star,true)
	for source in [howl,crash]:
		source.bus = &"Effects"
		source.unit_size = 18.
		source.max_distance = 55.
		add_child(source)
	howl.stream = preload("res://assets/audio/rimefang_howl.wav")
	howl.volume_db = -6.
	var puff := QuadMesh.new()
	var vapor := ShaderMaterial.new()
	vapor.shader = preload("res://shaders/rimefang_mist.gdshader")
	puff.material = vapor
	mist.use_custom_data = true
	_batch(mist,36,puff,true)
	rig = boss._model.find_children("*","Skeleton3D",true,false)[0]
	muzzle = rig.find_bone("Breath")
	light.light_color = Color("71dcff")
	add_child(light)
	light.position.y = 1.4

func _batch(batch: MultiMesh, count: int, shape: Mesh, decorative := false) -> void:
	batch.mesh = shape
	batch.transform_format = MultiMesh.TRANSFORM_3D
	batch.instance_count = count
	batch.visible_instance_count = 0
	var node := MultiMeshInstance3D.new()
	node.multimesh = batch
	node.extra_cull_margin = 10. if batch == currents else 1.
	if decorative:
		node.add_to_group("particle_emitters")
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(node)

func _fang_mesh() -> ArrayMesh:
	# Hand-cut cross sections. The tips hook in toward the centre of the bite.
	var mesh := SurfaceTool.new()
	mesh.begin(Mesh.PRIMITIVE_TRIANGLES)
	var ice := ShaderMaterial.new()
	ice.shader = preload("res://shaders/rimefang_fang.gdshader")
	mesh.set_material(ice)
	var profile := [Vector3(.52,-.08,0.),Vector3(.49,.27,.078),
		Vector3(.312,.655,.003),Vector3(.161,.86,-.157),Vector3(.003,1.,-.51)]
	for side in 6:
		for band in 4:
			for corner in [0,1,2,2,1,3]:
				var u:int = corner%2
				var ring:Vector3 = profile[band+(corner>>1)]
				var a := (side+u)*TAU/6.
				var shade := .49+.37*sin(side*3.86+band*.36)
				mesh.set_color(Color(shade,0.,0.))
				mesh.set_uv(Vector2(u,ring.y))
				mesh.add_vertex(Vector3(cos(a)*ring.x,ring.y,sin(a)*ring.x+ring.z))
	return mesh.commit()

func _flake_mesh() -> ArrayMesh:
	var mesh := SurfaceTool.new()
	mesh.begin(Mesh.PRIMITIVE_TRIANGLES)
	var ice := StandardMaterial3D.new()
	ice.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	ice.cull_mode = BaseMaterial3D.CULL_DISABLED
	ice.vertex_color_use_as_albedo = true
	mesh.set_material(ice)
	for i in 4:
		var a := Vector3.RIGHT.rotated(Vector3.UP,i*TAU/4.)*.52
		var b := a.rotated(Vector3.UP,TAU/4.)
		for point:Vector3 in [a,b,Vector3.UP,b,a,Vector3.DOWN*.43]:
			mesh.set_color(Color("6bedff") if i%2 else Color("deffff"))
			mesh.add_vertex(point)
	return mesh.commit()

func begin_local() -> void:
	local_time = 0
	boss.impact_delay = 2. if next_maw else 1.
	boss.attack_damage = 78 if next_maw else 38
	_begin(0,boss.impact_delay*100,(5. if next_maw else boss.attack_reach)+boss.body_radius,next_maw)
	next_maw = not next_maw
	set_physics_process(true)

func _physics_process(delta: float) -> void:
	local_time += delta*100
	_draw_phase(local_time)

func _begin(first: float, last: float, reach: float, big := false) -> void:
	howl.stop()
	howling = false
	currents.visible_instance_count = 0
	stars.visible_instance_count = 0
	gale.set_shader_parameter("reach",reach)
	maw = big
	field.set_shader_parameter("maw",maw)
	light.omni_range = reach+1.
	light.light_energy = 0.
	start = first
	impact = last
	released = false
	blades.visible_instance_count = 0
	mist.visible_instance_count = 0
	splinters.visible_instance_count = 0
	field.set_shader_parameter("burst",false)
	field.set_shader_parameter("phase",-1.)
	radius = reach
	global_position = boss.global_position + Vector3.UP*.12
	rotation.y = boss.rotation.y
	get_child(0).scale = Vector3(reach,1,reach)
	boss.combat_pose("nova" if maw else "attack",(last-first)*.01+.8,true)
	show()

func release(tick: float, big := false) -> void:
	if boss._dead or (released and impact == tick):
		return
	if not visible or impact != tick:
		_begin(tick-(200 if big else 100),tick,(5. if big else boss.attack_reach)+boss.body_radius,big)
	howl.stop()
	howling = false
	crash.stream = preload("res://assets/audio/rimefang_maw.wav") if maw else preload("res://assets/audio/rimefang_paw.wav")
	crash.volume_db = -1. if maw else -4.
	crash.play()
	if maw:
		get_tree().call_group("winter_surfaces","freeze_at",global_position,radius)
	var game := get_tree().current_scene
	if maw and game and game.has_method("landing_tremor"):
		game.landing_tremor(global_position,1.23)
	elif game and game.has_method("impact_tremor"):
		game.impact_tremor(global_position,.95 if maw else .37)
	released = true

func stop_cast() -> void:
	if not visible:
		return
	howl.stop()
	howling = false
	hide()
	set_physics_process(false)
	boss.boss_motion.sample(0.,0.,false)
	if not boss._dead and boss._player.current_animation in [boss._clips.attack,boss._clips.nova]:
		boss._emote_time = 0
		boss._play_idle()

func sample(now: float, cast: Dictionary) -> void:
	if boss._dead:
		stop_cast()
		return
	if not cast.is_empty() and (cast.start != start or (not visible and now < cast.end)):
		_begin(cast.start,cast.end,cast.reach,cast.get("key","")=="winters_maw")
	if visible and cast.is_empty() and not released:
		stop_cast()
	if visible:
		_draw_phase(now)

func _draw_phase(now: float) -> void:
	var t := (now-impact)*.01
	if boss._dead or t >= .8:
		stop_cast()
		return
	if released:
		t = maxf(0.,t)
	else:
		t = minf(t,-.001)
		global_position = boss.global_position + Vector3.UP*.12
		rotation.y = boss.rotation.y
	var p := clampf((now-start)/maxf(1,impact-start),0,1)
	if maw and not released and not howling and p < .975:
		howling = true
		howl.pitch_scale = clampf(200./maxf(1.,impact-start),.5,2.)
		howl.play(2.*p)
	# The forepaw plants at frame 30, the bite closes at frame 60.
	# Both take another 24 frames to settle. Easing is authored in the rig.
	var contact := 2. if maw else 1.
	var pose := contact+clampf(t,0.,.799) if released else contact*p
	# One short flash catches the stone under each eruption, without shadows.
	light.light_energy = (5.1 if maw else 2.2)*exp(-5.*t) if released else p*p*1.6
	boss.boss_motion.sample(p,clampf(t/.8,0.,1.),maw)
	if boss._player.current_animation == (boss._clips.nova if maw else boss._clips.attack):
		boss._emote_time = maxf(.04,.8-t)
		boss._player.seek(pose,true)
	if boss._model_sleeping:
		return
	var phase := t if released else p-1.
	field.set_shader_parameter("phase",phase)
	field.set_shader_parameter("burst",released)
	_teeth(t)
	_snow(p,t)
	_fog(p,t)

func _socket(i:int) -> float:
	return (PI if i>=12 else 0.)+((i%12)/11.-.5)*2.65

func _teeth(t:float) -> void:
	blades.visible_instance_count = 24 if released else 0
	if not released:
		return
	for i in 24:
		var tooth := _tooth_transform(i,t)
		blades.set_instance_transform(i,tooth)
		_glint(i+1,tooth*Vector3(0,1,-.51),.43*tooth.basis.y.length())

func _glint(i: int, pos: Vector3, size: float) -> void:
	stars.set_instance_transform(i,Transform3D(Basis.from_scale(Vector3.ONE*maxf(.001,size)),pos))
	stars.set_instance_color(i,Color(.13,.74,1.,minf(1.,size)))

func _tooth_transform(i:int,t:float) -> Transform3D:
	var a := i*TAU/24.
	var dist := .51+.33*(i%2)+.048*sin(i*7.7)
	var tilt := .77
	var height := 1.47+.61*cos(i*TAU/4.)+.39*sin(i*8.6)
	var width := .54
	var delay := .109*(dist-.44)
	if maw:
		# Send the bite down the two arcs from the hinge to the canines.
		var u := (i%12)/11.
		a = _socket(i)
		dist = .84
		delay = .076*sin(PI*u)
		tilt = .057-.796*smoothstep(.062,.345,t-delay*.63)
		height = 1.73+1.57*sin(PI*u)+.33*cos(i*4.)
		if i%12 in [3,8]:
			height += 2.34
		height *= 1.22
		width = .94+.23*sin(PI*u)
	var rise := 1.-pow(1.-clampf((t-delay)/.154,0.,1.),3.)
	var shatter := smoothstep(.33+delay,.76,t)
	var radial := Basis(Vector3.UP,a)
	var base := radial*Basis(Vector3.RIGHT,tilt)
	var pos := radial.z*radius*dist
	pos.y = -.035-.31*shatter
	width *= rise*(1.-shatter)
	var scale := Vector3(width,height*rise*(1.-shatter),width)
	return Transform3D(base.scaled_local(scale),pos)

func _snow(p:float,t:float) -> void:
	splinters.visible_instance_count = splinters.instance_count
	for i in splinters.instance_count:
		var a := i*2.4
		var axis := Vector3(sin(a),0,cos(a))
		# Keep radial distance independent of the golden-angle spacing.
		var f := fposmod(i*.75487766,1.)
		var h := fposmod(i*.41357,1.)
		var pos := axis*radius*(.26+.7*f)
		var size := .076 if maw else .056
		if not released:
			pos = pos.rotated(Vector3.UP,p*p*3.)*(1.-.7*p)
			pos.y = fposmod(h+p,1)*(4. if maw else 2.)
			size *= .25+.78*p
			if maw and i<48:
				var slot := i%24
				var angle := _socket(slot)
				var lift := smoothstep(.2+.02*(slot%12),.86,p)
				pos = Vector3(sin(angle),0,cos(angle))*radius*.84
				pos.y = .076+lift*(.41 if i<24 else .245)
				var scale := Vector3(.195,.52,.195) if i<24 else Vector3(.096,.26,.096)
				var tilt := Basis(Vector3.UP,angle)*Basis(Vector3.RIGHT,-.42)
				splinters.set_instance_transform(i,Transform3D(tilt.scaled_local(scale*lift),pos))
				continue
		else:
			var age := maxf(0.,t-.11*f)
			var progress := 1.-pow(1.-age,3.)
			pos = axis*radius*(.84-progress*(.18+.59*f) if maw else .28+progress*(.34+.42*f))
			pos.y = maxf(0,age*(4.+(10. if maw else 7.)*h)-13.*age*age)
			size *= (.98+1.23*f)*(1.-smoothstep(.17,.73,age))
		var rot := Basis(axis,i+(t if released else p)*9.)
		splinters.set_instance_transform(i,Transform3D(rot.scaled_local(Vector3(size,size*2.4,size)),pos))

func _cloud(i:int,pos:Vector3,w:float,h:float,alpha:float,drift:float) -> void:
	mist.set_instance_transform(i,Transform3D(Basis.from_scale(Vector3(w,h,1.)),pos))
	mist.set_instance_custom_data(i,Color(drift,alpha,0.,0.))

func _fog(p:float,t:float) -> void:
	var jaw := rig.get_bone_global_pose(muzzle)
	var origin := to_local(rig.to_global(jaw*Vector3(0,-.156,-.091)))
	var forward := global_basis.inverse()*rig.global_basis*jaw.basis*Vector3.BACK
	gale.set_shader_parameter("mouth",origin)
	gale.set_shader_parameter("wind",p)
	gale.set_shader_parameter("age",t)
	currents.visible_instance_count = 18 if maw else 7
	var power := smoothstep(.18,.94,p)*(1.-smoothstep(.0,.42,t))
	stars.visible_instance_count = 25 if released else 1
	_glint(0,origin,(3.4 if maw else 1.42)*power)
	var time := (impact-start)*p*.01+maxf(0.,t)
	var breath := smoothstep(.125,.57,p)*(1.-smoothstep(.0,.32,t))
	# Twelve eddies from the muzzle and 24 banks of low, cold vapour
	# around the advancing ice share one billboard batch.
	for i in 12:
		var u := fposmod(i/12.+time*1.41,1.)
		var offset := forward*u*(1.73 if maw else 1.16)
		offset += Vector3(.37*sin(i*7.),.23*cos(i*4.1)-.34,0.)*u*u
		var w := .24+u*(1.23 if maw else .86)
		_cloud(i,origin+offset,w,w*.81,breath*.396*sin(PI*u),i+u*5.)
	var strength := smoothstep(.25,1.,p)*(1.-smoothstep(.21,.789,t))
	for i in 24:
		var angle := _socket(i) if maw else i*TAU/24.
		var d := .84 if maw else .49+.33*(i%2)
		var step := maxf(t,0.)
		var wave := sin(time*5.+i)
		var pos := Vector3(sin(angle),0,cos(angle))*radius*(d+step*(-.67 if maw else .56))
		pos.y = .24+.13*wave+step*.67
		var w := (3.7 if maw else 2.1)+.44*wave
		_cloud(i+12,pos,w,w*(.31+.46*step),strength*(.15+.18*smoothstep(0.,.1,t)),i+time*3.)
	mist.visible_instance_count = mist.instance_count if strength>.001 else 12
