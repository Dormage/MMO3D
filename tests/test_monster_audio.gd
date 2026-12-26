extends SceneTree
const Sounds := preload("res://scripts/monster_attack_audio.gd")
const DIRECTED := ["kharoz","veyl","ossivar","eclipse_seraph","orivane","vesperion","prismarch","vorrakh","rimefang","azure_dragon","black_dragon"]

func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	var audio = root.get_node("GameAudio")
	var listener := CharacterBody3D.new()
	root.add_child(listener)
	audio.hero = listener
	var actor := Node3D.new()
	root.add_child(actor)
	var catalog: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/combat/monsters.json"))
	var mixes := {}
	for species in catalog:
		if species.begins_with("chest_") or species in DIRECTED:
			continue
		if not Sounds.PAIRS.has(species):
			push_error("Missing "+species)
			return quit(1)
		var pair: Array = Sounds.PAIRS[species]
		var key := str(pair[0],"+",pair[2])
		if mixes.has(key):
			push_error("Duplicate "+key)
			return quit(1)
		mixes[key] = true
		for i in [0,2]:
			var clip: String = pair[i]
			for suffix in (["","_2","_3"] if clip.begins_with("impacts/") else [""]):
				var stream = load("res://assets/audio/"+clip+suffix+".wav")
				if not stream or stream.get_length()<=0:
					return quit(1)
		Sounds.contact(actor,species)
		for name in ["Contact","Accent"]:
			var voice = actor.get_node(name)
			if not voice.playing or voice.bus != &"Effects":
				return quit(1)
			voice.stop()
	actor.position.x = 40
	Sounds.contact(actor,"wolf")
	if actor.get_node("Contact").playing: return quit(1)
	print("MONSTER_AUDIO ",mixes.size()," unique mixes, ",DIRECTED.size()," directed")
	actor.free()
	listener.free()
	await create_timer(.25).timeout
	audio.shutdown()
