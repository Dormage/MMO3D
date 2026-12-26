extends Node3D
## Residue stays where the blow landed, even when Ossivar turns or dies.
const LIFE := 4.65
const MAX_VENTS := 32
var soil: ShaderMaterial
var court: ShaderMaterial
var region: Node3D
var pulse := Vector4.ZERO
var mist := ShaderMaterial.new()
var vents := MultiMesh.new()

func setup(world: Node3D, ground: ShaderMaterial, slate: ShaderMaterial) -> void:
	region = world
	soil = ground
	court = slate
	top_level = true
	add_to_group("ossivar_marsh")
	mist.shader = preload("res://shaders/ossivar_miasma.gdshader")
	mist.set_shader_parameter("vapor",preload("res://assets/worlds/island/vapor.png"))
	var quad := QuadMesh.new()
	quad.material = mist
	vents.mesh = quad
	vents.transform_format = MultiMesh.TRANSFORM_3D
	vents.use_custom_data = true
	vents.instance_count = MAX_VENTS
	vents.visible_instance_count = 0
	var clouds := MultiMeshInstance3D.new()
	clouds.multimesh = vents
	clouds.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	clouds.extra_cull_margin = 6.
	add_child(clouds)
	clouds.add_to_group("particle_emitters")
	set_process(false)

func spill(point: Vector3, radius: float, big: bool, tick: int) -> void:
	global_position = point
	pulse = Vector4(point.x,point.z,radius,0.)
	# Repeatable for observers of the same impact, varied between attacks.
	var rng := RandomNumberGenerator.new()
	rng.seed = tick ^ hash(point.snapped(Vector3.ONE*.25))
	var count := 0
	var total := MAX_VENTS if big else 12
	for i in total:
		var az := (i+rng.randf())*TAU/total
		var distance := radius*sqrt(rng.randf_range(.10,.77))
		var pos := Vector3(cos(az),0,sin(az))*distance
		var y: float = region._ground_height(point.x+pos.x,point.z+pos.z)
		if not is_finite(y) or absf(y-point.y)>3.:
			continue
		pos.y = y-point.y
		var size := rng.randf_range(.67,1.24)*(1. if big else .64)
		vents.set_instance_transform(count,Transform3D(Basis.IDENTITY,pos))
		vents.set_instance_custom_data(count,Color(rng.randf(),size,rng.randf(),rng.randf()))
		count += 1
	vents.visible_instance_count = count
	set_process(true)
	_process(0.)

func _process(delta: float) -> void:
	pulse.w += delta
	if pulse.w>=LIFE:
		pulse = Vector4.ZERO
		vents.visible_instance_count = 0
		set_process(false)
	soil.set_shader_parameter("blight",pulse)
	if court:
		court.set_shader_parameter("blight",pulse)
	mist.set_shader_parameter("age",pulse.w)
