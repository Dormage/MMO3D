extends RefCounted
# Mixer time runs independently of the buffered combat clock. Hold the
# charge during a network stall, then gently correct its phase without
# replaying the onset. Both 2D and positional voices use this timeline.
var rate := 1.
var previous := -1.

func begin(source: Node, remaining: float, speed: float) -> void:
	rate = speed
	previous = -1.
	source.stream_paused = false
	source.pitch_scale = rate
	source.play(maxf(0.,source.stream.get_length()-remaining*rate))

func follow(source: Node, remaining: float) -> void:
	if not source.playing and not source.stream_paused:
		return
	var stalled := is_equal_approx(previous,remaining)
	previous = remaining
	if source.stream_paused != stalled:
		source.stream_paused = stalled
	if stalled:
		return
	var position: float = source.get_playback_position()
	if position <= 0.:
		return
	var error: float = (source.stream.get_length()-position)/rate-remaining
	var correction := clampf(error/maxf(.25,remaining*.4),-.14,.14)
	source.pitch_scale = rate*(1.+correction)

