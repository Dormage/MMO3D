extends Node3D
## A world-locked wake independent of the attack's much shorter recovery.
## The whole swarm shares a mesh, two travelling lights and the telegraph's
## existing terrain samples. Nothing here participates in combat or collision.
const LIFE := 3.32
const TOTAL := 6144
var age := 0.
var glow := MeshInstance3D.new()
var pool := ShaderMaterial.new()
var glass := ShaderMaterial.new()
var shards := MultiMesh.new()
var lights: Array[OmniLight3D] = []
var radius := 0.
var terrain: ImageTexture
var floor_map: Image

func _ready() -> void:
	top_level = true
	pool.shader = preload("res://shaders/vesperion_afterglow.gdshader")
	glow.material_override = pool
	glow.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(glow)
	var node := MultiMeshInstance3D.new()
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	node.add_to_group("particle_emitters")
	glass.shader = preload("res://shaders/vesperion_crystals.gdshader")
	var art := preload("res://scripts/island_sanctums.gd").new()
	art.st = SurfaceTool.new()
	art.st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in 4:
		var a := Vector3.RIGHT.rotated(Vector3.UP,i*PI*.5)
		var b := a.rotated(Vector3.UP,PI*.5)
		var tint := Color.WHITE*(.45+.16*i)
		art.tri(a,b,Vector3.UP,tint)
		art.tri(a,b,Vector3.DOWN*.36,tint.darkened(.32))
	art.st.set_material(glass)
	shards.mesh = art.st.commit()
	shards.transform_format = MultiMesh.TRANSFORM_3D
	shards.instance_count = TOTAL
	for i in TOTAL:
		shards.set_instance_transform(i,Transform3D.IDENTITY)
	node.multimesh = shards
	add_child(node)
	for color in [Color("8347ff"),Color("428dff")]:
		var light := OmniLight3D.new()
		light.omni_range = 3.2
		light.light_color = color
		light.shadow_enabled = false
		lights.append(light)
		add_child(light)
	hide()
	set_process(false)

func erupt(strike: Node3D, circle: ArrayMesh) -> void:
	global_transform = strike.global_transform
	radius = strike.nova_range
	glow.mesh = circle.duplicate()
	glow.global_basis = Basis.from_scale(Vector3(radius,1.,radius))
	glow.position = Vector3.UP*.081
	pool.set_shader_parameter("yaw",global_rotation.y)
	# Rasterize once at contact. Index by vertex position so the texture
	# is aligned to world X/Z regardless of the imported plane's UV order.
	var vertices: PackedVector3Array = circle.surface_get_arrays(0)[Mesh.ARRAY_VERTEX]
	var span := roundi(sqrt(vertices.size()))
	floor_map = Image.create_empty(span,span,false,Image.FORMAT_RF)
	for v in vertices:
		floor_map.set_pixel(roundi((v.x+1.)*.5*(span-1)),roundi((v.z+1.)*.5*(span-1)),Color(v.y,0.,0.))
	if not terrain:
		terrain = ImageTexture.create_from_image(floor_map)
	else:
		terrain.update(floor_map)
	glass.set_shader_parameter("floor_map",terrain)
	glass.set_shader_parameter("radius",radius)
	glass.set_shader_parameter("yaw",global_rotation.y)
	glass.set_shader_parameter("offset",fposmod(strike.impact,997.))
	shards.custom_aabb = AABB(Vector3(-radius-1.,-4.,-radius-1.),Vector3(2.*radius+2.,11.,2.*radius+2.))
	shards.visible_instance_count = TOTAL if get_node("/root/Controls").quality==0 else TOTAL/4
	show()
	set_process(true)
	sample(0.)

func sample(seconds: float) -> void:
	age = seconds
	if age >= LIFE:
		hide()
		set_process(false)
		return
	pool.set_shader_parameter("age",age)
	glass.set_shader_parameter("age",age)
	for i in 2:
		var wave := clampf((age-.12*i)/.63,0.,1.)
		var side := 2.*i-1.
		var a := side*(.25+.16*sin(6.*wave))
		var d := radius*(.12+wave*(.51+.16*i))
		var light := lights[i]
		# Keep the two moving lights just above the sampled terrain.
		var loc := Vector3(sin(a)*d,0.,cos(a)*d)
		var offset := global_basis*loc
		var half := (floor_map.get_width()-1)*.5
		loc.y = .87+floor_map.get_pixel(roundi(half*(1.+offset.x/radius)),roundi(half*(1.+offset.z/radius))).r
		light.position = loc
		light.light_energy = (2.1+.36*sin(18.*age+i))*(1.-smoothstep(1.63,LIFE,age))

func _process(delta: float) -> void:
	sample(age+delta)
