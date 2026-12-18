extends Node3D
## Pairs face each other across the stalls. The two sentries face the approaches.
const Cast = preload("res://scripts/townsfolk.gd")
const POSTS := {
	"kest": Vector3(7,2.45,-8),
	"moth": Vector3(-2,2.45,-18),
	"barge": Vector3(18,2.45,-31),
	"lace": Vector3(9,2.45,-19),
	"nibs": Vector3(-2,2.45,-16),
	"sedge": Vector3(-5,2.45,-31),
	"flintlock": Vector3(16,2.45,-31),
	"roan": Vector3(8,2.45,-37),
	"glint": Vector3(-3,2.45,-31),
	"wren": Vector3(9,2.45,-21)
}
const PARTNERS := {"moth":"nibs","barge":"flintlock","lace":"wren","sedge":"glint"}
var crew := {}
var turn := 0
var next := 1.0

func outfit(key: String, parent: Node3D) -> Node3D:
	var actor := Cast.create(key)
	parent.add_child(actor)
	actor.name = key
	var player: AnimationPlayer = actor.find_child("AnimationPlayer",true,false)
	player.play("Idle")
	player.seek(fmod(crew.size()*1.618,player.current_animation_length),true)
	for part in actor.find_children("*","MeshInstance3D",true,false):
		part.visibility_range_end = 42
	crew[key] = actor
	return actor

func populate(chief: StaticBody3D) -> void:
	outfit("marra",chief)
	for key in POSTS:
		var actor := outfit(key,self)
		actor.global_position = POSTS[key]
		actor.add_to_group("smugglers")
	crew.kest.rotation.y = -.36
	crew.roan.rotation.y = 2.8
	for a in PARTNERS:
		var b = PARTNERS[a]
		crew[a].look_at(POSTS[b],Vector3.UP,true)
		crew[b].look_at(POSTS[a],Vector3.UP,true)

func _process(delta: float) -> void:
	next -= delta
	if next > 0: return
	next = 2.3
	var speakers := ["moth","nibs","lace","wren","kest","glint","sedge","barge","flintlock","roan"]
	var key: String = speakers[turn]
	turn = (turn+1)%speakers.size()
	var camera := get_viewport().get_camera_3d()
	if camera and camera.global_position.distance_to(crew[key].global_position)<42:
		Cast.gesture(crew[key],"Wave" if key in ["kest","roan"] else "Talk")
