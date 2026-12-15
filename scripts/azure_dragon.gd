extends Node3D
## Frost is driven by the imported muzzle joint and clip time, including seeks and interrupts.
const FROST := preload("res://shaders/azure_breath.gdshader")
var anim: AnimationPlayer
var skeleton: Skeleton3D
var muzzle: int
var jet := Node3D.new()
var light := OmniLight3D.new()
var frost := ShaderMaterial.new()
var flakes := MultiMesh.new()
var eyes: StandardMaterial3D

func _ready() -> void:
	var model := get_parent()
	anim = model.find_child("AnimationPlayer", true, false)
	skeleton = model.find_children("*","Skeleton3D",true,false)[0]
	muzzle = skeleton.find_bone("Breath")
	assert(muzzle >= 0)
	for body in model.find_children("*","MeshInstance3D",true,false):
		for i in body.mesh.get_surface_count():
			var base := body.get_active_material(i) as StandardMaterial3D
			if base and base.emission_enabled:
				eyes = base.duplicate()
				body.set_surface_override_material(i,eyes)
	add_child(light)
	light.light_color = Color("57e3ff")
	light.omni_range = 2.45
	light.light_energy = 0
	add_child(jet)
	frost.shader = FROST
	for layer in 3:
		var sheet := ImmediateMesh.new()
		sheet.surface_begin(Mesh.PRIMITIVE_TRIANGLE_STRIP, frost)
		for j in 17:
			var u := j/16.0
			for side in 2:
				sheet.surface_set_uv(Vector2(u,side))
				sheet.surface_add_vertex(Vector3((side*2-1)*(.13+.96*u),0,u))
		sheet.surface_end()
		var plane := MeshInstance3D.new()
		plane.mesh = sheet
		plane.rotation.z = PI*layer/3.0
		plane.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		jet.add_child(plane)
	var particles := MultiMeshInstance3D.new()
	var shard := SphereMesh.new()
	shard.radial_segments = 5
	shard.rings = 1
	var ice := StandardMaterial3D.new()
	ice.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	ice.vertex_color_use_as_albedo = true
	shard.material = ice
	flakes.transform_format = MultiMesh.TRANSFORM_3D
	flakes.use_colors = true
	flakes.mesh = shard
	flakes.instance_count = 86
	particles.multimesh = flakes
	particles.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	jet.add_child(particles)
	jet.hide()

func _process(_delta: float) -> void:
	var clip := anim.assigned_animation
	var t := 0.0 if clip.is_empty() else anim.current_animation_position/anim.get_animation(clip).length
	var attack := clip == "Attack"
	var power := smoothstep(.12,.39,t)*(1.-smoothstep(.72,.93,t)) if attack else 0.0
	if eyes:
		var fade := 1.0-smoothstep(.35,.8,t) if clip == "Death" else 1.0
		eyes.emission_energy_multiplier = (2.4+power*2.)*fade
		eyes.albedo_color = Color("142441").lerp(Color("16eeff"),fade)
	light.light_energy = power*2.2
	jet.visible = attack and t > .32 and t < .92
	if not attack:
		return
	var origin := to_local(skeleton.to_global(skeleton.get_bone_global_pose(muzzle).origin)) + Vector3(0,-.17,-.22)*power
	light.position = origin+Vector3(0,-.07,.23)
	if not jet.visible:
		return
	var extent := smoothstep(.32,.54,t)*(1.-smoothstep(.76,.92,t))
	var direction := (Vector3(0,.35,4.85)-origin).normalized()
	jet.position = origin
	jet.basis = Basis.looking_at(direction,Vector3.UP,true).scaled_local(Vector3(1,1,2.65)*maxf(.001,extent))
	frost.set_shader_parameter("phase",t)
	for i in flakes.instance_count:
		var a := i*2.399+t*7.
		var u := fposmod(t*3.4+i*.413,1.)
		var r := (.06+.86*u)*(.65+.32*sin(i*7.1))
		var pos := Vector3(cos(a)*r,sin(a)*r,u)
		var size := maxf(.001,(.024+.043*(i%4)/3.)*sin(u*PI))
		var basis := Basis(Vector3.UP,sin(a)*.23).scaled(Vector3(size,size*.74,size*.71))
		flakes.set_instance_transform(i,Transform3D(basis,pos))
		flakes.set_instance_color(i,Color("65d9ff") if i%2 else Color("efffff"))
