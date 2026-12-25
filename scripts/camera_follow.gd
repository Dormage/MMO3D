extends RefCounted

# Keep most of each horizontal stride in phase with the player. A smaller
# trailing component absorbs corrections without coasting through a U-turn.
const DIRECT := .70
var _smooth := Vector3.ZERO
var _from := Vector3.ZERO
var _goal := Vector3.INF
var _fraction := 1.0

func reset(point: Vector3) -> void:
	_smooth = point
	_from = point
	_goal = point
	_fraction = 1.0

func advance(point: Vector3, delta: float, tick: float) -> Vector3:
	if not _goal.is_finite() or _goal.distance_squared_to(point) > 6.25:
		reset(point)
		return point
	# Spread a physics step over its render frames on high refresh displays.
	if point != _goal:
		_from = _goal
		_goal = point
		_fraction = 0.0
	_fraction = minf(1.0,_fraction + delta / tick)
	var stride := _from.lerp(point,_fraction)
	_smooth = _smooth.lerp(stride,1.0-exp(-24.0*delta))
	if _smooth.distance_squared_to(stride) < .000001:
		_smooth = stride
	var result := _smooth.lerp(stride,DIRECT)
	result.y = _smooth.y
	return result
