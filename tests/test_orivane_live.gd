extends "res://tests/test_deep_live.gd"
## Run via tests/compare_deep_live.py --boss. Two witnesses to the same casts.
var victims := {}

func record(frame: Dictionary) -> void:
	super.record(frame)
	for ev in frame.events:
		if ev[0]=="hurt" and ev[4]>0:
			victims[ev[2]] = true

func run() -> void:
	slot = int(OS.get_cmdline_user_args().has("--slot=1"))
	root.get_node("RegionState").select_by_id("cave2")
	game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	await create_timer(.8).timeout
	first = game.player.network
	if not await login(first,"DeepScout"+str(slot)):
		return fail("Login")
	battle = game.combat
	battle.frame_applied.connect(record)
	var snapshot := -1
	var impacts := {}
	for i in 1200:
		await physics_frame
		var mobs: Dictionary = first.monsters.actors
		if mobs.is_empty(): continue
		var id: int = mobs.keys()[0]
		var boss = mobs[id]
		if boss.species != "orivane": return fail("Wrong encounter")
		originals[id] = boss.species
		var frame: Dictionary = first.monsters.frames.front()
		if snapshot != frame.tick:
			snapshot = frame.tick
			print("MOVE ",snapshot," ",frame.entries[id].point)
		if impacts.has("nova") and first.clock > impacts.nova+170: break
		var fx = boss.strike
		if not fx.visible: continue
		if fx.role=="nova" and not fx.landed and game._impact_strength>0.:
			return fail("Tremor before release")
		if boss._player.current_animation != boss._clips[fx.role]:
			return fail("Wrong clip")
		if not poses.has(fx.role):
			poses[fx.role] = fx.start
			print("POSE ",fx.role," ",fx.start," ",fx.impact)
			if not is_equal_approx(fx.impact-fx.start,220. if fx.role=="nova" else 100.):
				return fail("Wrong windup")
		if fx.landed and not impacts.has(fx.role):
			impacts[fx.role] = fx.impact
			if fx.role=="nova":
				if fx.spell_fx.hits.size()!=2 or fx.spell_fx.gem_count<18:
					return fail("Expected a visible volley at each damaged hero")
				if game._impact_strength<=0.:
					return fail("Missing tremor on release")
			if absf(boss._player.current_animation_position-fx.contact) > .16:
				return fail("Impact out of sync")
	if impacts.size()!=2 or victims.size()!=2: return fail("Missing boss impact or damage")
	first.socket.close()
	unload_current_scene()
	await create_timer(.4).timeout
	print("DEEP_LIVE_OK")
	quit()
