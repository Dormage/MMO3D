extends Node3D
## Link spell timing to the clip so stun, cancellation and death snuff out the cast.
const CELESTIAL := preload("res://shaders/seraph_celestial.gdshader")
var anim: AnimationPlayer
var bones: Skeleton3D
var halo: int
var chest: int
var planes: Array[MeshInstance3D] = []
var dust := MultiMesh.new()
var preview_eclipse := false
var actor: PopulationActor
var clock := 0.0
var fire := OmniLight3D.new()

func _ready() -> void:
	var model := get_parent()
	anim = model.find_child("AnimationPlayer", true, false)
	bones = model.find_children("*","Skeleton3D",true,false)[0]
	halo = bones.find_bone("Orrery")
	chest = bones.find_bone("Torso")
	for layer in 5:
		var surface := MeshInstance3D.new()
		var plane := PlaneMesh.new()
		plane.size = Vector2.ONE * [8.6,4.7,1.,1.,1.61][layer]
		if layer == 1 or layer == 4:
			plane.orientation = PlaneMesh.FACE_Z
		if layer == 2 or layer == 3:
			plane.subdivide_width = 92
			surface.extra_cull_margin = 5
		surface.mesh = plane
		var shader := ShaderMaterial.new()
		shader.shader = CELESTIAL
		shader.set_shader_parameter("layer",layer)
		surface.material_override = shader
		surface.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(surface)
		planes.append(surface)
	planes[0].position.y = .076
	planes[1].rotation.x = -.35
	fire.light_color = Color("ffc778")
	fire.omni_range = 3.2
	add_child(fire)
	var field := MultiMeshInstance3D.new()
	var prism := SphereMesh.new()
	prism.radial_segments = 4
	prism.rings = 1
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.vertex_color_use_as_albedo = true
	prism.material = m
	dust.transform_format = MultiMesh.TRANSFORM_3D
	dust.use_colors = true
	dust.mesh = prism
	dust.instance_count = 132
	field.multimesh = dust
	field.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(field)

func _joint(index: int) -> Vector3:
	return to_local(bones.to_global(bones.get_bone_global_pose(index).origin))

func _process(delta: float) -> void:
	if not is_visible_in_tree():
		return
	clock += delta
	var clip := anim.assigned_animation
	var t := 0.0 if clip.is_empty() else anim.current_animation_position/anim.get_animation(clip).length
	var phase := t if clip in ["Attack","Boss/nova"] else 0.0
	var charge := smoothstep(.12,.48,phase)*(1.-smoothstep(.66,.95,phase))
	var eclipse := actor.eclipsed() if actor != null else preview_eclipse
	var fade := 1.-smoothstep(.02,.56,t) if clip == "Death" else 1.
	planes[1].position = _joint(halo)+Vector3(0,.35,-.83)
	planes[4].position = _joint(chest)+Vector3(0,.67,.47)
	fire.position = planes[4].position+Vector3.BACK*.32
	fire.light_energy = charge*.69
	for i in planes.size():
		var surface := planes[i]
		surface.visible = fade > 0. and (i != 2 and i != 3 or charge > .01)
		if surface.visible:
			var mat := surface.material_override as ShaderMaterial
			mat.set_shader_parameter("eclipse",eclipse)
			mat.set_shader_parameter("phase",phase)
			mat.set_shader_parameter("charge",charge)
			mat.set_shader_parameter("fade",fade)
	dust.visible_instance_count = 0 if fade <= 0. else (132 if charge > .001 else 44)
	for i in dust.visible_instance_count:
		var life := fposmod(clock*.182+i*.7549,1.)
		var a := i*2.39996+clock*.33+phase*2.
		var r := 2.12+.89*sin(i*1.46)+.45*charge
		var pos := Vector3(cos(a)*r,life*(4.4+1.9*charge),sin(a)*r)
		var size := (.018+.024*charge)*sin(life*PI)*fade*(1.4+.68*sin(clock*4.+i))
		if i >= 44:
			size *= charge
		var basis := Basis(Vector3.UP,a).scaled(Vector3(1,1.86,1)*maxf(size,.00001))
		dust.set_instance_transform(i,Transform3D(basis,pos))
		dust.set_instance_color(i,Color("d890ff") if cos(a)<0 else Color("ffdb83"))
