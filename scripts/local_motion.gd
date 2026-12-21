extends RefCounted
## Only the local presentation gets a head start. Keep one intent, never a
## queue of inputs to re-simulate. All authoritative samples remain untouched.
const SPEED := 4.0 # World.PLAYER_SPEED in metres per second
const MAX_LEAD := 1.2
const MAX_GAP := .20

var confirmed := Vector3.INF # Latest received position, used for interaction checks
var playback := Vector3.INF # Authoritative position at the shared playback clock
var _pending := -1
var _path := PackedVector3Array()
var _corner := 0
var _budget := 0.0
var _approved := false
var _gap := 0.0

func begin(seq: int, path := PackedVector3Array(), reach := 0.0) -> void:
	_pending = seq
	_path = path
	_corner = 1
	_budget = MAX_LEAD
	if reach > 0 and not path.is_empty():
		_budget = minf(_budget, maxf(0, path[0].distance_to(path[-1]) - reach))
	_approved = false
	_gap = 0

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
	var step := sample - playback
	playback = sample
	if disabled or not step.is_finite() or step.length() > 1.5 or pos.distance_to(sample) > 2.5:
		begin(-1)
		return sample
	# Wait for the matching playback sample, not the first packet after a
	# redirect. Older snapshots can still be in the jitter buffer.
	if _pending >= 0 and ((seq - _pending) & 65535) < 32768:
		_pending = -1
		if not _approved:
			_path = PackedVector3Array()
	if _pending >= 0 and not _path.is_empty():
		# Ease to a stop on a long outage. Repeated steering cannot refresh
		# the distance limit relative to the most recent server position.
		var distance := minf(SPEED, _budget * 7.0) * delta
		_budget = maxf(0, _budget - distance)
		var next := _advance(pos, distance)
		if next.distance_to(confirmed) <= MAX_LEAD and next.distance_to(sample) <= MAX_LEAD:
			return next
		return pos.move_toward(sample, minf(SPEED * delta, maxf(0, pos.distance_to(sample) - MAX_LEAD)))
	if not walking:
		_approved = false
		_path = PackedVector3Array()
	elif _approved:
		_skip_passed(sample)
		if stalled and _gap < MAX_GAP:
			var advance := minf(delta, MAX_GAP - _gap)
			_gap += advance
			if pos.distance_to(sample) <= MAX_LEAD - SPEED * advance:
				return _advance(pos, SPEED * advance)
	if not stalled:
		_gap = 0
	# Apply the server stride. Blend out only the presentation error, at
	# most half a stride per frame so a late reply cannot reverse a walk.
	var projected := pos + step
	var error := sample - projected
	if error.length() < .002:
		return sample
	if not walking:
		return pos.move_toward(sample, 6.0 * delta)
	var correction := error * (1.0 - exp(-6.0 * delta))
	var result := projected + correction.limit_length(step.length() * .5)
	# If playback is catching up at the end of a route, the last stride
	# can be longer than the distance still visible on the client.
	if _approved and not _path.is_empty() and pos.distance_to(_path[-1]) <= pos.distance_to(result):
		return _path[-1]
	return result
