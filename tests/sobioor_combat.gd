extends SceneTree

func _initialize() -> void:
	call_deferred("_check")

func _check() -> void:
	var target := Node3D.new()
	root.add_child(target)
	target.position.z = 3
	var roster: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/sobioor_monsters.json"))
	var total := 0
	for entry in roster.actors:
		total += int(entry.count)
		var actor := preload("res://scripts/population_actor.gd").new()
		actor.configure(entry)
		actor.add_to_group("island_enemies")
		root.add_child(actor)
		print(entry.key," ",actor.anim_check())
		assert(actor.strike and not actor.anim_check().contains("MISSING") and not actor.anim_check().contains("BROKEN"))
		var skills := ["attack"]
		if entry.key == "vorrakh":
			skills.append("eclipse_nova")
			actor.strike.sun_seal(true)
		for skill in skills:
			actor.strike.begin(100,220,target,skill,7.68)
			assert(actor.strike.role == ("nova" if skill == "eclipse_nova" else "attack"))
			for tick in [100,145,192,218,220,235,255]:
				if tick == 220:
					actor.strike.release(tick,target,skill)
				actor.strike.sample(tick)
				assert(actor.strike.used <= actor.strike.pieces.instance_count)
				if entry.key == "vorrakh":
					assert(actor.strike.spell_fx.socket >= 0)
					assert(actor.strike.seal.visible == (tick < 220))
			assert(actor.strike.used > 0)
			actor.strike.stop_cast()
		actor.free()
	assert(total == 31)
	for ore in [false,true]:
		assert(preload("res://scripts/gather_art.gd").new().model(ore,"sobioor").get_surface_count()==1)
	target.free()
	print("Sobioor attacks and harvest meshes passed")
	quit()
