extends "res://tests/veilbloom_stage.gd"
## The Vampire Countess on graveyard soil. Same keys and options as the Veilbloom
## stage, plus K for the greatsword (--skill=harvest_t4).
##
##   godot --path . res://tests/vampire_countess_stage.tscn

func _init() -> void:
	species = "vampire_countess"
	roster = "res://data/graveyard_monsters.json"
	windup = 85.
	distance = "2.4"
	ground = Color("3a3d4a")
	daylight = .6
	second_skill = "harvest_t4"
