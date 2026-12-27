extends Node3D
## Sample the imported clip directly so cancellation and playback speed also drive the spell.
const SPELL := preload("res://shaders/prismarch.gdshader")
const COLORS := [Color("46ecff"), Color("ff44f8"), Color("ffbf43")]
const Crystal := preload("res://scripts/prismarch_crystals.gd")
var fan := MultiMesh.new()
var quartz := ShaderMaterial.new()
var animation: AnimationPlayer
var spell := Node3D.new()
var layers: Array[ShaderMaterial] = []
var shards := MultiMesh.new()
var glow := OmniLight3D.new()
var gems: Array[ShaderMaterial] = []
var clock := 0.0

func _ready() -> void:
	var model := get_parent()
	animation = model.find_child("AnimationPlayer", true, false)
	for body in model.find_children("*", "MeshInstance3D", true, false):
		for i in body.mesh.get_surface_count():
			var base := body.get_active_material(i) as StandardMaterial3D
			if not base:
				continue
			var kind := base.resource_name.get_slice(".",0)
			if kind not in ["Sun filigree","Amethyst","Orchid","Sapphire","Aether","Star"]:
				continue
			var gem := ShaderMaterial.new()
			gem.shader = preload("res://shaders/prismarch_quartz.gdshader")
			gem.set_shader_parameter("tint",base.albedo_color)
			gem.set_shader_parameter("metal",kind=="Sun filigree")
			gem.set_shader_parameter("star",kind=="Star")
			body.set_surface_override_material(i,gem)
			gems.append(gem)
	var rig: Skeleton3D = model.find_children("*","Skeleton3D",true,false)[0]
	var back := BoneAttachment3D.new()
	rig.add_child(back)
	back.bone_name = "Mantle"
	var spines := MultiMeshInstance3D.new()
	quartz.shader = preload("res://shaders/prismarch_spire.gdshader")
	fan.transform_format = MultiMesh.TRANSFORM_3D
	fan.use_colors = true
	fan.mesh = Crystal.mesh(quartz)
	fan.instance_count = Crystal.COUNT
	spines.multimesh = fan
	back.add_child(spines)
	add_child(glow)
	glow.position = Vector3(0,2.2,1.63)
	glow.light_color = COLORS[0]
	glow.omni_range = 2.45
	glow.omni_attenuation = 1.6
	add_child(spell)
	for side in [0,-1,1]:
		var surf := MeshInstance3D.new()
		var plane := PlaneMesh.new()
		plane.size = Vector2(7.4,7.4)
		plane.subdivide_width = 88 if side else 0
		surf.mesh = plane
		surf.position.y = .07
		surf.extra_cull_margin = 4
		surf.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var shader := ShaderMaterial.new()
		shader.shader = SPELL
		shader.set_shader_parameter("strand",float(side))
		surf.material_override = shader
		layers.append(shader)
		spell.add_child(surf)
	var particles := MultiMeshInstance3D.new()
	var prism := SphereMesh.new()
	prism.radial_segments = 5
	prism.rings = 1
	var material := StandardMaterial3D.new()
	material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	material.vertex_color_use_as_albedo = true
	prism.material = material
	shards.transform_format = MultiMesh.TRANSFORM_3D
	shards.use_colors = true
	shards.mesh = prism
	shards.instance_count = 64
	particles.multimesh = shards
	particles.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(particles)

func _process(delta: float) -> void:
	clock += delta
	var clip := animation.assigned_animation
	var t := 0.0
	if not clip.is_empty():
		t = animation.current_animation_position / animation.get_animation(clip).length
	var dying := clip == "Death"
	var casting := clip in ["Attack","Prism/Cross","Prism/Slam"] and t > 0 and t < 1
	var energy := smoothstep(.08,.55,t)*(1.-smoothstep(.67,.97,t)) if casting else 0.
	var pulse := 1. if casting else 1.+.118*sin(clock*3.4)
	if dying:
		pulse *= 1.0-smoothstep(.15,.83,t)
	if clip == "Hit":
		pulse += 1.6*sin(t*PI)
	var shine := energy*energy
	quartz.set_shader_parameter("flash",shine*.82)
	for i in Crystal.COUNT:
		var tint := Color("7734ee") if i%2 else Color("c15aff")
		fan.set_instance_transform(i,Crystal.fan(i,energy))
		fan.set_instance_color(i,tint.lerp(Crystal.BLUE if i%2 else Crystal.ICE,shine))
	glow.light_color = Color("ae60ff").lerp(Crystal.ICE,shine)
	glow.light_energy = pulse*(.22+energy*1.1)
	for gem in gems:
		gem.set_shader_parameter("phase",t*2.45 if casting else clock*.27)
		gem.set_shader_parameter("charge",energy)
		gem.set_shader_parameter("life",pulse)
	spell.visible = casting and clip=="Attack"
	# Live attacks have their own socket-bound particles in prismarch_break.
	shards.visible_instance_count = 64 if spell.visible else (24 if dying else 0)
	if not spell.visible and not dying:
		return
	for mat in layers:
		mat.set_shader_parameter("phase",t)
	for i in shards.visible_instance_count:
		var a := i*2.4 + t*5
		var life := fposmod(t*1.6+i*.618,1.0)
		var radius := 2.45+.49*sin(i*1.7+t*6)
		var h := .1+life*3.9
		var width := (.22 if i%5==0 else .058)*sin(life*PI)*energy
		if dying:
			radius = .42*sin(i*2.3)
			h = 1.16+life*2
			width = .12*sin(life*PI)*sin(PI*smoothstep(.43,1,t))
		var pos := Vector3(radius*cos(a),h,radius*sin(a))
		var basis := Basis(Vector3.UP,a).scaled(Vector3(1,1.43,1)*maxf(width,.0001))
		shards.set_instance_transform(i,Transform3D(basis,pos))
		shards.set_instance_color(i,COLORS[i%3 if casting else 1])
