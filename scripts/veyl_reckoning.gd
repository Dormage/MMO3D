extends Node3D
## World-space aftermath. These are transient apparitions, never combat actors.
const LIFE := 2.56
const COUNT := 12
var pulse := Vector4.ZERO
var land: ShaderMaterial
var region: Node3D
var masks := MultiMesh.new()
var wisps := MultiMesh.new()

func setup(world: Node3D, ground: ShaderMaterial) -> void:
	top_level = true
	region = world
	land = ground
	add_to_group("veyl_reckoning")
	var art := preload("res://scripts/bone_prison.gd").new()
	masks.mesh = art.build_skull()
	wisps.mesh = QuadMesh.new()
	for mesh in [masks,wisps]:
		var mat := ShaderMaterial.new()
		if mesh==masks:
			mat.shader = preload("res://shaders/veyl_spectre.gdshader")
		else:
			mat.shader = preload("res://shaders/veyl_shroud.gdshader")
			mat.set_shader_parameter("cloud",preload("res://assets/worlds/island/vapor.png"))
		mesh.mesh.surface_set_material(0,mat)
		mesh.transform_format = MultiMesh.TRANSFORM_3D
		mesh.use_custom_data = true
		mesh.instance_count = COUNT
		mesh.visible_instance_count = 0
		var node := MultiMeshInstance3D.new()
		node.multimesh = mesh
		node.extra_cull_margin = 6.
		node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(node)
		node.add_to_group("particle_emitters")
	set_process(false)

func reap(point: Vector3, radius: float, big: bool) -> void:
	global_position = point
	pulse = Vector4(point.x,point.z,radius,0.)
	var count := 0
	var total := COUNT if big else 5
	for i in total:
		var az := (i+.32)*TAU/total
		var distance := radius*(.53+.31*fposmod(i*.618,1.))
		var pos := Vector3(cos(az),0,sin(az))*distance
		var y: float = region._ground_height(point.x+pos.x,point.z+pos.z)
		if not is_finite(y) or absf(y-point.y)>3.:
			continue
		pos.y = y-point.y
		var size := (.73+.27*cos(az*3.))*(1.36 if big else .92)
		var data := Color(.04+.25*distance/radius,1.78+.41*sin(az*4.),size,az)
		for mesh in [masks,wisps]:
			mesh.set_instance_transform(count,Transform3D(Basis(Vector3.UP,.51*cos(az)),pos))
			mesh.set_instance_custom_data(count,data)
		count += 1
	masks.visible_instance_count = count
	wisps.visible_instance_count = count
	set_process(true)
	_process(0.)

func _process(delta: float) -> void:
	pulse.w += delta
	if pulse.w>=LIFE:
		pulse = Vector4.ZERO
		masks.visible_instance_count = 0
		wisps.visible_instance_count = 0
		set_process(false)
	if land:
		land.set_shader_parameter("reckoning",pulse)
	for mesh in [masks,wisps]:
		mesh.mesh.surface_get_material(0).set_shader_parameter("age",pulse.w)
