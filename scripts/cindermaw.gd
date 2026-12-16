extends GPUParticles3D
## A small updraft follows the spine, with a bright core and cooling ash.
func _ready() -> void:
	position = Vector3(0,2.53,-.15)
	amount = 38
	lifetime = 1.05
	preprocess = .85
	visibility_range_end = 31
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var fx := ParticleProcessMaterial.new()
	fx.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	fx.emission_box_extents = Vector3(.43,.11,.21)
	fx.direction = Vector3.UP
	fx.spread = 17
	fx.gravity = Vector3(.25,.55,0)
	fx.initial_velocity_min = .86
	fx.initial_velocity_max = 1.45
	fx.scale_min = .35
	var ramp := GradientTexture1D.new()
	ramp.gradient = Gradient.new()
	ramp.gradient.offsets = PackedFloat32Array([0,.44,.73,1])
	ramp.gradient.colors = PackedColorArray([Color(1,.83,.14),Color(1,.32,.01),Color(.74,.054,.01),Color(.3,.13,.09,0)])
	fx.color_ramp = ramp
	process_material = fx
	var spark := PrismMesh.new()
	spark.size = Vector3(.065,.21,.057)
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.vertex_color_use_as_albedo = true
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	spark.material = mat
	draw_pass_1 = spark
