extends "res://tests/test_online_boss.gd"
## Real network client. Observe playback after the combat frame has been applied.
var audio
var slot := 0
var species := ""
var seen_casts := {}
var hits := {}
var impacts := {}
var nova := -1.
const BossAudio := preload("res://scripts/boss_skill_audio.gd")
var monitors := {}
var drift := 0.
var peaks := {}
var pending := {}

# Tap separate mixer buses, all feeding Effects. Music and weapon hits
# cannot make a missing spatial skill pass the sample check.
func monitor(node: Node) -> void:
	if not node is AudioStreamPlayer3D: return
	var parent := node.get_parent()
	if parent is BossAudio:
		node.bus = &"BossCharge" if node == parent.charge else &"BossImpact"
	elif node.name in [&"SkillCharge",&"SkillAudio"]:
		node.bus = node.name

func sample_buses() -> void:
	for channel in monitors:
		var capture: AudioEffectCapture = monitors[channel]
		var count := capture.get_frames_available()
		if count == 0: continue
		var peak: float = peaks[channel]
		for pair in capture.get_buffer(count):
			peak = maxf(peak, maxf(pair.abs().x, pair.abs().y))
		peaks[channel] = peak

func trace_event(tick: int, kind: String, key: String) -> void:
	print("SOUND ",tick," ",kind," ",key," ",roundi(Time.get_unix_time_from_system()*1000.)," ",roundi(first.clock-tick))

func record(frame: Dictionary) -> void:
	for ev in frame.events:
		if ev[0] in ["hit","hurt","cast","resolve","swing","monster_impact","cancel","down"]:
			print("EV ",frame.tick," ",ev)
		if ev[0]=="monster_impact":
			var victims := {}
			for hit in frame.events:
				if hit[0]=="hurt" and hit[1]==ev[1] and hit[4]>0:
					victims[hit[2]] = true
			impacts[ev[4]] = victims.size()
		if ev[0]=="hit" and ev[4]>0:
			hits[ev[1]] = true
		if ev[0] not in ["cast","resolve"] or not battle.skills.definitions.get(ev[3],{}).has("cooldown_ms"):
			continue
		var own: bool = first.self_id == ev[1]
		var peer = first.peers.get(ev[1])
		var id: String = ev[3].left(-3)
		var filename := "/"+id+".wav"
		if ev[0]=="cast":
			pending[ev[1]] = frame.tick+ev[4]
			filename = "/skill_charge.wav" if id=="rend" else "/vorrakh_inhale.wav"
		elif pending.has(ev[1]):
			return fail("Missing swing before release")
		elif not frame.events.any(func(hit): return hit[0]=="hit" and hit[1]==ev[1] and hit[4]>0):
			return fail("Skill release without expected damage")
		var source
		if ev[0]=="cast":
			source = audio.charge if own else peer.get_node_or_null("SkillCharge")
		elif own:
			for voice in audio.voices:
				if voice.playing and voice.stream.resource_path.ends_with(filename):
					source = voice
		else:
			source = peer.get_node_or_null("SkillAudio")
		if source and source.playing and source.stream.resource_path.ends_with(filename):
			trace_event(frame.tick,ev[0]+str(ev[1]),source.stream.resource_path.get_file())
		else:
			return fail("Wrong skill audio "+str(ev))

func check_swings() -> void:
	for id in pending.keys():
		var own: bool = first.self_id == id
		var voices: Array = audio.voices if own else [first.peers[id].get_node_or_null("SkillCharge")]
		for source in voices:
			if source and source.playing and source.stream.resource_path.ends_with("/skill_cut.wav"):
				if absf(first.clock-pending[id]) > 17.:
					return fail("Swing outside contact window")
				trace_event(pending[id],"cut"+str(id),"skill_cut.wav")
				pending.erase(id)
				break

func run() -> void:
	var region := "cave2"
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--region="): region = arg.trim_prefix("--region=")
		if arg.begins_with("--boss="): species = arg.trim_prefix("--boss=")
	slot = int(OS.get_cmdline_user_args().has("--slot=1"))
	root.get_node("RegionState").select_by_id(region)
	game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	await create_timer(.8).timeout
	first = game.player.network
	if not await login(first,"DeepScout"+str(slot)):
		return fail("Login")
	battle = game.combat
	battle.frame_applied.connect(record)
	audio = root.get_node("GameAudio")
	for channel in ["BossCharge","BossImpact","SkillCharge","SkillAudio","SelfCharge"]:
		var bus := AudioServer.bus_count
		AudioServer.add_bus()
		AudioServer.set_bus_name(bus,channel)
		AudioServer.set_bus_send(bus,"Effects")
		monitors[channel] = AudioEffectCapture.new()
		peaks[channel] = 0.
		AudioServer.add_bus_effect(bus,monitors[channel])
	audio.charge.bus = &"SelfCharge"
	node_added.connect(monitor)
	var bag = first.state.inventory
	var equipped := false
	var next := 0.
	var step := 0
	for i in 1350:
		await physics_frame
		sample_buses()
		check_swings()
		if slot == 1 and not equipped and bag.snapshot.has("slots"):
			equipped = true
			if bag.snapshot.slots.main_hand.key != "curse_staff":
				bag.equip(bag.item_intent("4"))
		for id in first.monsters.actors:
			var boss = first.monsters.actors[id]
			if boss.species != species: continue
			if next == 0. and not first.peers.is_empty():
				print("READY ",first.self_id," ",game.player.position," ",boss.position," ",audio.focused," ",battle.skills.actions)
				next = first.clock+25.+slot*12.
			if next > 0 and first.clock >= next:
				first.combat_intent(1 if step%5==1 else 0,id)
				step += 1
				# The opening fight starts with a five-second equip cooldown.
				next = first.clock+(525. if step == 1 and species == "eclipse_seraph" else 180.)
			var fx = boss.strike
			if not fx or not fx.visible: continue
			var key := str(fx.impact,"/",fx.landed)
			if seen_casts.has(key):
				if not fx.landed and first.clock < fx.impact-12:
					var wind = fx.skill_audio.charge
					var pos: float = wind.get_playback_position()
					if pos > 0.:
						var rate := clampf(wind.stream.get_length()*100./(fx.impact-fx.start),.65,1.55)
						var left: float = (wind.stream.get_length()-pos)/rate
						drift = maxf(drift,absf(left-(fx.impact-first.clock)*.01))
				continue
			seen_casts[key] = true
			var source = fx.skill_audio.blast if fx.landed else fx.skill_audio.charge
			print("POSE ",fx.role," ",boss._player.current_animation," ",fx.start," ",fx.impact," ",fx.landed," ",boss._player.current_animation_position-fx.contact)
			if boss._player.current_animation != boss._clips[fx.role]:
				return fail("Wrong boss pose "+key)
			if fx.landed and absf(boss._player.current_animation_position-fx.contact) > .12:
				return fail("Audio outside animation contact "+key)
			if fx.landed and impacts.get(int(fx.impact),0) != (2 if fx.role=="nova" else 1):
				return fail("Boss audio without matching damage "+key)
			var clip: String = species+"_"+(fx.role if fx.landed else "charge")+".wav"
			if not source.playing or source.stream.resource_path.get_file()!=clip:
				return fail("Wrong boss sound "+key)
			trace_event(int(fx.impact if fx.landed else fx.start),fx.role,source.stream.resource_path.get_file())
			if fx.role=="nova" and fx.landed: nova = fx.impact
		if nova>=0. and first.clock>nova+150. and hits.size()==2: break
	print("DRIFT ",drift)
	if drift > .16: return fail("Charge drifted from animation")
	print("MIX ",peaks)
	if nova<0. or hits.size()!=2 or peaks.values().min()<.0001:
		return fail("Incomplete encounter or silent channel")
	node_added.disconnect(monitor)
	audio.charge.bus = &"Effects"
	for channel in monitors:
		AudioServer.remove_bus(AudioServer.get_bus_index(channel))
	first.socket.close()
	unload_current_scene()
	await create_timer(.4).timeout
	print("AUDIO_LIVE_DONE")
	audio.shutdown()
