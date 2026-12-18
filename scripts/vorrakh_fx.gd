extends Node3D
## Cast geometry is sampled on the same timeline as combat. Only the cooling
## ground scar outlives the attack, in world space independent of its caster.
var strike: Node3D
var skeleton: Skeleton3D
var socket := -1
var sun := MeshInstance3D.new()
var corona := ShaderMaterial.new()
var fault: ShaderMaterial
var light := OmniLight3D.new()

func _ready() -> void:
	strike = get_parent()
	for rig: Skeleton3D in strike.actor._model.find_children("*","Skeleton3D",true,false):
		skeleton = rig
		socket = rig.find_bone("Solar vortex")
		if socket >= 0:
			break
	sun.mesh = QuadMesh.new()
	corona.shader = preload("res://shaders/vorrakh_sun.gdshader")
	sun.material_override = corona
	sun.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(sun)
	light.light_color = Color("ff6617")
	light.omni_range = 6.0
	light.distance_fade_enabled = true
	light.distance_fade_begin = 32
	add_child(light)
	fault = ShaderMaterial.new()
	fault.shader = preload("res://shaders/vorrakh_faults.gdshader")
	strike.seal.material_override = fault

func prepare(nova: bool) -> void:
	corona.set_shader_parameter("eclipse",nova)
	fault.set_shader_parameter("nova",nova)
	strike.seal.show()
	sun.hide()
	light.hide()

func impact(nova: bool) -> void:
	strike.seal.hide()
	var scar := MeshInstance3D.new()
	scar.mesh = strike.seal.mesh
	scar.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var material: ShaderMaterial = fault.duplicate()
	scar.material_override = material
	scar.top_level = true
	strike.actor.add_child(scar)
	scar.global_position = strike.global_position+Vector3.UP*.1 if nova else strike.to_global(Vector3(0,strike.height+.085,strike.length_m))
	scar.scale = Vector3.ONE*(strike.nova_range if nova else 3.2)
	material.set_shader_parameter("charge",1.0)
	material.set_shader_parameter("age",0.0)
	var tween := scar.create_tween()
	tween.tween_method(func(t: float): material.set_shader_parameter("age",t),0.,1.85,1.85)
	tween.tween_callback(scar.queue_free)
	var game := get_tree().current_scene
	if game and game.has_method("impact_tremor"):
		game.impact_tremor(scar.global_position,1.0 if nova else .48)

func sample(p: float,r: float,nova: bool) -> void:
	var mouth := Vector3(0,5.95,2.1)
	if socket>=0:
		mouth = to_local(skeleton.to_global(skeleton.get_bone_global_pose(socket).origin))
	# Gather embers into the jaws, then accelerate into the target.
	var flight := pow(clampf((p-.64)/.36,0,1),2.1)
	var shot := mouth.lerp(strike.dest,flight) if not nova else mouth+Vector3.UP*(.2+1.35*p)
	var fade := 1.0-r
	var charge := smoothstep(.0,.68,p)
	sun.position = shot
	sun.scale = Vector3.ONE*(.45+charge*2.6)*(1.0+2.7*r)*pow(fade,3)
	sun.visible = r<.9
	corona.set_shader_parameter("phase",p+r)
	light.show()
	light.position = shot if not nova or not strike.landed else Vector3.UP*2
	light.light_energy = (charge*2.4+sin(r*PI)*7)*fade
	fault.set_shader_parameter("charge",p)
	if nova:
		strike.seal.scale = Vector3.ONE*strike.nova_range
	if not strike.landed:
		for i in 48:
			var u := fposmod(i*.618+p*1.7,1.)
			var spoke: Vector3 = strike._rad(i*2.4+u*2.6)
			var pos := shot+spoke*(.4+3.2*u*u)+Vector3.UP*(sin(i*7.1)*u*2.2)
			strike._line(pos,pos-(spoke+Vector3.UP*.3)*(.08+.45*u),.045*(1-u),strike.accent)
		if not nova:
			for i in 3:
				var last := shot
				for j in range(1,21):
					var u := j/20.
					var angle := u*8+p*13+i*TAU/3
					var tip := shot.lerp(mouth,u)+Vector3(cos(angle),sin(angle),0)*(.12+u*.88)*(1-.66*flight)
					strike._line(last,tip,.11*(1-.5*u),strike.accent if i==0 else strike.primary)
					last = tip
		return
	# Ballistic fragments and a staggered crown of volcanic teeth.
	var base := Vector3.ZERO if nova else Vector3(0,strike.height,strike.length_m)
	var radius: float = strike.nova_range if nova else 3.2
	for i in 44:
		var u := fposmod(i*.7549,1.)
		var spoke: Vector3 = strike._rad(i*2.4)
		var pos := base+spoke*radius*(.18+.8*u)-Vector3.UP*.18
		var h := sin(PI*clampf((r-u*.21)*1.3,0,1))*(1.1+2.4*u)*(1.0 if nova else .52)
		var tip := pos+(Vector3.UP+spoke*.38)*h
		strike._line(pos,tip,.18*h,Color("57242a"))
		strike._line(pos+spoke*.17*h,tip+Vector3.UP*.08*h,.065*h,strike.primary)
	for i in 84:
		var v: Vector3 = strike._rad(i*2.4)*radius*(.24+.84*fposmod(i*.736,1.))
		v.y = 3.0+fposmod(i*.47,1.)*7
		var pos := base+v*r-Vector3.UP*8*r*r
		strike._line(pos,pos+(v-Vector3.UP*16*r)*.073,.105*fade,strike.accent if i%3 else strike.primary)
