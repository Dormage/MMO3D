extends SceneTree
## Exercise the same camera plane convention as the game without loading a biome.
func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	var camera := Camera3D.new()
	root.add_child(camera)
	var actor := PopulationActor.new()
	actor.add_to_group("island_enemies")
	actor.model_path = "res://assets/models/monsters/gloomfang.glb"
	root.add_child(actor)
	actor.position = Vector3(80,0,-12)
	actor.update_model_visibility(camera.get_frustum())
	var ok := actor._model_sleeping and not actor._model.visible and actor.collision_layer == 4
	actor.engaged = true
	actor.update_model_visibility(camera.get_frustum())
	ok = ok and not actor._model_sleeping and actor._model.visible
	actor.engaged = false
	actor.update_model_visibility(camera.get_frustum())
	camera.position.x = 80
	actor.update_model_visibility(camera.get_frustum())
	ok = ok and not actor._model_sleeping and actor._model.can_process()
	actor.set_physics_process(false)
	actor.position = Vector3(0,0.05,0)
	_box(Vector3(0,-0.5,0),Vector3(6,1,6),1)
	_box(Vector3(2,1,0),Vector3(0.1,2,4),2)
	await physics_frame
	await physics_frame
	for i in 12:
		actor._physics_process(1.0/60)
		await physics_frame
	ok = ok and actor.is_on_floor()
	var settled := actor.position
	for i in 20:
		actor._step_body(1.0/60)
	ok = ok and actor.position == settled
	for i in 100:
		actor.velocity = Vector3.RIGHT*2
		actor._step_body(1.0/60)
	ok = ok and actor.position.x > 0.9 and actor.position.x < 1.65
	for i in 180:
		actor.velocity = Vector3.LEFT*2
		actor._step_body(1.0/60)
	ok = ok and actor.position.x >= -3.0 and actor.position.x < -2.9
	actor.position = Vector3(0,0.4,0)
	actor.velocity = Vector3.ZERO
	for i in 24:
		actor._physics_process(1.0/60)
		await physics_frame
	ok = ok and actor.position.y < 0.02 and actor.is_on_floor()
	print("MONSTER_VISIBILITY passed=",ok)
	quit(0 if ok else 1)


func _box(center: Vector3, size: Vector3, layer: int) -> void:
	var body := StaticBody3D.new()
	body.position = center
	body.collision_layer = layer
	var collider := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = size
	collider.shape = box
	body.add_child(collider)
	root.add_child(body)
