extends RefCounted
## Actor factory for quest scenes. Models face +Z and stand on local y=0.
const ROSTER := "res://data/townsfolk.json"

static func create(key: String) -> Node3D:
	var path := "res://assets/models/townsfolk/"+key+".glb"
	var util := preload("res://scripts/glb_util.gd")
	var actor: Node3D = util.instantiate(path) if ResourceLoader.exists(path) else util.instantiate_raw(path)
	var paint := ShaderMaterial.new()
	paint.shader = preload("res://shaders/townsfolk.gdshader")
	for part in actor.find_children("*","MeshInstance3D",true,false):
		part.material_override = paint
	var player: AnimationPlayer = actor.find_child("AnimationPlayer",true,false)
	player.get_animation("Idle").loop_mode = Animation.LOOP_LINEAR
	player.play("Idle")
	return actor

static func gesture(actor: Node3D, clip: String) -> void:
	var player: AnimationPlayer = actor.find_child("AnimationPlayer",true,false)
	player.clear_queue()
	player.play(clip,.15)
	if clip != "Idle":
		player.queue("Idle")
