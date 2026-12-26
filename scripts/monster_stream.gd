extends RefCounted
## Full regional snapshots use the player interpolation clock. A new life gets a new ID.
var frames: Array[Dictionary] = []
var actors := {}
var roster := {}
var hidden := OS.get_cmdline_user_args().has("--nopop")

func receive(stream: StreamPeerBuffer) -> bool:
	if stream.get_available_bytes() < 10:
		return false
	var tick := stream.get_64()
	var entries := {}
	for i in stream.get_u16():
		if stream.get_available_bytes() < 22:
			return false
		var id := stream.get_32()
		var target := stream.get_32()
		var point := Vector3(stream.get_32(),stream.get_32(),stream.get_32()) / 1000.0
		var length := stream.get_u16()
		if length > stream.get_available_bytes() or entries.has(id):
			return false
		entries[id] = {"point":point,"target":target,"species":stream.get_utf8_string(length)}
	frames.append({"tick":tick,"entries":entries})
	while frames.size() > 24:
		frames.pop_front()
	return stream.get_available_bytes() == 0

func render(game: Node, clock: float, delta: float, pending: Array = []) -> void:
	if hidden:
		return
	if roster.is_empty():
		for path in ["res://data/cave2_monsters.json","res://data/town_monsters.json","res://data/island_monsters.json","res://data/desert_monsters.json","res://data/graveyard_monsters.json","res://data/wetlands_monsters.json","res://data/ruins2_monsters.json","res://data/sobioor_monsters.json","res://data/dragon_lair_monsters.json","res://data/chest_monsters.json"]:
			var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
			for entry in (data.actors if data is Dictionary else data):
				roster[entry.key] = entry
	var time := clock - 5.0
	while frames.size() > 1 and frames[1].tick <= time:
		frames.pop_front()
	var a := frames[0]
	var b := frames[mini(1,frames.size()-1)]
	var weight := clampf((time-a.tick)/maxf(1,b.tick-a.tick),0,1)
	for id in actors.keys():
		if not a.entries.has(id):
			# A clock jump can consume the removal snapshot before combat runs.
			# Keep the actor available for the queued death event in that case.
			if not is_instance_valid(actors[id]):
				actors.erase(id)
				continue
			if not actors[id]._dead:
				if pending.any(func(frame): return frame.events.any(func(ev): return ev[0]=="death" and ev[2]==id)):
					actors[id].health = 0
					actors[id].collision_layer = 0
					continue
				actors[id].queue_free()
			actors.erase(id)
	for id in a.entries:
		var mob: Dictionary = a.entries[id]
		if not roster.has(mob.species):
			continue
		if not actors.has(id):
			var actor := PopulationActor.new()
			actor.configure(roster[mob.species])
			actor.name = "Monster_%d" % id
			actor.position = mob.point
			actor.set_meta("server_id",id)
			actor.add_to_group("server_monsters")
			actor.add_to_group("island_enemies")
			game.add_child(actor)
			actor.set_physics_process(false)
			actors[id] = actor
		var point: Vector3 = mob.point.lerp(b.entries.get(id,mob).point,weight)
		actors[id].display_motion(point,mob.target,delta)
