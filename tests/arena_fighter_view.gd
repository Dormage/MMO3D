extends "res://scripts/online_combat.gd"

var captured := {}
var swings := {}
var hits := {}
func _apply_frame(net: Node, frame: Dictionary) -> void:
	super(net,frame)
	if frame.events:
		captured[frame.tick] = frame
	for ev in frame.events:
		if ev[0]=="cast" and _hero(net,ev[1])._attacking:
			swings[ev[1]] = true
		if ev[0]=="duel_hit" and hud.numbers:
			hits[ev[2]] = true
