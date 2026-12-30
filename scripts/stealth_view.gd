extends Node3D
## Only the owner and visible party members wear the veil.
const PAINT := [
	preload("res://shaders/outfit.gdshader"), preload("res://shaders/hero_skin.gdshader"),
	preload("res://shaders/hero_eyes.gdshader"), preload("res://shaders/hero_locks.gdshader"),
	preload("res://shaders/cape.gdshader"), preload("res://shaders/boss_relic.gdshader"), preload("res://shaders/relic_bloom.gdshader")
]
static var variants := {}
var original := {}
var hidden_fx := {}
var painted := {}
var pivot: Node3D

func apply(model_root: Node3D) -> void:
	pivot = model_root
	for part in pivot.find_children("*","GeometryInstance3D",true,false):
		_cover(part)
	get_tree().node_added.connect(_added)

func _added(node: Node) -> void:
	if node is GeometryInstance3D and is_instance_valid(pivot) and pivot.is_ancestor_of(node):
		_cover.call_deferred(node)

func _transparent(source: Material) -> Material:
	# Character paint and cape materials are per-actor. Keep their live outfit
	# and animation uniforms when switching between opaque and alpha passes.
	if source is ShaderMaterial and source.shader in PAINT:
		var shader: Shader = source.shader
		if not variants.has(shader):
			var variant := Shader.new()
			variant.code = "#define STEALTH\n" + shader.code
			variants[shader] = variant
		painted[source] = shader
		source.shader = variants[shader]
		return source
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/stealth.gdshader")
	if source is ShaderMaterial and source.shader in [preload("res://shaders/forged_shield.gdshader"),preload("res://shaders/armor_finish.gdshader")]:
		# Equipment geometry and finish are shared. Tint only this wearer's veil.
		mat.set_shader_parameter("vertex_tint",true)
	elif source is BaseMaterial3D:
		mat.set_shader_parameter("tint",source.albedo_color)
		mat.set_shader_parameter("art",source.albedo_texture)
		mat.set_shader_parameter("vertex_tint",source.vertex_color_use_as_albedo)
	return mat

func _cover(part: GeometryInstance3D) -> void:
	if not is_instance_valid(part) or original.has(part) or hidden_fx.has(part) or not is_inside_tree():
		return
	# A weapon spiral is a plane deformed by its vertex shader. Replacing
	# that shader would expose the underlying rectangle.
	if not part is MeshInstance3D or part.mesh is PlaneMesh or part.mesh is QuadMesh:
		hidden_fx[part] = part.layers
		part.layers = 0
		return
	if not part.mesh:
		return
	var overrides := []
	original[part] = [part.material_override,part.material_overlay,part.cast_shadow,overrides]
	part.material_overlay = null
	part.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	if part.material_override:
		part.material_override = _transparent(part.material_override)
	else:
		for i in part.mesh.get_surface_count():
			overrides.append(part.get_surface_override_material(i))
			part.set_surface_override_material(i,_transparent(part.get_active_material(i)))

func _exit_tree() -> void:
	if get_tree().node_added.is_connected(_added):
		get_tree().node_added.disconnect(_added)
	for mat in painted:
		mat.shader = painted[mat]
	for fx in hidden_fx:
		if is_instance_valid(fx):
			# Discard the world-space trail left while the wearer was veiled.
			if fx is CPUParticles3D and fx.name == "Stardust":
				fx.restart()
			fx.layers = hidden_fx[fx]
	for part in original:
		if not is_instance_valid(part):
			continue
		var saved: Array = original[part]
		part.material_override = saved[0]
		part.material_overlay = saved[1]
		part.cast_shadow = saved[2]
		for i in saved[3].size():
			part.set_surface_override_material(i,saved[3][i])

static func puff(world: Node3D, feet: Vector3) -> void:
	var cloud := Node3D.new()
	cloud.name = "VanishCloud"
	world.add_child(cloud)
	cloud.global_position = feet + Vector3.UP * .85
	var quad := QuadMesh.new()
	var smoke := ShaderMaterial.new()
	smoke.shader = preload("res://shaders/vanish_cloud.gdshader")
	smoke.set_shader_parameter("age",0.0)
	quad.material = smoke
	var burst := cloud.create_tween().set_parallel()
	burst.tween_property(smoke,"shader_parameter/age",1.0,.46).from(0.0)
	for i in 10:
		var part := MeshInstance3D.new()
		part.mesh = quad
		part.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		cloud.add_child(part)
		var outward := Vector3.RIGHT.rotated(Vector3.UP,i*TAU/10)
		part.position = outward*.12 + Vector3.UP*(.22*(i%3)-.32)
		part.scale = Vector3.ONE*.08
		var drift := outward*(.74+.13*(i%3)) + Vector3.UP*(.18+.16*(i%4))
		burst.tween_property(part,"position",part.position+drift,.46).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
		burst.tween_property(part,"scale",Vector3.ONE*(.86+.15*(i%3)),.19).set_delay(.012*(i%3)).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	burst.chain().tween_callback(cloud.queue_free)
