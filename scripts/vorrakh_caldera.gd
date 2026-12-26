extends Node3D
## A local eclipse over Sobioor. Negative time follows the cast, positive
## time cools in world space even if the wyrm moves away after contact.
const LIFE := 3.13
const VENTS := 12
var pulse := Vector4.ZERO
var terrain: Array[ShaderMaterial] = []
var rocks := MultiMesh.new()
var jets := MultiMesh.new()
var region: Node3D
var caster: Node3D

func setup(world: Node3D) -> void:
	top_level = true
	region = world
	add_to_group("vorrakh_caldera")
	var stone := SphereMesh.new()
	stone.radial_segments = 5
	stone.rings = 2
	stone.height = 1.4
	rocks.mesh = stone
	jets.mesh = QuadMesh.new()
	for mesh in [rocks,jets]:
		var mat := ShaderMaterial.new()
		if mesh==rocks:
			mat.shader = preload("res://shaders/vorrakh_ejecta.gdshader")
		else:
			mat.shader = preload("res://shaders/vorrakh_vent.gdshader")
			mat.set_shader_parameter("cloud",preload("res://assets/worlds/island/vapor.png"))
		mesh.mesh.surface_set_material(0,mat)
		mesh.transform_format = MultiMesh.TRANSFORM_3D
		mesh.use_custom_data = true
		mesh.instance_count = VENTS*(4 if mesh==rocks else 1)
		mesh.visible_instance_count = 0
		var node := MultiMeshInstance3D.new()
		node.multimesh = mesh
		node.extra_cull_margin = 8.
		node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		node.add_to_group("particle_emitters")
		add_child(node)
	set_process(false)

func _place(point: Vector3, radius: float, big: bool) -> void:
	global_position = point
	rocks.mesh.surface_get_material(0).set_shader_parameter("nova",big)
	var count := 0
	var total := VENTS if big else 5
	for i in total:
		var az := (i+.27)*TAU/total
		var distance := radius*(.42+.37*fposmod(i*.618,1.))
		var pos := Vector3(cos(az),0,sin(az))*distance
		var y: float = region._ground_height(point.x+pos.x,point.z+pos.z)
		if not is_finite(y) or absf(y-point.y)>3.:
			continue
		pos.y = y-point.y
		var base := Transform3D(Basis(Vector3.UP,-az),pos)
		var size := (.83+.22*cos(az*3.))*(1. if big else .54)
		jets.set_instance_transform(count,base)
		jets.set_instance_custom_data(count,Color(distance/radius,size,az,0.))
		for k in 4:
			var id := count*4+k
			rocks.set_instance_transform(id,base)
			rocks.set_instance_custom_data(id,Color(distance/radius,size,az+1.67*k,k))
		count += 1
	rocks.visible_instance_count = count*4
	jets.visible_instance_count = count

func gather(source: Node3D, radius: float, p: float) -> void:
	if caster!=source or not is_equal_approx(pulse.z,radius) or global_position.distance_squared_to(source.global_position)>.01:
		caster = source
		_place(source.global_position,radius,true)
	set_process(true)
	_update(radius,minf(-.001,p-1.))

func erupt(point: Vector3, radius: float, big: bool) -> void:
	caster = null
	_place(point,radius,big)
	set_process(true)
	_update(radius,0.)

func cancel(source: Node3D) -> void:
	if caster==source:
		_clear()

func _update(radius: float, age: float) -> void:
	pulse = Vector4(global_position.x,global_position.z,radius,age) if radius>0. else Vector4.ZERO
	for mat in terrain:
		mat.set_shader_parameter("sunfall",pulse)
	for mesh in [rocks,jets]:
		mesh.mesh.surface_get_material(0).set_shader_parameter("age",age)

func _clear() -> void:
	caster = null
	rocks.visible_instance_count = 0
	jets.visible_instance_count = 0
	_update(0.,0.)
	set_process(false)

func _process(delta: float) -> void:
	if pulse.w<0.:
		if not is_instance_valid(caster) or not caster.is_visible_in_tree() or caster.actor._model_sleeping:
			_clear()
		return
	if pulse.w+delta>=LIFE:
		_clear()
	else:
		_update(pulse.z,pulse.w+delta)
