extends "res://tests/test_online_boss.gd"
func run() -> void:
	var observer := "--observer" in OS.get_cmdline_user_args()
	game=load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene=game
	await create_timer(.8).timeout
	first=game.player.network
	if not await login(first,"graveyard"+str(int(observer))): return fail("Login")
	battle=game.combat
	for i in 900:
		if first.peers.size()==1 and first.monsters.actors.size()==2: break
		await physics_frame
	if first.peers.size()!=1 or first.monsters.actors.size()!=2: return fail("Missing combatants")
	var ids=first.monsters.actors.keys()
	ids.sort()
	var mob=first.monsters.actors[ids[0]]
	var other=first.monsters.actors[ids[1]]
	await create_timer(.8).timeout
	battle.inspect_node(mob,mob.display_name,ids[0])
	battle.frame_applied.connect(func(frame):
		if is_instance_valid(mob) and mob.health<mob.max_health and not mob._dead:
			print("SYNC hp ",frame.tick," ",mob.health)
	)
	await create_timer(.7).timeout
	if not observer: battle.activate_selection()
	var wounded:=false
	var delayed:=false
	for i in 1200:
		await physics_frame
		if not is_instance_valid(mob): return fail("Missing corpse")
		if mob._dead: break
		# Force the observer to consume a disappearance snapshot before combat.
		if observer and not delayed and first.combat_frames.any(func(f): return f.events.any(func(e): return e[0]=="death")):
			delayed=true
			battle.set_physics_process(false)
			await create_timer(.35).timeout
			battle.set_physics_process(true)
			continue
		if mob.global_position.distance_to(other.global_position)<mob.body_radius+other.body_radius:
			return fail("Overlap")
		if mob.health>0 and mob.health<mob.max_health:
			wounded=true
			if battle.hud.monster_bar_ratio(mob,null,game.player.global_position)!=float(mob.health)/mob.max_health:
				return fail("Missing overhead HP")
	if not wounded or not mob._dead or mob._death_surfaces.is_empty(): return fail("Missing damage or fade")
	print("SYNC death ",mob.get_meta("server_id"))
	if observer and not delayed: return fail("No observer stall")
	var mat=mob._death_surfaces[0][0].get_active_material(0)
	var picked_survivor:=false
	var death_tick=mob.get_meta("death_tick")
	print("SYNC tick ",death_tick)
	var alpha:float=mat.albedo_color.a
	if alpha>.54 or alpha<=0: return fail("Opaque corpse")
	for i in 360:
		await physics_frame
		if not is_instance_valid(mob): break
		var expected:float=.53*clampf((250.0-(first.clock-death_tick))/187.5,0,1)
		if absf(mat.albedo_color.a-expected)>.035: return fail("Clock drift")
		if i%12==0: battle.cycle_target()
		if battle.selection()==other: picked_survivor=true
		if battle.selection()==mob or mob.targetable() or mob.health!=0 or mob.collision_layer!=0:
			return fail("Corpse targeted")
		if mat.albedo_color.a>alpha: return fail("Fade reversed")
		alpha=mat.albedo_color.a
	if not picked_survivor: return fail("Never selected surviving monster")
	if is_instance_valid(mob) or alpha>.05: return fail("Incomplete fade")
	print("PASS combat sync")
	first.socket.close()
	unload_current_scene()
	await create_timer(.25).timeout
	root.get_node("GameAudio").shutdown(0)
