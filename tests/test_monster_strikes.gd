extends SceneTree

func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	var hero := Node3D.new()
	root.add_child(hero)
	hero.position = Vector3(1,0,2)
	preload("res://scripts/bone_prison.gd").show_on(hero,true)
	if not hero.has_node("BonePrison"):
		return fail("Missing prison")
	preload("res://scripts/bone_prison.gd").show_on(hero,false)
	var tested := 0
	for region in ["island","desert","graveyard","wetlands","ruins2"]:
		var roster = JSON.parse_string(FileAccess.get_file_as_string("res://data/"+region+"_monsters.json"))
		for entry in roster.actors:
			if entry.key == "rimefang":
				continue
			var mob := PopulationActor.new()
			mob.configure(entry)
			root.add_child(mob)
			mob.set_physics_process(false)
			var fx = mob.strike
			if not fx:
				fail(entry.key+" missing animation")
				return
			fx.begin(10,110,hero)
			fx.sample(60)
			if not fx.visible or absf(mob._player.current_animation_position-fx.contact*.5)>.01:
				fail(entry.key+" late windup")
				return
			fx.stop_cast()
			if fx.visible or mob._player.current_animation=="Attack":
				fail(entry.key+" interrupted")
				return
			fx.begin(200,300,hero)
			fx.sample(295)
			var before: int = fx.used
			fx.release(300,hero)
			fx.sample(300)
			if not fx.landed or absf(mob._player.current_animation_position-fx.contact)>.01:
				fail(entry.key+" contact")
				return
			fx.sample(315)
			if before==0 or fx.used<20 or fx.used>fx.pieces.instance_count:
				fail(entry.key+" particles")
				return
			print("ATTACK ",entry.key," ",fx.move[0]," charge=",before," impact=",fx.used)
			fx.sample(400)
			if fx.visible:
				fail(entry.key+" recovery")
				return
			fx.release(500,hero)
			fx.sample(506)
			if not fx.landed or not fx.visible:
				fail(entry.key+" missed start")
				return
			mob._dead = true
			mob.combat_pose("die",0)
			fx.sample(510)
			if fx.visible or mob._player.current_animation!="Death":
				fail(entry.key+" death")
				return
			mob.queue_free()
			await process_frame
			tested += 1
	hero.queue_free()
	await process_frame
	quit(0 if tested==25 else 1)

func fail(reason: String) -> void:
	push_error(reason)
	quit(1)
