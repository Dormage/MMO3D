extends Node3D
## Skin, membranes and Thunder Breath follow the imported clip, including seeks.
const BREATH := preload("res://shaders/azure_breath.gdshader")
var anim: AnimationPlayer
var skeleton: Skeleton3D
var muzzle: int
var jet := Node3D.new()
var light := OmniLight3D.new()
var plasma := ShaderMaterial.new()
var sparks := MultiMesh.new()
var eyes: StandardMaterial3D
var membrane := ShaderMaterial.new()
var brass := ShaderMaterial.new()
var clock := 0.

func _ready() -> void:
	var model := get_parent()
	anim = model.find_child("AnimationPlayer", true, false)
	skeleton = model.find_children("*","Skeleton3D",true,false)[0]
	muzzle = skeleton.find_bone("Breath")
	assert(muzzle >= 0)
	membrane.shader = preload("res://shaders/azure_mantle.gdshader")
	brass.shader = membrane.shader
	brass.set_shader_parameter("brass",true)
	for body in model.find_children("*","MeshInstance3D",true,false):
		for i in body.mesh.get_surface_count():
			var base := body.get_active_material(i) as StandardMaterial3D
			if not base:
				continue
			match base.resource_name.get_slice(".",0):
				"Aurora":
					eyes = base.duplicate()
					body.set_surface_override_material(i,eyes)
				"Lagoon":
					body.set_surface_override_material(i,membrane)
				"Sun brass":
					body.set_surface_override_material(i,brass)
	add_child(light)
	light.light_color = Color("57e3ff")
	light.omni_range = 2.45
	light.light_energy = 0
	add_child(jet)
	plasma.shader = BREATH
	# All three crossed sheets share one draw, including when viewed end-on.
	var sheet := ImmediateMesh.new()
	sheet.surface_begin(Mesh.PRIMITIVE_TRIANGLES, plasma)
	for layer in 3:
		var axis := Vector3.RIGHT.rotated(Vector3.BACK,layer*PI/3.)
		for j in 12:
			for corner in [0,1,2,2,1,3]:
				var u := (j+floorf(corner*.5))/12.
				var side:int = corner%2
				sheet.surface_set_uv(Vector2(u,side))
				sheet.surface_add_vertex(axis*(side*2.-1.)*(.28+.71*u)+Vector3.BACK*u)
	sheet.surface_end()
	var plane := MeshInstance3D.new()
	plane.mesh = sheet
	plane.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	jet.add_child(plane)
	var particles := MultiMeshInstance3D.new()
	var shard := SphereMesh.new()
	shard.radial_segments = 5
	shard.rings = 1
	var filament := StandardMaterial3D.new()
	filament.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	filament.vertex_color_use_as_albedo = true
	shard.material = filament
	sparks.transform_format = MultiMesh.TRANSFORM_3D
	sparks.use_colors = true
	sparks.mesh = shard
	sparks.instance_count = 86
	particles.add_to_group("particle_emitters")
	particles.multimesh = sparks
	particles.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	jet.add_child(particles)
	jet.hide()

func _process(delta: float) -> void:
	if not is_visible_in_tree():
		return
	clock += delta
	var clip := anim.assigned_animation
	var t := 0.0 if clip.is_empty() else anim.current_animation_position/anim.get_animation(clip).length
	var strike = get_parent().get_parent().get("strike")
	var attack := clip == "Attack"
	var nova := clip == "Nova"
	var power := 0.
	if attack or nova:
		var contact := 66./86. if nova else 30./54.
		power = smoothstep(.02,contact*.87,t)*(1.-smoothstep(contact,.96,t))
	var fade := 1.0-smoothstep(.35,.8,t) if clip == "Death" else 1.0
	membrane.set_shader_parameter("wind",t*2.7 if attack or nova else clock*.16)
	for mat in [membrane,brass]:
		mat.set_shader_parameter("charge",power)
		mat.set_shader_parameter("life",fade)
	if eyes:
		eyes.emission_energy_multiplier = (.82+power*1.41)*fade
		eyes.albedo_color = Color("142441").lerp(Color("069fc9"),fade)
	light.light_energy = power*1.44 if attack else 0.
	jet.visible = attack and t > .365 and t < .817
	if not attack:
		return
	var origin := to_local(skeleton.to_global(skeleton.get_bone_global_pose(muzzle)*Vector3(0,-.18,-.16)))
	light.position = origin+Vector3(0,-.07,.23)
	if not jet.visible:
		return
	var extent := smoothstep(.365,30./54.,t)
	var width := smoothstep(.365,.49,t)*(1.-smoothstep(.615,.817,t))
	var aim := Vector3(0,.35,4.85)
	if strike:
		aim = to_local(strike.to_global(strike.dest))
	var direction := (aim-origin).normalized()
	jet.position = origin
	var up := Vector3.UP if absf(direction.y)<.995 else Vector3.RIGHT
	jet.basis = Basis.looking_at(direction,up,true).scaled_local(Vector3(width,width,maxf(.001,origin.distance_to(aim)*extent)))
	plasma.set_shader_parameter("phase",t)
	for i in sparks.instance_count:
		var a := i*2.399+t*7.
		var u := fposmod(t*3.4+i*.413,1.)
		var r := (.06+.86*u)*(.65+.32*sin(i*7.1))
		var pos := Vector3(cos(a)*r,sin(a)*r,u)
		var size := maxf(.001,(.024+.043*(i%4)/3.)*sin(u*PI))
		var basis := Basis(Vector3.UP,sin(a)*.23).scaled(Vector3(size,size*.74,size*.71))
		sparks.set_instance_transform(i,Transform3D(basis,pos))
		sparks.set_instance_color(i,Color("65d9ff") if i%2 else Color("ffcf68"))
