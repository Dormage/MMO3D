extends Node3D
## Link spell timing to the clip so stun, cancellation and death snuff out the cast.
const CELESTIAL := preload("res://shaders/seraph_celestial.gdshader")
var anim: AnimationPlayer
var bones: Skeleton3D
var halo: int
var chest: int
var planes: Array[MeshInstance3D] = []
var dust := MultiMesh.new()
var motes := ShaderMaterial.new()
var preview_eclipse := false
var actor: PopulationActor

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
	var field := MultiMeshInstance3D.new()
	var prism := SphereMesh.new()
	prism.radial_segments = 4
	prism.rings = 1
	motes.shader = preload("res://shaders/seraph_motes.gdshader")
	prism.material = motes
	dust.transform_format = MultiMesh.TRANSFORM_3D
	dust.mesh = prism
	dust.instance_count = 104
	dust.custom_aabb = AABB(Vector3(-4,0,-4),Vector3(8,7,8))
	for i in dust.instance_count:
		dust.set_instance_transform(i,Transform3D.IDENTITY)
	field.multimesh = dust
	field.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(field)

func _joint(index: int) -> Vector3:
	return to_local(bones.to_global(bones.get_bone_global_pose(index).origin))

func _process(_delta: float) -> void:
	if not is_visible_in_tree():
		return
	var clip := anim.assigned_animation
	var t := 0.0 if clip.is_empty() else anim.current_animation_position/anim.get_animation(clip).length
	var phase := 0.
	if clip in ["Attack","Nova"]:
		# Map both contact frames to the same point in the corona's pulse.
		var contact := 72./92. if clip=="Nova" else 48./68.
		phase = .59*minf(1.,t/contact)+.41*maxf(0.,(t-contact)/(1.-contact))
	var charge := smoothstep(.12,.48,phase)*(1.-smoothstep(.66,.95,phase))
	var eclipse := actor.eclipsed() if actor != null else preview_eclipse
	if actor and actor.boss_motion:
		for mat in actor.boss_motion.accents:
			mat.set_shader_parameter("eclipse",eclipse)
	var fade := 1.-smoothstep(.02,.56,t) if clip == "Death" else 1.
	planes[1].position = _joint(halo)+Vector3(0,.35,-.83)
	planes[4].position = _joint(chest)+Vector3(0,.67,.47)
	for i in planes.size():
		var surface := planes[i]
		# Don't draw the decorative zodiac through a gameplay warning.
		surface.visible = fade > 0. and (i != 2 and i != 3 or charge > .01) and (i != 0 or phase == 0.)
		if surface.visible:
			var mat := surface.material_override as ShaderMaterial
			mat.set_shader_parameter("eclipse",eclipse)
			mat.set_shader_parameter("phase",phase)
			mat.set_shader_parameter("charge",charge)
			mat.set_shader_parameter("fade",fade)
	dust.visible_instance_count = 0 if fade <= 0. else (dust.instance_count if charge > .001 else 32)
	motes.set_shader_parameter("strength",Vector3(phase,charge,fade))
