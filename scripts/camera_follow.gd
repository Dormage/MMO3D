extends RefCounted

# A critically damped spring keeps its velocity through a repath. At walking
# speed the camera trails by about 0.3 m and turns around in roughly 70 ms.
const RESPONSE := 27.0
const SNAP_DISTANCE := 2.5
var _target := Vector3.INF
var _previous := Vector3.ZERO
var _center := Vector3.ZERO
var _velocity := Vector3.ZERO

func reset(point: Vector3) -> void:
	_target = point
	_previous = point
	_center = point
	_velocity = Vector3.ZERO

func step(point: Vector3, delta: float) -> void:
	if not _target.is_finite() or _target.distance_squared_to(point) > SNAP_DISTANCE * SNAP_DISTANCE:
		reset(point)
		return
	_target = point
	_previous = _center
	# Exact spring solution over one physics tick with a fixed target.
	var offset := _center - point
	var slope := _velocity + offset * RESPONSE
	var decay := exp(-RESPONSE * delta)
	_center = point + (offset + slope * delta) * decay
	_velocity = (_velocity - slope * RESPONSE * delta) * decay
	if _center.distance_squared_to(point) < 1e-8 and _velocity.length_squared() < 1e-6:
		_center = point
		_velocity = Vector3.ZERO

func sample(fraction: float) -> Vector3:
	return _previous.lerp(_center, fraction)
