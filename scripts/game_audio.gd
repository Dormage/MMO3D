extends Node
## One soundtrack across boot, character selection, and region reloads.
## The legacy forest, town and cemetery folders had identical recordings.
const ROOT := "res://assets/audio/legacy/"
const VOICE_ROOT := "res://assets/audio/quests/"
const COMBAT_TRACK := "sobioor/combat/Dune Skirmish Loop"
const MUSIC_DB := -15.0
const SFX_DB := -10.0
const HEARING_RANGE := 24.0
var variation := RandomNumberGenerator.new()
var impact_take := {}
var charge := AudioStreamPlayer.new()
var swing_threshold := -1.0
var swing_cut := true

var music := AudioStreamPlayer.new()
var steps := AudioStreamPlayer.new()
var speech := AudioStreamPlayer.new()
var voices: Array[AudioStreamPlayer] = []
var sounds := {}
var last_played := {}
var region := ""
var tracks: Array[String] = []
## Songs by map, in playing order. The server sends its own order.
var playlists: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/music.json")).regions
var index := 0
var hero: CharacterBody3D
var combat_left := 0.0
var resume_at := 0.0
var focused := true
var closing := false

func _ready() -> void:
	add_child(charge)
	music.bus = &"Music"
	add_child(music)
	music.finished.connect(_advance)
	add_child(steps)
	steps.volume_db = -20
	add_child(speech)
	for i in 8:
		var voice := AudioStreamPlayer.new()
		add_child(voice)
		voices.append(voice)
	if get_tree().auto_accept_quit:
		get_tree().auto_accept_quit = false
		get_window().close_requested.connect(shutdown)

func _release_streams() -> void:
	cancel_skill()
	hero = null
	combat_left = 0.0
	tracks.clear()
	for channel in [music, steps, speech, charge] + voices:
		channel.stop()
		channel.stream = null
	sounds.clear()
	last_played.clear()

func shutdown(exit_code := 0) -> void:
	if closing:
		return
	closing = true
	set_process(false)
	set_process_input(false)
	# stop() hands active playbacks to the audio thread for a final mix.
	# Let the mixer release them before SceneTree shuts down, even when paused.
	var pending: Array[WeakRef] = []
	for channel in [music, steps, speech, charge] + voices:
		if channel.has_stream_playback():
			pending.append(weakref(channel.get_stream_playback()))
	_release_streams()
	var deadline := Time.get_ticks_msec()+250
	while Time.get_ticks_msec()<deadline and pending.any(func(ref): return ref.get_ref()!=null):
		await get_tree().process_frame
	get_tree().quit(exit_code)

func _hero_leaving(player: CharacterBody3D) -> void:
	if hero != player:
		return
	cancel_skill()
	hero = null
	# Normal travel hands the soundtrack to the next scene. Unloading the
	# game without a replacement must also release the autoload's players.
	if not RegionState.transition_in_progress:
		_release_streams()

# A native popup temporarily owns window focus inside the application.
func _notification(what: int) -> void:
	if not is_node_ready() or closing:
		return
	if what == NOTIFICATION_APPLICATION_FOCUS_OUT:
		_check_focus.call_deferred()
	elif what == NOTIFICATION_APPLICATION_FOCUS_IN:
		_focus(true)

func _check_focus() -> void:
	if closing:
		return
	for id in DisplayServer.get_window_list():
		if DisplayServer.window_is_focused(id):
			return
	# Embedded menus can also cause a synthetic focus loss on Linux.
	for popup in get_tree().root.get_embedded_subwindows():
		if popup is PopupMenu and popup.visible:
			if not popup.popup_hide.is_connected(_check_focus.call_deferred):
				popup.popup_hide.connect(_check_focus.call_deferred,CONNECT_ONE_SHOT)
			return
	_focus(false)

func _focus(value: bool) -> void:
	focused = value
	music.stream_paused = not value
	steps.stream_paused = not value
	if not value:
		cancel_skill()
		for voice in voices:
			voice.stop()
		speech.stop()

func enter(id: String, player: CharacterBody3D = null) -> void:
	if closing:
		return
	hero = player
	if hero and not hero.tree_exiting.is_connected(_hero_leaving):
		hero.tree_exiting.connect(_hero_leaving.bind(hero),CONNECT_ONE_SHOT)
	steps.stop()
	if id == region and music.playing and combat_left <= 0:
		return
	region = id
	combat_left = 0
	tracks.clear()
	index = 0
	_queue()
	music.stop()
	if tracks.is_empty():
		music.stream = null
	else:
		_music(tracks[index])

func _queue() -> void:
	tracks.clear()
	var titles: Array = ["lobby/The Realm Awakens"] if region == "lobby" else playlists.get(region,[])
	for title: String in titles:
		if ResourceLoader.exists(ROOT+title+".mp3"):
			tracks.append(title)

## Use the order from the server. A song that stays on the list plays on.
func arrange(lists: Dictionary) -> void:
	playlists = lists
	if closing or region.is_empty() or region == "lobby":
		return
	var current := tracks[index] if index < tracks.size() else ""
	_queue()
	index = maxi(tracks.find(current),0)
	if current in tracks:
		return
	resume_at = 0.0
	if combat_left > 0 and region == "sobioor":
		return
	music.stop()
	music.stream = null
	if not tracks.is_empty():
		_music(tracks[index])

func _music(title: String, offset := 0.0) -> void:
	music.stream = load(ROOT+title+".mp3")
	music.volume_db = MUSIC_DB
	music.play(offset)
	music.stream_paused = not focused

func _advance() -> void:
	if combat_left > 0 and region == "sobioor":
		music.play()
	elif not tracks.is_empty():
		index = (index+1)%tracks.size()
		_music(tracks[index])

func combat() -> void:
	if closing:
		return
	if combat_left <= 0:
		cue("combat/combat_enter")
		if region == "sobioor":
			resume_at = music.get_playback_position()
			_music(COMBAT_TRACK)
	combat_left = 5.0

func _process(delta: float) -> void:
	if combat_left > 0:
		combat_left = maxf(0,combat_left-delta)
		if combat_left == 0 and region == "sobioor":
			if tracks.is_empty():
				music.stop()
			else:
				_music(tracks[index],resume_at)
	if not focused:
		return
	var moving: bool = is_instance_valid(hero) and hero.is_inside_tree() and hero.get("_current_clip") == "Walk" and not hero.get("defeated")
	if moving and not steps.playing:
		if not steps.stream:
			steps.stream = load(ROOT+"player/walk.mp3")
		steps.play()
	elif not moving and steps.playing:
		steps.stop()

func _input(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT and not event.pressed:
		cue("ui/click",-9)

func cue(key: String, trim := 0.0, varied := false) -> void:
	if closing or not focused or voices.is_empty():
		return
	var voice := _available_voice()
	if voice == null:
		return
	var now := Time.get_ticks_msec()
	if now-int(last_played.get(key,-1000)) < 100:
		return
	last_played[key] = now
	voice.stream = _sample(key)
	voice.pitch_scale = variation.randf_range(.92,1.08) if varied else 1.0
	voice.volume_db = SFX_DB+trim
	if varied:
		voice.volume_db += linear_to_db(variation.randf_range(.92,1.08))
	voice.play()

func _sample(key: String) -> AudioStream:
	# All takes share the same multi-hit cooldown. Pick a different recording
	# before applying the smaller per-voice pitch and gain variation.
	if key.begins_with("impacts/"):
		var take := variation.randi_range(0,2)
		if impact_take.has(key):
			take = (int(impact_take[key]) + variation.randi_range(1,2)) % 3
		impact_take[key] = take
		key += ["","_2","_3"][take]
	if not sounds.has(key):
		var modern := key == "shield_clang" or key.begins_with("skill_") or key.begins_with("impacts/") or key.begins_with("skills/")
		sounds[key] = load(("res://assets/audio/" if modern else ROOT)+key+".wav")
	return sounds[key]

func _available_voice() -> AudioStreamPlayer:
	for voice in voices:
		if not voice.playing:
			return voice
	return null

func attack(actor: CharacterBody3D) -> void:
	if actor != hero:
		return
	var hand: Array = actor.equipment.get("main_hand",[])
	if hand.is_empty() or hand[0] in ["pickaxe","woodcutting_axe"]:
		return
	combat()
	var key := "weapons/%s_attack" % hand[0]
	if ResourceLoader.exists(ROOT+key+".wav"):
		cue(key,0,true)

# The attacker supplies the weapon even on the receiving PvP client.
func weapon_contact(attacker: CharacterBody3D, armor: bool, skill := "", weapon := "", observer_at: CharacterBody3D = null) -> void:
	var hand: Array = attacker.equipment.get("main_hand",[]) if attacker else []
	if weapon.is_empty() and not hand.is_empty(): weapon = hand[0]
	var key := "impacts/%s_%s" % [weapon,"armor" if armor else "flesh"]
	var has_clip := not weapon.is_empty() and ResourceLoader.exists("res://assets/audio/"+key+".wav")
	if observer_at:
		if _audible(attacker):
			peer_contact(observer_at,"ArmorImpact",key if has_clip else "combat/player_hit")
		return
	if not has_clip:
		impact(armor)
		return
	combat()
	cue(key,0,true)
	if not skill.is_empty():
		# Keep the skill's weight underneath the distinct surface contact.
		skill_impact(skill,-10.)

## Give the finishing sounds their own voices so they can overlap the last hit.
func gather(origin: Node3D, key: String) -> void:
	if origin == hero:
		cue("impacts/"+key,-4.,true)
		return
	if not _audible(origin):
		return
	var channel := "GatherImpact"
	var gain := -19.
	match key:
		"ore_break": channel = "GatherBreak"
		"tree_crack":
			channel = "TreeCrack"
			gain = -16.
		"tree_crash":
			channel = "TreeCrash"
			gain = -15.
	var source := _peer_voice(origin,channel)
	# Keep spatial panning, but measure range from the player. The overhead
	# camera is already 18–26 m away even when standing beside a tree.
	source.attenuation_model = AudioStreamPlayer3D.ATTENUATION_DISABLED
	source.max_distance = 0.
	var distance := hero.global_position.distance_to(origin.global_position)
	var falloff := 1.-smoothstep(3.,HEARING_RANGE,distance)
	_play_contact(source,"impacts/"+key,1.,gain+linear_to_db(maxf(falloff,.001)))

func impact(own: bool) -> void:
	combat()
	cue("combat/player_hit" if own else "combat/enemy_hit",0,true)

# One windup per caster. A separate release voice lets an instant skill
# resolve without stealing the caster's ongoing charge.
class PeerVoice extends AudioStreamPlayer3D:
	var clock := ChargeClock.new()
	var threshold := -1.
	var cut := false

	func _notification(what: int) -> void:
		if what == NOTIFICATION_VISIBILITY_CHANGED and not is_visible_in_tree():
			threshold = -1.
			stop()

func _audible(peer: Node3D) -> bool:
	return focused and not closing and peer.is_visible_in_tree() and is_instance_valid(hero) and hero.global_position.distance_squared_to(peer.global_position) <= HEARING_RANGE*HEARING_RANGE

func _peer_voice(peer: Node3D, channel: String) -> PeerVoice:
	var source := peer.get_node_or_null(channel) as PeerVoice
	if not source:
		source = PeerVoice.new()
		source.name = channel
		source.bus = &"Effects"
		source.unit_size = 12.
		source.max_distance = 36.
		peer.add_child(source)
	return source

# Nearby duels use positional voices and never put spectators in combat.
func peer_contact(actor: CharacterBody3D, channel: String, key: String, pitch := 1., gain := -17.) -> void:
	if not _audible(actor):
		return
	_play_contact(_peer_voice(actor,channel),key,pitch,gain)

func _play_contact(source: PeerVoice, key: String, pitch: float, gain: float) -> void:
	source.stream = _sample(key)
	source.pitch_scale = pitch*variation.randf_range(.94,1.06)
	source.volume_db = gain+linear_to_db(variation.randf_range(.94,1.06))
	source.play()

func _charge_stream(id: String) -> AudioStream:
	match id:
		"robe_time_skip": return preload("res://assets/audio/skills/eclipse_seraph_charge.wav")
		"life_fracture","harvest": return preload("res://assets/audio/vorrakh_inhale.wav")
		"firebolt","dstaff_entangling_roots": return preload("res://assets/audio/skills/orivane_charge.wav")
	return preload("res://assets/audio/skill_charge.wav")

const ChargeClock := preload("res://scripts/charge_clock.gd")
var local_charge := ChargeClock.new()

func start_skill(seconds: float, id := "", peer: CharacterBody3D = null) -> void:
	cancel_skill(peer)
	if closing or not focused or seconds <= 0 or (peer and not _audible(peer)):
		return
	var threshold := minf(.13,seconds*.36)
	var cut := id not in ["round_bash","robe_time_skip","leggings_kick"]
	var timing := local_charge
	var source: Node = charge
	if peer:
		var spatial := _peer_voice(peer,"SkillCharge")
		timing = spatial.clock
		spatial.threshold = threshold
		spatial.cut = cut
		source = spatial
	else:
		swing_threshold = threshold
		swing_cut = cut
	var stream := _charge_stream(id)
	source.stream = stream
	source.volume_db = -22. if peer else SFX_DB - 9
	timing.begin(source,seconds,clampf(stream.get_length()/seconds,.5,2.))

# Use the animation timeline, including any network buffering or stalls.
func advance_skill(remaining: float, peer: CharacterBody3D = null) -> void:
	var threshold := swing_threshold
	if peer:
		var source := peer.get_node_or_null("SkillCharge") as PeerVoice
		if not source:
			return
		threshold = source.threshold
		if threshold >= 0 and remaining > threshold:
			source.clock.follow(source,remaining)
	elif threshold >= 0 and remaining > threshold:
		local_charge.follow(charge,remaining)
	if threshold >= 0 and remaining <= threshold:
		release_skill(peer)

func cancel_skill(peer: CharacterBody3D = null) -> void:
	if peer:
		var source := peer.get_node_or_null("SkillCharge") as PeerVoice
		if source:
			source.stream_paused = false
			source.threshold = -1.
			source.stop()
		return
	swing_threshold = -1
	charge.stop()

func release_skill(peer: CharacterBody3D = null) -> void:
	if peer:
		var source := peer.get_node_or_null("SkillCharge") as PeerVoice
		if not source or source.threshold < 0:
			return
		cancel_skill(peer)
		if source.cut and _audible(peer):
			source.stream = preload("res://assets/audio/skill_cut.wav")
			source.volume_db = -20.
			source.pitch_scale = variation.randf_range(.92,1.08)
			source.play()
		return
	if swing_threshold >= 0 and swing_cut:
		cue("skill_cut",-7,true)
	cancel_skill()

# Trigger once on confirmed resolution, including instant utility skills.
# Only damage events play a weapon contact, so dodged skills still sound right.
func resolve_skill(id: String, peer: CharacterBody3D = null) -> void:
	if closing or not focused:
		return
	var path := "res://assets/audio/skills/"+id+".wav"
	if not ResourceLoader.exists(path):
		return
	if peer == null:
		cue("skills/"+id,-2,true)
		return
	if not _audible(peer):
		return
	var source := _peer_voice(peer,"SkillAudio")
	source.volume_db = -15.
	source.stream = load(path)
	source.pitch_scale = variation.randf_range(.96,1.04)
	source.play()

func skill_impact(id: String, trim := -2.) -> void:
	combat()
	var shatter := id in ["firebolt","life_fracture","dstaff_entangling_roots","shatter"]
	cue("skill_shatter" if shatter else "skill_crush",trim,true)

func play_voice(quest: String, slot: String) -> bool:
	stop_voice()
	if closing or not focused:
		return false
	var path := VOICE_ROOT + quest + "/" + slot + ".ogg"
	if not ResourceLoader.exists(path):
		return false
	speech.stream = load(path)
	speech.volume_db = -3.0
	speech.play()
	return true

func stop_voice() -> void:
	speech.stop()

func effect(own: bool, harmful: bool) -> void:
	if own:
		cue("combat/player_debuf" if harmful else "combat/player_buff",-3)
	else:
		cue("combat/enemy_debuff" if harmful else "combat/enemy_buff",-3)
