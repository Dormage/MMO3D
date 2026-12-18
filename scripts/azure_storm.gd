extends Node3D
## Thunder Breath and Tempest Break share a single batch of lightning ribbons.
## All moving parts are sampled from the strike, including after a late join.
var strike: Node3D
var rig: Skeleton3D
var muzzle: int
var wings: Array[int]
var field := ShaderMaterial.new()
var light := OmniLight3D.new()
var vortex := ShaderMaterial.new()
var core := MeshInstance3D.new()
var electricity := ShaderMaterial.new()
var bolts := MultiMesh.new()
var active := 0

func _ready() -> void:
	strike = get_parent()
	rig = strike.actor._model.find_children("*","Skeleton3D",true,false)[0]
	muzzle = rig.find_bone("Breath")
	wings = [rig.find_bone("Fan.R"),rig.find_bone("Fan.L")]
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
	electricity.shader = preload("res://shaders/azure_arc.gdshader")
	var strip := SurfaceTool.new()
	strip.begin(Mesh.PRIMITIVE_TRIANGLE_STRIP)
	strip.set_material(electricity)
	for i in 21:
		for j in 2:
			strip.set_uv(Vector2(i/20.,j))
			strip.add_vertex(Vector3(j*2.-1.,0.,i/20.))
	bolts.mesh = strip.commit()
	bolts.transform_format = MultiMesh.TRANSFORM_3D
	bolts.use_custom_data = true
	bolts.instance_count = 32 # up to three branches per spoke and a central bolt
	bolts.visible_instance_count = 0
	var batch := MultiMeshInstance3D.new()
	batch.multimesh = bolts
	batch.extra_cull_margin = 2.
	batch.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(batch)

func impact(big: bool) -> void:
	var point := strike.global_position if big else strike.to_global(Vector3(0,strike.height+.08,strike.length_m))
	var game := get_tree().current_scene
	if game and game.has_method("impact_tremor"):
		game.impact_tremor(point,.95 if big else .34)

func arc(a:Vector3,b:Vector3,width:float,seed_angle:float,energy:float) -> void:
	var axis := b-a
	if axis.length_squared()<.0001 or energy<.01:
		return
	var dir := axis.normalized()
	var side := dir.cross(Vector3.UP if absf(dir.y)<.95 else Vector3.RIGHT).normalized()
	var basis := Basis(side,dir.cross(side),axis)
	bolts.set_instance_transform(active,Transform3D(basis,a))
	bolts.set_instance_custom_data(active,Color(seed_angle,width,minf(.54,axis.length()*.13),energy))
	active += 1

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
		focus = mouth.lerp(Vector3(0,5.55,.6),smoothstep(.14,.68,p))
		focus = focus.lerp(center+Vector3.UP*.58,smoothstep(.89,1.,p))
	active = 0
	electricity.set_shader_parameter("step_id",floorf(p*17.+r*10.))
	light.position = focus
	light.light_energy = (3.4 if big else 1.7)*fade*smoothstep(.1,.94,p)
	core.position = focus
	core.visible = fade>.01
	core.scale = Vector3.ONE*(3.25 if big else 1.32)*(.35+smoothstep(.1,.91,p)*.65+sqrt(r)*.89)
	vortex.set_shader_parameter("phase",p+r)
	vortex.set_shader_parameter("force",fade*smoothstep(.02,.31,p))

	if not strike.landed:
		for i in 2:
			var wrist := rig.get_bone_global_pose(wings[i]).origin
			arc(to_local(rig.to_global(wrist)),focus if big else mouth,.16,i,p)
		for i in 40:
			var u := fposmod(i*.618+p*1.6,1.)
			var spoke:Vector3 = strike._rad(i*2.4+p*4.+u*u)
			var spark := focus+(spoke+Vector3.UP*sin(i*7.))*(1.-u)*(3.4 if big else 1.6)
			var velocity := (focus-spark+spoke.cross(Vector3.UP)*.7)*.18
			strike._line(spark,spark+velocity,.034*p,Color("63edff") if i%5 else Color("ffd481"))
	if big:
		_tempest(center,focus,radius,p,r,fade)
	else:
		arc(mouth,focus,.23,11.,fade)
		arc(mouth,focus,.14,13.,fade*.79)
		if strike.landed:
			for i in 6:
				arc(focus,ground+strike._rad(i*TAU/6.)*radius,.14,i,fade)
	bolts.visible_instance_count = active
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
		var top := foot+Vector3.UP*(6.+sin(i)*1.65)-spoke*.64+spoke.cross(Vector3.UP)*1.5
		if strike.landed:
			var power := 1.-smoothstep(.09,.48+.14*sin(i),r)
			arc(top,foot,.34,i,power)
			arc(foot,center,.18,i+9.,fade*.9)
			arc(top.lerp(foot,.65),foot+spoke.cross(Vector3.UP)*1.1,.12,i+18.,power)
		else:
			var branch := focus.lerp(top,smoothstep(.41,.78,p))
			arc(focus,branch,.146,i+9.,p*.75)
			arc(branch,branch.lerp(foot,.81*smoothstep(.75,1.,p)),.182,i,p)
	if strike.landed:
		arc(Vector3.UP*11.,center,.59,28.,fade)
