extends "res://tools/world_preview.gd"
## Run with --headless --script res://tests/test_world_preview.gd -- --region=town --nopop
func _start() -> void:
	folder = "user://"
	await super._start()
	var draft := {"focus":{"x":0,"height":0,"z":0},"angle":0,"distance":14,"pitch":42,"sites":[]}
	for pair in [["layout","cinder_eye"],["resources","ore"],["npcs","bruna"],["npcs","service_103"]]:
		var i: int = draft.sites.size()
		draft.sites.append({"layer":pair[0],"key":pair[1],"point":{"x":i,"height":1,"z":2},"index":i,"yaw":90})
	_apply(draft)
	stream.render(game,5.,.03)
	var actor = stream.actors[1]
	var npc = props["npcs/bruna/3"]
	if not actor.visible or not actor.has_node("Model") or props.size()!=3 or not is_equal_approx(npc.rotation_degrees.y,90.):
		quit(1)
		return
	draft.sites[0].point.x = 5
	draft.sites[1].key = "wood"
	draft.sites[2].yaw = 45
	draft.sites.pop_back()
	_apply(draft)
	stream.render(game,5.,.03)
	if actor.position.x!=5 or not is_equal_approx(npc.rotation_degrees.y,45.) or props.size()!=2 or gathering.active[2].kind!="wood":
		quit(1)
		return
	draft.sites.clear()
	_apply(draft)
	stream.render(game,5.,.03)
	if not props.is_empty() or not gathering.active.is_empty() or not stream.actors.is_empty():
		quit(1)
		return
	print("World preview load, move, rotate, replace and remove passed")
	quit()

func _process(_delta: float) -> bool:
	return false
