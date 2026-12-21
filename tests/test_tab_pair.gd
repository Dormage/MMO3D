extends "res://tests/test_online_boss.gd"
## CityFixture graveyard --targeting, isolated single serpent population.
func run() -> void:
	var observer := "--observer" in OS.get_cmdline_user_args()
	game=load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene=game
	await create_timer(.8).timeout
	first=game.player.network
	if not await login(first,"graveyard"+str(int(observer))): return fail("Login")
	battle=game.combat
	var dialog=first.chat.social
	for i in 900:
		if first.peers.size()==1 and first.monsters.actors.size()==1: break
		await physics_frame
	if first.peers.size()!=1 or first.monsters.actors.size()!=1: return fail("Missing combatants")
	var peer=first.peers.values()[0]
	var mob=first.monsters.actors.values()[0]
	await create_timer(1).timeout
	print("Positions ",game.player.global_position,peer.global_position,mob.global_position)
	if not peer.get_meta("hostile",false): return fail("Expected PvP")
	if OS.get_environment("TAB_SKILL") in ["peer","mob","basic"]:
		await rapid_skill(observer,peer,mob,OS.get_environment("TAB_SKILL")=="mob")
		return
	if observer:
		for i in 1200:
			if dialog.mode=="invite": break
			await physics_frame
		if dialog.mode!="invite": return fail("No invite")
		dialog.choose(0)
	else:
		for actor in [peer,mob,peer]:
			if not await tab(actor,"ff6252"): return fail("Hostile cycle")
		dialog.context(peer)
		dialog.choose(4)
	for i in 400:
		if dialog.party.size()==2 and not peer.get_meta("hostile",true): break
		await physics_frame
	if dialog.party.size()!=2 or peer.get_meta("hostile",true): return fail("Party transition")
	if not observer:
		for i in 2:
			if not await tab(mob,"ff6252"): return fail("Party priority")
		for arg in OS.get_cmdline_user_args():
			if arg.begins_with("--clear="):
				FileAccess.open(arg.trim_prefix("--clear="),FileAccess.WRITE).close()
	for i in 600:
		if first.monsters.actors.is_empty(): break
		await physics_frame
	if not first.monsters.actors.is_empty(): return fail("Serpent still present")
	if not await tab(peer,"65caff"): return fail("Ally fallback")
	await create_timer(.6).timeout
	print("PASS Tab PvP ",observer)
	quit()

func tab(actor, color: String) -> bool:
	var previous=battle.selection()
	var key=InputEventKey.new()
	key.keycode=KEY_TAB
	key.pressed=true
	root.push_input(key,true)
	if battle.selection()!=actor:
		print("Expected ",actor," selected ",battle.selection())
		return false
	await create_timer(.45).timeout
	if battle.selection()!=actor or first.selection_sequence>=0: return false
	if DisplayServer.get_name()=="headless": return true
	await RenderingServer.frame_post_draw
	var image=root.get_texture().get_image()
	if is_instance_valid(previous) and previous!=actor and samples(image,previous,Color("ff6252"))>=10:
		printerr("Old ring still visible")
		return false
	return samples(image,actor,Color(color))>=24

func samples(image: Image, actor, tint: Color) -> int:
	var radius=actor.body_radius+.36 if actor is PopulationActor else .72
	var hits=0
	for i in 40:
		var angle=TAU*i/40
		var point=battle.camera.unproject_position(actor.global_position+Vector3(radius*cos(angle),.08,radius*sin(angle)))
		point *= Vector2(image.get_size()) / root.get_visible_rect().size
		if Rect2i(Vector2i.ZERO,image.get_size()).has_point(Vector2i(point)):
			var pixel=image.get_pixelv(Vector2i(point))
			# Allow for the final color grade and antialiasing.
			if maxf(absf(pixel.r-tint.r),maxf(absf(pixel.g-tint.g),absf(pixel.b-tint.b))) < .18: hits+=1
	print("Ring ",tint," samples ",hits)
	return hits

func press(code: Key):
	var key=InputEventKey.new()
	key.keycode=code
	key.pressed=true
	root.push_input(key,true)
	key=key.duplicate()
	key.pressed=false
	root.push_input(key,true)

func rapid_skill(observer: bool, peer, mob, attack_mob: bool) -> void:
	var slot := 0 if OS.get_environment("TAB_SKILL") == "basic" else 1
	var lead_id=peer.get_meta("peer_id") if observer else first.self_id
	var victim=mob.get_meta("server_id") if attack_mob else -(first.self_id if observer else peer.get_meta("peer_id"))
	var wanted=mob if attack_mob else peer
	var casts=[]
	battle.frame_applied.connect(func(frame):
		for ev in frame.events:
			if ev[0]=="cast" and ev[1]==lead_id: casts.append(ev))
	var hp=battle.health if observer else peer.get_meta("inspect_hp")
	var initial=mob.health
	var swings := []
	var started := 0
	var motion_ms := -1
	if not observer:
		if slot == 1 and not attack_mob:
			# Send a stale target assertion before selecting anyone. A plausible
			# local wind-up must unwind when the server declines the action.
			first.combat_intent(1,victim)
			if not game.player._attacking: return fail("No initial wind-up")
			for i in 80:
				await physics_frame
				if battle.skills.pressed_slot < 0: break
			if battle.skills.pressed_slot >= 0 or game.player._attacking or battle.skills.global_cd > 0 or battle.skills.cooldowns or casts:
				return fail("Rejected skill left a cast, pose or cooldown")
			print("Rejected skill cleared")
		game.player._ap.animation_started.connect(func(clip):
			if clip == game.player._attack_clip: swings.append(clip))
		await create_timer(.8).timeout
		for i in (8 if attack_mob else 7):
			press(KEY_TAB)
			if battle.selection()!=(peer if i%2==0 else mob): return fail("Rapid cycle "+str(i))
			if i%2==1 and i<6: await process_frame
		started = Time.get_ticks_msec()
		press(KEY_1 if slot == 0 else KEY_2)
		if battle.skills.pressed_slot != slot or battle.skills.global_cd > 0 or battle.skills.cooldowns:
			return fail("Missing intent feedback or premature cooldown")
		if not attack_mob and not game.player._attacking:
			return fail("In-range weapon did not start its wind-up on key-down")
		if attack_mob and game.player._attacking:
			return fail("Out-of-range weapon swung before approaching")
		print("Skill ",battle.skills.actions[slot]," expected ",victim)
	for i in 600:
		await physics_frame
		if not observer and battle.selection()!=wanted: return fail("Selection reverted")
		if not observer and not attack_mob:
			var phase: float = game.player.attack_progress()
			if casts.is_empty() and phase >= game.player.impact_phase():
				return fail("Reached contact without a cast")
			if motion_ms < 0 and phase > 0:
				motion_ms = Time.get_ticks_msec()-started
				if not casts.is_empty(): return fail("Wind-up waited for confirmation")
		var current=battle.health if observer else peer.get_meta("inspect_hp")
		if (attack_mob and current!=hp) or (not attack_mob and mob.health!=initial): return fail("Wrong victim")
		if (mob.health<initial if attack_mob else current<hp):
			print("Damage ",hp-current," mob ",initial-mob.health," casts ",casts)
			if casts.is_empty() or casts[0][2]!=victim or casts[0][3]!=battle.skills.actions[slot]: return fail("Cast mismatch")
			if not observer:
				print("Response windup_ms=",motion_ms," damage_ms=",Time.get_ticks_msec()-started," swings=",swings.size())
				if swings.size()!=1 or battle.skills.pressed_slot!=-1:
					return fail("Attack restarted or input stayed pending")
				if not attack_mob and (motion_ms < 0 or battle._cast_lead <= 0):
					return fail("Lost the preview pose at confirmation")
			if not observer and DisplayServer.get_name()!="headless":
				await RenderingServer.frame_post_draw
				var image=root.get_texture().get_image()
				if samples(image,wanted,Color("ff6252"))<24 or samples(image,peer if attack_mob else mob,Color("ff6252"))>=10: return fail("Ring mismatch")
			await create_timer(1).timeout
			print("PASS rapid Tab ",victim)
			first.socket.close()
			unload_current_scene()
			await create_timer(.25).timeout
			root.get_node("GameAudio").shutdown(0)
			return
	fail("No damage "+str(casts))
