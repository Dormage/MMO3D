extends Node
## One soundtrack across boot, character selection, and region reloads.
## The legacy forest, town and cemetery folders had identical recordings.
const ROOT := "res://assets/audio/legacy/"
const RUINS := "starter_town/Echoes of the Ruins"
const FOREST := "starter_town/Emerald Watchpath"
const GRAVES := "starter_town/Graveyard of the Fallen"
const CARAVAN := "sobioor/Caravan of Salt Wind"
const PLAYLISTS := {
	"town":[RUINS, FOREST, GRAVES],
	"graveyard":[GRAVES, RUINS, FOREST],
	"pines":[FOREST, RUINS, GRAVES],
	"wetlands":[FOREST, GRAVES],
	"ruins2":[RUINS, GRAVES],
	"desert":[CARAVAN, RUINS],
	"sobioor":[CARAVAN],
	"island":["flying_islands/Cloudborne Ruins","flying_islands/Cloudstep Sanctum","flying_islands/Skybridge Drift"]
}
const COMBAT_TRACK := "sobioor/combat/Dune Skirmish Loop"
const MUSIC_DB := -15.0
const SFX_DB := -10.0
var music := AudioStreamPlayer.new()
var steps := AudioStreamPlayer.new()
var voices: Array[AudioStreamPlayer] = []
var sounds := {}
var last_played := {}
var region := ""
var tracks: Array[String] = []
var index := 0
var hero: CharacterBody3D
var combat_left := 0.0
var resume_at := 0.0
var focused := true

func _ready() -> void:
	add_child(music)
	music.finished.connect(_advance)
	add_child(steps)
	steps.volume_db = -20
	for i in 8:
		var voice := AudioStreamPlayer.new()
		add_child(voice)
		voices.append(voice)
	get_window().focus_exited.connect(_focus.bind(false))
	get_window().focus_entered.connect(_focus.bind(true))

func _focus(value: bool) -> void:
	focused = value
	music.stream_paused = not value
	steps.stream_paused = not value
	if not value:
		for voice in voices:
			voice.stop()

func enter(id: String, player: CharacterBody3D = null) -> void:
	hero = player
	steps.stop()
	if id == region and music.playing and combat_left <= 0:
		return
	region = id
	combat_left = 0
	tracks.clear()
	index = 0
	if id == "lobby":
		tracks.append("lobby/The Realm Awakens")
	else:
		for title in PLAYLISTS.get(id,[]):
			tracks.append(title+"(1)")
			tracks.append(title)
	music.stop()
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

func cue(key: String, trim := 0.0) -> void:
	if not focused or voices.is_empty():
		return
	var now := Time.get_ticks_msec()
	if now-int(last_played.get(key,-1000)) < 100:
		return
	last_played[key] = now
	if not sounds.has(key):
		sounds[key] = load(ROOT+key+".wav")
	for voice in voices:
		if not voice.playing:
			voice.stream = sounds[key]
			voice.volume_db = SFX_DB+trim
			voice.play()
			return

func attack(actor: CharacterBody3D) -> void:
	if actor != hero:
		return
	var hand: Array = actor.equipment.get("main_hand",[])
	if hand.is_empty() or hand[0] in ["pickaxe","woodcutting_axe"]:
		return
	combat()
	var key := "weapons/%s_attack" % hand[0]
	if ResourceLoader.exists(ROOT+key+".wav"):
		cue(key)

func impact(own: bool) -> void:
	combat()
	cue("combat/player_hit" if own else "combat/enemy_hit")

func effect(own: bool, harmful: bool) -> void:
	if own:
		cue("combat/player_debuf" if harmful else "combat/player_buff",-3)
	else:
		cue("combat/enemy_debuff" if harmful else "combat/enemy_buff",-3)
