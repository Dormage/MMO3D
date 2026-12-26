extends RefCounted
## One crisp nudge along a blow, with an exponential return. Never a rattle.
const Tuning := preload("res://scripts/combat_tuning.gd")
var offset := Vector3.ZERO

func push(direction: Vector3, strength := 1.) -> void:
	if not Controls.options.camera_shake:
		return
	var limit := Tuning.camera_push*1.25
	offset = (offset+direction.slide(Vector3.UP).normalized()*Tuning.camera_push*strength).limit_length(limit)

func advance(delta: float) -> Vector3:
	var now := offset
	offset *= exp(-delta/Tuning.camera_return)
	if offset.length_squared() < .000004:
		offset = Vector3.ZERO
	return now
