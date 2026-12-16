extends Node3D
## Cosmetic only. Each statue has a separate clock and a stationary plinth.
const SITES = preload("res://data/sky_dragons.json")
const HINGE := Vector3(-.4,7.,-1.77)
var stone: ShaderMaterial
var jaw: MeshInstance3D
var gaze := Node3D.new()
var iris := StandardMaterial3D.new()
var plume := MultiMeshInstance3D.new()
var flame := ShaderMaterial.new()
var light := OmniLight3D.new()
var clock := 0.
var period := 20.

func setup(world: Node3D, body: MeshInstance3D, index: int) -> void:
	var site = SITES.data[index]
	position = Vector3(site[0],site[1],site[2])
	rotation.y = -float(site[3])
	period = 19.+index*.83
	clock = fmod(index*7.37,period)
	stone = body.material_override.duplicate()
	body.material_override = stone
	body.extra_cull_margin = .7
	stone.set_shader_parameter("layer",10)
	stone.set_shader_parameter("statue_base",position)
	stone.set_shader_parameter("statue_right",basis.x)
	jaw = world.find_child("Aerie_Mandible_%d"%index,true,false)
	add_child(gaze)
	iris.albedo_color = Color("084b88")
	iris.emission_enabled = true
	iris.emission = Color("06caff")
	var eye := SphereMesh.new()
	eye.radius = .17
	eye.height = .22
	eye.radial_segments = 12
	eye.rings = 5
	eye.material = iris
	for side in [-1,1]:
		var orb := MeshInstance3D.new()
		orb.mesh = eye
		orb.position = Vector3(-.4+side*.66,7.44,-1.98)
		orb.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		gaze.add_child(orb)
	var batch := MultiMesh.new()
	batch.transform_format = MultiMesh.TRANSFORM_3D
	batch.mesh = QuadMesh.new()
	batch.instance_count = 80
	for i in batch.instance_count:
		batch.set_instance_transform(i,Transform3D.IDENTITY)
	plume.multimesh = batch
	plume.position = Vector3(-.4,6.53,-3.04)
	plume.rotation.x = -.52
	plume.extra_cull_margin = 11.
	plume.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	flame.shader = preload("res://shaders/dragon_breath.gdshader")
	flame.set_shader_parameter("vapor",preload("res://assets/worlds/island/vapor.png"))
	plume.material_override = flame
	gaze.add_child(plume)
	light.light_color = Color("29baff")
	light.omni_range = 5.
	light.omni_attenuation = .72
	gaze.add_child(light)
	_process(0.)

func _process(delta: float) -> void:
	clock = fmod(clock+delta,period)
	var camera := get_viewport().get_camera_3d()
	var nearby := camera != null and global_position.distance_squared_to(camera.global_position)<6400.
	visible = nearby
	if not nearby:
		if not gaze.visible: return
		gaze.visible = false
		jaw.transform = Transform3D.IDENTITY
		stone.set_shader_parameter("head_shift",Vector3.ZERO)
		stone.set_shader_parameter("wing_lift",0.)
		return
	gaze.visible = true
	var t := clock-2.
	var inhale := smoothstep(-1.6,-.25,t)*(1.-smoothstep(-.25,.25,t))
	var exhale := smoothstep(-.24,.15,t)*(1.-smoothstep(1.76,2.4,t))
	var glow := smoothstep(-1.6,-.1,t)*(1.-smoothstep(1.9,2.68,t))
	var idle := sin(clock*TAU*4./period)
	gaze.position = Vector3(.075*idle,.095*idle+.31*inhale-.17*exhale,.14*inhale-.19*exhale)
	var shift := basis*gaze.position
	stone.set_shader_parameter("head_shift",shift)
	stone.set_shader_parameter("wing_lift",idle*.16+inhale*.43-exhale*.15)
	var pivot := transform*HINGE
	var turn := Basis(basis.x,-.4*exhale-.1*inhale)
	jaw.transform = Transform3D(turn,pivot-turn*pivot+shift)
	iris.emission_energy_multiplier = 1.36+.32*idle+glow*1.6
	plume.visible = t>=0. and t<2.71
	if plume.visible:
		flame.set_shader_parameter("age",t)
	light.position = Vector3(-.4,7.48-exhale*1.35,-2.36-exhale*1.42)
	light.light_energy = .58+.12*idle+glow*(4.2+.45*sin(t*24.))
