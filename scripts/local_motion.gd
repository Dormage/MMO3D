extends RefCounted
## Only the local presentation gets a head start. Keep one intent, never a
## queue of inputs to re-simulate. All authoritative samples remain untouched.
const SPEED := 4.0 # Initial estimate before two moving samples arrive.
const MAX_LEAD := 1.2
const MAX_GAP := .20
const HANDOFF := .12

var confirmed := Vector3.INF # Latest received position, used for interaction checks
var playback := Vector3.INF # Authoritative position at the shared playback clock
# During reconciliation, face the true stride instead of the correction.
# INF leaves facing to the displayed stride (including new local inputs).
var facing_step := Vector3.INF
var _pace := SPEED
var _previous_speed := 0.0
var _pending := -1
var _path := PackedVector3Array()
var _corner := 0
var _budget := 0.0
var _approved := false
var _gap := 0.0
var _handoff := 0.0

func begin(seq: int, path := PackedVector3Array(), reach := 0.0) -> void:
	_pending = seq
	_path = path
	_corner = 1
	_budget = MAX_LEAD
	if reach > 0 and not path.is_empty():
		_budget = minf(_budget, maxf(0, path[0].distance_to(path[-1]) - reach))
	_approved = false
	_gap = 0
	_handoff = 0

func cancel(seq: int) -> void:
	if seq == _pending:
		begin(-1)

func plan(seq: int, path: PackedVector3Array) -> void:
	if seq != _pending:
		return
	_path = path
	_corner = 1
	_approved = not path.is_empty()

# Track passed corners even when packets arrive regularly. Otherwise a
# later gap on a winding road can pull the player back to the first bend.
func _skip_passed(pos: Vector3) -> void:
	while _corner < _path.size():
		var end := _path[_corner]
		if (end - pos).dot(end - _path[_corner-1]) > 0.0001:
			break
		_corner += 1

func _advance(pos: Vector3, distance: float) -> Vector3:
	_skip_passed(pos)
	while _corner < _path.size():
		var end := _path[_corner]
		var length := pos.distance_to(end)
		if length > distance:
			return pos.move_toward(end, distance)
		distance -= length
		pos = end
		_corner += 1
	return pos

func render(pos: Vector3, sample: Vector3, seq: int, walking: bool, stalled: bool, delta: float, disabled: bool) -> Vector3:
	facing_step = Vector3.INF
	var step := sample - playback
	playback = sample
	if disabled or not step.is_finite() or step.length() > 1.5 or pos.distance_to(sample) > 2.5:
		begin(-1)
		return sample
	# Learn from authoritative playback, independent of the visual correction.
	# Require consecutive similar speeds so a fractional first/last segment,
	# a sharp corner or a buffer catch-up doesn't set the next preview rate.
	var speed := Vector2(step.x,step.z).length() / delta if walking and not stalled else 0.0
	if speed >= .5 and speed <= 16.0 and absf(speed - _previous_speed) < speed * .15:
		_pace = lerpf(_pace, speed, 1.0 - exp(-14.0 * delta))
	_previous_speed = speed
	# Wait for the matching playback sample, not the first packet after a
	# redirect. Older snapshots can still be in the jitter buffer.
	if _pending >= 0 and ((seq - _pending) & 65535) < 32768:
		_pending = -1
		if not _approved:
			_path = PackedVector3Array()
	if _pending >= 0 and not _path.is_empty():
		# Ease to a stop on a long outage. Repeated steering cannot refresh
		# the distance limit relative to the most recent server position.
		var distance := minf(_pace, _budget * maxf(7.0, _pace / MAX_LEAD)) * delta
		_budget = maxf(0, _budget - distance)
		var next := _advance(pos, distance)
		if next.distance_to(confirmed) <= MAX_LEAD and next.distance_to(sample) <= MAX_LEAD:
			if next != pos:
				_handoff = HANDOFF
			return next
		# A buffered sample can still be moving away after a U-turn.
		# Hold at the preview limit instead of following that old command.
		if _approved and pos.distance_to(confirmed) <= MAX_LEAD:
			return pos
		return pos.move_toward(sample, minf(_pace * delta, maxf(0, pos.distance_to(sample) - MAX_LEAD)))
	if not walking:
		_approved = false
		_path = PackedVector3Array()
	elif _approved:
		_skip_passed(sample)
		if stalled and _gap < MAX_GAP:
			var advance := minf(delta, MAX_GAP - _gap)
			_gap += advance
			if pos.distance_to(sample) <= MAX_LEAD - _pace * advance:
				return _advance(pos, _pace * advance)
	if not stalled:
		_gap = 0
	if not walking:
		facing_step = step
		return pos.move_toward(sample, maxf(6.0, _pace) * delta)
	var error := sample - (pos + step)
	var correction := error * (1.0 - exp(-6.0 * delta))
	# Keep lateral corrections responsive, but repay a lead along the path
	# gradually. Halving the forward stride here looks like tapping the brakes.
	var forward := step.normalized()
	var braking := -correction.dot(forward)
	correction += forward * maxf(0.0, braking - step.length() * .10)
	var result := pos + step + correction.limit_length(step.length() * .5)
	if _approved and _handoff > 0 and not stalled:
		# The first acknowledged stride spans two snapshots and can still
		# point down the previous route. Ease in the new playback velocity.
		var stride := _advance(pos, _pace * delta)
		var weight := smoothstep(0.0, HANDOFF, _handoff)
		_handoff = maxf(0.0, _handoff - delta)
		var blended := result.lerp(stride, weight)
		if blended.distance_to(sample) <= MAX_LEAD:
			result = blended
	elif error.length() < .002:
		facing_step = step
		return sample
	# If playback is catching up at the end of a route, the last stride
	# can be longer than the distance still visible on the client.
	if _approved and not _path.is_empty() and pos.distance_to(_path[-1]) <= pos.distance_to(result):
		return _path[-1]
	return result
