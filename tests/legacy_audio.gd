extends SceneTree
# Run with godot --headless --script tests/legacy_audio.gd -- --temporary-bag
class Walker extends CharacterBody3D:
	var _current_clip := "Idle"
	var defeated := false
	var equipment := {}

func _initialize() -> void:
	call_deferred("_test")


func _mute_voices(sound) -> void:
	for voice in sound.voices:
		voice.stop()


func _test() -> void:
	var sound = root.get_node("GameAudio")
	var player := Walker.new()
	root.add_child(player)
	sound._focus(true)
	var limiter := AudioServer.get_bus_effect(0,0) as AudioEffectHardLimiter
	assert(limiter and is_equal_approx(db_to_linear(limiter.pre_gain_db), 2.0))
	assert(limiter.ceiling_db < 0.0)
	var capture := AudioEffectCapture.new()
	capture.buffer_length = 2.0
	AudioServer.add_bus_effect(0,capture)
	sound.enter("lobby")
	assert(sound.music.playing)
	await create_timer(1.0).timeout
	var samples := capture.get_buffer(capture.get_frames_available())
	AudioServer.remove_bus_effect(0,AudioServer.get_bus_effect_count(0)-1)
	var peak := 0.0
	for sample in samples:
		peak = maxf(peak,sample.length())
	print("Lobby mixed peak ",peak)
	assert(peak > 0.0001)
	var unique := {}
	for entry in root.get_node("RegionState").regions:
		sound.enter(entry.id,player)
		if entry.id in ["dragon_lair","dragon_lair_review"]:
			assert(not sound.music.playing and sound.music.stream == null and sound.tracks.is_empty())
			continue
		assert(sound.music.playing and sound.tracks.size()>0)
		for track in sound.tracks:
			assert(sound.music.stream.resource_path.ends_with(track+".mp3"))
			assert(sound.music.stream.get_length()>1)
			unique[track] = true
			sound._advance()
		assert(sound.index==0)
	assert(unique.size()==32)
	player._current_clip = "Walk"
	sound._process(.01)
	assert(sound.steps.playing and sound.steps.stream.loop)
	player._current_clip = "Idle"
	sound._process(.01)
	assert(not sound.steps.playing)
	sound.enter("sobioor",player)
	var exploration = sound.music.stream
	sound.impact(true)
	assert(sound.music.stream.resource_path.ends_with("Dune Skirmish Loop.mp3"))
	sound._process(6)
	assert(sound.music.stream==exploration)
	sound._focus(false)
	assert(sound.music.stream_paused)
	sound._focus(true)
	assert(not sound.music.stream_paused)
	sound.enter("town",player)
	var town = sound.music.stream
	var gear: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/equipment.json"))
	for id in gear:
		if gear[id].get("slot")!="main_hand" or id in ["pickaxe","woodcutting_axe"]:
			continue
		player.equipment.main_hand = [id,1]
		sound.attack(player)
		assert(sound.sounds.has("weapons/"+id+"_attack"))
		_mute_voices(sound)
	assert(sound.music.stream == town)
	for own in [false,true]:
		sound.impact(own)
		_mute_voices(sound)
		for harmful in [false,true]:
			sound.effect(own,harmful)
			_mute_voices(sound)
	for key in ["menu_open","bell00","item_move","click"]:
		sound.cue("ui/"+key)
		_mute_voices(sound)
	assert(sound.sounds.size()==26)
	for stream in sound.sounds.values():
		assert(stream.get_length()>0)
	var combat = load("res://scripts/online_combat.gd").new()
	# This fixture never mounts combat. Mount its standalone dialog so
	# _ready parents the window controls and they share its lifetime.
	root.add_child(combat.challenge)
	combat.player = player
	combat.skills = load("res://scripts/gear_skills.gd").new(combat)
	var state := {"heroes":{"1":{"target":2}},"monsters":{"2":{"effects":{"bleed":{"count":1}}}}}
	var added := state.duplicate(true)
	added.monsters["2"].effects.bleed.count = 2
	sound.last_played.clear()
	combat._compare_effects(state,state,1)
	assert(sound.last_played.is_empty())
	combat._compare_effects(state,added,1)
	assert(sound.last_played.keys()==["combat/enemy_debuff"])
	combat.duel_label.free()
	combat.challenge.free()
	combat.gathering.sparks.free()
	combat.gathering.free()
	combat.free()
	# The autoload survives scene changes, so freeing the hero should
	# preserve a travelling soundtrack but release the final one.
	var registry = root.get_node("RegionState")
	registry.transition_in_progress = true
	player.free()
	assert(sound.music.playing)
	registry.transition_in_progress = false
	player = Walker.new()
	root.add_child(player)
	sound.enter("town",player)
	assert(sound.music.stream == town)
	var playback: WeakRef = weakref(sound.music.get_stream_playback())
	player.free()
	assert(not sound.music.playing and sound.music.stream == null)
	assert(sound.speech.stream == null and sound.steps.stream == null)
	for voice in sound.voices:
		assert(not voice.playing and voice.stream == null)
	await create_timer(.35).timeout
	assert(playback.get_ref() == null)
	print("PASS: playlists, combat resume, focus, walking, 26 cues, unload")
	sound.enter("lobby")
	await create_timer(.15).timeout
	paused = true
	root.close_requested.emit()
	sound.combat()
	assert(sound.closing and sound.music.stream == null and sound.combat_left == 0)
