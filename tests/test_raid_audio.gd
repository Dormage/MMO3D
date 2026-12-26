extends SceneTree

func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	var actor := PopulationActor.new()
	var roster = JSON.parse_string(FileAccess.get_file_as_string("res://data/dragon_lair_monsters.json"))
	actor.configure(roster.actors[0])
	actor.add_to_group("server_monsters")
	root.add_child(actor)
	actor.set_physics_process(false)
	var fx = actor.dragon_fx
	var sound = fx.skill_audio
	var tick := 100
	for key in ["rend","nullfire","cataclysm","call_brood","wingstorm"]:
		var wind := {"start":tick,"end":tick+200,"key":key,"reach":8.0,"yaw":0.0}
		fx.sample_raid(tick+40,wind)
		if not sound.charge.playing:
			return fail(key+" missing charge")
		if key == "wingstorm":
			fx.sample_raid(tick+155,wind)
			if not sound.blast.stream.resource_path.ends_with("_wingstorm.wav"):
				return fail("Missing wing beats")
		fx.sample_raid(tick+201,wind)
		var clip: String = {"nullfire":"breath","cataclysm":"nova","wingstorm":"landing"}.get(key,key)
		if not sound.blast.playing or not sound.blast.stream.resource_path.ends_with("black_dragon_"+clip+".wav") or sound.charge.playing:
			return fail(key+" contact")
		print("RAID_CUE ",clip)
		fx.stop_raid()
		tick += 400
	actor.queue_free()
	await process_frame
	OS.delay_msec(150)
	quit()

func fail(reason: String) -> void:
	push_error(reason)
	quit(1)
