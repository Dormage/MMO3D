extends "res://tests/test_online_boss.gd"
## Run via compare_pvp_impacts_live.py. Players 1 and 2 duel while 3 observes.
var audio
var probe
var slot := 0
var finish := 0
var hits := 0
var taps := {}
var pending := {}
var mixed := 0
var first_bus := 0
var recording := OS.get_environment("PVP_CAPTURE")
var recorder

# Isolate each voice. A combat sound on a different channel must not mask
# a missing strike, or a spatial source with no actual mixer output.
func tap(voice: Node) -> void:
	var index := AudioServer.bus_count
	AudioServer.add_bus()
	var channel := "Duel"+str(index)
	AudioServer.set_bus_name(index,channel)
	AudioServer.set_bus_send(index,"Effects")
	var capture := AudioEffectCapture.new()
	AudioServer.add_bus_effect(index,capture)
	voice.bus = channel
	taps[voice] = capture

func watch_peer(node: Node) -> void:
	if node is AudioStreamPlayer3D and node.name in [&"WeaponSwing",&"ArmorImpact",&"ShieldImpact",&"ShieldBreak"]:
		tap(node)

func expect_clip(prefix: String, expected := 1, guard := 2) -> void:
	var found := 0
	for voice in taps:
		if voice.playing and voice.stream.resource_path.get_file().begins_with(prefix):
			found += 1
			if guard != 2 and (voice.pitch_scale > .9) != (guard == 1):
				return fail("Wrong block/parry pitch "+str(voice.pitch_scale))
			taps[voice].clear_buffer()
			pending[voice] = Time.get_ticks_msec()
	if found != expected: fail("Expected %d %s, got %d" % [expected,prefix,found])

func sample() -> void:
	for voice in pending.keys():
		var capture: AudioEffectCapture = taps[voice]
		var count := capture.get_frames_available()
		var age := Time.get_ticks_msec()-int(pending[voice])
		if age > 200: return fail("Silent or late "+voice.stream.resource_path)
		if count == 0: continue
		for pair in capture.get_buffer(count):
			if pair.length_squared() > .00000001:
				print("MIX ",voice.stream.resource_path.get_file()," ",age)
				pending.erase(voice)
				mixed += 1
				break

func record(frame: Dictionary) -> void:
	for ev in frame.events:
		if ev[0]=="cast" and ev[2]<0:
			expect_clip("arming_sword_attack")
		if ev[0]!="duel_hit": continue
		var attacker = battle._hero(first,ev[1])
		var target = battle._hero(first,ev[2])
		var key: String = battle._hit_key(ev)
		var shield: Array = probe.pieces.get(probe.Kind.SHIELD,[])
		var metal: Array = probe.pieces.get(probe.Kind.METAL,[])
		var tier := int(key.right(1))
		if [probe.weapon_color(tier),tier] not in metal or (tier==6 and [probe.BLUE,6] not in metal):
			return fail("Missing metal sparks "+key)
		var phase: float = attacker.attack_progress()-attacker.impact_phase()
		var guard: int = 2 if shield.is_empty() else shield[0][1]
		print("CONTACT ",frame.tick," ",key," ",ev[4]," ",guard," ",roundi(Time.get_unix_time_from_system()*1000.)," ",phase)
		if absf(phase)>.001: return fail("Off-contact pose "+str(phase))
		if guard!=2 and (shield.size()!=1 or target.shield_motion.raised<=.1):
			return fail("Missing shield pose")
		expect_clip("arming_sword_armor",int(guard==2))
		expect_clip("shield_clang",int(guard!=2),guard)
		expect_clip("skill_shatter",int(guard==-1))
		hits+=1
		finish=frame.tick+180
	probe.pieces.clear()

func run() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--slot="): slot=int(arg.trim_prefix("--slot="))
	if recording:
		root.mode=Window.MODE_WINDOWED
		await process_frame
		root.size=Vector2i(1152,648)
		root.position=[Vector2i(20,40),Vector2i(1200,40),Vector2i(605,710)][slot]
		await process_frame
		root.title=["Amber","Mica","Spectator"][slot]
		root.get_node("Controls").set_ui_scale(80)
		root.get_node("Controls").volume("Music",0)
	game=load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene=game
	await create_timer(.8).timeout
	first=game.player.network
	if not await login(first,"HoodScout"+str(slot)): return fail("login")
	battle=game.combat
	audio=root.get_node("GameAudio")
	probe=load("res://tests/impact_probe.gd").new()
	battle.feel.fx.queue_free()
	battle.feel.fx=probe
	battle.feel.add_child(probe)
	first_bus = AudioServer.bus_count
	for voice in audio.voices: tap(voice)
	tap(battle.feel.clang)
	node_added.connect(watch_peer)
	battle.frame_applied.connect(record)
	if recording:
		while first.peers.size()<2:
			await physics_frame
		recorder=preload("res://tests/pvp_recorder.gd").new()
		recorder.start(game,slot,recording)
		await create_timer(1.).timeout
		FileAccess.open(recording+"/ready",FileAccess.WRITE).close()
		for i in 3:
			while not FileAccess.file_exists(recording.get_base_dir()+"/view%d/ready"%i):
				await process_frame
	var sent := {}
	for i in 2700:
		await physics_frame
		# Three local windows share one desktop focus. Keep their independent
		# effects mixers active even when the window manager focuses another.
		if recording and not audio.focused: audio._focus(true)
		sample()
		if hits>=6 and first.clock>finish: break
		if first.peers.size()<2 or battle.last_frame.is_empty() or slot==2: continue
		var f=battle.last_frame
		var other=2-slot
		if not f.duel:
			if slot==0 and not sent.has("invite"):
				first.duel_request(other)
				sent.invite=true
			elif slot==1 and f.invited and not sent.has("accepted"):
				first.duel_request(other,1)
				sent.accepted=true
			continue
		if not sent.has("ready"): sent.ready=f.duelReady
		for a in [[60,0,0],[210,1,0],[395,1,2],[470,0,0],[665,0,0],[860,0,0],[1120,0,2],[1150,1,0]]:
			if a[1]!=slot or sent.has(a[0]) or first.clock<sent.ready+a[0]: continue
			sent[a[0]]=true
			print("ATTEMPT ",first.clock," ",a)
			if a[2]==0: first.combat_intent(0,-other)
			else: first.combat_intent(2)
		if first.clock>sent.ready+1460: break
	if hits<6: return fail("Missing hits "+str(hits))
	if mixed!=13: return fail("Missing mixer output: "+str(mixed))
	if recording: recorder.finish()
	node_added.disconnect(watch_peer)
	for voice in taps: voice.bus = &"Effects"
	while AudioServer.bus_count>first_bus:
		AudioServer.remove_bus(AudioServer.bus_count-1)
	first.socket.close()
	unload_current_scene()
	await create_timer(.4).timeout
	print("IMPACT_OK")
	audio.shutdown()
