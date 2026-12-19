extends Node3D
## Ambient lights are animated by the GPU. The concert itself uses server ticks.
var actor
var lantern := OmniLight3D.new()
var glass := ShaderMaterial.new()
var furious := false

func _ready() -> void:
	actor = get_parent()
	var batch := MultiMeshInstance3D.new()
	var prism := PrismMesh.new()
	prism.size = Vector3.ONE
	glass.shader = preload("res://shaders/vesperion_votives.gdshader")
	prism.material = glass
	var motes := MultiMesh.new()
	motes.mesh = prism
	motes.transform_format = MultiMesh.TRANSFORM_3D
	motes.instance_count = 66
	for i in motes.instance_count:
		motes.set_instance_transform(i,Transform3D.IDENTITY)
	motes.custom_aabb = AABB(Vector3(-3.6,-.1,-3.6),Vector3(7.2,8.7,7.2))
	batch.multimesh = motes
	batch.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(batch)
	lantern.position = Vector3(0,2.1,1.3)
	lantern.omni_range = 5.2
	lantern.light_energy = .43
	lantern.light_color = Color("37e3cd")
	lantern.shadow_enabled = false
	add_child(lantern)

func _process(_delta: float) -> void:
	visible = not actor._dead and not actor._model_sleeping
	if not visible or not actor.boss_motion or furious == (actor.health*2 <= actor.base_health):
		return
	furious = not furious
	lantern.light_color = Color("ff1e47") if furious else Color("37e3cd")
	glass.set_shader_parameter("furious",furious)
	for material in actor.boss_motion.accents:
		material.set_shader_parameter("furious",furious)
