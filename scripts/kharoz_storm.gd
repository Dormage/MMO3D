extends Node3D
## The windup belongs to the spell. Sand and smoke stay on the dunes after
## the caster recovers, turns, dies or leaves the client's interest area.
const LIFETIME := 4.2
const Cloud := preload("res://shaders/kharoz_wind.gdshader")
const Vapor := preload("res://assets/worlds/island/vapor.png")
var region: Node3D
var surface: ShaderMaterial
var debris: MultiMeshInstance3D
var sockets := PackedVector3Array()
var smoking := 0
var burn := Vector4.ZERO

static func batch(count: int) -> MultiMeshInstance3D:
	var node := MultiMeshInstance3D.new()
	var mat := ShaderMaterial.new()
	mat.shader = Cloud
	mat.set_shader_parameter("vapor",Vapor)
	var mesh := QuadMesh.new()
	mesh.material = mat
	var particles := MultiMesh.new()
	particles.transform_format = MultiMesh.TRANSFORM_3D
	particles.use_custom_data = true
	particles.mesh = mesh
	particles.instance_count = count
	particles.visible_instance_count = 0
	node.multimesh = particles
	node.extra_cull_margin = 8.
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	node.add_to_group("particle_emitters")
	return node

static func place(node: MultiMeshInstance3D, i: int, point: Vector3, kind: int, size: float) -> void:
	node.multimesh.set_instance_transform(i,Transform3D(Basis.IDENTITY,point))
	node.multimesh.set_instance_custom_data(i,Color(kind,fposmod(.618034*i,.999),size,atan2(point.z,point.x) if kind==2 else i*2.39996))

func _ready() -> void:
	add_to_group("kharoz_dunes")
	top_level = true
	debris = batch(72)
	add_child(debris)
	set_process(false)

func survey(map: Node3D, ground: ShaderMaterial, patches: Array) -> void:
	region = map
	surface = ground
	# Desert plants and rock plates share tiled meshes. Keep the highest
	# actual vertex per small patch, in world space, for the smoke origins.
	var tops := {}
	for patch: MeshInstance3D in patches:
		for i in patch.mesh.get_surface_count():
			var vs: PackedVector3Array = patch.mesh.surface_get_arrays(i)[Mesh.ARRAY_VERTEX]
			for j in range(0,vs.size(),5):
				var point := patch.global_transform*vs[j]
				var cell := Vector2i((Vector2(point.x,point.z)/2.5).floor())
				if not tops.has(cell) or tops[cell].y < point.y:
					tops[cell] = point
	sockets = PackedVector3Array(tops.values())

func erupt(point: Vector3, radius: float, big: bool) -> void:
	global_position = point
	burn = Vector4(point.x,point.z,radius,0.)
	var count := 0
	var size := 1. if big else .54
	# Anchor each little fire to the slope once. Motion and erosion run on
	# the GPU, with no physics queries or particle spawning per frame.
	var flames := 36 if big else 14
	for i in flames:
		var angle := (i%12)*TAU/12.+.11*sin(i*8.21)
		var d := radius*(.37+.46*fposmod(i*.618034,1.))
		var pos := Vector3(cos(angle)*d,0.,sin(angle)*d)
		var y: float = region._ground_height(point.x+pos.x,point.z+pos.z)
		if not is_finite(y):
			continue
		pos.y = y-point.y
		place(debris,count,pos,1,size)
		count += 1
		if i%2==0:
			place(debris,count,pos,2,size)
			count += 1
	smoking = 0
	for socket in sockets:
		var offset := socket-point
		if offset.length_squared()>radius*radius*2.56:
			continue
		place(debris,count,offset,3,.84)
		count += 1
		smoking += 1
		if smoking>=18:
			break
	debris.multimesh.visible_instance_count = count
	set_process(true)
	_process(0.)

func _process(delta: float) -> void:
	burn.w += delta
	if burn.w >= LIFETIME:
		burn = Vector4.ZERO
		smoking = 0
		debris.multimesh.visible_instance_count = 0
		set_process(false)
	surface.set_shader_parameter("sunfire",burn)
	debris.multimesh.mesh.material.set_shader_parameter("age",burn.w)
