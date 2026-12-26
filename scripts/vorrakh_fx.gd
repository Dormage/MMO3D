extends Node3D
## The eclipse descends into the burrow. The smaller sun follows the jaw socket
## until it is spat at the target. Both take their time from the strike packet.
const COUNT := 16
const RING := .818
const MARK := 1.24
const FIRE := Color(1.,.165,.026)
const GOLD := Color(1.,.66,.14)
var intake := AudioStreamPlayer3D.new()
var blast := AudioStreamPlayer3D.new()
var charging := false
var strike: Node3D
var skeleton: Skeleton3D
var socket := -1
var sun := MeshInstance3D.new()
var corona := ShaderMaterial.new()
var field := ShaderMaterial.new()
var light := OmniLight3D.new()
var scar := MeshInstance3D.new()
var scar_age := 0.
var circle := preload("res://scripts/ground_sigil.gd").new()
var mark := PlaneMesh.new()
var fangs := MultiMesh.new()
var batch := MultiMeshInstance3D.new()
var trail := MeshInstance3D.new()
var streams := MeshInstance3D.new()
var infall := ShaderMaterial.new()

func _ready() -> void:
	set_process(false)
	strike = get_parent()
	for sound in [intake,blast]:
		sound.bus = &"Effects"
		sound.unit_size = 17.
		sound.max_distance = 55.
		add_child(sound)
	intake.volume_db = -6.
	blast.top_level = true
	skeleton = strike.actor._model.find_children("*","Skeleton3D",true,false)[0]
	socket = skeleton.find_bone("Solar vortex")
	sun.mesh = QuadMesh.new()
	corona.shader = preload("res://shaders/vorrakh_sun.gdshader")
	sun.material_override = corona
	sun.extra_cull_margin = 2.
	field.shader = preload("res://shaders/vorrakh_faults.gdshader")
	strike.seal.material_override = field
	# Keep a single world-space scar, independent of movement during recovery.
	scar.material_override = field.duplicate()
	scar.top_level = true
	scar.hide()
	scar.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	strike.actor.add_child(scar)
	light.light_color = Color("ff6617")
	light.distance_fade_enabled = true
	light.distance_fade_begin = 32
	add_child(light)
	var jet := CylinderMesh.new()
	jet.radial_segments = 14
	jet.rings = 0
	jet.cap_top = false
	jet.cap_bottom = false
	jet.top_radius = .79
	jet.bottom_radius = .09
	jet.height = 1.
	trail.mesh = jet
	var flame := ShaderMaterial.new()
	flame.shader = preload("res://shaders/vorrakh_trail.gdshader")
	trail.material_override = flame
	fangs.mesh = _tooth()
	fangs.transform_format = MultiMesh.TRANSFORM_3D
	fangs.instance_count = COUNT
	batch.multimesh = fangs
	streams.mesh = _ribbons()
	streams.extra_cull_margin = 16.
	infall.shader = preload("res://shaders/vorrakh_infall.gdshader")
	streams.material_override = infall
	for node:GeometryInstance3D in [batch,trail,sun,streams]:
		node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		node.hide()
		add_child(node)
	light.hide()

func _ribbons() -> ArrayMesh:
	# All three strips share one draw. UV encodes the cross section and
	# height, vertex color selects the starting angle around the burrow.
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in 3:
		st.set_color(Color(i*.5,0.,0.))
		for j in 49:
			for side in 2:
				st.set_uv(Vector2(side,j/48.))
				st.add_vertex(Vector3(side,j/48.,i))
			if j:
				var k := (i*49+j)*2
				for index in [k-2,k-1,k,k,k-1,k+1]:
					st.add_index(index)
	return st.commit()

func _tooth() -> ArrayMesh:
	# A broken basalt cuff with a bright fracture and hooked enamel core.
	var art := preload("res://scripts/island_sanctums.gd").new()
	art.st = SurfaceTool.new()
	art.st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var m := ShaderMaterial.new()
	m.shader = preload("res://shaders/sanctum.gdshader")
	art.st.set_material(m)
	var stone := Color("382336")
	var up := Vector3.UP
	var x := Vector3.RIGHT
	art.shaft(-up*.18,up*.24,.65,.56,stone,.09,6)
	art.shaft(up*.22,up*.28,.567,.54,FIRE,1.34,6)
	art.shaft(up*.275,up*.42,.55,.42,Color("68302b"),.13,6)
	art.shaft(up*.41,up*.69+x*.18,.41,.27,Color("cf773c"),.36,6)
	art.shaft(up*.68+x*.18,up*.85+x*.14,.28,.165,Color("ffc974"),.34,6)
	art.shaft(up*.84+x*.14,up-x*.34,.17,0.,Color("ffdb93"),.58,6)
	for i in 5:
		var side := art.ray(i*TAU/5.)
		art.shaft(side*.43,side*.67+up*(.41+.092*(i%3)),.19,0.,stone,.2,4)
	art.st.index()
	return art.st.commit()

func cancel() -> void:
	intake.stop()
	charging = false
	get_tree().call_group("vorrakh_caldera","cancel",strike)

func impact(big:bool) -> void:
	intake.stop()
	charging = false
	var radius:float = strike.nova_range if big else MARK
	if big:
		circle.fit(strike,radius,COUNT,RING)
	scar.mesh = circle if big else mark
	var center:Vector3 = strike.global_position+Vector3.UP*.13 if big else strike.to_global(Vector3(0,strike.height+.08,strike.length_m))
	scar.global_transform = Transform3D(Basis().scaled(Vector3(radius,1.,radius)),center)
	var heat:ShaderMaterial = scar.material_override
	heat.set_shader_parameter("charge",1.)
	heat.set_shader_parameter("nova",big)
	heat.set_shader_parameter("age",0.)
	scar.show()
	scar_age = 0.
	set_process(true)
	var point := center-Vector3.UP*(.13 if big else .08)
	get_tree().call_group("vorrakh_caldera","erupt",point,radius if big else 2.85,big)
	blast.global_position = point
	blast.stream = preload("res://assets/audio/vorrakh_nova.wav") if big else preload("res://assets/audio/vorrakh_maw.wav")
	blast.volume_db = -1. if big else -3.
	blast.play()
	var game := get_tree().current_scene
	if big and game and game.has_method("landing_tremor"):
		game.landing_tremor(point,1.32)
	elif game and game.has_method("impact_tremor"):
		game.impact_tremor(point,1. if big else .64)

func _process(delta:float) -> void:
	# Don't let local frame time overwrite the strike clock on impact.
	if strike.visible and strike.landed and not strike.actor._model_sleeping:
		return
	scar_age += delta
	scar.material_override.set_shader_parameter("age",scar_age)
	if scar_age>=1.85:
		scar.hide()
		set_process(false)

func sample(p:float,r:float,big:bool,ground:Vector3) -> void:
	var radius:float = strike.nova_range if big else MARK
	if not strike.landed:
		if big:
			get_tree().call_group("vorrakh_caldera","gather",strike,radius,p)
		if not charging and p<.975:
			charging = true
			var duration := 2. if big else 1.55
			intake.stream = preload("res://assets/audio/vorrakh_umbra.wav") if big else preload("res://assets/audio/vorrakh_inhale.wav")
			intake.pitch_scale = clampf(duration*100./maxf(1.,strike.impact-strike.start),.5,2.)
			intake.play(duration*p)
	var center := Vector3.UP*.13 if big else ground
	if big:
		circle.fit(strike,radius,COUNT,RING)
	strike.seal.mesh = circle if big else mark
	strike.seal.global_basis = Basis().scaled(Vector3(radius,1.,radius))
	strike.seal.visible = not strike.landed
	field.set_shader_parameter("charge",p)
	field.set_shader_parameter("nova",big)
	var age:float = r*strike.recovery if strike.landed else -1.
	field.set_shader_parameter("age",age)
	if strike.landed:
		scar_age = age
		scar.material_override.set_shader_parameter("age",age)
	var mouth := to_local(skeleton.to_global(skeleton.get_bone_global_pose(socket).origin))
	var power := smoothstep(.02,.58,p)
	var focus:Vector3
	var flight := smoothstep(.735,1.,p)
	if big:
		# The black sun breaks free of the jaws at the top of the rear.
		# Hold it aloft as the head dives, then drive it into the burrow.
		var rise := (mouth+Vector3.BACK*.75).lerp(Vector3(0,10.48,1.52),smoothstep(.29,.69,p))
		var drop := smoothstep(.785,1.,p)
		focus = rise.lerp(Vector3(0,.52,1.51),drop*drop)
	else:
		var launch := mouth+Vector3.BACK*.66
		focus = launch.lerp(strike.dest,flight)
		focus += Vector3(.43,.58,0.)*sin(flight*PI)
	streams.visible = big and p>.22 and p<.92 and not strike.landed
	if streams.visible:
		infall.set_shader_parameter("charge",p)
		infall.set_shader_parameter("focus",focus)
		infall.set_shader_parameter("radius",radius)
	sun.position = focus
	var weight := power*(1.-smoothstep(.045,.38,r))
	sun.visible = weight>.001
	sun.scale = Vector3.ONE*(8.65 if big else 3.43)*maxf(.001,weight)*(1.+r*2.)
	corona.set_shader_parameter("phase",p+r)
	corona.set_shader_parameter("eclipse",big)
	light.visible = p>.19 and r<.52
	if light.visible:
		light.position = center+Vector3.UP*1.2 if strike.landed else focus
		light.omni_range = 6. if big else 3.7
		light.light_energy = (5.6*exp(-4.*r)*(1.-smoothstep(.27,.52,r)) if strike.landed else 3.1*smoothstep(.19,.62,p))
	_flame(mouth,focus,p,r,big)
	_erupt(center,p,r,big)
	_embers(center,focus,radius,p,r,big)

func _flame(mouth:Vector3,focus:Vector3,p:float,r:float,big:bool) -> void:
	var axis := focus-mouth
	var side := axis.cross(Vector3.UP).normalized()
	var weight := (smoothstep(.34,.61,p) if big else smoothstep(.72,.86,p))*(1.-smoothstep(.0,.42,r))
	trail.visible = weight>.001 and axis.length_squared()>.04 and not side.is_zero_approx()
	if not trail.visible:
		return
	var radius := weight*(1.3 if big else .68)
	var normal := side.cross(axis).normalized()
	trail.transform = Transform3D(Basis(side*radius,axis,normal*radius),mouth.lerp(focus,.5))
	trail.material_override.set_shader_parameter("phase",p+r)

func _erupt(center:Vector3,p:float,r:float,big:bool) -> void:
	var count := COUNT if big else 6
	fangs.visible_instance_count = count
	batch.visible = strike.landed or (big and p>.28)
	if not batch.visible:
		return
	var unturn := global_basis.inverse()
	for i in count:
		var a := i*TAU/count
		var spoke:Vector3 = strike._rad(a)
		var base:Vector3 = unturn*circle.bases[i] if big else center+unturn*spoke*.99
		var u := clampf((r-.048*(i%3))*1.13,0.,1.)
		var rise := 1.-pow(1.-minf(1.,u*2.7),3.)
		var size := (.13*smoothstep(.28,.92,p) if big else .0)+rise
		size = maxf(.001,size*(1.-smoothstep(.46,.97,u)))
		var height := (2.31+.82*(i%2)+.18*sin(i*3.)) if big else 1.16+.44*(i%2)
		var basis := unturn*Basis(Vector3.UP,-a)*Basis(Vector3.BACK,.44*rise)
		var scale_x := (.97 if big else .47)*sqrt(size)
		fangs.set_instance_transform(i,Transform3D(basis.scaled_local(Vector3(scale_x,height*size,scale_x)),base))

func _embers(center:Vector3,focus:Vector3,radius:float,p:float,r:float,big:bool) -> void:
	var fade := 1.-smoothstep(.62,1.,r)
	for i in (76 if strike.landed else 44):
		var seed_value := fposmod(i*.7549,1.)
		var axis:Vector3 = strike._rad(i*2.4)
		if strike.landed:
			var v := axis*radius*(.21+.76*seed_value)
			v.y = 2.1+fposmod(i*.47,1.)*(7. if big else 4.)
			var pos := center+v*r-Vector3.UP*8*r*r
			strike._line(pos,pos+(v-Vector3.UP*16*r)*.064,.081*fade,GOLD if i%3 else FIRE)
		else:
			var u := fposmod(seed_value+p*1.46,1.)
			var ray := axis.rotated(Vector3.UP,u*2.6+p*4.)
			ray.y = sin(i*7.1)*.92
			var pos := focus+ray*(.38+u*u*(4.4 if big else 2.1))
			var drift := ray+ray.cross(Vector3.UP)*.84
			strike._line(pos,pos-drift*(.084+.48*u),.074*(1.-u)*p,GOLD if i%3 else FIRE)
