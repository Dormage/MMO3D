extends Node3D
## Two ceremonial sites. All ambient motion stays on the GPU.
func _ready() -> void:
	if DisplayServer.get_name() == "headless":
		return
	var shrine := Vector3(-41.5, 0.3, -44)
	var court := Vector3(-31, 0.14, 20)
	var amber := Color(1, .23, .02)
	_ring(shrine, 3.2, amber)
	_ring(court, 6.95, Color(.04, .94, .81))
	_ring(Vector3(30,.06,27), 1.4, amber)
	var fire := OmniLight3D.new()
	fire.light_color = amber
	fire.light_energy = 3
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
	add_child(sparks)
	# The region loads its GLB during the parent ready callback.
	_light_scar.call_deferred(sparks)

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
	var melt := get_parent().find_child("Molten",true,false) as MeshInstance3D
	if not melt:
		push_warning("Sobioor lake mesh missing")
		return
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/sobioor_melt.gdshader")
	melt.material_override = mat
	melt.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	for offset in [Vector3(-8,0,0), Vector3(3,0,-6), Vector3(6,0,5)]:
		var vent: Vector3 = Vector3(41,1.6,45) + offset
		var light := OmniLight3D.new()
		light.position = vent
		light.light_color = Color(1,.26,.045)
		light.light_energy = 4.0
		light.omni_range = 10
		light.distance_fade_enabled = true
		light.distance_fade_begin = 36
		add_child(light)
		var ash := sparks.duplicate() as GPUParticles3D
		ash.position = vent - Vector3.UP
		ash.amount = 42
		ash.visibility_range_end = 48
		add_child(ash)
