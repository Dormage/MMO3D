extends "res://tests/test_online_boss.gd"
## Run via test_gather_audio_live.py. Monitor actual players and spatial voices,
## including the last contact, when the resource leaves the server snapshot.
const COUNTS := {"axe_wood":10,"pickaxe_ore":10,"ore_break":1,"tree_crack":1,"tree_crash":1}
var voices := []
var sources := {}
var heard := {}
var captures := {}
var pending := {}
var levels := {}
var last_pick: Node
var resources := {}
var audio: Node
var slot := 0
var tier := 6
var folder := ""
var errors := 0
var drift := 0.

func check(ok: bool, message: String) -> void:
	if not ok:
		print("BAD ",message)
		errors += 1

func watch(voice: Node) -> void:
	var id := AudioServer.bus_count
	AudioServer.add_bus()
	var channel := "Gather%d"%id
	AudioServer.set_bus_name(id,channel)
	AudioServer.set_bus_send(id,"Effects")
	var tap := AudioEffectCapture.new()
	tap.buffer_length = .25
	AudioServer.add_bus_effect(id,tap)
	captures[channel] = tap
	voice.bus = channel
	voices.append(voice)

func spatial(node: Node) -> void:
	if node is AudioStreamPlayer3D and node.name in [&"GatherImpact",&"GatherBreak",&"TreeCrack",&"TreeCrash"]:
		watch(node)

func finish_sample(channel: String) -> void:
	if not pending.has(channel): return
	var cue: Dictionary = pending[channel]
	# All listeners are within a few metres, even at maximum camera zoom.
	check(cue.peak>.01,"silent or too quiet "+cue.path)
	levels[cue.path] = minf(levels.get(cue.path,1.),cue.peak)
	pending.erase(channel)

func observe(field: Node) -> void:
	for voice in voices:
		if not is_instance_valid(voice) or not voice.playing or not voice.stream: continue
		var path: String = voice.stream.resource_path.get_file().get_basename().trim_suffix("_2").trim_suffix("_3")
		if not COUNTS.has(path): continue
		var channel: String = voice.bus
		if not voice.has_stream_playback(): continue
		var playback: int = voice.get_stream_playback().get_instance_id()
		if sources.get(channel) == playback: continue
		sources[channel] = playback
		finish_sample(channel)
		pending[channel] = {"path":path,"peak":0.}
		if path=="pickaxe_ore": last_pick=voice
		heard[path] = heard.get(path,0)+1
		var kind := "wood" if path == "axe_wood" or path.begins_with("tree") else "ore"
		var n: Dictionary = resources[kind]
		var phase := 0.
		if path in ["axe_wood","pickaxe_ore"]:
			var actor: CharacterBody3D = n.actor
			phase = actor.gather_rig._phase
			drift = maxf(drift,absf(phase-.6)*actor.gather_rig.seconds)
			check(actor.gather_rig.weight > .5 and n.struck and n.age < .07,"missing contact "+path)
		elif path == "ore_break":
			check(not field.active.has(n.id),"ore still active")
			check(is_instance_valid(last_pick) and last_pick!=voice and last_pick.playing,"break cut off final strike")
		elif path == "tree_crack": check(field.falling.size()==1 and field.falling[0].landed<0.,"wrong split")
		elif path == "tree_crash": check(field.falling.size()==1 and field.falling[0].landed==0.,"wrong crash")
		print("CUE ",path," ",roundi(Time.get_unix_time_from_system()*1000.)," ",phase," ",channel," ",n.start)
	for channel in captures:
		var tap: AudioEffectCapture = captures[channel]
		var count := tap.get_frames_available()
		if count == 0: continue
		var peak := 0.
		for frame in tap.get_buffer(count):
			peak = maxf(peak,maxf(absf(frame.x),absf(frame.y)))
		if pending.has(channel): pending[channel].peak = maxf(pending[channel].peak,peak)

func run() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--tier="): tier = int(arg.get_slice("=",1))
		if arg.begins_with("--slot="): slot = int(arg.get_slice("=",1))
		if arg.begins_with("--folder="): folder = arg.trim_prefix("--folder=")
	var state := root.get_node("RegionState")
	state.select_by_id("wetlands")
	game = load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene = game
	await create_timer(.8).timeout
	first=game.player.network
	if not await login(first,"GatherTest"+str(slot)): return fail("Login")
	battle=game.combat
	var field: Node = battle.gathering
	var bag: Node = state.inventory
	for i in 900:
		await physics_frame
		if first.peers.size()==2 and field.active.size()==2 and bag.snapshot.has("slots"): break
	print("READY ",slot," ",first.peers.size()," ",field.active.size()," ",game.player.global_position)
	if first.peers.size()!=2 or field.active.size()!=2: return fail("Missing peers or resources")
	for n in field.active.values(): resources[n.kind]=n
	if slot<2:
		var tool := "pickaxe" if slot else "woodcutting_axe"
		for id in bag.snapshot.slots:
			var item: Dictionary = bag.snapshot.slots[id]
			if item.key == tool and item.tier == tier:
				bag.equip(bag.item_intent(id))
				if await bag.remote.completed != "": return fail("Equip failed")
				break
		for i in 180:
			await physics_frame
			if game.player.weapon_key()==tool: break
		if game.player.weapon_key()!=tool: return fail("No "+tool)
	game.debug_set_zoom([18.,22.,26.][slot])
	audio=root.get_node("GameAudio")
	for v in audio.voices: watch(v)
	node_added.connect(spatial)
	FileAccess.open(folder+"/ready"+str(slot),FileAccess.WRITE).close()
	for i in 900:
		if [0,1,2].all(func(k): return FileAccess.file_exists(folder+"/ready"+str(k))): break
		await physics_frame
		if i == 899: return fail("Clients did not reach gathering barrier")
	await create_timer(.4).timeout
	if slot<2:
		var target: Dictionary = resources["ore" if slot else "wood"]
		first.gather(target.id,target.model.global_position)
	var done := 0
	var deadline := Time.get_ticks_msec()+22000
	while Time.get_ticks_msec()<deadline:
		await process_frame
		observe(field)
		if field.active.is_empty() and field.falling.is_empty():
			done+=1
			if done>8: break
	check(done>8,"timeout")
	check(heard==COUNTS,"cue counts "+str(heard))
	check(drift<.06,"animation mismatch")
	for channel in pending.keys(): finish_sample(channel)
	print("RESULT ","PASS" if not errors else "FAIL"," ",heard," worst_ms=",roundi(drift*1000)," min_peaks=",levels)
	node_added.disconnect(spatial)
	first.set_physics_process(false)
	first.socket.close()
	audio.shutdown(mini(1,errors))
