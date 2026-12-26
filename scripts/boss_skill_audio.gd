extends Node3D
## Follows MonsterStrike's sampled clock. An impact received without the
## windup plays immediately and never starts a second charge.
const STYLES := ["prismarch","orivane","eclipse_seraph","vesperion"]
const ROOT := "res://assets/audio/skills/"
var charge := AudioStreamPlayer3D.new()
var blast := AudioStreamPlayer3D.new()
var species: String
var started := false
var timing := preload("res://scripts/charge_clock.gd").new()
@onready var audio := get_node("/root/GameAudio")

func setup(key: String) -> void:
	species = key
	for source in [charge,blast]:
		source.bus = &"Effects"
		source.max_distance = 56.
		source.unit_size = 18.
		add_child(source)
	blast.top_level = true
	# Vesperion already winds up with the Requiem bell.
	if species != "vesperion":
		charge.stream = load(ROOT+species+"_charge.wav")
	charge.volume_db = -9.

func reset() -> void:
	charge.stop()
	started = false

func windup(progress: float, seconds: float) -> void:
	if charge.stream == null or progress >= 1. or seconds <= 0.:
		return
	var remaining := seconds*(1.-progress)
	if started:
		timing.follow(charge,remaining)
		return
	started = true
	if audio.closing or not audio.focused:
		return
	var length := charge.stream.get_length()
	timing.begin(charge,remaining,clampf(length/seconds,.65,1.55))

func impact(role: String, point: Vector3) -> void:
	charge.stop()
	if audio.closing or not audio.focused:
		return
	blast.global_position = point
	blast.stream = load(ROOT+species+"_"+role+".wav")
	blast.volume_db = -2. if role == "nova" else -5.
	blast.pitch_scale = audio.variation.randf_range(.96,1.04)
	blast.play()
