extends Node3D
## Thunder Breath and Tempest Break share a single batch of lightning ribbons.
## All moving parts are sampled from the strike, including after a late join.
var strike: Node3D
var rig: Skeleton3D
var muzzle: int
var wings: Array[int]
var tail: Array[int]
var field := ShaderMaterial.new()
var light := OmniLight3D.new()
var vortex := ShaderMaterial.new()
var core := MeshInstance3D.new()
var forks := preload("res://scripts/azure_arcs.gd").new()
var bolts: MultiMesh
var charge := AudioStreamPlayer3D.new()
var thunder := AudioStreamPlayer3D.new()
var charging := false

func _ready() -> void:
	strike = get_parent()
	rig = strike.actor._model.find_children("*","Skeleton3D",true,false)[0]
	muzzle = rig.find_bone("Breath")
	wings = [rig.find_bone("Fan.R"),rig.find_bone("Fan.L")]
	tail = [rig.find_bone("Tail0"),rig.find_bone("Tail4"),rig.find_bone("Tail8")]
	field.shader = preload("res://shaders/azure_storm.gdshader")
	strike.seal.material_override = field
	light.light_color = Color("52caff")
	light.omni_range = 5.
	add_child(light)
	vortex.shader = preload("res://shaders/azure_core.gdshader")
	core.mesh = QuadMesh.new()
	core.material_override = vortex
	core.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	core.extra_cull_margin = 2.
	add_child(core)
	forks.setup(40)
	bolts = forks.multimesh
	add_child(forks)
	for source in [charge,thunder]:
		source.bus = &"Effects"
		source.max_distance = 56.
		source.unit_size = 18.
		add_child(source)
	thunder.top_level = true
	charge.stream = preload("res://assets/audio/azure_charge.wav")
	charge.volume_db = -6.

func silence_charge() -> void:
	charging = false
	charge.stop()

func impact(big: bool) -> void:
	silence_charge()
	var point := strike.global_position if big else strike.to_global(Vector3(0,strike.height+.08,strike.length_m))
	thunder.global_position = point
	thunder.stream = preload("res://assets/audio/azure_tempest.wav") if big else preload("res://assets/audio/azure_bolt.wav")
	thunder.volume_db = -1. if big else -4.
	thunder.play()
	get_tree().call_group("azure_surfaces","energize",point,strike.nova_range*1.95 if big else 5.2)
	var game := get_tree().current_scene
	if big and game and game.has_method("landing_tremor"):
		game.landing_tremor(point,1.31)
	elif game and game.has_method("impact_tremor"):
		game.impact_tremor(point,.95 if big else .4)

func sample(p:float,r:float,big:bool,ground:Vector3) -> void:
	var mouth := to_local(rig.to_global(rig.get_bone_global_pose(muzzle)*Vector3(0,-.18,-.16)))
	var center := Vector3.UP*.13 if big else ground
	var radius:float = strike.nova_range if big else 1.1+smoothstep(0.,.42,r)*1.1
	strike.seal.scale = Vector3.ONE*radius
	field.set_shader_parameter("charge",p)
	field.set_shader_parameter("age",r*strike.recovery if strike.landed else -1.)
	field.set_shader_parameter("tempest",big)
	var fade := 1.-smoothstep(.06,.68,r)
	var focus:Vector3 = mouth.lerp(strike.dest,smoothstep(.657,1.,p))
	if big:
		focus = mouth.lerp(Vector3(0,6.65,.6),smoothstep(.14,.68,p))
		focus = focus.lerp(center+Vector3.UP*.58,smoothstep(.89,1.,p))
	if not strike.landed and not charging and p < .975:
		charging = true
		var seconds := 2.2 if big else 1.
		charge.pitch_scale = clampf(seconds*100./maxf(1.,strike.impact-strike.start),.5,2.)
		charge.play(2.2-seconds*(1.-p))
	forks.begin(floorf(p*18.+r*13.))
	light.position = focus
	light.light_energy = (5.2 if big else 2.6)*fade*smoothstep(.1,.94,p)
	core.position = focus
	core.visible = fade>.01
	core.scale = Vector3.ONE*(4.25 if big else 1.95)*(.35+smoothstep(.1,.91,p)*.65+sqrt(r)*.89)
	vortex.set_shader_parameter("phase",p+r)
	vortex.set_shader_parameter("force",fade*smoothstep(.02,.31,p))

	if not strike.landed:
		for i in 2:
			var wrist := rig.get_bone_global_pose(wings[i]).origin
			forks.arc(to_local(rig.to_global(wrist)),focus if big else mouth,.25,i,p)
		# Charge jumps down the blade tail in three successive sections.
		var tip := mouth
		for i in 3:
			var joint := rig.get_bone_global_pose(tail[i]).origin
			var socket := to_local(rig.to_global(joint))
			forks.arc(tip,socket,.14,29.+i,p*.82)
			tip = socket
		for i in 40:
			var u := fposmod(i*.618+p*1.6,1.)
			var spoke:Vector3 = strike._rad(i*2.4+p*4.+u*u)
			var spark := focus+(spoke+Vector3.UP*sin(i*7.))*(1.-u)*(3.4 if big else 1.6)
			var velocity := (focus-spark+spoke.cross(Vector3.UP)*.7)*.18
			strike._line(spark,spark+velocity,.034*p,Color("63edff") if i%5 else Color("ffd481"))
	if big:
		_tempest(center,focus,radius,p,r,fade)
	else:
		forks.arc(mouth,focus,.38,11.,fade)
		forks.arc(mouth,focus,.21,13.,fade*.79)
		if strike.landed:
			for i in 6:
				forks.arc(focus,ground+strike._rad(i*TAU/6.)*radius,.22,i,fade)
	forks.finish()
	if strike.landed:
		for i in 64:
			var v:Vector3 = strike._rad(i*2.4)
			var pos := center+v*radius*sqrt(r)*(.65+.4*sin(i*5.))+Vector3.UP*r*(1.-r)*(4.+3.*sin(i))
			strike._line(pos,pos+v*.32+Vector3.UP*(.38-r),.051*(1.-r),Color("85deff") if i%4 else Color("ffd47a"))

func _tempest(center:Vector3,focus:Vector3,radius:float,p:float,r:float,fade:float) -> void:
	# The nine diamonds on the seal are the feet of the forks.
	for i in 9:
		var spoke:Vector3 = strike._rad(i*TAU/9.)
		var foot := center+spoke*radius*.79
		var top := foot+Vector3.UP*(7.7+sin(i)*1.65)-spoke*.64+spoke.cross(Vector3.UP)*1.5
		if strike.landed:
			var power := 1.-smoothstep(.09,.48+.14*sin(i),r)
			forks.arc(top,foot,.46,i,power)
			forks.arc(foot,center,.26,i+9.,fade*.9)
			forks.arc(top.lerp(foot,.65),foot+spoke.cross(Vector3.UP)*1.1,.12,i+18.,power)
		else:
			var branch := focus.lerp(top,smoothstep(.41,.78,p))
			forks.arc(focus,branch,.216,i+9.,p*.75)
			forks.arc(branch,branch.lerp(foot,.81*smoothstep(.75,1.,p)),.23,i,p)
	if strike.landed:
		forks.arc(Vector3.UP*14.,center,.78,28.,fade)
