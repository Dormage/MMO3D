extends "res://tests/test_online_boss.gd"

func run() -> void:
	game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	await create_timer(.8).timeout
	first = game.player.network
	var slot := int(OS.get_cmdline_user_args().has("--observer"))
	if not await login(first,"eye_player"+str(slot)):
		return fail("Login")
	battle = game.combat
	var last := -1
	var targeted := false
	var poses := {}
	var hits := 0
	for i in 840:
		await physics_frame
		if first.peers.is_empty() or first.monsters.actors.size()!=61:
			continue
		if not targeted:
			var counts := {}
			for actor in first.monsters.actors.values():
				counts[actor.species] = counts.get(actor.species,0)+1
			print("PACKS ",counts)
			if counts.get("bilewraith") != 20 or counts.get("mire_harrower") != 20 or counts.get("cinder_eye") != 20:
				return fail("Unexpected roster")
			var nearest := INF
			var target := 0
			for id in first.monsters.actors:
				var mob = first.monsters.actors[id]
				if mob.species != "mire_harrower":
					continue
				var gap: float = mob.global_position.distance_to(game.player.global_position)
				if gap < nearest:
					nearest = gap
					target = id
			if slot == 0:
				first.combat_intent(0,target)
			targeted = true
		for id in first.monsters.actors:
			var mob = first.monsters.actors[id]
			var fx = mob.strike
			if mob.species != "mire_harrower" or not fx or not fx.visible:
				continue
			var rig: Skeleton3D = mob.find_children("*","Skeleton3D",true,false)[0]
			var left := rig.get_bone_global_pose(rig.find_bone("Talon-1_0")).origin
			var right := rig.get_bone_global_pose(rig.find_bone("Talon1_0")).origin
			var flap := 0.0
			for bone in ["Wing1","Wing-1"]:
				flap += rig.get_bone_pose_rotation(rig.find_bone(bone)).angle_to(Quaternion.IDENTITY)*.5
			var key := Vector2i(id,int(fx.impact))
			if mob._player.current_animation == mob._clips.attack:
				var gap := left.distance_to(right)
				if absf(first.clock-fx.impact)<4 and gap<.8 and flap>.7:
					poses[key] = true
				print("POSE ",id," ",fx.start," ",fx.impact," ",first.clock," ",gap," ",flap)
		var frame: Dictionary = battle.last_frame
		if frame.is_empty() or last == frame.tick:
			continue
		last = frame.tick
		for ev in frame.events:
			if ev[0] not in ["monster_impact","hurt"]:
				continue
			print("EVENT ",last," ",ev," ",frame.heroes[str(int(ev[2]))].hp)
			if ev[0] != "monster_impact":
				continue
			var key := Vector2i(ev[1],ev[4])
			var mob = first.monsters.actors.get(ev[1])
			if not poses.has(key) or not mob:
				return fail("Missing claw closure or wing stroke at contact")
			if not mob.strike.landed or mob.strike.impact != ev[4]:
				return fail("Impact mismatch")
			hits += 1
	if not hits:
		return fail("No grabs observed")
	print("GRABS_OK ",hits)
	first.socket.close()
	unload_current_scene()
	await create_timer(.4).timeout
	quit()
