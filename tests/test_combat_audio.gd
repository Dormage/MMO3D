extends SceneTree

class Fighter extends CharacterBody3D:
	var equipment := {"main_hand":["arming_sword"]}

var failures := 0

func check(ok: bool, label: String) -> void:
	if not ok:
		push_error(label)
		failures += 1

func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	var audio = root.get_node("GameAudio")
	audio.focused = true
	var fighter := Fighter.new()
	audio.hero = fighter
	audio.combat_left = 5.
	audio.start_skill(.8)
	check(audio.charge.playing and audio.swing_threshold > 0, "missing charge")
	audio.cancel_skill()
	audio.advance_skill(0.)
	check(not audio.charge.playing and not audio.last_played.has("skill_cut"), "cancel leaked swing")
	audio.start_skill(.8)
	audio.advance_skill(.4)
	check(audio.charge.playing, "early release")
	audio.advance_skill(.4)
	check(audio.charge.stream_paused,"charge ran ahead of stalled timeline")
	audio.advance_skill(.35)
	check(audio.charge.playing and not audio.charge.stream_paused,"charge failed to resume")
	audio.advance_skill(.11)
	check(audio.last_played.has("skill_cut") and not audio.charge.playing, "missing release")
	audio.last_played.clear()
	audio.release_skill()
	check(not audio.last_played.has("skill_cut"), "duplicate release")
	audio.skill_impact("firebolt")
	audio.skill_impact("rend")
	check(audio.last_played.has("skill_shatter") and audio.last_played.has("skill_crush"), "missing hits")
	for voice in audio.voices:
		voice.stop()
	var catalog: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/equipment.json"))
	var skill_ids := {}
	for row in catalog.values():
		for tier in row.tiers.values():
			if tier.has("skill"):
				skill_ids[tier.skill.left(-3)] = true
	for id in skill_ids:
		audio.resolve_skill(id)
		var sound = audio.voices[0]
		check(sound.playing and sound.stream.resource_path.ends_with("/skills/"+id+".wav"),id)
		sound.stop()
	print("PLAYER_SKILLS ",skill_ids.size())
	check(skill_ids.size()>=35,"missing skills")
	var attacker := Fighter.new()
	root.add_child(attacker)
	root.add_child(fighter)
	audio.start_skill(.95,"firebolt")
	audio.last_played.clear()
	audio.resolve_skill("shoes_blink")
	check(audio.charge.playing and audio.last_played.has("skills/shoes_blink"),"instant overlay cancelled cast")
	audio.cancel_skill()
	audio.voices[0].stop()
	attacker.hide()
	audio.start_skill(.8,"rend",attacker)
	check(not attacker.has_node("SkillCharge"),"hidden charge disclosed")
	audio.resolve_skill("execute",attacker)
	check(not attacker.has_node("SkillAudio"),"hidden player disclosed")
	attacker.show()
	attacker.position.x = 40
	audio.start_skill(.8,"rend",attacker)
	check(not attacker.has_node("SkillCharge"),"distant charge audible")
	audio.resolve_skill("execute",attacker)
	check(not attacker.has_node("SkillAudio"),"distant player audible")
	attacker.position.x = 3
	audio.resolve_skill("execute",attacker)
	check(attacker.has_node("SkillAudio") and attacker.get_node("SkillAudio").playing,"nearby skill missing")
	audio.start_skill(.65,"rend")
	audio.start_skill(.95,"life_fracture",attacker)
	var wind = attacker.get_node("SkillCharge")
	check(wind.playing and wind.stream.resource_path.ends_with("/vorrakh_inhale.wav"),"wrong peer charge")
	audio.resolve_skill("shoes_blink",attacker)
	check(wind.playing and audio.charge.playing,"overlay cancelled simultaneous casts")
	audio.cancel_skill(attacker)
	audio.advance_skill(0.,attacker)
	check(not wind.playing and audio.charge.playing,"cancelled peer swung or stopped own charge")
	audio.start_skill(.8,"rend",attacker)
	audio.advance_skill(.07,attacker)
	check(wind.playing and wind.stream.resource_path.ends_with("/skill_cut.wav"),"missing spatial swing")
	attacker.hide()
	check(not wind.playing and not attacker.get_node("SkillAudio").playing,"stealth leaked audio")
	attacker.show()
	audio.cancel_skill()
	audio.variation.seed = 83
	var weapons := 0
	for weapon in catalog:
		var row: Dictionary = catalog[weapon]
		if row.slot != "main_hand" or not row.tiers["1"].has("attack"):
			continue
		weapons += 1
		attacker.equipment = {"main_hand":[weapon,1]}
		for surface in ["armor","flesh"]:
			var key := "impacts/%s_%s" % [weapon,surface]
			var played := {}
			var previous := ""
			for i in 24:
				audio.last_played.clear()
				audio.weapon_contact(attacker,surface=="armor")
				var first = audio.voices[0]
				check(audio.last_played.has(key) and first.playing,key)
				var path: String = first.stream.resource_path
				check(path.begins_with("res://assets/audio/"+key) and path!=previous, path)
				played[path] = true
				previous = path
				first.stop()
				audio.weapon_contact(attacker,surface=="armor")
				check(not first.playing,"Repeated sound in cooldown")
			check(played.size()==3,key+" takes")
	var target := Fighter.new()
	root.add_child(target)
	audio.combat_left = 0.
	attacker.hide()
	audio.weapon_contact(attacker,true,"","arming_sword",target)
	check(not target.has_node("ArmorImpact"),"Hidden fighter disclosed through armor sound")
	attacker.show()
	target.position.x = 35
	audio.weapon_contact(attacker,true,"","arming_sword",target)
	check(not target.has_node("ArmorImpact"),"Distant fight audible")
	target.position.x = 1
	audio.weapon_contact(attacker,true,"","arming_sword",target)
	var contact = target.get_node_or_null("ArmorImpact")
	check(contact and contact.playing and "arming_sword_armor" in contact.stream.resource_path,"Delayed hit lost its resolved weapon")
	check(audio.combat_left==0.,"Observing PvP put player in combat")
	target.free()
	attacker.free()
	print("WEAPON_PAIRS ",weapons)
	check(weapons >= 15,"missing weapons")
	audio.variation.seed = 83
	var voice = audio.voices[0]
	for swing in [true,false]:
		var pitches := {}
		var volumes := {}
		for i in 64:
			audio.last_played.clear()
			if swing:
				audio.attack(fighter)
			else:
				audio.weapon_contact(fighter,false)
			var gain := db_to_linear(voice.volume_db-audio.SFX_DB)
			check(voice.playing and voice.pitch_scale >= .9199 and voice.pitch_scale <= 1.0801, "pitch")
			check(gain >= .9199 and gain <= 1.0801, "gain")
			pitches[voice.pitch_scale] = true
			volumes[gain] = true
			voice.stop()
		check(pitches.size()>60 and volumes.size()>60, "variation missing")
	audio.cue("ui/click")
	check(voice.pitch_scale == 1. and voice.volume_db == audio.SFX_DB, "variation leaked to UI")
	audio._release_streams()
	fighter.free()
	# Allow the real audio mixer to drain even under --fixed-fps.
	OS.delay_msec(150)
	await process_frame
	print("COMBAT_AUDIO failures=",failures)
	quit(int(failures>0))
