# The headless renderer doesn't retain MultiMesh colors. Record the pieces
# submitted to the actual hit shader, including their packed tier/outcome.
extends "res://scripts/hit_fx.gd"
var pieces := {}
func piece(kind: Kind, _at: Vector3, _motion: Vector3, _life: float, _size: float, color: Color, spare := Vector2(.05,0)) -> void:
	super.piece(kind,_at,_motion,_life,_size,color,spare)
	if not pieces.has(kind): pieces[kind] = []
	pieces[kind].append([color, int(spare.y)])
