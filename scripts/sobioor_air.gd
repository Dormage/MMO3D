extends Node3D
## Dress the already conditioned world. Preserve the underlying physics and navigation.
const FIELD_PATH := "res://assets/worlds/sobioor/sunfall_field.png"
const GRAIN_PATH := "res://assets/worlds/sobioor/sunfall_grain.png"
const DETAIL_PATH := "res://assets/worlds/sobioor/sunfall_detail.glb"
const PALETTE := {
	"umber":"714046", "brick":"aa5640", "rose":"ce794c", "earth":"984b3e", "cap":"e9ab65",
	"clay":"df9d61", "gold":"e9ae51", "obsidian":"3a2436", "basalt":"573644",
	"bone":"e4c28e", "soul":"36cab1", "magma":"d75121", "sun":"ff9a39",
	"silk":"982038", "leaf":"b9ad5b", "jade":"377d68", "dry":"b76d42", "bark":"663741"}
const KINDS := {"gold":1,"soul":2,"obsidian":3,"basalt":3,"bone":4,"silk":5,
	"sun":6,"magma":6,"jade":7,"leaf":7,"dry":7,"bark":7}

# Spatial batches share one material per treatment. Only substantial relief
# casts shadows, with no collision or navigation on the visual layer.
const TYPES := {"Scrub":1,"Cloth":2,"Glass":3,"Backdrop":4,"Eclipse":5,"Zenith":6,"Nadir":7}

var caldera: Node3D
var _grain: Texture2D
var _field: Texture2D


func _material(shader: Shader) -> ShaderMaterial:
	var mat := ShaderMaterial.new()
	mat.shader = shader
	mat.set_shader_parameter("grain",_grain)
	mat.set_shader_parameter("field",_field)
	return mat


func _dress() -> void:
	var materials := {}
	for id in ["Sand","Stone","Detail","Molten"]:
		var mesh := get_parent().find_child(id,true,false) as MeshInstance3D
		if not mesh:
			push_warning("Sobioor missing " + id)
			continue
		if id == "Sand" or id == "Molten":
			mesh.material_override = _material(preload("res://shaders/sobioor_sand.gdshader") if id=="Sand" else preload("res://shaders/sobioor_melt.gdshader"))
			if id=="Sand":
				caldera.terrain.append(mesh.material_override)
			mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			continue
		for i in mesh.mesh.get_surface_count():
			var source := mesh.mesh.surface_get_material(i)
			if not source:
				continue
			var key := source.resource_name
			# The shared wind conditioner leaves the leaf material unnamed.
			if key.is_empty() and source is ShaderMaterial and source.shader==preload("res://shaders/vegetation_wind.gdshader"):
				key = "leaf"
			if not PALETTE.has(key):
				continue
			if not materials.has(key):
				var mat := _material(preload("res://shaders/sobioor_relic.gdshader"))
				var c := Color(PALETTE[key])
				mat.set_shader_parameter("pigment",Vector3(c.r,c.g,c.b))
				mat.set_shader_parameter("kind",KINDS.get(key,0))
				caldera.terrain.append(mat)
				materials[key] = mat
			mesh.set_surface_override_material(i,materials[key])


func _landmarks() -> void:
	var model := preload("res://scripts/glb_util.gd").instantiate(DETAIL_PATH)
	if not model:
		return
	model.name = "Sunfall"
	add_child(model)
	var surfaces := {}
	for mesh: MeshInstance3D in model.find_children("*","MeshInstance3D",true,false):
		var kind: int = TYPES.get(String(mesh.name).get_slice("_",0),0)
		if not surfaces.has(kind):
			var mat := ShaderMaterial.new()
			mat.shader = preload("res://shaders/sobioor_detail.gdshader")
			mat.set_shader_parameter("grain",_grain)
			mat.set_shader_parameter("kind",kind)
			surfaces[kind] = mat
		mesh.material_override = surfaces[kind]
		mesh.extra_cull_margin = 3.8 if kind >= 5 else .25
		if kind != 4:
			mesh.visibility_range_end = 56.0 if kind == 1 else 105.0
		if kind != 0:
			mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


func _wind() -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = 7026
	var dust := PackedVector3Array()
	for i in 117:
		var x := rng.randf_range(-57,57)
		var z := rng.randf_range(-58,58)
		if x>9 and z< -15 and (x<16 or z> -29):
			continue # Keep the moving sheets clear of the ramp.
		var h := 3.0 if x>=16 and z<= -29 else 0.0
		dust.append(Vector3(x,h+.56,z))
	for i in 48:
		var z := rng.randf_range(-120,120)
		dust.append(Vector3(-110 if i%2 else -68,.58,z))
	_sheets("Sirocco",dust,Vector2(12,2.38),false)
	_sheets("Corona",PackedVector3Array([Vector3(-41.5,4,-44)]),Vector2(8,8),true)


func _sheets(label: String, sites: PackedVector3Array, size: Vector2, corona: bool) -> void:
	var quad := QuadMesh.new()
	quad.size = size
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/sobioor_wind.gdshader")
	mat.set_shader_parameter("grain",_grain)
	mat.set_shader_parameter("corona",corona)
	quad.material = mat
	var batch := MultiMesh.new()
	batch.transform_format = MultiMesh.TRANSFORM_3D
	batch.mesh = quad
	batch.instance_count = sites.size()
	for i in sites.size():
		batch.set_instance_transform(i,Transform3D(Basis.IDENTITY,sites[i]))
	var sheets := MultiMeshInstance3D.new()
	sheets.name = label
	sheets.multimesh = batch
	sheets.extra_cull_margin = 8.0
	sheets.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	sheets.add_to_group(&"sobioor_extra")
	add_child(sheets)


func _horizon() -> void:
	var sky := MeshInstance3D.new()
	sky.name = "OchreSky"
	var dome := SphereMesh.new()
	dome.radius = 310
	dome.height = 620
	dome.radial_segments = 24
	dome.rings = 12
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/sobioor_sky.gdshader")
	mat.set_shader_parameter("grain",_grain)
	dome.material = mat
	sky.mesh = dome
	sky.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(sky)


func _eruptions() -> void:
	var points := [Vector3(38,.13,40),Vector3(43,.13,44),Vector3(35,.13,46),
		Vector3(40,.13,49),Vector3(46,.13,41),Vector3(49,.13,46)]
	# Spatter follows the river centreline, away from the three crossings.
	for z in [-110,-91,-54,-37,-16,19,39,58,93,113]:
		points.append(Vector3(-87+7*sin(z*.069)+3*sin(z*.149),-.19,z))
	var rng := RandomNumberGenerator.new()
	rng.seed = 9741
	var drop := SphereMesh.new()
	drop.radius = .1
	drop.height = .36
	drop.radial_segments = 5
	drop.rings = 3
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/sobioor_spatter.gdshader")
	drop.material = mat
	var batch := MultiMesh.new()
	batch.transform_format = MultiMesh.TRANSFORM_3D
	batch.mesh = drop
	batch.use_custom_data = true
	batch.instance_count = 16*points.size()
	for i in points.size():
		var speed := rng.randf_range(.24,.39)
		for j in 16:
			var idx := i*16+j
			var phase := i*.421+rng.randf_range(0,.18)
			batch.set_instance_transform(idx,Transform3D(Basis.IDENTITY,points[i]))
			batch.set_instance_custom_data(idx,Color(phase,rng.randf_range(0,TAU),rng.randf_range(.78,2.61),speed))
	var vents := MultiMeshInstance3D.new()
	vents.name = "Eruptions"
	vents.multimesh = batch
	vents.extra_cull_margin = 3.0
	vents.visibility_range_end = 56
	vents.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	vents.add_to_group(&"sobioor_extra")
	add_child(vents)


func _ready() -> void:
	caldera = preload("res://scripts/vorrakh_caldera.gd").new()
	add_child(caldera)
	caldera.setup(get_parent())
	if DisplayServer.get_name() == "headless":
		return
	# RegionState preloads this script. Keep the two map textures scoped to this visit.
	_field = load(FIELD_PATH)
	_grain = load(GRAIN_PATH)
	_dress.call_deferred()
	_landmarks()
	_horizon()
	_eruptions()
	_wind()
	var shrine := Vector3(-41.5, 0.3, -44)
	var court := Vector3(-31, 0.14, 20)
	var amber := Color(1, .23, .02)
	_ring(shrine, 3.2, amber)
	_ring(court, 7.72, Color(.04, .94, .81))
	_ring(Vector3(30,.06,27), 1.4, amber)
	var fire := OmniLight3D.new()
	fire.light_color = amber
	fire.add_to_group(&"sobioor_extra")
	fire.light_energy = 1.7
	fire.omni_range = 9
	fire.position = shrine + Vector3.UP*2
	add_child(fire)
	var sparks := GPUParticles3D.new()
	sparks.position = shrine
	sparks.amount = 92
	sparks.lifetime = 3.2
	sparks.visibility_aabb = AABB(Vector3(-5,-1,-5),Vector3(14,11,10))
	var process := ParticleProcessMaterial.new()
	process.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_SPHERE
	process.emission_sphere_radius = 2.4
	process.direction = Vector3.UP
	process.spread = 22
	process.gravity = Vector3(.65,.3,0)
	process.initial_velocity_min = 1.1
	process.initial_velocity_max = 2.6
	process.scale_min = .25
	var ember := BoxMesh.new()
	ember.size = Vector3(.067,.115,.067)
	var glow := StandardMaterial3D.new()
	glow.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	glow.albedo_color = Color(1,.68,.09)
	ember.material = glow
	sparks.draw_pass_1 = ember
	sparks.process_material = process
	sparks.visibility_range_end = 48
	add_child(sparks)
	_light_scar(sparks)

func _ring(at: Vector3, radius: float, tint: Color) -> void:
	var ring := MeshInstance3D.new()
	ring.position = at
	var band := TorusMesh.new()
	band.outer_radius = radius+.065
	band.inner_radius = radius-.065
	band.rings = 96
	band.ring_segments = 6
	ring.mesh = band
	ring.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/sobioor.gdshader")
	mat.set_shader_parameter("tint",tint)
	ring.material_override = mat
	add_child(ring)

func _light_scar(sparks: GPUParticles3D) -> void:
	for offset in [Vector3(-8,0,0), Vector3(3,0,-6), Vector3(6,0,5)]:
		var vent: Vector3 = Vector3(41,1.6,45) + offset
		var light := OmniLight3D.new()
		light.position = vent
		light.light_color = Color(1,.26,.045)
		light.add_to_group(&"sobioor_extra")
		light.light_energy = 2.45
		light.omni_range = 10
		light.distance_fade_enabled = true
		light.distance_fade_begin = 36
		add_child(light)
		var ash := sparks.duplicate() as GPUParticles3D
		ash.position = vent - Vector3.UP
		ash.amount = 42
		ash.visibility_range_end = 48
		ash.add_to_group(&"sobioor_extra")
		add_child(ash)
