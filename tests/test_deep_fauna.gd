extends SceneTree
## Exercise the same roster, clock and effects used for remote monsters.
const SPECIES := ["cinderclasp","gloamstalker","veilbloom","orivane"]

func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	var settings := root.get_node("Controls")
	settings.options.particles = true
	var world := Node3D.new()
	root.add_child(world)
	var stream = load("res://scripts/monster_stream.gd").new()
	var entries := {}
	for i in SPECIES.size():
		entries[i+1] = {"species":SPECIES[i],"point":Vector3(i*5,0,0),"target":0}
	stream.frames.append({"tick":0,"entries":entries})
	stream.render(world,5.,.01)
	if stream.actors.size() != SPECIES.size():
		push_error("Missing Lantern Deep species")
		quit(1)
		return
	var target := Node3D.new()
	world.add_child(target)
	var combat: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/combat/monsters.json"))
	var failed := false
	for actor in stream.actors.values():
		var result: String = actor.anim_check()
		print(actor.species," ",result)
		if "MISSING" in result or "BROKEN" in result or not actor.strike:
			failed = true
			continue
		var spec: Dictionary = combat[actor.species]
		if roundi(actor.impact_delay*1000) != spec.windup_ms or roundi(actor.attack_interval*1000) != spec.interval_ms or actor.attack_reach != spec.reach:
			push_error("Combat timing or range mismatch for "+actor.species)
			failed = true
		if not ResourceLoader.exists("res://assets/ui/portraits/"+actor.species+".webp"):
			push_error("Missing portrait for "+actor.species)
			failed = true
		for role in ["idle","walk","run","attack","hit","die"]:
			var clip: Animation = actor._player.get_animation(actor._clips[role])
			if clip.length <= 0. or clip.get_track_count() < 3:
				failed = true
		actor.display_motion(actor.position+Vector3.BACK*.135,0,.1)
		if actor._player.current_animation != actor._clips.walk:
			failed = true
		actor.display_motion(actor.position+Vector3.BACK*.28,1,.1)
		if actor._player.current_animation != actor._clips.run:
			failed = true
		target.position = actor.position+Vector3.BACK*2
		var impact: float = actor.impact_delay*100.
		actor.strike.begin(0,impact,target)
		for j in 11:
			actor.strike.sample(impact*.1*j)
		# Veilbloom's pollen has cleared by contact; its eight comets are arriving.
		var drawn: int = actor.strike.spell_fx.comets.visible_instance_count if actor.species == "veilbloom" else actor.strike.used
		if drawn <= 0 or absf(actor._player.current_animation_position-actor.strike.contact) > .01:
			push_error("Missed contact on "+actor.species)
			failed = true
		actor.strike.release(impact,target)
		actor.strike.sample(impact+10)
		actor.strike.stop_cast()
		# The stream can discard the actor immediately after the death frame.
		# It must not depend on a subsequent sample to hide a cancelled attack.
		if actor.species == "orivane":
			for cast in [["reap",spec.enraged_windup_ms*.1,"orivane"],["nova",spec.nova_windup_ms*.1,"lantern_corona"]]:
				actor.strike.begin(200,200+cast[1],target,cast[2])
				actor.strike.sample(200+cast[1])
				if actor._player.current_animation != actor._clips[cast[0]] or actor.strike.used <= 0 or absf(actor._player.current_animation_position-actor.strike.contact)>.01:
					push_error("Missed contact on "+cast[0])
					failed = true
				actor.strike.release(200+cast[1],target,cast[2])
				actor.strike.sample(210+cast[1])
				actor.strike.stop_cast()
			if not _check_corona(actor.strike,target,settings):
				push_error("Orivane presentation mismatch")
				failed = true
			actor.strike.begin(200,420,target,"lantern_corona")
		else:
			actor.strike.begin(200,200+impact,target)
		actor.strike.sample(200+impact*.65)
		var effect = actor.strike.spell_fx if actor.strike.spell_fx else actor.strike.lantern
		if not effect.is_visible_in_tree():
			failed = true
		actor.kill()
		if effect.is_visible_in_tree():
			push_error("Active spell on dead "+actor.species)
			failed = true
		if actor.targetable() or actor._player.current_animation != actor._clips.die:
			failed = true
	await create_timer(2.7).timeout
	for actor in stream.actors.values():
		if is_instance_valid(actor):
			failed = true
	world.queue_free()
	print("Deep fauna checks failed" if failed else "Deep fauna checks passed")
	quit(int(failed))

func _check_corona(strike: Node3D,target: Node3D,settings: Node) -> bool:
	var fx = strike.spell_fx
	strike.begin(0,220,target,"lantern_corona")
	settings.quality = 1
	strike.sample(200)
	if fx.gem_count!=18 or strike.seal.material_override!=fx.field:
		return false
	settings.quality = 0
	strike.sample(200)
	if fx.gem_count!=36:
		return false
	settings.options.particles = false
	strike.sample(210)
	if not strike.seal.is_visible_in_tree() or fx.gem_count or fx.flare_count or strike.used:
		return false
	settings.options.particles = true
	strike.stop_cast()
	if fx.is_visible_in_tree():
		return false
	# Release without a windup, then sample a crowded volley and its debris.
	strike.release(450,target,"lantern_corona")
	if not fx.hits.is_empty():
		return false
	for i in 16:
		fx.hit_at(target.position+Vector3.RIGHT*i*.2)
	for frame in 39:
		strike.sample(450+frame*1.65)
		if fx.gem_count>fx.gems.instance_count or fx.flare_count>fx.flares.instance_count or strike.used>strike.pieces.instance_count:
			return false
	strike.sample(520)
	if strike.visible:
		return false
	strike.begin(550,650,target)
	strike.sample(620)
	var restored: bool = strike.seal.material_override==strike.ink and not fx.gem_count
	strike.stop_cast()
	return restored
