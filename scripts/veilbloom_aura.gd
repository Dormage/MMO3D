extends MultiMeshInstance3D
## Pollen drifting around a living Veilbloom. It scatters when he dies.
var actor: Node3D
var life := 1.
var mat := ShaderMaterial.new()

func _init(owner_actor: Node3D) -> void:
	actor = owner_actor
	mat.shader = preload("res://shaders/veil_pollen.gdshader")
	mat.set_shader_parameter("tone",Color("de67ff"))
	mat.set_shader_parameter("edge",Color("fff4a8"))
	var quad := QuadMesh.new()
	quad.size = Vector2.ONE*2.
	quad.material = mat
	multimesh = MultiMesh.new()
	multimesh.transform_format = MultiMesh.TRANSFORM_3D
	multimesh.use_colors = true
	multimesh.mesh = quad
	multimesh.instance_count = 22
	for i in 22:
		multimesh.set_instance_transform(i,Transform3D.IDENTITY)
		multimesh.set_instance_color(i,Color.WHITE)
	multimesh.custom_aabb = AABB(Vector3(-3,-1,-3),Vector3(6,6,6))
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_to_group("particle_emitters")

func _process(delta: float) -> void:
	var goal := 0. if actor._dead else 1.
	if life != goal:
		life = move_toward(life,goal,delta*.8)
		mat.set_shader_parameter("life",life)
